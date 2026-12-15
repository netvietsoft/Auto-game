"""
Comprehensive Unit, Real-Frame Vision, Safety, and Replay Test Suite for NextAI Windows Hybrid AI Game Agent.
Bộ kiểm thử đơn vị, nhận diện khung hình game thật, an toàn CAPTCHA/Human Takeover và Dry-Run Replay (TASK-046).
"""

from __future__ import annotations

import math
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

AGENT_ROOT = Path(__file__).resolve().parents[1]
if str(AGENT_ROOT) not in sys.path:
    sys.path.insert(0, str(AGENT_ROOT))

from nextai_agent.agent_runner import WindowsGameAgentRunner
from nextai_agent.capture import apply_viewport_crop
from nextai_agent.humanizer import MouseHumanizer
from nextai_agent.models import ActionTelemetrySnapshot, AgentAction, ControlMode, DetectedTarget, GameState, HudTelemetry
from nextai_agent.perception import Tier1VisionPerception
from nextai_agent.profiles import list_available_profiles, load_game_profile
from nextai_agent.tactical_brain import HybridTacticalBrain, MissionGuard
from nextai_agent.telemetry_ui import render_actions_snapshot_png
from nextai_agent.win32_input import SCANCODE_MAP, Win32InputController

REAL_FRAMES_ROOT = Path(r"D:\Auto Game\File x\frames")


