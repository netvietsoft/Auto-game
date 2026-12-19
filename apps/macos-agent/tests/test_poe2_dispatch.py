"""Mock Quartz receipts, ownership and frame deadlines. Mô phỏng quyền điều khiển và kiểm tra lệnh."""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nextai_macos.core_loader import AgentAction, ControlMode, GameState, HudTelemetry, load_macos_profile
from nextai_macos.macos_input import MACOS_KEYCODE_MAP
from nextai_macos.macos_runner import MacOSGameAgentRunner
from nextai_macos.poe2_focus import _AX, _MissingFocus, foreground


class DispatchTests(unittest.TestCase):
    """No OS input, window activation or capture. Không điều khiển hay chụp cửa sổ thật."""

    def setUp(self):
        """Isolate the clock, pointer and window. Dùng thời gian và con trỏ mô phỏng."""
        self.now = 10.
        self.rect = (0, 0, 960, 568)
        self.info = dict(title="Path of Exile 2", process_name="Path of Exile 2", rect=self.rect)
        self.backend = Mock()
        self.cursor = (480, 280)
        self.keys = set()
        self.backend.get_cursor_pos.side_effect = lambda: self.cursor
        self.backend.is_keycode_pressed.side_effect = self.keys.__contains__
        self.backend.post_mouse_move.side_effect = self.move
        self.backend.post_mouse_button.return_value = True
        self.backend.post_key.return_value = True
        self.backend.post_scroll_wheel.return_value = True
        self.runner = MacOSGameAgentRunner(load_macos_profile("poe2_click_to_move"), mode="live",
                                            enable_backend=False, quartz_backend=self.backend,
                                            window_inspector=lambda: self.info)
        self.runner.control_mode = ControlMode.AI_CONTROLLING
        self.runner.controller.set_viewport(*self.rect)
        self.runner.controller.sync_cursor_from_os()
        self.campaign = Mock(last_input=None, dashboard_error=None)
        self.campaign.recovery.pending = False
        self.campaign.recovery.reason = self.campaign.fights.error = None
        self.campaign.finish.return_value = {}
        self.well = AgentAction("move_click", x=434, y=183, decision_source="poe2_well")
        self.survey = AgentAction("key_tap", key="i", decision_source="poe2_survey")
        self.route = AgentAction("aim_and_key", key="q", x=599, y=360, decision_source="poe2_route")
        clock = patch("nextai_macos.macos_runner.time")
        clock.start().monotonic.side_effect = lambda: self.now
        self.addCleanup(clock.stop)
        sleep = patch("nextai_macos.macos_input.time.sleep")
        self.sleep = sleep.start()
        self.addCleanup(sleep.stop)
        system = patch("nextai_macos.macos_input.subprocess.run", side_effect=AssertionError("real activation"))
        system.start()
        self.addCleanup(system.stop)

    def move(self, x, y, **kwargs):
        """Mirror successful cursor motion. Đồng bộ vị trí chuột giả lập."""
        self.cursor = x, y
        return True

    def dispatch(self, action):
        """Dispatch against the original timestamp. Dùng thời điểm chụp gốc."""
        return self.runner._dispatch_campaign(self.campaign, action, self.rect, 10.)

    def live_frame(self):
        """Run one isolated live-loop cycle. Chạy đúng một vòng bằng ảnh và dữ liệu giả."""
        capture = Mock()
        capture.grab.return_value = Image.new("RGB", (960, 568))
        self.runner.brain.load_session_lessons = Mock()
        with patch("nextai_macos.macos_runner.Campaign", return_value=self.campaign):
            return self.runner.run_live(start_active=True, max_cycles=1, capture_override=capture,
                                         skip_permission_check=True)

    def test_confirm_only_the_exact_dispatched_proposal(self):
        """All event edges must be sent. Chỉ xác nhận sau khi hoàn tất cả nhấn và nhả."""
        self.now = 10.45
        for action in (self.well, self.route, self.survey,
                       AgentAction("hover", x=400, y=410, decision_source="poe2_survey"),
                       AgentAction("key_combo", combo_keys=["ctrl", "space"]),
                       AgentAction("scroll", scroll_delta=-3), AgentAction("hold_attack", x=380, y=145, key="e")):
            with self.subTest(action=action.action):
                self.assertIs(self.dispatch(action), action)
                self.campaign.confirmed.assert_called_once_with(action, self.now)
                self.assertIs(self.campaign.confirmed.call_args.args[0], action)
                self.campaign.confirmed.reset_mock()
        self.campaign.interrupt.assert_not_called()

    def test_expired_frames_never_dispatch(self):
        """Account for capture and OCR time. Tính cả thời gian chụp và đọc chữ."""
        self.now = 10.451
        for action in (self.well, self.route, self.survey, AgentAction("hover", x=7, y=7, decision_source="poe2_survey")):
            self.assertEqual(self.dispatch(action).reason, "expired_frame")
        self.assertEqual(self.runner.controller.os_events_sent, 0)
        self.campaign.confirmed.assert_not_called()
        self.assertEqual(self.campaign.expired.call_count, 4)
        self.campaign.interrupt.assert_not_called()
        self.assertEqual(self.runner.control_mode, ControlMode.AI_CONTROLLING)

    def test_reported_stale_frame_keeps_pending_flow_unconfirmed(self):
        """A stale timestamp cannot be reset by a fresh proposal. Không dùng thời gian ra lệnh thay lúc chụp."""
        self.runner.perception.analyze = Mock(return_value=HudTelemetry(1, 960, 568, 80, 70, frame_age_ms=455))
        self.campaign.decide.return_value = self.survey
        report = self.live_frame()
        self.assertEqual(report["os_events_sent"], 0)
        self.assertEqual(report["actions_executed"], 0)
        self.assertEqual(report["action_log"][0]["action"]["reason"], "expired_frame")
        self.campaign.expired.assert_called_once_with(self.survey)
        self.campaign.confirmed.assert_not_called()
        self.campaign.interrupt.assert_not_called()

    def test_deadline_rechecked_after_the_last_move(self):
        """A valid proposal can expire while aiming. Lệnh còn hạn lúc bắt đầu có thể hết hạn sau khi rê."""
        def age(_):
            """Inject a delay. Mô phỏng độ trễ."""
            self.now = 10.52

        self.sleep.side_effect = age
        for action in (self.well, self.route):
            self.now = 10.
            self.runner.controller.humanizer.cubic_bezier_path = Mock(return_value=[(action.x, action.y)])
            self.assertEqual(self.dispatch(action).reason, "expired_frame")
        self.backend.post_mouse_button.assert_not_called()
        self.backend.post_key.assert_not_called()
        self.campaign.confirmed.assert_not_called()

    def test_takeover_during_aim_prevents_click(self):
        """Manual movement cancels the remaining path. Hủy cả đường rê khi người chơi can thiệp."""
        self.sleep.side_effect = lambda _: setattr(self, "cursor", (0, 0))
        action = self.dispatch(self.well)
        self.assertTrue(action.safety_hold)
        self.assertEqual(action.reason, "operator_mouse_takeover")
        self.assertEqual(self.backend.post_mouse_move.call_count, 1)
        self.backend.post_mouse_button.assert_not_called()
        self.campaign.confirmed.assert_not_called()
        self.assertEqual(self.runner.control_mode, ControlMode.HUMAN_CONTROL)

    def test_different_pid_same_window_rect_is_not_the_capture_owner(self):
        """A different client cannot inherit coordinates. Không dùng tọa độ cũ sau khi tiến trình đổi."""
        self.info["pid"] = 51
        self.runner._capture_pid = 50
        self.assertEqual(self.dispatch(self.survey).reason, "window_changed")
        self.campaign.confirmed.assert_not_called()
        self.assertEqual(self.runner.controller.os_events_sent, 0)

    def test_stop_during_key_hold_releases_and_does_not_confirm(self):
        """F9 stays latched even during cleanup. Luôn nhả phím và giữ nguyên trạng thái dừng khẩn."""
        self.sleep.side_effect = lambda _: self.keys.add(MACOS_KEYCODE_MAP["f9"])
        self.assertEqual(self.dispatch(self.survey).reason, "emergency_stop")
        self.assertEqual(self.runner.control_mode, ControlMode.STOPPED)
        self.assertEqual(self.backend.post_key.call_count, 2)
        self.assertFalse(self.runner.controller.get_telemetry_state()["active_keys"])
        self.campaign.confirmed.assert_not_called()

    def test_skydive_before_and_during_dispatch(self):
        """A second controller blocks the trigger. Dừng khi phát hiện bộ điều khiển khác."""
        self.info["skydive"] = True
        report = self.live_frame()
        self.assertEqual(report["safety_pause"], "skydive_owns_input")
        self.assertFalse(report["ok"])
        self.assertEqual(report["os_events_sent"], 0)
        self.campaign.decide.assert_not_called()
        self.info["skydive"] = False
        self.runner.control_mode = ControlMode.AI_CONTROLLING
        self.sleep.side_effect = lambda _: self.info.update(skydive=True)
        self.assertEqual(self.dispatch(self.route).reason, "skydive_owns_input")
        self.backend.post_key.assert_not_called()
        self.campaign.confirmed.assert_not_called()

    def test_partial_click_blocks_followup_key_and_retries_release(self):
        """An unsent button-up cannot become a success. Lỗi nhả chuột phải chặn phím đánh tiếp."""
        self.backend.post_mouse_button.side_effect = [True, False, True]
        act = AgentAction("hold_attack", "COMBAT", x=500, y=163, key="r")
        self.assertEqual(self.dispatch(act).reason, "incomplete_dispatch")
        self.assertEqual([call.args[3] for call in self.backend.post_mouse_button.call_args_list], [True, False, False])
        self.backend.post_key.assert_not_called()
        self.campaign.confirmed.assert_not_called()
        self.assertFalse(self.runner.controller.get_telemetry_state()["left_down"])

    def test_partial_move_or_key_or_scroll_never_counts(self):
        """Check every sub-event. Loại cả lệnh khi một bước bị lỗi."""
        self.backend.post_mouse_move.side_effect = [False]
        self.backend.post_key.side_effect = [True, False, True]
        self.backend.post_scroll_wheel.side_effect = [True, False]
        for action in (self.route, self.survey, AgentAction("scroll", scroll_delta=3)):
            self.runner.control_mode = ControlMode.AI_CONTROLLING
            self.assertEqual(self.dispatch(action).reason, "incomplete_dispatch")
        self.assertEqual(self.backend.post_key.call_count, 3)
        self.assertFalse(self.runner.controller.get_telemetry_state()["active_keys"])
        self.campaign.confirmed.assert_not_called()

    def test_pause_cannot_be_counted_or_bypassed(self):
        """Latched review beats route proposals. Luôn tôn trọng yêu cầu dừng để xem xét."""
        self.dispatch(AgentAction("wait"))
        self.runner.brain.safety_gate._paused_review = True
        self.assertEqual(self.dispatch(self.route).reason, "paused_review")
        self.assertEqual(self.runner.controller.os_events_sent, 0)
        self.campaign.confirmed.assert_not_called()
        self.assertEqual(self.runner.control_mode, ControlMode.HUMAN_CONTROL)

    def test_forged_or_missing_receipt_is_not_confirmed(self):
        """A total count cannot prove which key was sent. Đếm sự kiện không đủ để xác nhận đúng phím."""
        ctrl = self.runner.controller
        ctrl.os_events_sent = 2
        ctrl.recorded_events.append(dict(kind="key_press", key="q", posted=True))
        self.assertFalse(self.runner._posted(self.survey, 0, 0))
        ctrl.recorded_events[0] = dict(kind="key_press", key="i")
        self.assertFalse(self.runner._posted(self.survey, 0, 0))

    def test_live_uses_corrected_town_state(self):
        """Observe the campaign's corrected state. Tránh ghi nhận giả trận đánh tại trại."""
        tel = HudTelemetry(1, 960, 568, 80, 70, detected_state=GameState.COMBAT)
        self.runner.perception.analyze = Mock(return_value=tel)

        def decide(brain, observation, frame, now):
            """Mock the town filter. Giả lập nhận diện lại trại."""
            observation.detected_state = GameState.NAVIGATION
            return self.survey

        self.campaign.decide.side_effect = decide
        report = self.live_frame()
        self.assertEqual(report["errors"], 0)
        self.assertEqual(report["action_log"][0]["state"], "NAVIGATION")
        self.assertEqual(report["actions_executed"], 1)
        self.campaign.confirmed.assert_called_once_with(self.survey, 10.)

    def test_live_rejects_input_on_pause_menu(self):
        """Do not send pending input through the menu. Không gửi lệnh xuyên bảng tạm dừng."""
        self.runner.perception.analyze = Mock(return_value=HudTelemetry(1, 960, 568, 80, 70, pause_menu_open=True))
        self.campaign.decide.return_value = self.route
        report = self.live_frame()
        self.assertEqual(report["errors"], 0)
        self.assertEqual(report["os_events_sent"], 0)
        self.assertEqual(report["action_log"][0]["action"]["action"], "wait")
        self.assertEqual(report["actions_executed"], 0)
        self.campaign.confirmed.assert_not_called()


