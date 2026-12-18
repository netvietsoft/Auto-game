"""Offline accounting and campaign boundaries. Thử thống kê và giới hạn điều khiển khi ngoại tuyến."""
from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from nextai_macos.__main__ import main
from nextai_macos.core_loader import (
    AgentAction, GameState, HudTelemetry, HybridTacticalBrain, StagePlaybookStore, load_macos_profile,
)
from nextai_macos.poe2_accounting import CounterReader, InventorySurvey, Ledger
from nextai_macos.poe2_journal import TOWN
from nextai_macos.poe2_loadout import _INVENTORY
from nextai_macos.poe2_progress import publish_local, render
from nextai_macos.poe2_session import Campaign, CampaignOptions


def bag_image() -> Image.Image:
    """Synthetic header, item and number regions. Tạo tiêu đề, ô vật phẩm và vùng số giả."""
    a = np.full((568, 960, 3), 13, dtype=np.uint8)
    a[56:72, 741:841] = (219, 194, 102)
    a[63, 793-len(_INVENTORY):793+len(_INVENTORY), 1] = 194 - np.repeat(_INVENTORY, 2) * 8
    a[327:347, 639:659] = (25, 54, 20)
    a[331:343, 645:653] = 107
    a[466, 657:670] = 170
    a[550, 344:479] = 156
    return Image.fromarray(a)


