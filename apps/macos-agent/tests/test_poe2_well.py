"""Offline town trips and negative evidence. Kiểm thử về trại ngoại tuyến và trường hợp phải dừng."""

import sys
import tempfile
import unittest
from pathlib import Path
from typing import Optional
from unittest.mock import patch

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nextai_macos.core_loader import (
    AgentAction, GameState, HudTelemetry, HybridTacticalBrain, StagePlaybookStore, load_macos_profile,
)
from nextai_macos.poe2_loadout import _INVENTORY
from nextai_macos.poe2_session import Campaign, CampaignOptions
from nextai_macos.poe2_well import TownWell, verified_town, _BUTTON_LIGHT, _PLATES, _SPENT, _WELL


def _glyph(a, x, y, pattern):
    """Render synthetic label evidence. Tạo chữ mô phỏng từ độ tương phản theo cột."""
    for i, value in enumerate(pattern):
        col = x-len(pattern)+2*i
        a[y+(-4 if i%2 else 3), col:col+2, 1] = value


def _scene(destination="", town=False, spent=False, arc=True, water=True, button=True):
    """No screenshot fixtures or Quartz. Không dùng ảnh cá nhân hoặc gửi phím thật."""
    a = np.zeros((568, 960, 3), dtype=np.uint8)
    if button:
        a[513:523, 724:754, 1] = np.repeat(_BUTTON_LIGHT, 2)
        a[513:518, 724:754, 1] += 9
        a[518:523, 724:754, 1] -= 9
    if town:
        a[505:514, 769:787] = 165
        if spent:
            _glyph(a, 628, 173, _SPENT)
        else:
            _glyph(a, 676, 148, _WELL)
            if water:
                a[168:198, 653:700] = (32, 140, 150)
    if destination:
        x, y = (418, 195) if spent else (480, 165) if town else (480, 139)
        _glyph(a, x, y, _PLATES[destination])
        if arc:
            a[y+15:y+35, x-40:x+40] = (160, 175, 220)
    return Image.fromarray(a)