class FocusTests(unittest.TestCase):
    """No live AX or process calls. Kiểm tra quyền sở hữu bằng dữ liệu giả."""

    def test_block_skydive_and_fail_closed(self):
        """Only a clean negative probe allows AX. Chỉ truy vấn AX khi xác nhận Skydive không chạy."""
        with patch("nextai_macos.poe2_focus._native") as load, patch("nextai_macos.poe2_focus.subprocess.run") as probe:
            native = load.return_value
            probe.return_value.returncode = 0
            self.assertTrue(foreground([])["skydive"])
            probe.return_value.returncode = 2
            self.assertTrue(foreground([])["focus_error"])
            probe.side_effect = subprocess.TimeoutExpired("pgrep", .12)
            self.assertTrue(foreground([])["focus_error"])
            probe.side_effect = None
            probe.return_value.returncode = 1
            native.ax.AXIsProcessTrusted.return_value = False
            self.assertTrue(foreground([])["focus_error"])
            native.focused.assert_not_called()
            native.ax.AXIsProcessTrusted.return_value = True
            native.focused.side_effect = ValueError("invalid AX bounds")
            self.assertTrue(foreground([])["focus_error"])
            load.return_value = None
            self.assertIsNone(foreground([]))

    def test_geometry_owner_and_focus_rechecked(self):
        """Reject switched apps or swapped windows. Kiểm tra lại cả tiến trình và cửa sổ trước khi trả tọa độ."""
        native = object.__new__(_AX)
        native.ax, native.cf = Mock(), Mock()
        native.ax.AXUIElementCreateSystemWide.return_value = 10
        native.ax.AXUIElementSetMessagingTimeout.return_value = 0
        native.cf.CFEqual.return_value = True
        native._attribute = Mock(return_value=20)
        native._pid = Mock(return_value=35)
        native._process = Mock(return_value="pathofexile")
        native._front = Mock(return_value=True)
        native._pair = Mock(side_effect=[(2, 8), (960, 568)] * 4)

        def copy_title(handle, out, size, encoding):
            """Return synthetic title. Điền tiêu đề giả."""
            out.value = b"Path of Exile 2"
            return True

        native.cf.CFStringGetCString.side_effect = copy_title
        names = ["pathofexile"]
        self.assertEqual(native.focused(names)["rect"], (2, 8, 960, 568))
        native.cf.CFRelease.assert_called_once_with(10)
        native._attribute.side_effect = [_MissingFocus(), 24, 25, 24]
        native._game = Mock(return_value=22)
        self.assertEqual(native.focused(names)["pid"], 35)
        native._attribute.side_effect = None
        native.cf.CFEqual.return_value = False
        with self.assertRaisesRegex(ValueError, "focus changed"):
            native.focused(names)
        native._pid.side_effect = [35, 36]
        with self.assertRaisesRegex(ValueError, "owner mismatch"):
            native.focused(names)
        self.assertEqual(native.cf.CFRelease.call_count, 4)