class WindowsHybridAgentTests(unittest.TestCase):
    """End-to-end verification suite for the Windows Hybrid 2-Tier AI Game Agent."""

    def test_01_bezier_mouse_humanizer_smooth_curve_and_bounds(self) -> None:
        hum = MouseHumanizer(seed=42)
        path = hum.cubic_bezier_path((100, 100), (760, 520), bounds=(1280, 720))
        self.assertGreaterEqual(len(path), 10)
        self.assertEqual(path[-1], (760, 520))
        for x, y in path:
            self.assertGreaterEqual(x, 0)
            self.assertLess(x, 1280)
            self.assertGreaterEqual(y, 0)
            self.assertLess(y, 720)
        # Verify path is genuinely curved (not a rigid straight line)
        mid = path[len(path) // 2]
        line_y = 100 + (mid[0] - 100) * ((520 - 100) / (760 - 100))
        self.assertGreater(abs(mid[1] - line_y), 3.0, "Bezier trajectory should have organic curvature")

        hx, hy = hum.humanize_point(500, 400, jitter_radius_px=6.0, bounds=(1280, 720))
        self.assertLessEqual(math.hypot(hx - 500, hy - 400), 6.5)

    def test_02_profiles_loader_all_profiles(self) -> None:
        catalog = list_available_profiles()
        ids = {c["profile_id"] for c in catalog}
        self.assertTrue({"diablo4_arpg_farm", "diablo4_livestream_replay", "generic_arpg_pc", "classic_autoclick"}.issubset(ids))
        for pid in ("diablo4_arpg_farm", "diablo4_livestream_replay", "generic_arpg_pc", "classic_autoclick"):
            prof = load_game_profile(pid)
            self.assertEqual(prof.profile_id, pid)
            self.assertIn("kill_switch", prof.hotkeys)

    def test_03_tier1_perception_on_real_diablo4_frames(self) -> None:
        prof = load_game_profile("diablo4_livestream_replay")
        perc = Tier1VisionPerception(prof)

        # Synthetic black loading screen must classify as LOADING
        black = Image.new("RGB", (929, 589), (3, 3, 4))
        t_load = perc.analyze(black, frame_index=0)
        self.assertEqual(t_load.detected_state, GameState.LOADING)
        self.assertTrue(t_load.is_loading)

        # Real extracted Diablo IV frames (if present on D:\Auto Game\File x\frames)
        f_combat = REAL_FRAMES_ROOT / "bursts" / "t05400s" / "f_003.jpg"
        f_blacksmith = REAL_FRAMES_ROOT / "timeline" / "frame_015.jpg"
        f_nav = REAL_FRAMES_ROOT / "timeline" / "frame_001.jpg"
        if f_combat.is_file() and f_blacksmith.is_file() and f_nav.is_file():
            img_combat = apply_viewport_crop(Image.open(f_combat).convert("RGB"), prof.viewport_crop)
            t_c = perc.analyze(img_combat, frame_index=1)
            self.assertLess(t_c.perception_ms, 120.0, f"CPU CV too slow: {t_c.perception_ms}ms")
            self.assertGreater(t_c.hp_pct, 40.0, f"Expected live red HP orb on f_003.jpg, got {t_c.hp_pct}%")
            self.assertEqual(t_c.detected_state, GameState.COMBAT)
            self.assertGreaterEqual(len(t_c.enemies), 1)
            self.assertIsNotNone(t_c.minimap_heading)

            img_bs = apply_viewport_crop(Image.open(f_blacksmith).convert("RGB"), prof.viewport_crop)
            t_bs = perc.analyze(img_bs, frame_index=2)
            self.assertTrue(t_bs.is_modal_open, f"Blacksmith screen must be detected as modal, got state={t_bs.detected_state}")
            self.assertEqual(t_bs.detected_state, GameState.BLACKSMITH)

            img_nav = apply_viewport_crop(Image.open(f_nav).convert("RGB"), prof.viewport_crop)
            t_nav = perc.analyze(img_nav, frame_index=3)
            self.assertGreater(t_nav.hp_pct, 40.0)
            self.assertFalse(t_nav.is_loading)

    def test_04_tactical_fsm_survival_combat_loot_stuck_and_captcha_safety(self) -> None:
        prof = load_game_profile("diablo4_arpg_farm")
        brain = HybridTacticalBrain(prof, backend_url=None, enable_backend_vlm=False)

        # 1. Critical HP -> Space evade
        a_ev = brain.decide(HudTelemetry(1, 1280, 720, hp_pct=28.0, resource_pct=80.0), now_s=10.0)
        self.assertEqual(a_ev.action, "key_tap")
        self.assertEqual(a_ev.key, "space")

        # 2. Low HP -> Q potion
        a_pot = brain.decide(HudTelemetry(2, 1280, 720, hp_pct=48.0, resource_pct=80.0), now_s=15.0)
        self.assertEqual(a_pot.action, "key_tap")
        self.assertEqual(a_pot.key, "q")

        # 3. Combat with high resource -> Right-Click core spender at dynamic enemy coords
        enemy = DetectedTarget(kind="enemy", x=720, y=208, confidence=0.9, label="enemy_healthbar")
        a_r = brain.decide(
            HudTelemetry(3, 1280, 720, hp_pct=92.0, resource_pct=68.0, enemies=[enemy], detected_state=GameState.COMBAT),
            now_s=20.0,
        )
        self.assertEqual(a_r.action, "hold_attack")
        self.assertEqual(a_r.button, "right")
        self.assertEqual((a_r.x, a_r.y), (720, 208))

        # 4. Combat with low resource -> Left-Click generator at enemy coords
        a_l = brain.decide(
            HudTelemetry(4, 1280, 720, hp_pct=92.0, resource_pct=12.0, enemies=[enemy], detected_state=GameState.COMBAT),
            now_s=21.0,
        )
        self.assertEqual(a_l.action, "hold_attack")
        self.assertEqual(a_l.button, "left")

        # 5. Combat with ready skill -> aim_and_key skill cast
        a_sk = brain.decide(
            HudTelemetry(5, 1280, 720, hp_pct=92.0, resource_pct=60.0, ready_skills=["2", "3"], enemies=[enemy], detected_state=GameState.COMBAT),
            now_s=25.0,
        )
        self.assertEqual(a_sk.action, "aim_and_key")
        self.assertEqual(a_sk.key, "2")

        # 6. Loot pickup when no enemies
        loot = DetectedTarget(kind="loot", x=610, y=430, confidence=0.88, label="valuable_loot")
        a_loot = brain.decide(
            HudTelemetry(6, 1280, 720, hp_pct=95.0, resource_pct=70.0, loot_items=[loot], detected_state=GameState.LOOT),
            now_s=26.0,
        )
        self.assertEqual(a_loot.action, "move_click")
        self.assertEqual((a_loot.x, a_loot.y), (610, 430))

        # 7. CAPTCHA / Human verification hard stop (NEVER bypass!)
        a_cap = brain.decide(
            HudTelemetry(7, 1280, 720, hp_pct=100.0, resource_pct=100.0, ocr_text="Please verify you are human"),
            now_s=27.0,
        )
        self.assertEqual(a_cap.action, "pause_human")
        self.assertTrue(a_cap.safety_hold)
        self.assertEqual(a_cap.decision_source, "safety_guard")

    def test_05_dry_run_controller_zero_os_inputs_and_scancodes(self) -> None:
        self.assertIn("q", SCANCODE_MAP)
        self.assertIn("space", SCANCODE_MAP)
        self.assertIn("1", SCANCODE_MAP)

        ctrl = Win32InputController(dry_run=True)
        ctrl.click_at(820, 260, button="right", hold_ms=120)
        ok_key = ctrl.key_press("q", hold_ms=50)
        self.assertTrue(ok_key)
        ctrl.release_all()

        st = ctrl.get_telemetry_state()
        self.assertEqual(st["os_events_sent"], 0)
        self.assertGreaterEqual(len(st["mouse_trail"]), 5)
        self.assertFalse(st["left_down"])
        self.assertFalse(st["right_down"])

    def test_06_classic_autoclick_backward_compatibility(self) -> None:
        prof = load_game_profile("classic_autoclick")
        brain = HybridTacticalBrain(prof, backend_url=None, enable_backend_vlm=False)
        tel = HudTelemetry(1, 1000, 1000, hp_pct=100.0, resource_pct=100.0)
        a1 = brain.decide(tel, now_s=1.0)
        a2 = brain.decide(tel, now_s=2.0)
        self.assertEqual(a1.decision_source, "autoclick")
        self.assertEqual((a1.x, a1.y), (500, 500))
        self.assertEqual((a2.x, a2.y), (620, 540))

    def test_07_mission_guard_halts_on_consecutive_errors(self) -> None:
        mg = MissionGuard(max_duration_minutes=60.0, max_consecutive_errors=3)
        self.assertTrue(mg.can_continue())
        mg.record_error("err1")
        mg.record_error("err2")
        self.assertTrue(mg.can_continue())
        mg.record_success()
        self.assertEqual(mg.consecutive_errors, 0)
        for i in range(3):
            mg.record_error(f"fatal_{i}")
        self.assertFalse(mg.can_continue())
        self.assertIn("Max consecutive errors", mg.halted_reason or "")

    def test_08_headless_actions_telemetry_png_and_real_burst_replay(self) -> None:
        with tempfile.TemporaryDirectory(prefix="nextai_agent_test_") as td:
            out_png = Path(td) / "actions_preview.png"
            out_rep = Path(td) / "replay_report.json"

            snap = ActionTelemetrySnapshot(
                timestamp=1700000000.0,
                control_mode=ControlMode.DRY_RUN_REPLAY,
                game_state=GameState.COMBAT,
                hp_pct=86.0,
                resource_pct=52.0,
                enemies_count=3,
                loot_count=1,
                minimap_heading=(0.7, 0.5),
                mouse_x=720,
                mouse_y=208,
                mouse_trail=[(500, 400), (610, 300), (720, 208)],
                left_down=False,
                right_down=True,
                active_keys=["2"],
                last_action=AgentAction(action="hold_attack", state="COMBAT", x=720, y=208, button="right", key="2", reason="Attacking pack"),
                fps=18.5,
                perception_ms=8.4,
                actions_executed=12,
                screen_width=929,
                screen_height=589,
            )
            render_actions_snapshot_png(snap, out_png, game_frame=Image.new("RGB", (929, 589), (30, 35, 45)))
            self.assertTrue(out_png.is_file())
            self.assertGreater(out_png.stat().st_size, 5000)

            burst_dir = REAL_FRAMES_ROOT / "bursts" / "t05400s"
            if burst_dir.is_dir():
                prof = load_game_profile("diablo4_livestream_replay")
                runner = WindowsGameAgentRunner(
                    profile=prof,
                    mode="replay",
                    backend_url=None,
                    enable_backend=False,
                    show_ui=False,
                )
                rep = runner.run_replay(
                    frames_dir=burst_dir,
                    fps=2.0,
                    max_frames=15,
                    report_out=out_rep,
                    preview_png_out=Path(td) / "burst_preview.png",
                )
                self.assertTrue(rep["ok"])
                self.assertEqual(rep["frames_processed"], 15)
                self.assertEqual(rep["os_events_sent"], 0)
                # Prove dynamic multi-coordinate control (NOT stuck at 1 fixed coordinate!)
                coords = {
                    (r["action"]["x"], r["action"]["y"])
                    for r in rep["sample_records"]
                    if r["action"]["x"] is not None
                }
                self.assertGreaterEqual(len(coords), 3, f"Expected dynamic moving target coordinates, got {coords}")

    def test_09_web_news_reader_vision_scroll_and_alt_left_combo(self) -> None:
        """Verify WEB_NEWS_READER profile detects colorful article cards, scrolls, clicks, and presses Alt+Left."""
        prof = load_game_profile("web_news_reader")
        self.assertEqual(prof.genre, "WEB_NEWS_READER")

        # Synthesize a clean white news page with two colorful photographic article thumbnails
        img = Image.new("RGB", (1280, 720), (248, 249, 250))
        arr = np.asarray(img, dtype=np.uint8).copy()
        rng = np.random.default_rng(7)
        # Card 1 thumbnail inside editorial ROI
        arr[220:360, 220:440] = rng.integers(10, 245, size=(140, 220, 3), dtype=np.uint8)
        # Card 2 thumbnail further down
        arr[420:550, 220:440] = rng.integers(15, 240, size=(130, 220, 3), dtype=np.uint8)
        page_img = Image.fromarray(arr, mode="RGB")

        perc = Tier1VisionPerception(prof)
        tel = perc.analyze(page_img, frame_index=0)
        self.assertEqual(tel.detected_state, GameState.WEB_FEED)
        self.assertGreaterEqual(len(tel.loot_items), 1, "Should detect at least 1 news article card visually")

        brain = HybridTacticalBrain(prof, backend_url=None, enable_backend_vlm=False)
        ctrl = Win32InputController(dry_run=True)

        # Cycle 1: feed scroll -> Cycle 2: move_click on detected card -> Cycle 3: wait -> Cycles 4..7: read scrolls -> Cycle 8: Alt+Left back
        a1 = brain.decide(tel)
        self.assertEqual(a1.action, "scroll")
        self.assertLess(a1.scroll_delta, 0)
        ctrl.scroll_wheel(a1.scroll_delta)

        a2 = brain.decide(tel)
        self.assertEqual(a2.action, "move_click")
        self.assertIsNotNone(a2.x)
        self.assertIsNotNone(a2.y)

        a3 = brain.decide(tel)
        self.assertEqual(a3.action, "wait")

        # Simulate 4 reading scrolls then expect Alt+Left back
        for _ in range(4):
            ar = brain.decide(tel)
            self.assertEqual(ar.action, "scroll")
        a_back = brain.decide(tel)
        self.assertEqual(a_back.action, "key_combo")
        self.assertEqual(a_back.combo_keys, ["alt", "left"])
        self.assertTrue(ctrl.key_combo(a_back.combo_keys))
        self.assertEqual(ctrl.os_events_sent, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
