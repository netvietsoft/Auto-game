"""Offline observer tests. Kiểm thử quan sát bằng ảnh giả, không thao tác máy."""
from __future__ import annotations

import ctypes as c
import json
import plistlib
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nextai_macos import poe2_observer as obs
from nextai_macos.core_loader import GameState, HudTelemetry, StagePlaybookStore

_RECT = (420, 80, 960, 568)
_OK = (True, {"rect": _RECT, "pid": 10, "title": "Path of Exile", "process_name": "Path of Exile 2"})


def _hud(state=GameState.NAVIGATION, hp=95, motion=0, **flags):
    """Only synthetic measurements. Chỉ dùng giá trị mô phỏng."""
    return HudTelemetry(1, 960, 568, hp, 85, ready_skills=["w"], motion_delta=motion,
                        detected_state=state, ocr_text="excluded", **flags)


class ObserverTests(unittest.TestCase):
    """No native capture, real Git or player files. Không chụp thật, không dùng Git hoặc dữ liệu thật."""

    def setUp(self):
        """Isolate all external calls. Cách ly các hàm gọi ra ngoài."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.api = self.stub("_api").return_value
        self.api.front.return_value = (10, 99)
        self.api.grab.return_value = Image.new("RGB", (960, 568), "#444444")
        self.clock = self.stub("time").monotonic
        self.sync = self.stub("ExperienceSync").return_value
        self.sync.enabled.return_value = False
        self.store = self.stub("StagePlaybookStore")
        self.store.return_value = StagePlaybookStore(self.root)
        self.watcher = obs.Observer()
        self.watcher.guard.is_target_foreground = Mock(return_value=_OK)
        self.watcher.vision = Mock()

    def stub(self, name):
        """Automatically restore mocked dependencies. Tự khôi phục sau mỗi ca."""
        obj = patch.object(obs, name)
        self.addCleanup(obj.stop)
        return obj.start()

    def sample(self, t, *args, **kwargs):
        """Supply a frame at a known instant. Mô phỏng thời điểm lấy mẫu."""
        self.clock.return_value = t
        self.watcher.vision.analyze.return_value = _hud(*args, **kwargs)
        return self.watcher.sample(_RECT)

    def test_wide_tracker_returns_only_known_main_steps(self):
        """Do not keep names or infer item credit. Chỉ giữ mục tiêu trong danh sách cho phép."""
        reader = obs.HudReader()
        api = reader.api = Mock()
        api.MeanTextConf.return_value = 85
        large = Image.new("RGB", (1920, 971))
        step = "Collect the last Rune of Power"
        api.GetUTF8Text.return_value = "private-marker " + step + " Travel to Mud Burrow"
        self.assertEqual(reader.vale_step(self.api.grab.return_value), "")
        self.assertEqual(reader.vale_step(Image.new("RGB", (1920, 1080))), "")
        api.SetImage.assert_not_called()
        self.assertEqual(reader.vale_step(large), step)
        self.assertEqual(api.SetImage.call_args.args[0].size, (1251, 1257))
        api.GetUTF8Text.return_value = "Travel to Mud Burrow"
        self.assertEqual(reader.vale_step(large), "")
        api.GetUTF8Text.return_value = "Travel to Mud Burrow Travel to The Red Vale"
        self.assertEqual(reader.vale_step(large), "Travel to The Red Vale")
        api.MeanTextConf.return_value = 42
        self.assertEqual(reader.vale_step(large), "")
        api.GetUTF8Text.side_effect = RuntimeError("unavailable")
        self.assertEqual(reader.vale_step(large), "")
        self.assertEqual(api.Clear.call_count, 5)

    def test_tracker_requires_two_recent_reads_without_extra_play_credit(self):
        """A menu or death cancels the pair. Không ghép qua bảng che hoặc lúc bị hạ."""
        step = "Collect the last Rune of Power"
        reader = self.watcher._reader = Mock()
        reader.vale_step.return_value = step
        self.assertTrue(self.sample(0))
        self.assertFalse(self.sample(2))
        self.assertIsNone(self.watcher.summary()["quest_step"])
        self.assertEqual(reader.vale_step.call_count, 1)
        self.assertFalse(self.sample(5))
        self.assertEqual(self.watcher.summary()["quest_step"], step)
        self.assertEqual(self.watcher.summary()["samples"], 1)
        self.assertEqual(self.watcher.summary()["active_seconds"], 0)
        self.sample(6, pause_menu_open=True)
        self.sample(10)
        self.assertIsNone(self.watcher.summary()["quest_step"])
        self.sample(25)
        self.assertIsNone(self.watcher.summary()["quest_step"])
        self.sample(30)
        self.assertEqual(self.watcher.summary()["quest_step"], step)
        self.sample(31, GameState.DEAD, 0)
        self.assertIsNone(self.watcher.finish()["quest_step"])
        reader.close.assert_called_once()

    def test_guard_checks_true_owner_even_when_another_app_has_matching_title(self):
        """Block ambiguous prompts. Loại cửa sổ trùng tên hoặc sai vùng."""
        self.assertFalse(self.watcher.guard.exclusive_game)
        self.assertTrue(self.watcher.guard.require_both)
        for key, value in (("process_name", "Fake Path of Exile 2"), ("title", "Path of Exile notes"),
                           ("rect", (0, 0, 960, 568)), ("pid", 12)):
            self.watcher.guard.is_target_foreground.return_value = (True, {**_OK[1], key: value})
            self.assertFalse(self.sample(1))
        self.assertFalse(self.watcher.sample((0, 0, 0, 0)))
        self.api.grab.assert_not_called()
        self.watcher.vision.analyze.assert_not_called()

    def test_native_observer_reads_both_sides_without_requesting_input(self):
        """Require fresh trusted AX readings around capture. Xác minh hai lần và không giành quyền."""
        with patch("nextai_macos.poe2_focus._native") as load, patch("subprocess.run") as system:
            native = load.return_value
            native.ax.AXIsProcessTrusted.return_value = True
            native.focused.return_value = _OK[1]
            watcher = obs.Observer()
            watcher.vision = Mock()
            watcher.vision.analyze.return_value = _hud()
            self.clock.return_value = 0.
            self.assertTrue(watcher.sample(_RECT))
            self.assertEqual(native.focused.call_count, 2)
            native.focused.assert_called_with(["path of exile 2"], timeout=.25)
            self.assertEqual(native.ax.AXIsProcessTrusted.call_count, 2)
            self.assertFalse(watcher.guard.activate_target_window())
            system.assert_not_called()

    def test_native_observer_rejects_missing_or_changed_owner(self):
        """No fallback to the desktop or a stale PID. Không dùng cửa sổ hoặc tiến trình cũ."""
        with patch("nextai_macos.poe2_focus._native") as load, patch("subprocess.run") as system:
            watcher = obs.Observer()
            watcher.vision = Mock()
            self.clock.return_value = 0.
            native = Mock()
            load.return_value = None
            self.assertFalse(watcher.sample(_RECT))
            load.return_value = native
            native.ax.AXIsProcessTrusted.return_value = False
            self.assertFalse(watcher.sample(_RECT))
            native.focused.assert_not_called()
            native.ax.AXIsProcessTrusted.return_value = True
            missing = {k: v for k, v in _OK[1].items() if k != "pid"}
            changed = dict(_OK[1], pid=11)
            native.focused.side_effect = [ValueError("timeout"), missing, dict(missing, pid=10.0),
                                          changed, _OK[1], changed]
            for _ in range(4):
                self.assertFalse(watcher.sample(_RECT))
            self.api.grab.assert_not_called()
            self.assertFalse(watcher.sample(_RECT))
            self.api.grab.assert_called_once_with(99, _RECT)
            watcher.vision.analyze.assert_not_called()
            system.assert_not_called()

    def test_no_learning_across_window_replacement(self):
        """Recheck both sides of the capture. Kiểm tra cả trước và sau khi chụp."""
        self.api.front.side_effect = [(10, 99), (10, 98), (10, 98)]
        self.assertFalse(self.sample(1))
        self.assertFalse(self.sample(2))
        self.watcher.vision.analyze.assert_not_called()
        self.assertEqual(self.watcher.finish()["samples"], 0)
        self.store.assert_not_called()

    def test_pause_and_warning_cannot_be_counted(self):
        """Verification holds are sticky. Không ghi khi yêu cầu xác minh."""
        self.assertTrue(self.sample(0))
        self.assertFalse(self.sample(1, pause_menu_open=True))
        self.assertFalse(self.sample(2, is_loading=True))
        self.assertFalse(self.sample(3, is_modal_open=True))
        self.assertFalse(self.sample(4, captcha_detected=True))
        self.assertFalse(self.sample(5, GameState.COMBAT, 50))
        self.assertEqual(self.watcher.finish()["issue"], "verification_required")
        self.store.assert_not_called()

    def test_death_and_idle_are_not_recounted(self):
        """Require living HUD between deaths. Phải thấy nhân vật sống trước lần tử vong tiếp theo."""
        self.assertFalse(self.sample(0, GameState.DEAD, 0, is_dead=True))
        self.assertTrue(self.sample(1))
        self.assertFalse(self.sample(2))
        self.assertTrue(self.sample(3, GameState.COMBAT, 40))
        self.assertTrue(self.sample(4, GameState.DEAD, 0))
        self.assertFalse(self.sample(5, GameState.DEAD, 0))
        self.assertFalse(self.sample(6, is_loading=True))
        self.assertFalse(self.sample(7, GameState.DEAD, 0))
        self.assertTrue(self.sample(8))
        self.assertTrue(self.sample(16, GameState.COMBAT, 75))
        self.assertTrue(self.sample(17, GameState.DEAD, 0))
        report = self.watcher.finish()
        self.assertEqual(report["active_seconds"], 2.)
        self.assertEqual(report["deaths"], 2)
        self.assertEqual(report["samples"], 6)
        self.assertEqual(report["states"]["COMBAT"], 2)
        self.assertEqual(report["sync"], "disabled")
        self.assertNotIn("excluded", json.dumps(report))
        history = (self.root / "episodes" / "poe2_click_to_move.json").read_text()
        self.assertNotIn("excluded", history)
        counts = json.loads(history)["last_session"]
        self.assertEqual((counts["deaths"], counts["low_hp"], counts["stuck"]), (2, 1, 0))
        self.sync.publish.assert_not_called()

    def test_one_finish_and_one_sync(self):
        """Only sync on explicit configuration. Chỉ đồng bộ khi được cấu hình."""
        self.sync.enabled.return_value = True
        self.sync.publish.return_value = {"status": "published", "head": "private"}
        self.assertTrue(self.sample(1))
        self.assertTrue(self.sample(2, motion=5))
        first = self.watcher.finish()
        self.assertEqual(first["sync"], "published")
        self.assertEqual(self.watcher.finish(), first)
        self.assertFalse(self.sample(3, motion=8))
        self.assertNotIn("private", json.dumps(first))
        self.sync.publish.assert_called_once()
        self.store.assert_called_once()

    def test_capture_failure_stops_credit(self):
        """No desktop fallback or error detail. Không chụp vùng khác khi lỗi."""
        self.api.grab.side_effect = RuntimeError("excluded")
        self.assertFalse(self.sample(1))
        self.assertEqual(self.watcher.summary()["issue"], "capture_failed")
        self.assertNotIn("excluded", json.dumps(self.watcher.finish()))
        self.store.assert_not_called()

    def test_public_capture_checks_window_id_and_dimensions(self):
        """Reject a different window or untrusted bounds. Loại cửa sổ khác và vùng ngoài giới hạn."""
        self.assertIs(obs.grab_poe2(_RECT), self.api.grab.return_value)
        self.api.grab.assert_called_once_with(99, _RECT)
        self.api.front.side_effect = [(10, 99), None]
        with self.assertRaises(RuntimeError):
            obs.grab_poe2(_RECT)
        with self.assertRaises(ValueError):
            obs.grab_poe2((0, 0, 20000, 30000))
        self.api.front.side_effect = AttributeError("unavailable")
        with self.assertRaises(RuntimeError):
            obs.grab_poe2(_RECT)

    def test_window_server_includes_only_the_foremost_game(self):
        """Verify synthetic window metadata and release. Kiểm tra danh sách giả và giải phóng tài nguyên."""
        api = obs._Window.__new__(obs._Window)
        api.cg, api.cf = Mock(), Mock()
        api.cg.CGWindowListCopyWindowInfo.return_value = 123
        api.cf.CFPropertyListCreateData.return_value = 124
        game = dict(kCGWindowLayer=0, kCGWindowOwnerName="Path of Exile 2", kCGWindowIsOnscreen=True,
                    kCGWindowOwnerPID=10, kCGWindowNumber=99, kCGWindowBounds=dict(zip(("X", "Y", "Width", "Height"), _RECT)))
        # Distinguish the title-bar badge from unrelated overlays. Xác minh cả vị trí và tiến trình.
        badge = dict(game, kCGWindowNumber=98, kCGWindowBounds=dict(X=_RECT[0]+12, Y=_RECT[1]+4, Width=66, Height=20))
        moved = dict(badge, kCGWindowBounds=dict(badge["kCGWindowBounds"], X=_RECT[0]+13))
        for rows, expected in (([badge, game], (10, 99)),
                               ([moved, game], None), ([badge, badge, game], None), ([badge], None),
                               ([dict(badge, kCGWindowOwnerPID=11), game], None),
                               ([dict(badge, kCGWindowOwnerName="Other"), game], None),
                               ([badge, {"kCGWindowLayer": 0}, game], None),
                               ([{"kCGWindowLayer": 9}, game], (10, 99)),
                               ([{"kCGWindowLayer": 0}, game], None),
                               ([{**game, "kCGWindowIsOnscreen": False}], None)):
            # Two native references must be released for each case. Kiểm tra từng ca giải phóng đủ hai tham chiếu.
            released = api.cf.CFRelease.call_count
            raw = plistlib.dumps(rows)
            buf = c.create_string_buffer(raw)
            api.cf.CFDataGetLength.return_value = len(raw)
            api.cf.CFDataGetBytePtr.return_value = c.addressof(buf)
            self.assertEqual(api.front(_RECT), expected)
            self.assertEqual(api.cf.CFRelease.call_count - released, 2)
