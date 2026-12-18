"""Handoff policy tests. Kiểm tra quy tắc chuyển quyền không gửi phím."""
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nextai_macos.poe2_handoff import should_switch, sky_process_running, stop_auto


class HandoffTests(unittest.TestCase):
    """Test without starting controllers. Không khởi động bộ điều khiển."""

    def test_failure_and_stagnation(self):
        self.assertTrue(should_switch({"well": {"issue": "well_timeout_prepare"}}, None, 0))
        self.assertFalse(should_switch({"inputs": 2}, {"inputs": 2}, 2))
        self.assertTrue(should_switch({"inputs": 2}, {"inputs": 2}, 3))
        self.assertFalse(should_switch({"inputs": 3}, {"inputs": 2}, 3))

    def test_process_check_fails_closed(self):
        with patch("nextai_macos.poe2_handoff.subprocess.run", return_value=Mock(returncode=2, stderr=b"")):
            with self.assertRaises(RuntimeError):
                sky_process_running()

    def test_graceful_stop(self):
        child = Mock()
        child.poll.return_value = None
        stop_auto(child)
        child.send_signal.assert_called_once()
        child.wait.assert_called_once_with(timeout=90)
