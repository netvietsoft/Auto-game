"""Offline cursor lag regression. Kiểm tra độ trễ bằng chuột mô phỏng, không gửi lệnh thật."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nextai_macos.core_loader import AgentAction, ControlMode, MouseHumanizer, load_macos_profile
from nextai_macos.macos_input import MACOS_KEYCODE_MAP
from nextai_macos.macos_runner import MacOSGameAgentRunner


class LagTests(unittest.TestCase):
    """Fake game and HID readings. Giả lập cửa sổ game và thiết bị nhập."""

    def setUp(self):
        """Start outside the window. Bắt đầu từ màn hình bên trái cửa sổ."""
        self.rect = (876, 121, 960, 568)
        self.first = (200, 400)
        self.cursor = self.first
        self.now = 10.
        self.stale = 1
        self.keys = set()
        self.backend = Mock()
        self.backend.get_cursor_pos.side_effect = self.position
        self.backend.is_keycode_pressed.side_effect = self.keys.__contains__
        self.backend.post_mouse_move.side_effect = self.move
        self.backend.post_mouse_button.return_value = True
        self.backend.post_key.return_value = True
        info = dict(title="Path of Exile", process_name="Path of Exile 2", rect=self.rect)
        self.runner = MacOSGameAgentRunner(load_macos_profile("poe2_click_to_move"), mode="live",
                                            enable_backend=False, quartz_backend=self.backend,
                                            window_inspector=lambda: info)
        self.runner.control_mode = ControlMode.AI_CONTROLLING
        self.runner.controller.set_viewport(*self.rect)
        self.runner.controller.sync_cursor_from_os()
        self.runner.controller.humanizer = MouseHumanizer(seed=1)
        self.campaign = Mock()
        self.click = AgentAction("move_click", x=480, y=430, state="DEAD", button="left",
                                 decision_source="tier1_reflex")
        self.clock = Mock()
        self.clock.monotonic.side_effect = lambda: self.now
        self.clock.sleep.side_effect = self.sleep
        for module in ("macos_input", "macos_runner"):
            clock = patch(f"nextai_macos.{module}.time", self.clock)
            clock.start()
            self.addCleanup(clock.stop)

    def sleep(self, delay):
        """Advance synthetic time. Chỉ tăng đồng hồ giả."""
        self.now += delay

    def move(self, x, y, **kwargs):
        """Only update a mock pointer. Chỉ di chuyển con trỏ giả."""
        self.cursor = (x, y)
        return True

    def position(self):
        """Simulate lag after the first event only. Chỉ mô phỏng trễ sau lần rê đầu."""
        if self.backend.post_mouse_move.call_count == 1 and self.stale > 0:
            self.stale -= 1
            return self.first
        return self.cursor

    def dispatch(self, at=10.):
        """Run the real guard against simulated inputs. Kiểm tra chốt an toàn với đầu vào giả."""
        return self.runner._dispatch_campaign(self.campaign, self.click, self.rect, at)

    def test_stale_entry_recovers_without_a_second_click(self):
        """Delayed cursor convergence. Chờ đúng một lượt nhả và nhấn."""
        self.assertIs(self.dispatch(), self.click)
        self.assertEqual(self.backend.post_mouse_button.call_count, 2)
        self.campaign.confirmed.assert_called_once()
        self.assertEqual(self.stale, 0)

    def test_no_ack_never_clicks_or_retries_movement(self):
        """Limit the wait without posting. Giới hạn thời gian chờ, không gửi thêm lệnh."""
        self.stale = 100
        self.assertTrue(self.dispatch().safety_hold)
        self.assertLessEqual(self.now, 10.021)
        self.assertEqual(self.backend.post_mouse_move.call_count, 1)
        self.backend.post_mouse_button.assert_not_called()
        self.campaign.confirmed.assert_not_called()

    def test_takeover_during_lag(self):
        """A third position means stop. Vị trí khác cả hai mốc phải dừng."""
        def moved(delay):
            """A human takes the cursor. Người dùng di chuột trong khi chờ."""
            self.sleep(delay)
            if delay <= .002:
                self.cursor = (500, 380)
        self.clock.sleep.side_effect = moved
        self.assertTrue(self.dispatch().safety_hold)
        self.backend.post_mouse_button.assert_not_called()
        self.assertEqual(self.runner.control_mode, ControlMode.HUMAN_CONTROL)

    def test_f9_during_lag(self):
        """F9 remains immediate. Vẫn dừng khẩn khi nhấn F9."""
        def emergency(delay):
            """One F9 press. Giả lập một lần nhấn F9."""
            self.sleep(delay)
            if delay <= .002:
                self.keys.add(MACOS_KEYCODE_MAP["f9"])
        self.clock.sleep.side_effect = emergency
        self.assertEqual(self.dispatch().reason, "emergency_stop")
        self.assertEqual(self.runner.control_mode, ControlMode.STOPPED)
        self.backend.post_mouse_button.assert_not_called()

    def test_f8_during_lag(self):
        """F8 still hands over. Giữ nguyên nhường quyền bằng F8."""
        def toggle(delay):
            """One F8 press. Giả lập một lần nhấn F8."""
            self.sleep(delay)
            if delay <= .002:
                self.keys.add(MACOS_KEYCODE_MAP["f8"])
        self.clock.sleep.side_effect = toggle
        self.assertTrue(self.dispatch().safety_hold)
        self.assertEqual(self.runner.control_mode, ControlMode.HUMAN_CONTROL)
        self.backend.post_mouse_button.assert_not_called()

    def test_wait_cannot_extend_the_450ms_deadline(self):
        """The input timer keeps running. Không gia hạn ảnh trong lúc chờ."""
        self.click.decision_source = "poe2_well"
        self.assertEqual(self.dispatch(9.555).reason, "expired_frame")
        self.campaign.expired.assert_called_once()
        self.assertEqual(self.backend.post_mouse_move.call_count, 1)
        self.backend.post_mouse_button.assert_not_called()

    def test_repeated_external_position_inside_game_is_not_an_entry(self):
        """Ordinary movement receives no grace period. Không chờ khi chuột đã ở trong cửa sổ."""
        monitor = self.runner.takeover
        monitor.record_ai_cursor(970, 360)
        monitor.record_ai_cursor(1420, 400, viewport=self.rect)
        self.cursor = (970, 360)
        self.assertTrue(monitor.poll_events()["human_moved_mouse"])
        self.clock.sleep.assert_not_called()
