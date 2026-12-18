"""Offline integration of the Mac campaign. Thử luồng chơi trên ảnh giả, không gửi phím thật."""

from __future__ import annotations

import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, call, patch

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nextai_macos.__main__ import main
from nextai_macos.core_loader import (
    AgentAction, ControlMode, GameState, HudTelemetry, HybridTacticalBrain, StagePlaybookStore, load_macos_profile,
)
from nextai_macos.macos_input import MACOS_KEYCODE_MAP, NativeQuartzBackend, kCGEventFlagMaskCommand
from nextai_macos.macos_runner import MacOSGameAgentRunner
from nextai_macos.poe2_ocr import HudReader
from nextai_macos.poe2_recovery import ClientRestart, Recovery
from nextai_macos.poe2_session import Campaign, CampaignOptions
from nextai_macos.poe2_sync import ExperienceSync


class CampaignTests(unittest.TestCase):
    """Test transitions with a synthetic clock. Kiểm tra trạng thái bằng đồng hồ mô phỏng."""

    def setUp(self):
        """No user captures or live store. Cách ly toàn bộ ảnh và dữ liệu học."""
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)
        self.store = StagePlaybookStore(self.path / "books")
        self.pic = Image.new("RGB", (960, 568), "#383838")
        self.tel = HudTelemetry(1, 960, 568, hp_pct=88, resource_pct=75, ready_skills=["w", "r"],
                                detected_state=GameState.NAVIGATION)
        self.lost = [("An unexpected disconnection occurred", 460, 205), ("Reconnect", 478, 327)]
        self.profile = load_macos_profile("poe2_click_to_move")
        self.brain = HybridTacticalBrain(self.profile, enable_backend_vlm=False)
        self.brain.load_session_lessons(mac_live=True)

    def test_reconnect_and_verify_fresh_gameplay(self):
        """Confirm the correct character and a fresh HUD. Không tính khung chưa đọc là đã trở lại."""
        rec = Recovery("LocalTest")
        login = [("Gateway", 550, 208), ("Log in", 510, 377)]
        play = [("Characters", 640, 102), ("Selected: LocalTest", 740, 245), ("Play", 715, 460)]
        for sec, labels, reason in [(0, self.lost, "retry"), (3, login, "login"), (9, play, "play")]:
            self.assertEqual(rec.decide(self.tel, self.pic, labels, sec).action, "wait")
            action = rec.decide(self.tel, self.pic, labels, sec + .5)
            self.assertEqual((action.action, action.reason), ("move_click", reason))
            for extra in (.6, .7, .8, .9):
                rec.decide(self.tel, self.pic, [], sec + extra, False)
            self.assertTrue(rec.pending)
        for t in (10, 11, 12):
            rec.decide(self.tel, self.pic, [], t)
        self.assertFalse(rec.pending)
        self.assertEqual((rec.rejoins, rec.clicks), (1, 3))
        self.assertNotIn("localtest", str(rec.summary()).lower())

    def test_missing_button_stale_prompt_and_retry_limit(self):
        """Only one stable control is actionable. Không bấm nút mâu thuẫn hoặc quá hạn."""
        rec = Recovery()
        for labels, sec in [(self.lost, 0), (self.lost + [("OK", 455, 355)], 1),
                            (self.lost, 2), (self.lost, 7), (self.lost, 7.1)]:
            self.assertEqual(rec.decide(self.tel, self.pic, labels, sec).action, "wait")
        for sec in (7.6, 11, 11.5, 16, 16.5):
            rec.decide(self.tel, self.pic, self.lost, sec)
        self.assertEqual(rec.clicks, 3)
        self.assertTrue(rec.decide(self.tel, self.pic, self.lost, 28).safety_hold)
        self.assertEqual(rec.reason, "retry_limit")
        self.assertTrue(rec.decide(self.tel, self.pic, [], 110).safety_hold)

    def test_identity_and_verification_stop_all_input(self):
        """Stop for login challenges or wrong identity. Không tự điền tài khoản hoặc chọn nhân vật khác."""
        for extra in ("Password", "Verification code", "CAPTCHA", "Selected: Other"):
            rec = Recovery("LocalTest")
            rec.decide(self.tel, self.pic, self.lost, 0)
            labels = [("Characters", 600, 160), (extra, 720, 238), ("Play", 714, 460)]
            self.assertTrue(rec.decide(self.tel, self.pic, labels, 1).safety_hold)
            self.assertEqual(rec.clicks, 0)

    def test_freeze_then_recovery_and_loading_timeout(self):
        """Detect stalls independently of frame rate. Phân biệt màn đứng, tải và tự hồi phục."""
        rec = Recovery()
        self.assertIsNone(rec.decide(self.tel, self.pic, [], 0))
        self.assertEqual(rec.decide(self.tel, self.pic, [], 13).action, "wait")
        self.assertTrue(rec.decide(self.tel, self.pic, [], 60).safety_hold)
        self.assertEqual(rec.stalls, 1)
        self.assertIsNone(rec.decide(self.tel, Image.new("RGB", self.pic.size), [], 61))
        self.tel.is_loading = True
        rec.decide(self.tel, self.pic, [], 62)
        self.assertEqual(rec.decide(self.tel, self.pic, [], 153).reason, "loading_timeout")
        self.assertEqual(rec.clicks, 0)

    def test_optional_ocr_unavailable(self):
        """Missing OCR is explicit. Thiếu OCR phải báo trạng thái rõ ràng."""
        reader = HudReader()
        with patch("nextai_macos.poe2_ocr.importlib.import_module", side_effect=ImportError):
            self.assertEqual(reader.read(self.pic), [])
        self.assertEqual(reader.status, "unavailable")

    def test_recovery_preempts_loot_and_forgets_stale_prompts(self):
        """Reconnect before moving. Xóa xác nhận sau khi người dùng can thiệp."""
        run = Campaign(self.store, CampaignOptions(upgrade="Earthquake"), False, self.path)
        run.reader.read = Mock(return_value=self.lost)
        self.assertEqual(run.decide(self.brain, self.tel, self.pic, 0).reason, "verify_prompt")
        run.loadout.attempted = True
        run.interrupt()
        self.assertTrue(run.loadout.attempted)
        self.assertEqual(run.decide(self.brain, self.tel, self.pic, 2).reason, "verify_prompt")
        self.assertEqual(run.decide(self.brain, self.tel, self.pic, 3).reason, "retry")
        self.tel.captcha_detected = True
        self.assertTrue(run.decide(self.brain, self.tel, self.pic, 3.1).safety_hold)
        self.assertFalse(run.finish()["recovery"]["pending"])

    def test_healthy_navigation_and_bounded_revive(self):
        """Close the life threshold gap and bound revives. Bù máu trước khi đi, giới hạn hồi sinh."""
        run = Campaign(self.store, CampaignOptions(), False, self.path)
        run.reader.read = Mock(return_value=[])
        self.tel.hp_pct = 63
        self.tel.life_flask_pct = 80
        self.assertEqual(run.decide(self.brain, self.tel, self.pic, 0).key, "1")
        self.assertEqual(run.decide(self.brain, self.tel, self.pic, .5).action, "wait")
        self.tel.is_dead = True
        self.tel.detected_state = GameState.DEAD
        self.assertEqual(run.decide(self.brain, self.tel, self.pic, 2).action, "wait")
        self.tel.debug_meta["checkpoint_xy"] = (471, 353)
        for sec in (3, 9, 15):
            action = run.decide(self.brain, self.tel, self.pic, sec)
            self.assertEqual((action.x, action.y), (471, 353))
        self.assertTrue(run.decide(self.brain, self.tel, self.pic, 21).safety_hold)

    def test_recovery_wait_does_not_consume_navigation_retries(self):
        """Reproduce 19.2% HP with no charges. Chờ hồi máu không tiêu lượt kiểm tra bản đồ."""
        run = Campaign(self.store, CampaignOptions(), False, self.path)
        run.reader.read = Mock(return_value=[])
        self.tel.hp_pct = 19.2
        self.tel.life_flask_pct = 8.2
        self.tel.localization_status = "UNKNOWN"
        gate = self.brain.safety_gate
        with patch.object(run.route, "decide", side_effect=AssertionError("unsafe navigation")):
            for i in range(gate.max_wait_frames + 4):
                self.tel.frame_index = i
                if i == 8:
                    self.tel.life_flask_pct = 10.2
                    self.tel.is_stuck = True
                action = run.decide(self.brain, self.tel, self.pic, i * .25)
                self.assertEqual((action.action, action.key, action.safety_hold), ("wait", None, False))
            self.assertEqual(gate.blocked_proposals, 0)
            self.assertEqual(self.tel.localization_status, "UNKNOWN")
            self.tel.life_flask_pct = 30
            self.assertEqual(run.decide(self.brain, self.tel, self.pic, 5).key, "1")
            self.tel.hp_pct = 44
            self.assertEqual(run.decide(self.brain, self.tel, self.pic, 5.5).action, "wait")
            self.assertEqual(gate.blocked_proposals, 0)
            self.tel.hp_pct = 18
            self.tel.hp_delta = -26
            self.tel.incoming_threat = (535, 275, 90)
            roll = run.decide(self.brain, self.tel, self.pic, 6)
            self.assertEqual((roll.action, roll.key), ("aim_and_key", "space"))
            self.assertLess(roll.x, 480)
            self.tel.captcha_detected = True
            self.assertTrue(run.decide(self.brain, self.tel, self.pic, 7).safety_hold)

    def test_recovery_preserves_navigation_timeout_and_latched_pause(self):
        """Fail closed on actual moves. Giữ giới hạn đi mù và lệnh dừng đã kích hoạt."""
        run = Campaign(self.store, CampaignOptions(), False, self.path)
        run.reader.read = Mock(return_value=[])
        self.tel.hp_pct = 19.2
        self.tel.life_flask_pct = 8.2
        self.tel.localization_status = "UNKNOWN"
        self.tel.detected_state = GameState.WAIT_TARGET
        self.assertEqual(run.decide(self.brain, self.tel, self.pic, 0).action, "wait")
        gate = self.brain.safety_gate
        move = AgentAction("aim_and_key", state=GameState.NAVIGATION.value, key="q", x=595, y=290)
        for i in range(gate.max_wait_frames - 1):
            self.assertEqual(gate.validate(move, self.tel, is_poe2=True).action, "wait")
        self.assertEqual(run.decide(self.brain, self.tel, self.pic, 1).action, "wait")
        self.assertTrue(gate.validate(move, self.tel, is_poe2=True).safety_hold)
        for charges in (8.2, 45):
            self.tel.life_flask_pct = charges
            action = run.decide(self.brain, self.tel, self.pic, 2)
            self.assertTrue(action.safety_hold)
            self.assertEqual(action.action, "pause_human")

    def test_replay_does_not_publish_or_input(self):
        """Use actual replay, mock transport. Phát lại qua vòng chính, cấm gửi phím và Git."""
        # Verify CLI boundaries before simulating a replay. Kiểm tra giới hạn ngay tại dòng lệnh.
        with patch("sys.stdout", new_callable=io.StringIO) as output, self.assertRaises(SystemExit) as help_exit:
            main(["--help"])
        self.assertEqual(help_exit.exception.code, 0)
        self.assertIn("--sync-experience", output.getvalue())
        for arg in ("--reopen-game", "--sync-experience"):
            with patch("sys.stderr", new_callable=io.StringIO), self.assertRaises(SystemExit) as caught:
                main(["--profile", "poe2_click_to_move", "--mode", "replay", arg])
            self.assertEqual(caught.exception.code, 2)
        frames = self.path / "frames"
        frames.mkdir()
        self.pic.save(frames / "1.png")
        runner = MacOSGameAgentRunner(self.profile, mode="replay", quartz_backend=Mock(),
                                      campaign_options=CampaignOptions(sync=True))
        runner.playbook_store = runner.brain.playbook_store = self.store
        with patch.object(ExperienceSync, "publish") as publish, patch.object(HudReader, "read", return_value=[]):
            report = runner.run_replay(frames_dir=frames)
        self.assertEqual((report["os_events_sent"], report["backend_calls"]), (0, 0))
        self.assertEqual(report["campaign"]["frames"], 1)
        self.assertFalse(list(self.path.rglob("*.json")))
        publish.assert_not_called()

    def test_focus_after_ocr_and_human_override(self):
        """Recheck before dispatch. Kiểm tra lại tiêu điểm và phím dừng sau khi đọc chữ."""
        with self.assertRaises(ValueError):
            MacOSGameAgentRunner(self.profile, mode="live", allow_any_window=True, quartz_backend=Mock())
        runner = MacOSGameAgentRunner(self.profile, mode="live", quartz_backend=Mock())
        with self.assertRaises(ValueError):
            runner.run_replay(frames_dir=self.path)
        for malformed in [(), "960x568", (0, 0, 960), (0, 0, None, 568)]:
            with patch.object(runner.focus_guard, "get_foreground_info",
                              return_value=dict(rect=malformed, process_name="Path of Exile 2", title="Path of Exile 2")):
                self.assertFalse(runner.focus_guard.is_target_foreground()[0])
        rect = (0, 0, 960, 568)
        for event in ("human_moved_mouse", "emergency_triggered", "toggle_triggered", "unfocused", "resized", "old"):
            runner.control_mode = ControlMode.AI_CONTROLLING
            runner._stop_requested = False
            runner.focus_guard.is_target_foreground = Mock(return_value=(
                event != "unfocused", {"rect": (0, 0, 951, 568) if event == "resized" else rect}))
            runner.takeover.poll_events = Mock(return_value={k: event == k for k in
                ("human_moved_mouse", "emergency_triggered", "toggle_triggered")})
            with patch("nextai_macos.macos_runner.time.monotonic", return_value=10):
                self.assertFalse(runner._campaign_input_ok(rect, 6 if event == "old" else 9))
            if event == "emergency_triggered":
                self.assertEqual(runner.control_mode, ControlMode.STOPPED)
        self.assertEqual(runner.controller.os_events_sent, 0)

    def test_restart_after_confirmed_exit_only(self):
        """A window switch is insufficient. Không chạy lại vì mất tiêu điểm tạm thời."""
        watch = ClientRestart()
        with patch.object(watch, "_absent", return_value=False) as gone, patch.object(watch, "_open") as start:
            watch.poll(0, True, False)
            gone.assert_not_called()
            watch.poll(1, True, True)
            watch.poll(2, True, False)
            watch.poll(16, True, False)
            start.assert_not_called()
            gone.return_value = True
            watch.poll(22, True, False)
            watch.poll(25, False, False)
            watch.poll(42, True, False)
            start.assert_not_called()
            watch.poll(43, True, True)
            for sec in (44, 48, 52, 56):
                watch.poll(sec, True, False)
            start.assert_called_once()
            self.assertEqual(watch.poll(75, True, True), "rejoin")
            watch.poll(80, True, False)
            self.assertEqual(watch.poll(93, True, False), "stop")
            start.assert_called_once()

    def test_reentry_needs_verified_identity_and_hud(self):
        """No blind Play after a restart. Không bấm Play khi chưa xác minh nhân vật."""
        rec = Recovery()
        rec.begin_rejoin(0)
        self.assertTrue(rec.pending)
        menu = [("Characters", 600, 160), ("Play", 715, 460)]
        self.assertTrue(rec.decide(self.tel, self.pic, menu, 1).safety_hold)
        self.assertEqual(rec.clicks, 0)

    def test_manual_panel_suppresses_travel_and_attacks(self):
        """No click behind the menu. Không phát lệnh di chuyển sau bảng kỹ năng."""
        run = Campaign(self.store, CampaignOptions(), False, self.path)
        with patch("nextai_macos.poe2_session.panel_open", return_value=True), \
                patch.object(run.reader, "read", return_value=[]), patch.object(run.route, "decide") as route:
            action = run.decide(self.brain, self.tel, self.pic, 2)
            self.assertEqual(action.action, "wait")
            route.assert_not_called()

    def test_quartz_explicitly_clears_inherited_fn_on_q(self):
        """Reset modifiers before posting Q and keep real combos. Xóa Fn khi đi, giữ tổ hợp có chủ đích."""
        driver = NativeQuartzBackend.__new__(NativeQuartzBackend)
        cg = Mock()
        driver._cg, driver._cf = cg, Mock()
        cg.CGEventCreateKeyboardEvent.side_effect = [10, 11, 12]
        self.assertTrue(driver.post_key(MACOS_KEYCODE_MAP["q"], True))
        self.assertTrue(driver.post_key(MACOS_KEYCODE_MAP["q"], False))
        self.assertTrue(driver.post_key(MACOS_KEYCODE_MAP["left"], True, kCGEventFlagMaskCommand))
        sent = [c for c in cg.mock_calls if c[0] in ("CGEventSetFlags", "CGEventPost")]
        self.assertEqual(sent, [call.CGEventSetFlags(10, 0), call.CGEventPost(0, 10),
                                call.CGEventSetFlags(11, 0), call.CGEventPost(0, 11),
                                call.CGEventSetFlags(12, kCGEventFlagMaskCommand), call.CGEventPost(0, 12)])