class ProgressTests(unittest.TestCase):
    """Never use real game files or controls. Tách khỏi màn hình, nhật ký và phím thật."""

    def setUp(self):
        """Use synthetic timestamps. Dùng đồng hồ mô phỏng."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.pic = Image.new("RGB", (960, 568), "#202020")
        self.tel = HudTelemetry(1, 960, 568, hp_pct=93, resource_pct=87, detected_state=GameState.NAVIGATION)
        self.book = Ledger()

    def test_balance_interval_and_net_loss(self):
        """Net change can be negative. Tính tốc độ theo mốc đọc thay vì thời lượng cả phiên."""
        self.assertIsNone(self.book.summary()["gold"]["first"])
        self.book.snapshot("gold", 120, 11)
        self.assertIsNone(self.book.summary()["gold"]["delta"])
        self.book.snapshot("gold", 117, 25)
        self.assertIsNone(self.book.summary()["gold"]["per_hour"])
        self.book.snapshot("gold", 100, 71)
        self.book.snapshot("gold", 900, 51)
        self.book.snapshot("xp", 0, 52)
        data = self.book.summary()
        self.assertEqual(data["gold"], dict(first=120, latest=100, seconds=60, delta=-20, per_hour=-1200.))
        self.assertEqual(data["xp"]["latest"], 0)
        self.assertIsNone(data["credited"]["gold"])

    def test_credited_only_after_two_matching_observations(self):
        """Visible drops and chat cannot count as receipts. Không tính chữ chat hay nhãn rơi."""
        self.tel.detected_state = GameState.LOOT
        labels = [("100 Gold", 439, 249), ("+40 Gold", 50, 320), ("+1 Uncut Spirit Gem", 792, 327),
                  ("+8 Gold", 455, 209), ("+1 Uncut Skill Gem", 417, 272), ("+1,00 Gold", 470, 251)]
        self.book.observe(self.tel, self.pic, labels, True, 1.)
        self.assertTrue(self.book.receipt_pending)
        self.book.observe(self.tel, self.pic, labels, False, 1.1)
        self.assertIsNone(self.book.summary()["credited"]["gold"])
        for t in (1.6, 2., 6., 6.5):
            self.book.observe(self.tel, self.pic, labels, True, t)
        self.assertFalse(self.book.receipt_pending)
        self.assertEqual(self.book.summary()["credited"], dict(gold=8, skill=1, spirit=None, support=None))
        self.book.observe(self.tel, self.pic, [], True, 7.)
        for t in (12., 12.6):
            self.book.observe(self.tel, self.pic, labels, True, t)
        self.assertEqual(self.book.summary()["credited"]["gold"], 16)

    def test_no_pair_across_loading_modal_or_slow_ocr(self):
        """A stale confirmation must fail. Không nối chữ qua tải cảnh hoặc mất quan sát."""
        labels = [("+1,500 Gold", 455, 209)]
        for i, mode in enumerate(("is_loading", "is_dead", "is_modal_open", "captcha_detected")):
            self.book.observe(self.tel, self.pic, labels, True, i*4.)
            setattr(self.tel, mode, True)
            self.book.observe(self.tel, self.pic, labels, True, i*4.+.4)
            setattr(self.tel, mode, False)
            self.book.observe(self.tel, self.pic, labels, True, i*4.+.8)
        self.assertIsNone(self.book.summary()["credited"]["gold"])

    def test_two_scales_header_and_width_required(self):
        """Reject truncated digits and broken XP. Bỏ kết quả thiếu chữ số hoặc XP sai."""
        reader = CounterReader()
        xp = "Current Exp: 15,383 / Next Level: 20,000"
        bad = "Current Exp: 15,383 / Next Level: 10,000"
        for reads, result in [
            (["207", "207", xp, xp], (207, 15383)), (["207", "307", xp, bad], (None, None)),
            (["07", "07", bad, bad], (None, None)), (["7", "7", xp, xp], (None, 15383)),
        ]:
            with patch.object(reader, "_line", side_effect=reads):
                self.assertEqual(reader.values(bag_image()), result)
        with patch.object(reader, "_line", side_effect=AssertionError("Unexpected OCR")):
            self.assertEqual(reader.values(self.pic), (None, None))
            self.assertEqual(reader.values(self.pic.resize((960, 540))), (None, None))

    def test_verified_gem_cells_are_separate_from_receipts(self):
        """A hovered cell isn't a pickup. Không cộng ô đang trỏ vào số ngọc nhặt được."""
        labels = [("Uncut Skill Gem (Level 2)", 649, 282), ("Uncut Spirit Gem (Level 1)", 698, 282)]
        with patch.object(self.book.reader, "values", return_value=(207, None)):
            for t in (0., 1.):
                self.book.observe(self.tel, bag_image(), labels, True, t)
        self.assertEqual(self.book.summary()["verified_gem_cells"], {"skill": 1})
        self.assertEqual(self.book.scans, 1)
        self.assertIsNone(self.book.summary()["credited"]["skill"])

    @patch("nextai_macos.poe2_accounting.verified_town", return_value=True)
    def test_survey_requires_ownership_and_fresh_frames(self, verified):
        """Only the original confirmed proposal may advance. Kiểm tra đúng lệnh đã gửi."""
        survey = InventorySurvey()
        self.assertIsNone(survey.decide(self.tel, self.pic, [], 0., True, "Clearfell"))
        self.assertEqual(survey.decide(self.tel, self.pic, [], 1., True, TOWN).action, "wait")
        self.assertEqual(survey.decide(self.tel, self.pic, [], 2., True, TOWN).action, "wait")
        self.tel.frame_index += 1
        move = survey.decide(self.tel, self.pic, [], 2.5, True, TOWN)
        self.assertEqual((move.action, move.key), ("hover", None))
        survey.confirmed(AgentAction("hover"), 2.5)
        self.assertEqual(survey.phase, "idle")
        survey.confirmed(move, 2.6)
        self.assertEqual(survey.phase, "xp")
        self.tel.frame_index += 1
        opened = survey.decide(self.tel, self.pic, [], 3.2, True, TOWN)
        self.assertEqual(opened.key, "i")
        survey.confirmed(opened, 3.2)
        self.tel.frame_index += 1
        self.assertTrue(survey.decide(self.tel, bag_image(), [("Trade", 500, 500)], 4., True, TOWN).safety_hold)
        self.assertFalse(survey.active)
        self.assertEqual(survey.completed, 0)

    def game(self):
        """Isolated profile. Tạo hồ sơ tạm, không mở nhật ký thật."""
        profile = load_macos_profile("poe2_click_to_move")
        brain = HybridTacticalBrain(profile, enable_backend_vlm=False)
        options = CampaignOptions(inventory_scan=False, dashboard_dir=self.path)
        run = Campaign(StagePlaybookStore(self.path / "books"), options, False, self.path)
        run.reader.read = Mock(return_value=[])
        return run, brain

    def test_camp_does_not_route_or_count_empty_combat(self):
        """Camp colors cannot send the character out. Chặn tự chạy khỏi trại."""
        run, brain = self.game()
        self.tel.zone_name, self.tel.zone_confidence = TOWN, .97
        self.tel.detected_state = GameState.COMBAT
        with patch.object(run.route, "decide", side_effect=AssertionError("route")):
            for keys in ([], ["w"]):
                self.tel.ready_skills = keys
                self.assertEqual(run.decide(brain, self.tel, self.pic, 1.).action, "wait")
        self.assertEqual(run.combat_frames, 0)
        self.assertFalse(self.path.joinpath("index.html").exists())

    def test_latched_review_blocks_ui_and_route_until_resume(self):
        """A latch overrides gear, recovery and route. Dừng khóa mọi nhánh kể cả hồi sinh."""
        run, brain = self.game()
        for gate in (run.route.gate, brain.safety_gate):
            with patch.object(gate, "_paused_review", True):
                for t in (1., 2.):
                    self.assertTrue(run.decide(brain, self.tel, self.pic, t).safety_hold)
        run.reader.read.assert_not_called()

    def test_new_receipt_schedules_fast_sample_without_delaying_reflex(self):
        """Immediate danger takes priority. Ưu tiên né đòn trước khi đọc thưởng."""
        run, brain = self.game()
        run.reader.read.return_value = [("+5 Gold", 451, 230)]
        self.tel.enemies = [Mock(label="unknown")]
        with patch.object(brain, "decide", return_value=AgentAction("wait")):
            run.decide(brain, self.tel, self.pic, 1.)
            self.assertLessEqual(run._next_read, 1.55)
            self.tel.hp_delta = -25.
            run.decide(brain, self.tel, self.pic, 1.6)
            self.assertEqual(run.reader.read.call_count, 1)
            self.tel.hp_delta = 0.
            run.decide(brain, self.tel, self.pic, 1.8)
        self.assertEqual(run.ledger.summary()["credited"]["gold"], 5)

    def test_dashboard_live_final_empty_and_escaped(self):
        """Hide unknown counts and disable final refresh. Ô chưa có dữ liệu giữ dấu gạch."""
        data = {"period": "<script>x</script>", "journal": {"status": "waiting"}, "chat": "ignored"}
        page = render(data)
        self.assertNotIn("<script>", page)
        self.assertNotIn("ignored", page)
        self.assertIn("Khu chiến đấu</small><strong>—", page)
        self.assertNotIn("http://", page)
        data.pop("chat")
        publish_local(self.path, data, live=True)
        dest = self.path / "index.html"
        self.assertIn('http-equiv="refresh"', dest.read_text())
        self.assertIn("AutoGame · ĐANG THEO DÕI", dest.read_text())
        data.update(journal={"status": "ready", "map_count": 1, "deaths_by_area": {"Mud Burrow": 2}})
        publish_local(self.path, data)
        self.assertNotIn('http-equiv="refresh"', dest.read_text())
        self.assertIn("Mud Burrow", dest.read_text())
        self.assertIn("AutoGame · BÁO CÁO PHIÊN", dest.read_text())
        self.assertEqual(json.loads((self.path / "summary.json").read_text()), data)
        self.assertEqual(len(list(self.path.iterdir())), 2)

    def test_panel_motion_never_clicks_or_suppresses_damage(self):
        """Deny input until motion clears. Không bấm khi hiệu ứng túi giống đòn đánh."""
        run, brain = self.game()
        run.config = CampaignOptions()
        run.survey.phase, run.survey.since = "bag", 1.
        self.tel.incoming_threat = (396, 240, 2130.)
        self.tel.zone_name, self.tel.zone_confidence = TOWN, .95
        self.tel.is_modal_open = True
        self.tel.detected_state = GameState.INVENTORY
        with patch.object(run.ledger.reader, "values", return_value=(None, None)):
            self.assertEqual(run.decide(brain, self.tel, bag_image(), 1.2).action, "wait")
            self.assertTrue(run.survey.active)
            self.assertTrue(run.decide(brain, self.tel, bag_image(), 2.35).safety_hold)
            run.survey.phase, run.survey.since = "closing", 3.
            self.tel.hp_delta = -5
            self.assertTrue(run.decide(brain, self.tel, self.pic, 3.1).safety_hold)

    def test_expiry_retries_fresh_evidence_without_losing_owned_panel(self):
        """No retry of stale coordinates. Loại bỏ tọa độ cũ, giữ quyền đóng đúng túi."""
        run, _ = self.game()
        run.well.phase, run.well.since = "refill", 2.
        run.well.candidate = (334, 227)
        click = AgentAction("move_click", x=334, y=227, decision_source="poe2_well")
        run.well.pending = click
        run.expired(click)
        self.assertIsNone(run.well.pending)
        self.assertIsNone(run.well.candidate)
        self.assertEqual((run.well.phase, run.well.since, run.well.clicks), ("refill", 2., 0))
        run.survey.phase, run.survey.since = "inspect", 4.
        action = run.survey._propose("inspect", (649, 337))
        run.expired(action)
        self.assertEqual(run.survey.cells, [(649, 337)])
        self.assertTrue(run.survey.active)
        self.assertEqual(run.survey.since, 4.)
        self.assertEqual(run.stats()["expired_frames"], 2)
        self.assertEqual(run.inputs, 0)

    def test_keep_aggregate_report_after_next_session(self):
        """Overwriting the live report preserves final files. Phiên sau vẫn xem được báo cáo cũ."""
        run, brain = self.game()
        self.assertIsNone(run._dashboard)
        run._dashboard = self.path
        run.decide(brain, self.tel, self.pic, 1.)
        run.finish()
        publish_local(self.path, {"frames": 5}, live=True)
        archived = list(self.path.glob("sessions/*/summary.json"))
        self.assertEqual(len(archived), 1)
        self.assertEqual(json.loads(archived[0].read_text())["frames"], 1)
        self.assertNotIn('http-equiv="refresh"', archived[0].with_name("index.html").read_text())

    def test_invalid_dashboard_flags(self):
        """Report options stay on the campaign. Cờ bảng theo dõi chỉ dùng đúng hồ sơ."""
        for args in (["--mode", "replay", "--dashboard-dir", str(self.path)],
                     ["--mode", "live", "--no-campaign", "--no-auto-well"],
                     ["--mode", "live", "--no-dashboard", "--dashboard-dir", str(self.path)]):
            with patch("sys.stderr", new_callable=io.StringIO), self.assertRaises(SystemExit) as error:
                main(["--profile", "poe2_click_to_move", *args])
            self.assertEqual(error.exception.code, 2)