class WellTests(unittest.TestCase):
    """Drive transitions using independently dispatched commands. Xác nhận từng lệnh đã gửi."""

    def setUp(self):
        """Start on a calm field with empty flasks. Bắt đầu ở vùng an toàn khi hết bình."""
        self.w = TownWell()
        self.t = HudTelemetry(0, 960, 568, 26, 80, ready_skills=["w", "r"], life_flask_pct=0)
        self.field = _scene()
        self.portal = _scene("clearfell encampment")
        self.town = _scene("red vale", town=True)
        self.spent = _scene("red vale", town=True, spent=True)

    def step(self, now, image=None, sampled=True, zone="The Red Vale", labels=(), survey=False) -> Optional[AgentAction]:
        """Advance one tick without dispatch. Quan sát một bước chưa gửi lệnh."""
        self.t.frame_index += 1
        return self.w.decide(self.t, image or self.field, list(labels), now, sampled, zone, survey=survey)

    def click(self, start, image, point, gap=.7):
        """Require two readings at the same location. Hai lần phải khớp vị trí."""
        self.assertEqual(self.step(start, image).action, "wait")
        action = self.step(start+gap, image)
        self.assertEqual((action.action, action.button, action.x, action.y), ("move_click", "left", *point))
        self.w.confirmed(action, start+gap)

    def enter(self):
        """Cast and enter a verified portal. Mở và đi qua cổng trại đã xác minh."""
        self.click(0, self.field, (737, 518), 3)
        self.click(4, self.portal, (480, 139))
        self.t.is_loading = True
        self.assertEqual(self.step(5).action, "wait")
        self.t.is_loading = False
        self.t.ready_skills = []
        self.t.detected_state = GameState.COMBAT

    def test_return_to_moved_portal_only_after_refill(self):
        """Return coordinates must move with camera. Dùng tọa độ mới sau khi di chuyển."""
        self.enter()
        self.assertTrue(verified_town(self.town, []))
        self.click(6, self.town, (676, 148))
        self.assertEqual(self.step(7, self.spent).action, "wait")
        self.t.hp_pct = 97
        self.assertEqual(self.step(8, self.spent).action, "wait")
        self.assertEqual(self.step(9, self.spent).action, "wait")
        self.t.life_flask_pct = 49
        self.assertTrue(verified_town(self.spent, []))
        self.click(10, self.spent, (418, 195))
        self.assertEqual(self.w.summary()["refills"], 1)
        self.t.ready_skills = ["w"]
        self.t.detected_state = GameState.NAVIGATION
        self.assertEqual(self.step(12, zone="Grelwood").action, "wait")
        self.assertEqual(self.step(13).action, "wait")
        self.assertEqual(self.w.summary()["returned"], 0)
        self.assertEqual(self.step(14).action, "wait")
        self.assertEqual(self.w.summary()["returned"], 1)
        self.assertEqual(self.w.summary()["clicks"], 4)
        self.assertFalse(self.w.active)
        self.t.hp_pct, self.t.life_flask_pct = 14, 0
        self.assertIsNone(self.step(15))

    def enter_survey(self):
        """Only a verified refill grants a survey. Chỉ mở kiểm tra túi sau khi đã xác nhận hồi bình."""
        self.enter()
        self.click(6, self.town, (676, 148))
        self.t.hp_pct = 97
        for now in (7, 8):
            self.assertEqual(self.step(now, self.spent, survey=True).action, "wait")
        self.assertEqual(self.w.phase, "refill")
        self.t.life_flask_pct = 44
        self.assertEqual(self.step(9, self.spent, survey=True).action, "wait")
        self.assertEqual(self.w.phase, "refill")
        self.assertEqual(self.step(10, self.spent, survey=True).action, "wait")
        self.assertEqual(self.w.phase, "survey")
        self.assertEqual((self.w.refills, self.w.clicks), (1, 3))
        self.assertIsNone(self.w.pending)
        self.assertIsNone(self.w.candidate)

    def test_survey_resumes_once_with_two_fresh_portal_samples(self):
        """Discard the pre-survey location. Không bấm cổng theo ảnh cũ trước khi mở túi."""
        self.enter_survey()
        self.t.is_modal_open = True
        self.t.detected_state = GameState.INVENTORY
        self.assertEqual(self.step(11, self.spent, labels=[("Inventory", 750, 90)]).action, "wait")
        self.t.is_modal_open = False
        self.t.detected_state = GameState.COMBAT
        self.assertEqual(self.step(12, self.spent).action, "wait")
        self.assertEqual(self.w.resume(12, success=True).action, "wait")
        self.assertEqual(self.w.decide(self.t, self.spent, [], 13, survey=True).action, "wait")
        self.assertIsNone(self.w.candidate)
        moved = np.asarray(self.spent).copy()
        moved[160:245, 350:500] = np.roll(moved[160:245, 350:500], 17, axis=1)
        frame = Image.fromarray(moved)
        self.assertEqual(self.step(14, frame, survey=True).action, "wait")
        action = self.step(15, frame, survey=True)
        self.assertEqual((action.action, action.x, action.y), ("move_click", 435, 195))
        self.w.confirmed(action, 15)
        self.assertEqual((self.w.phase, self.w.refills, self.w.clicks), ("return", 1, 4))

    def test_survey_failure_never_clicks_return(self):
        """Bound the whole pause, including the last tick. Giới hạn cả thời gian chờ đóng túi."""
        for failure in ("aborted", "late_resume", "timeout", "danger", "trade"):
            with self.subTest(failure=failure):
                self.w = TownWell()
                self.t = HudTelemetry(0, 960, 568, 26, 80, ready_skills=["w", "r"], life_flask_pct=0)
                self.enter_survey()
                if failure == "aborted":
                    action = self.w.resume(12, success=False)
                elif failure == "late_resume":
                    action = self.w.resume(40, success=True)
                elif failure == "timeout":
                    action = self.step(40, self.spent, sampled=False)
                elif failure == "danger":
                    self.t.incoming_threat = (430, 220, 15)
                    action = self.step(12, self.spent)
                else:
                    action = self.step(12, self.spent, labels=[("Trade", 400, 100)])
                self.assertTrue(action.safety_hold)
                self.assertFalse(self.w.active)
                self.assertTrue(self.w.resume(41, success=True).safety_hold)
                self.assertIsNone(self.step(42, self.spent))
                self.assertEqual((self.w.refills, self.w.returned, self.w.clicks), (1, 0, 3))

    def replay(self, inventory_scan):
        """Simulate each confirmed action without OCR. Mô phỏng từng thao tác khi OCR không đọc được chữ."""
        bag = np.full((568, 960, 3), 13, dtype=np.uint8)
        bag[56:72, 741:841] = (219, 194, 102)
        bag[63, 793-len(_INVENTORY):793+len(_INVENTORY), 1] = 194 - np.repeat(_INVENTORY, 2) * 8
        bag[331:343, 645:653] = 107
        panel = Image.fromarray(bag)
        scenes = [self.field, self.portal, self.town]
        if inventory_scan:
            scenes += [self.spent, self.spent, panel, panel]
        scenes += [self.spent, self.field]
        brain = HybridTacticalBrain(load_macos_profile("poe2_click_to_move"), enable_backend_vlm=False)
        no_labels = patch("nextai_macos.poe2_session.HudReader.read", return_value=[])
        no_counters = patch("nextai_macos.poe2_accounting.CounterReader.values", return_value=(None, None))
        with tempfile.TemporaryDirectory() as tmp, no_labels, no_counters:
            root = Path(tmp)
            options = CampaignOptions(inventory_scan=inventory_scan)
            game = Campaign(StagePlaybookStore(root / "books"), options, persist=False, cache=root)
            clicks = []
            survey = []
            tick = 0
            for step, frame in enumerate(scenes):
                town = 2 <= step < len(scenes)-1
                # The HUD classifier reported combat in both town views. Cả hai ảnh trại từng bị nhận nhầm giao tranh.
                state = GameState.COMBAT if town else GameState.NAVIGATION
                if frame is panel:
                    state = GameState.INVENTORY
                for _ in range(60):
                    tick += 1
                    tel = HudTelemetry(tick, 960, 568, 94 if step >= 3 else 22, 80,
                                       ready_skills=[] if town else ["w", "r"],
                                       detected_state=state, is_modal_open=frame is panel,
                                       life_flask_pct=39 if step >= 3 else 0,
                                       zone_name="" if town else "The Red Vale", zone_confidence=1.)
                    action = game.decide(brain, tel, frame, tick/6)
                    self.assertFalse(action.safety_hold, action.reason)
                    if action.action != "wait":
                        if action.decision_source == "poe2_survey":
                            self.assertEqual((game.well.phase, len(clicks)), ("survey", 3))
                            survey.append((action.action, action.key, action.x, action.y))
                        else:
                            self.assertEqual((action.decision_source, action.action), ("poe2_well", "move_click"))
                            clicks.append((action.reason, action.x, action.y))
                        game.confirmed(action, tick/6, simulated=True)
                        break
                    if game.well.returned:
                        break
                else:
                    self.fail(f"stalled at scene {step}")
            report = game.finish()
            self.assertEqual(clicks, [("prepare", 737, 518), ("portal", 480, 139),
                                      ("town", 676, 148), ("refill", 418, 195)])
            self.assertEqual(report["well"]["returned"], 1)
            self.assertEqual(report["combat_frames"], 0)
            self.assertEqual((report["inputs"], report["hud_deaths"]), (0, 0))
            self.assertEqual(report["bag_surveys"], int(inventory_scan))
            self.assertFalse(any(p.is_file() for p in root.rglob("*")))
            return survey

    def test_campaign_replay_ignores_false_combat_without_survey(self):
        """Replay five scenes with four clicks. Phát lại năm cảnh khi tắt kiểm tra túi."""
        self.assertEqual(self.replay(inventory_scan=False), [])

    def test_campaign_replay_surveys_after_refill_before_return(self):
        """Only hover and toggle inventory while paused. Chỉ rê chuột và bật tắt túi khi tạm dừng."""
        self.assertEqual(self.replay(inventory_scan=True), [
            ("hover", None, 370, 562), ("key_tap", "i", None, None),
            ("hover", None, 649, 337), ("key_tap", "i", None, None),
        ])

    def test_no_icon_no_zone_or_charge_available(self):
        """Do not open a portal on incomplete evidence. Thiếu chứng cứ thì không mở cổng."""
        for t in (0, 1, 2, 3, 4):
            self.assertIsNone(self.step(t, _scene(button=False)))
            self.assertIsNone(self.step(t, zone=""))
            self.assertIsNone(self.step(t, zone="Clearfell Encampment"))
        self.t.life_flask_pct = 12
        self.assertIsNone(self.step(10))
        self.t.life_flask_pct = 0
        self.t.frame_age_ms = 600
        self.assertIsNone(self.step(11))
        self.assertEqual(self.w.clicks, 0)

    def test_danger_or_panel_invalidates_candidates(self):
        """No portal under fire or behind a modal. Tránh bị đánh và bảng che."""
        self.step(0)
        self.t.incoming_threat = (430, 220, 15)
        self.assertIsNone(self.step(3))
        self.assertFalse(self.w.active)
        self.t.incoming_threat = None
        self.step(4)
        self.t.hp_delta = -15
        self.assertIsNone(self.step(7))
        self.t.hp_delta = 0
        self.step(8)
        self.t.captcha_detected = True
        self.assertTrue(self.step(11).safety_hold)
        self.t.captcha_detected = False
        self.step(12)
        self.assertTrue(self.step(15, labels=[("Trade", 460, 115)]).safety_hold)
        self.assertEqual(self.w.clicks, 0)

    def test_no_dispatch_no_progress(self):
        """Only acknowledge the actual command. Chỉ chấp nhận đúng lệnh vừa đề xuất."""
        self.step(0)
        action = self.step(3)
        self.w.confirmed(AgentAction("wait"), 3)
        self.assertEqual(self.step(4, self.portal).action, "wait")
        self.assertEqual(self.w.trips, 0)
        self.w.reset()
        self.w.confirmed(action, 4)
        self.assertFalse(self.w.active)
        self.assertEqual(self.w.clicks, 0)

    def test_fresh_labels_and_timeout(self):
        """Do not accept stale frames or plain text. Không dùng ảnh cũ hoặc chỉ có chữ."""
        self.click(0, self.field, (737, 518), 3)
        self.assertEqual(self.step(4, self.portal).action, "wait")
        self.assertEqual(self.w.decide(self.t, self.portal, [], 5, True, "Red Vale").action, "wait")
        self.assertEqual(self.step(6, self.portal, sampled=False).action, "wait")
        self.assertEqual(self.step(7, _scene("clearfell encampment", arc=False)).action, "wait")
        self.assertEqual(self.step(8, self.portal, labels=[("Mud Burrow", 480, 138)]).action, "wait")
        self.assertEqual(self.step(9, self.portal).action, "wait")
        self.assertTrue(self.step(16, self.portal).safety_hold)
        self.assertEqual(self.w.clicks, 1)

    def test_well_requires_basin_and_correct_return_label(self):
        """Ignore wrong portals and empty basins. Bỏ qua cổng sai vùng và giếng cạn."""
        self.enter()
        images = [_scene("red vale", town=True, water=False), _scene("mud burrow", town=True), self.spent]
        for n, img in enumerate(images):
            for t in (7+2*n, 8+2*n):
                self.assertEqual(self.step(t, img).action, "wait")
        self.assertEqual(self.w.clicks, 2)
        self.assertTrue(self.step(44, self.town).safety_hold)
        self.assertFalse(verified_town(self.portal, []))
        self.assertFalse(verified_town(self.town.resize((970, 568)), []))

    def test_damage_during_cast_discards_portal_and_preserves_cooldown(self):
        """No stale entrance after damage. Hủy mục tiêu cổng sau khi bị đánh."""
        self.click(0, self.field, (737, 518), 3)
        self.assertEqual(self.step(4, self.portal).action, "wait")
        self.t.hp_pct = 12
        self.assertIsNone(self.step(5, self.portal))
        self.assertFalse(self.w.active)
        self.assertIsNone(self.step(7))
        self.assertEqual(self.w.summary()["trips"], 1)

    def test_conflicting_zone_and_stale_layout(self):
        """Require consistent origin and size. Xác nhận tên khu và kích thước cửa sổ."""
        self.t.zone_confidence, self.t.zone_name = .97, "The Grelwood"
        self.assertIsNone(self.step(0))
        self.assertIsNone(self.step(4))
        self.assertEqual(self.step(5, zone="Grelwood").action, "wait")
        self.assertTrue(self.step(8, image=self.field.resize((1920, 972))).safety_hold)
        self.assertEqual(self.w.clicks, 0)

    def test_wrong_destination_after_refill_aborts(self):
        """Reject a different return portal. Không bấm cổng về khác tên."""
        self.enter()
        self.click(6, self.town, (676, 148))
        self.t.hp_pct, self.t.life_flask_pct = 97, 45
        wrong = _scene("grelwood", town=True, spent=True)
        for t in (8, 9, 10):
            self.assertEqual(self.step(t, wrong).action, "wait")
        self.assertTrue(self.step(20, wrong).safety_hold)
        self.assertEqual(self.w.clicks, 3)
        self.assertEqual(self.w.returned, 0)
