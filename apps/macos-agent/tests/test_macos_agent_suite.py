"""
Comprehensive Automated Verification Suite for NextAI macOS Hybrid AI Game & Desktop Agent (TASK-047).
Bộ kiểm thử tự động cho phiên bản macOS (Apple ANSI CGKeyCode, Quartz CGEvent mock, Retina 2x,
FocusGuard lọc popup, Cmd+Left, quyền TCC, kiểm tra LF của shell scripts và Dry-Run Replay).
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
from PIL import Image

MACOS_AGENT_ROOT = Path(__file__).resolve().parents[1]
if str(MACOS_AGENT_ROOT) not in sys.path:
    sys.path.insert(0, str(MACOS_AGENT_ROOT))

from nextai_macos.core_loader import GameState, list_macos_profiles, load_macos_profile
from nextai_macos.macos_capture import normalize_retina_frame
from nextai_macos.macos_input import (
    MACOS_KEYCODE_MAP,
    MacOSFocusGuard,
    MacOSHumanTakeoverMonitor,
    MacOSInputController,
    kCGEventFlagMaskCommand,
)
from nextai_macos.macos_permissions import check_macos_permissions
from nextai_macos.macos_runner import MacOSGameAgentRunner

REAL_FRAMES_ROOT = Path(r"D:\Auto Game\File x\frames")


class MockQuartzBackend:
    """Deterministic Quartz CoreGraphics mock verifying exact CGEvent invocations on any OS.
    Mô phỏng tầng Quartz CoreGraphics giúp kiểm thử chính xác mọi lệnh CGEvent ngay trên Windows/CI.
    """

    def __init__(self) -> None:
        self.events: List[Dict[str, object]] = []
        self.cursor: Tuple[int, int] = (720, 450)
        self.pressed_keycodes: set[int] = set()

    def post_mouse_move(self, x: float, y: float, left_drag: bool = False, right_drag: bool = False) -> bool:
        self.cursor = (int(round(x)), int(round(y)))
        self.events.append({"op": "mouse_move", "x": x, "y": y, "left_drag": left_drag, "right_drag": right_drag})
        return True

    def post_mouse_button(self, x: float, y: float, button: str, down: bool) -> bool:
        self.events.append({"op": "mouse_button", "x": x, "y": y, "button": button, "down": down})
        return True

    def post_scroll_wheel(self, lines: int) -> bool:
        self.events.append({"op": "scroll_wheel", "lines": lines})
        return True

    def post_key(self, keycode: int, down: bool, modifier_flags: int = 0) -> bool:
        self.events.append({"op": "key", "keycode": keycode, "down": down, "flags": modifier_flags})
        return True

    def get_cursor_pos(self) -> Tuple[int, int]:
        return self.cursor

    def is_keycode_pressed(self, keycode: int) -> bool:
        return keycode in self.pressed_keycodes


class MacOSHybridAgentTests(unittest.TestCase):
    """End-to-end verification suite for `apps/macos-agent/`."""

    def test_01_apple_ansi_keycodes_and_macos_profiles(self) -> None:
        for required_key in ("q", "space", "1", "2", "3", "4", "cmd", "left", "esc", "f8", "f9"):
            self.assertIn(required_key, MACOS_KEYCODE_MAP)
        self.assertEqual(MACOS_KEYCODE_MAP["f8"], 0x64)
        self.assertEqual(MACOS_KEYCODE_MAP["f9"], 0x65)
        self.assertEqual(MACOS_KEYCODE_MAP["cmd"], 0x37)
        self.assertEqual(MACOS_KEYCODE_MAP["left"], 0x7B)

        catalog = list_macos_profiles()
        ids = {c["profile_id"] for c in catalog}
        self.assertTrue(
            {"macos_web_news_reader", "macos_arpg_farm", "macos_classic_autoclick", "macos_diablo4_replay"}.issubset(ids)
        )
        p_news = load_macos_profile("macos_web_news_reader")
        self.assertEqual(p_news.hotkeys.get("back_combo"), "cmd+left")

    def test_02_quartz_mock_bezier_scroll_cmd_left_and_dry_run_safety(self) -> None:
        mock = MockQuartzBackend()
        ctrl = MacOSInputController(dry_run=False, backend=mock, viewport_origin=(10, 20), viewport_size=(1440, 900))

        # 1. Curved Bezier click
        ctrl.click_at(980, 320, button="left", hold_ms=10)
        moves = [e for e in mock.events if e["op"] == "mouse_move"]
        clicks = [e for e in mock.events if e["op"] == "mouse_button"]
        self.assertGreaterEqual(len(moves), 10)
        self.assertEqual(len(clicks), 2)
        self.assertTrue(clicks[0]["down"])
        self.assertFalse(clicks[1]["down"])

        # 2. Smooth wheel scroll
        ctrl.scroll_wheel(-4, steps=3, step_sleep_s=0.0)
        scrolls = [e for e in mock.events if e["op"] == "scroll_wheel"]
        self.assertEqual(len(scrolls), 3)
        self.assertEqual(sum(int(e["lines"]) for e in scrolls), -12)

        # 3. macOS Cmd+Left shortcut MUST carry kCGEventFlagMaskCommand
        self.assertTrue(ctrl.key_combo(["cmd", "left"], hold_ms=5))
        left_downs = [e for e in mock.events if e["op"] == "key" and e["keycode"] == 0x7B and e["down"]]
        self.assertEqual(len(left_downs), 1)
        self.assertEqual(left_downs[0]["flags"], kCGEventFlagMaskCommand)
        self.assertGreater(ctrl.os_events_sent, 15)

        # 4. Dry-Run must emit ZERO Quartz events
        mock_dry = MockQuartzBackend()
        ctrl_dry = MacOSInputController(dry_run=True, backend=mock_dry)
        ctrl_dry.click_at(500, 300)
        ctrl_dry.scroll_wheel(-3)
        ctrl_dry.key_combo(["cmd", "left"])
        self.assertEqual(ctrl_dry.os_events_sent, 0)
        self.assertEqual(len(mock_dry.events), 0)

    def test_03_retina_2x_hidpi_normalization(self) -> None:
        raw_retina = Image.new("RGB", (2880, 1800), (245, 245, 245))
        norm, scale = normalize_retina_frame(raw_retina, logical_width=1440, logical_height=900)
        self.assertEqual(norm.size, (1440, 900))
        self.assertAlmostEqual(scale, 2.0, places=2)

        native_1x = Image.new("RGB", (1440, 900), (245, 245, 245))
        norm2, scale2 = normalize_retina_frame(native_1x, logical_width=1440, logical_height=900)
        self.assertEqual(norm2.size, (1440, 900))
        self.assertAlmostEqual(scale2, 1.0, places=2)

    def test_04_macos_focus_guard_popup_filter_and_browser_safety(self) -> None:
        state = {"app_name": "Safari", "process_name": "safari", "title": "Báo VnExpress - Tin mới nhất", "rect": (20, 40, 1440, 900)}
        fg = MacOSFocusGuard(
            process_names=["Safari", "Google Chrome"],
            title_keywords=["vnexpress", "báo"],
            require_both=True,
            window_inspector=lambda: state,
        )
        ok, _ = fg.is_target_foreground()
        self.assertTrue(ok)

        # Tiny notification bubble must be rejected
        state["rect"] = (40, 80, 330, 170)
        ok_popup, _ = fg.is_target_foreground()
        self.assertFalse(ok_popup)

        # Unrelated browser tab (e.g. Google Flow) must be rejected when require_both=True
        state["rect"] = (20, 40, 1440, 900)
        state["title"] = "Google Flow — Project Dashboard"
        ok_other, _ = fg.is_target_foreground()
        self.assertFalse(ok_other)

    def test_05_macos_human_takeover_f8_f9_and_mouse_override(self) -> None:
        mock = MockQuartzBackend()
        mon = MacOSHumanTakeoverMonitor(backend=mock, toggle_hotkey="f8", emergency_hotkey="f9", mouse_override_px=55.0)
        mon.record_ai_cursor(500, 400)
        mock.cursor = (510, 405)
        ev0 = mon.poll_events(dry_run=False)
        self.assertFalse(ev0["toggle_triggered"])
        self.assertFalse(ev0["emergency_triggered"])
        self.assertFalse(ev0["human_moved_mouse"])

        # Human drags mouse 120px away -> immediate takeover
        mock.cursor = (620, 400)
        ev1 = mon.poll_events(dry_run=False)
        self.assertTrue(ev1["human_moved_mouse"])

        # Press F8 -> edge-triggered toggle
        mock.pressed_keycodes.add(MACOS_KEYCODE_MAP["f8"])
        ev2 = mon.poll_events(dry_run=False)
        self.assertTrue(ev2["toggle_triggered"])
        # Holding F8 next tick shouldn't double-toggle
        ev3 = mon.poll_events(dry_run=False)
        self.assertFalse(ev3["toggle_triggered"])

        # Press F9 -> emergency stop
        mock.pressed_keycodes.add(MACOS_KEYCODE_MAP["f9"])
        ev4 = mon.poll_events(dry_run=False)
        self.assertTrue(ev4["emergency_triggered"])

    def test_06_macos_web_news_reader_live_loop_with_retina_and_cmd_left(self) -> None:
        prof = load_macos_profile("macos_web_news_reader")
        mock = MockQuartzBackend()

        # Synthetic 2880x1800 Retina page normalized to 1440x900 with 2 colorful article cards
        raw = Image.new("RGB", (2880, 1800), (248, 249, 250))
        arr = np.asarray(raw, dtype=np.uint8).copy()
        rng = np.random.default_rng(11)
        arr[520:820, 460:920] = rng.integers(15, 245, size=(300, 460, 3), dtype=np.uint8)
        arr[960:1240, 460:920] = rng.integers(15, 245, size=(280, 460, 3), dtype=np.uint8)
        retina_img = Image.fromarray(arr, mode="RGB")

        class _FakeRetinaCapture:
            def grab(self, rect):
                norm, _ = normalize_retina_frame(retina_img, rect[2], rect[3])
                return norm

        runner = MacOSGameAgentRunner(
            profile=prof,
            mode="live",
            backend_url=None,
            enable_backend=False,
            show_ui=False,
            target_fps=20.0,
            quartz_backend=mock,
            window_inspector=lambda: {
                "app_name": "Safari",
                "process_name": "safari",
                "title": "Báo VnExpress - Safari",
                "rect": (10, 30, 1440, 900),
            },
        )
        # Keep mock cursor synced with AI during automated test
        with tempfile.TemporaryDirectory() as td:
            rep = runner.run_live(
                start_active=True,
                max_cycles=8,
                skip_permission_check=True,
                capture_override=_FakeRetinaCapture(),
                preview_png_out=Path(td) / "mac_live_news.png",
                report_out=Path(td) / "mac_live_news.json",
            )
            self.assertTrue(rep["ok"])
            self.assertEqual(rep["platform"], "macos")
            self.assertEqual(rep["errors"], 0)
            self.assertEqual(rep["actions_executed"], 8)
            self.assertGreater(rep["os_events_sent"], 20)
            # Cycle 8 must press Cmd+Left on macOS!
            combos = [a["action"]["combo_keys"] for a in rep["action_log"] if a["action"]["action"] == "key_combo"]
            self.assertIn(["cmd", "left"], combos)
            self.assertTrue((Path(td) / "mac_live_news.png").is_file())

    def test_07_macos_permissions_gate_and_unix_lf_shell_scripts(self) -> None:
        perms = check_macos_permissions()
        self.assertIn("accessibility_trusted", perms)
        self.assertIn("screen_recording_granted", perms)
        if sys.platform != "darwin":
            self.assertFalse(perms["ready_for_live"])
            prof = load_macos_profile("macos_arpg_farm")
            runner = MacOSGameAgentRunner(profile=prof, mode="live", enable_backend=False)
            blocked = runner.run_live(start_active=False, max_cycles=1)
            self.assertFalse(blocked["ok"])
            self.assertEqual(blocked["error"], "MISSING_MACOS_PERMISSIONS_OR_HOST")

        # Verify all macOS shell scripts strictly use Unix LF (no CRLF that breaks macOS bash!)
        for sh_name in ("install_macos.sh", "run_agent.sh", "build_macos_app.sh"):
            raw_bytes = (MACOS_AGENT_ROOT / sh_name).read_bytes()
            self.assertTrue(raw_bytes.startswith(b"#!/usr/bin/env bash\n"), f"{sh_name} must start with LF shebang")
            self.assertNotIn(b"\r\n", raw_bytes, f"{sh_name} contains CRLF which breaks macOS bash!")

    def test_08_macos_runner_real_diablo4_burst_dry_run_replay(self) -> None:
        burst_dir = REAL_FRAMES_ROOT / "bursts" / "t05400s"
        if not burst_dir.is_dir():
            self.skipTest("Real Diablo IV burst frames not present")

        prof = load_macos_profile("macos_diablo4_replay")
        runner = MacOSGameAgentRunner(profile=prof, mode="replay", backend_url=None, enable_backend=False, show_ui=False)
        with tempfile.TemporaryDirectory() as td:
            out_png = Path(td) / "mac_replay_preview.png"
            out_rep = Path(td) / "mac_replay_report.json"
            rep = runner.run_replay(
                frames_dir=burst_dir,
                fps=2.0,
                max_frames=12,
                report_out=out_rep,
                preview_png_out=out_png,
            )
            self.assertTrue(rep["ok"])
            self.assertEqual(rep["platform"], "macos")
            self.assertEqual(rep["frames_processed"], 12)
            self.assertEqual(rep["os_events_sent"], 0)
            self.assertTrue(out_png.is_file())
            self.assertGreater(out_png.stat().st_size, 10000)

    def test_09_macos_runner_demo_recording_and_student_distillation_parity(self) -> None:
        """Verify macOS runner supports recording JSONL demos, training local Student, and distilled replay."""
        burst_dir = REAL_FRAMES_ROOT / "bursts" / "t05400s"
        if not burst_dir.is_dir():
            self.skipTest("Real Diablo IV burst frames not present")

        from nextai_macos.core_loader import train_student_from_jsonl

        prof = load_macos_profile("macos_diablo4_replay")
        with tempfile.TemporaryDirectory() as td:
            demos_path = Path(td) / "mac_demos.jsonl"
            model_path = Path(td) / "mac_student.json"

            rec_runner = MacOSGameAgentRunner(
                profile=prof,
                mode="replay",
                backend_url=None,
                enable_backend=False,
                record_demos_path=demos_path,
            )
            rep1 = rec_runner.run_replay(frames_dir=burst_dir, fps=2.0, max_frames=15)
            self.assertTrue(rep1["ok"])
            self.assertIsNotNone(rep1["recorder_summary"])
            self.assertGreaterEqual(rep1["recorder_summary"]["records_written"], 10)

            metrics = train_student_from_jsonl([demos_path], model_path, profile_id=prof.profile_id, epochs=120)
            self.assertTrue(model_path.is_file())
            self.assertGreaterEqual(metrics["train_accuracy"], 0.75)

            stu_runner = MacOSGameAgentRunner(
                profile=prof,
                mode="replay",
                backend_url=None,
                enable_backend=False,
                student_model_path=model_path,
            )
            rep2 = stu_runner.run_replay(frames_dir=burst_dir, fps=2.0, max_frames=12)
            self.assertTrue(rep2["ok"])
            self.assertGreaterEqual(rep2["student_hits"], 1)

    def test_10_macos_poe2_profile_and_quartz_wasd_flask_execution(self) -> None:
        """Verify macos_poe2_farm profile loads PoE 2 playbook and emits Quartz CGEvent for Flasks 1/2 & WASD+Space."""
        from nextai_macos.core_loader import StagePlaybookStore

        prof = load_macos_profile("macos_poe2_farm")
        self.assertEqual(prof.genre, "POE2_ARPG")
        self.assertEqual(prof.hotkeys["potion"], "1")
        self.assertEqual(prof.hotkeys["mana_flask"], "2")

        ctx = StagePlaybookStore().retrieve_stage_context("macos_poe2_farm", "COMBAT")
        self.assertGreaterEqual(len(ctx["best_practices"]), 2)

        mock = MockQuartzBackend()
        ctrl = MacOSInputController(dry_run=False, backend=mock)
        self.assertTrue(ctrl.key_press("1", hold_ms=5))
        self.assertTrue(ctrl.key_press("2", hold_ms=5))
        self.assertTrue(ctrl.key_combo(["a", "space"], hold_ms=5))
        posted_keycodes = {e["keycode"] for e in mock.events if e["op"] == "key" and e["down"]}
        self.assertTrue({MACOS_KEYCODE_MAP["1"], MACOS_KEYCODE_MAP["2"], MACOS_KEYCODE_MAP["a"], MACOS_KEYCODE_MAP["space"]}.issubset(posted_keycodes))


if __name__ == "__main__":
    unittest.main(verbosity=2)
