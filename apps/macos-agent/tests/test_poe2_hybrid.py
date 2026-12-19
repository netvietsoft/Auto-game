"""Offline tests of both driver transitions. Mô phỏng chuyển lượt hai chiều, không gửi lệnh thật."""
from __future__ import annotations

from datetime import datetime
import sys
from pathlib import Path
import threading
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nextai_macos.poe2_hybrid import Review, Rotation, Sky, auto_row, decision, instruction, sky_row
from nextai_macos.poe2_progress import render
from nextai_macos.macos_input import MacOSHumanTakeoverMonitor
from nextai_macos.poe2_hybrid import LOST, GameState, verify_scene


class HybridTests(unittest.TestCase):
    """Use only mock drivers and a synthetic clock. Tách hoàn toàn khỏi game."""

    def setUp(self):
        """Never initialize the native driver in tests. Không tạo trình phát phím thật."""
        self.sky = Sky(Path("nonexistent"), threading.Event())
        self.sky.stop.wait = Mock(return_value=False)
        self.sky.game = 9
        self.sky.anchor = [10, 20, 960, 568]
        self.status = dict(pid=88, game=9, rect=self.sky.anchor, state="empty")
        self.note = dict(control_status="AI_CONTROLLING", pause_reason=None, journal={"deaths": 0})

    def test_session_stop_keys_and_bridge(self):
        """F9 has priority and the default stays intact. F9 luôn ưu tiên và cấu hình mặc định giữ nguyên."""
        backend = Mock()
        keys = {100}
        backend.is_keycode_pressed.side_effect = keys.__contains__
        other = Sky(Path("nonexistent"), threading.Event(), f9_only=True)
        self.assertEqual(self.sky.stop_key(backend), "operator_f8")
        self.assertEqual(other.stop_key(backend), "")
        keys.add(101)
        for sky in (self.sky, other):
            self.assertEqual(sky.stop_key(backend), "operator_f9")
            with patch("nextai_macos.poe2_hybrid.subprocess.run",
                       return_value=Mock(stdout='{"pid":0,"game":9,"state":"closed"}')) as run:
                sky.call("status")
                self.assertEqual("--f9-only" in run.call_args.args[0], sky.f9_only)
        keys.clear()
        self.assertEqual(other.stop_key(backend), "")

    @patch("nextai_macos.poe2_hybrid.Journal")
    @patch("nextai_macos.poe2_hybrid.MacOSGameAgentRunner")
    def test_optional_toggle_preserves_f9_and_mouse(self, runner, journal):
        """One session only, mouse still works. Chỉ đổi phím trong phiên, vẫn nhường chuột."""
        backend = Mock()
        keys = {100}
        backend.is_keycode_pressed.side_effect = keys.__contains__
        monitor = MacOSHumanTakeoverMonitor(backend)
        runner.return_value.takeover = monitor
        runner.return_value.run_live.return_value = {"safety_pause": "emergency_stop"}
        self.sky.f9_only = True
        rotation = Rotation(self.sky, datetime.now(), 900, 120)
        with patch.object(self.sky, "restore"), patch.object(rotation, "publish"):
            self.assertFalse(rotation.auto())
        self.assertFalse(monitor.poll_events()["toggle_triggered"])
        keys.add(101)
        self.assertTrue(monitor.poll_events()["emergency_triggered"])
        keys.clear()
        monitor.record_ai_cursor(200, 200)
        backend.get_cursor_pos.return_value = (400, 400)
        self.assertTrue(monitor.poll_events()["human_moved_mouse"])
        keys.add(100)
        self.assertTrue(MacOSHumanTakeoverMonitor(backend).poll_events()["toggle_triggered"])

    def test_safe_stall_and_timebox(self):
        """A pause takes precedence. Luôn ưu tiên nhường người chơi."""
        self.assertEqual(decision(self.note, 64, 90, 100), "continue")
        self.assertEqual(decision(self.note, 65, 90, 100), "switch")
        self.assertEqual(decision(self.note, 0, 100, 100), "switch")
        self.note["control_status"] = "HUMAN_CONTROL"
        for reason in (None, "verification_required", "control_interrupted", "incomplete_dispatch"):
            self.assertEqual(decision(dict(self.note, pause_reason=reason), 200, 200, 100), "stop")
        self.assertEqual(decision(dict(self.note, pause_reason="well_timeout_prepare"), 0, 2, 100), "switch")

    def test_wait_for_recovery_not_just_deadline(self):
        """No ownership change mid-bag or refill. Không bàn giao giữa lúc đang mở túi."""
        self.assertEqual(decision(dict(self.note, well={"phase": "portal"}), 80, 200, 100), "continue")
        self.assertEqual(decision(dict(self.note, equipment={"phase": "inspect"}), 80, 200, 100), "continue")

    def test_briefing_is_fixed_vocabulary(self):
        """Exclude imported commands from prompts. Không sao chép lệnh hoặc tên riêng từ sổ tay."""
        text = instruction(600, ["private-marker Rune", "Bloom", "Well"], False)
        self.assertIn("10 phút", text)
        self.assertIn("Rune", text)
        self.assertIn("Bloom", text)
        self.assertNotIn("private-marker", text)
        self.assertIn("Obelisk of Rust", text)
        self.assertIn("bỏ qua Mud Burrow", text)
        self.assertLessEqual(len(instruction(43200, ["Rune Bloom Well"], True)), 800)
        self.assertNotIn("Obelisk", instruction(120, [], False))

    def test_rust_king_hint_is_bounded_and_uses_only_fixed_text(self):
        """Keep the retry advice within the Swift input limit. Không lộ văn bản tự do trong sổ tay."""
        text = instruction(43200, ["Rune", "Bloom Well", "THE RUST KING private-marker"], True)
        self.assertLessEqual(len(text), 800)
        self.assertNotIn("private-marker", text)
        self.assertIn("đầy bình mới thử lại", text)
        self.assertNotIn("Rust King", instruction(900, ["Rune", "Bloom Well"], True))
        self.assertIn("Dừng khi cần xác minh", text)

    @patch("nextai_macos.poe2_hybrid.Journal")
    def test_dashboard_keeps_only_the_current_quest(self, journal):
        """Never treat the previous turn as live. Chỉ báo bước của lượt mới nhất."""
        journal.return_value.summary.return_value = {}
        rotation = Rotation(self.sky, datetime.now(), 900, 120)
        step = "Collect the last Rune of Power"
        rotation.current = sky_row(dict(active_seconds=5, samples=2, states={}, deaths=0, sync="not_run",
                                        quest_step=step))
        with patch("nextai_macos.poe2_hybrid.publish_local") as save:
            rotation.publish()
            self.assertIn(step, render(save.call_args.args[1]))
            rotation.turns.append(rotation.current)
            rotation.current = auto_row({})
            rotation.publish(final=True)
            self.assertIsNone(save.call_args.args[1]["map"]["quest_step"])

    def test_submit_must_confirm_two_fresh_readings(self):
        """An open app or text field alone is insufficient. Cần hai lần báo đang chạy."""
        with patch("nextai_macos.poe2_hybrid.StagePlaybookStore"), patch("nextai_macos.poe2_hybrid.briefing", return_value=[]), \
                patch("nextai_macos.poe2_hybrid.sky_process_running", return_value=False):
            for states, success in [
                    (["empty", "submitted", "running", "running"], True),
                    (["empty", "submitted", "draft_present", "retried", "running", "running"], True),
                    (["empty", "submitted", "draft_present", "draft_changed"], False),
                    (["empty", "submitted", "running", "needs_review"], False),
                    (["draft_present"], False)]:
                self.sky.pid = 0
                with patch.object(self.sky, "call", side_effect=[dict(self.status, state=s) for s in states]) as call:
                    if success:
                        self.assertTrue(self.sky.start(600, False))
                    else:
                        with self.assertRaises(Review):
                            self.sky.start(600, False)
                    self.assertEqual(call.call_count, len(states))

    @patch("nextai_macos.poe2_hybrid.sky_process_running", return_value=False)
    @patch("nextai_macos.poe2_hybrid.StagePlaybookStore")
    @patch("nextai_macos.poe2_hybrid.briefing", return_value=[])
    def test_wait_only_for_same_opening_panel(self, notes, store, running):
        """Poll the matching panel, never type on a change. Chỉ chờ đúng bảng, đổi cửa sổ thì dừng."""
        unknown = dict(self.status, state="unknown")
        for second in (dict(self.status, pid=89), dict(self.status, rect=[]),
                       dict(self.status, state="draft_present"), dict(self.status, state="needs_review")):
            with patch.object(self.sky, "call", side_effect=[unknown, second]) as call:
                with self.assertRaises(Review):
                    self.sky.start(180, False)
                self.assertEqual([x.args[0] for x in call.call_args_list], ["open", "status"])
        with patch.object(self.sky, "call", return_value=unknown) as call:
            with self.assertRaisesRegex(Review, "sky_not_empty"):
                self.sky.start(180, False)
            self.assertEqual(call.call_count, 5)
        states = ["unknown", "unknown", "empty", "submitted", "running", "running"]
        with patch.object(self.sky, "call", side_effect=[dict(self.status, state=x) for x in states]) as call:
            self.assertTrue(self.sky.start(180, False))
            self.assertEqual([x.args[0] for x in call.call_args_list],
                             ["open", "status", "status", "submit", "status", "status"])

    def test_no_stop_on_other_pid_or_user_draft(self):
        """Do not consume or modify another task. Không nhận bản nháp của người dùng."""
        self.sky.pid = 88
        for record in ('{"pid":77,"game":9,"state":"running"}', '{"pid":88,"game":9,"state":"draft_present"}'):
            with patch("nextai_macos.poe2_hybrid.subprocess.run", return_value=Mock(stdout=record)) as call:
                with self.assertRaises(Review):
                    self.sky.release()
                self.assertEqual(call.call_count, 1)

    def test_restore_checks_release_and_geometry(self):
        """Verify PID and restore size before AutoGame. Kiểm tra nhả quyền, khôi phục kích thước."""
        closed = dict(self.status, pid=0, state="closed", rect=[0, 30, 1920, 972])
        with patch.object(self.sky, "call", side_effect=[closed, {"state": "restored"}]) as call, \
                patch("nextai_macos.poe2_hybrid.sky_process_running", return_value=False):
            self.sky.restore()
            self.assertEqual(call.call_count, 2)
        with patch.object(self.sky, "call", return_value=closed), \
                patch("nextai_macos.poe2_hybrid.sky_process_running", return_value=True):
            with self.assertRaises(Review):
                self.sky.restore()

    @patch("nextai_macos.poe2_hybrid.Journal")
    def test_both_directions_wait_for_release(self, journal):
        """A completed Sky observation must be finalized before the next turn. Lưu trước khi đổi lượt."""
        self.sky.pid = 88
        journal.return_value.summary.return_value = {"deaths": 0, "town_loads": 0}
        rotation = Rotation(self.sky, datetime.now(), 900, 120)
        events = []
        obs = Mock()
        obs.sample.return_value = True
        summary = dict(active_seconds=22, states={"COMBAT": 6}, samples=14, deaths=0, issue="", sync="published")
        obs.summary.return_value = summary
        obs.finish.side_effect = lambda: events.append("save") or summary
        with patch("nextai_macos.poe2_hybrid.Observer", return_value=obs), patch.object(rotation, "publish"), \
                patch.object(self.sky, "release", side_effect=lambda: events.append("stop")), \
                patch.object(self.sky, "call", side_effect=[dict(self.status, state="running"), self.status]):
            self.assertEqual(rotation.watch(120), 22.)
        self.assertEqual(events, ["stop", "save"])
        self.assertEqual(rotation.turns[0]["combat"], 6)
        self.assertEqual(rotation.turns[0]["observed"], 22)
        obs.sample.assert_called_once_with(tuple(self.sky.anchor))

    @patch("nextai_macos.poe2_hybrid.Journal")
    def test_journal_forces_switch_when_hud_misses_losses(self, journal):
        """Count new deaths in this turn. Chỉ dùng lần chết mới của lượt hiện tại."""
        self.sky.pid = 88
        journal.return_value.summary.side_effect = [{"deaths": 5}, {"deaths": 7}, {"deaths": 8}]
        rotation = Rotation(self.sky, datetime.now(), 900, 120)
        obs = Mock()
        obs.sample.return_value = True
        obs.summary.return_value = obs.finish.return_value = dict(
            active_seconds=27, states={"COMBAT": 3}, samples=10, deaths=0, issue="", sync="published")
        with patch("nextai_macos.poe2_hybrid.Observer", return_value=obs), patch.object(rotation, "publish"), \
                patch.object(self.sky, "release") as release, patch.object(self.sky, "call",
                return_value=dict(self.status, state="running")):
            self.assertEqual(rotation.watch(120), 27.)
        self.assertEqual(obs.sample.call_count, 2)
        release.assert_called_once()

    @patch("nextai_macos.poe2_hybrid.time.sleep")
    @patch("nextai_macos.poe2_hybrid.grab_poe2")
    @patch("nextai_macos.poe2_hybrid.Tier1VisionPerception")
    def test_lost_route_requires_two_new_checkpoint_frames(self, vision, grab, sleep):
        """Reject a modal, mixed or unverifiable scene. Dừng nếu hai ảnh mâu thuẫn hoặc có xác minh."""
        self.assertEqual(decision(dict(self.note, pause_reason=LOST, control_status="HUMAN_CONTROL"), 1, 1, 100),
                         "switch")
        dead = dict(is_dead=True, detected_state=GameState.DEAD, debug_meta={"checkpoint_xy": (480, 430)},
                    is_loading=False, captcha_detected=False, tab_overlay_open=False, pause_menu_open=False,
                    checkpoints_modal_open=False, is_modal_open=False)
        with patch.object(self.sky, "call", return_value=dict(self.status, pid=0, state="closed")):
            vision.return_value.analyze.side_effect = [Mock(**dead), Mock(**dead)]
            verify_scene(self.sky)
            self.assertEqual(grab.call_count, 2)
            for bad in (dict(captcha_detected=True), dict(debug_meta={}), dict(is_modal_open=True),
                        dict(is_loading=True), dict(debug_meta={"checkpoint_xy": (15, 40)})):
                vision.return_value.analyze.side_effect = [Mock(**dead), Mock(**dict(dead, **bad))]
                with self.assertRaises(Review):
                    verify_scene(self.sky)

    @patch("nextai_macos.poe2_hybrid.grab_poe2")
    @patch("nextai_macos.poe2_hybrid.Tier1VisionPerception")
    def test_fading_hud_only_before_first_confirmed_frame(self, vision, grab):
        """Allow one bounded grace period, never merge interrupted pairs. Chỉ chờ trước cặp ảnh đầu tiên."""
        fading = dict(is_dead=False, detected_state=GameState.NAVIGATION, hp_pct=0, ready_skills=[],
                      is_loading=False, captcha_detected=False, tab_overlay_open=False, pause_menu_open=False,
                      checkpoints_modal_open=False, is_modal_open=False)
        dead = dict(fading, is_dead=True, detected_state=GameState.DEAD, debug_meta={"checkpoint_xy": (480, 430)})
        read = vision.return_value.analyze
        with patch.object(self.sky, "call", return_value=dict(self.status, pid=0, state="closed")):
            read.side_effect = [Mock(**fading), Mock(**dead), Mock(**dead)]
            verify_scene(self.sky, wait_for_hud=True)
            self.assertEqual(grab.call_count, 3)
            for seq, grace, reason in [
                    ([fading], False, "unverified_scene"),
                    ([dead, fading], True, "unverified_scene"),
                    ([fading, dict(fading, captcha_detected=True)], True, "scene_obscured"),
                    ([fading, dict(fading, is_loading=True)], True, "scene_obscured"),
                    ([fading, dict(dead, debug_meta={})], True, "unverified_scene"),
                    ([fading, dead, dict(dead, debug_meta={"checkpoint_xy": (1, 1)})], True, "scene_changed"),
                    ([fading] * 11, True, "unverified_scene")]:
                read.side_effect = [Mock(**row) for row in seq]
                with self.assertRaisesRegex(Review, reason):
                    verify_scene(self.sky, wait_for_hud=grace)
            read.side_effect = [Mock(**fading)]
            self.sky.stop.wait.return_value = True
            with self.assertRaisesRegex(Review, "operator_stop"):
                verify_scene(self.sky, wait_for_hud=True)

    @patch("nextai_macos.poe2_hybrid.grab_poe2")
    @patch("nextai_macos.poe2_hybrid.Tier1VisionPerception")
    def test_hud_grace_checks_time_and_focus(self, vision, grab):
        """A stale frame or another window ends polling. Dừng ngay khi quá giờ hoặc đổi cửa sổ."""
        vision.return_value.analyze.return_value = Mock(
            is_dead=False, detected_state=GameState.COMBAT, hp_pct=80, ready_skills=[], is_loading=False,
            captcha_detected=False, tab_overlay_open=False, pause_menu_open=False,
            checkpoints_modal_open=False, is_modal_open=False)
        closed = dict(self.status, state="closed", pid=0)
        with patch.object(self.sky, "call", return_value=closed), patch(
                "nextai_macos.poe2_hybrid.time.monotonic", side_effect=[0., 6.1]):
            with self.assertRaisesRegex(Review, "unverified_scene"):
                verify_scene(self.sky, wait_for_hud=True)
        with patch.object(self.sky, "call", side_effect=[closed, dict(closed, rect=[])]):
            with self.assertRaisesRegex(Review, "game_not_exclusive"):
                verify_scene(self.sky, wait_for_hud=True)
        self.assertEqual(grab.call_count, 2)

    @patch("nextai_macos.poe2_hybrid.Journal")
    def test_stop_reason_preserved_across_cleanup(self, journal):
        """Do not overwrite the initiating reason. Bảo toàn nguyên nhân khi thu dọn."""
        rotation = Rotation(self.sky, datetime.now(), 900, 120)
        rotation.halt("operator_f9")
        rotation.halt("system_sigterm")
        self.assertTrue(self.sky.stop.is_set())
        self.assertEqual(rotation.stop_reason, "operator_f9")
        for reason, marker in (("operator_f9", "F9"), ("operator_f8", "F8"),
                               ("system_sigint", "SIGINT"), ("system_sigterm", "SIGTERM")):
            self.assertIn(marker, render(dict(turns=[], stop_reason=reason)))

    @patch("nextai_macos.poe2_hybrid.Journal")
    @patch("nextai_macos.poe2_hybrid.MacOSGameAgentRunner")
    def test_mouse_takeover_halts_rotation(self, runner, journal):
        """Keep the first takeover reason in the report. Lưu lý do nhường quyền và kết thúc điều phối."""
        runner.return_value.run_live.return_value = {"safety_pause": "operator_mouse_takeover"}
        rotation = Rotation(self.sky, datetime.now(), 900, 120)
        with patch.object(self.sky, "restore"), patch.object(rotation, "publish"):
            self.assertFalse(rotation.auto())
        self.assertEqual(rotation.stop_reason, "operator_mouse_takeover")
        self.assertTrue(rotation.stop.is_set())
        self.assertIn("tiếp quản chuột", render(dict(turns=[], stop_reason=rotation.stop_reason)))

    def test_dashboard_shows_independent_evidence(self):
        """Separate sent inputs from passive samples. Tách lệnh đã phát và quan sát thụ động."""
        rows = [auto_row({"inputs": 7}), sky_row(dict(active_seconds=21, samples=3, states={}, deaths=0, sync="current"))]
        page = render(dict(turns=rows, seconds_left=65), live=True)
        for token in ("AutoGame", "Skydive", "00:01:05", "7 lệnh", "3 mẫu"):
            self.assertIn(token, page)
