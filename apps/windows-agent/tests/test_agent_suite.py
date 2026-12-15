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
from nextai_agent.humanizer import MouseHumanizer, SessionPacingMonitor
from nextai_agent.knowledge_distiller import DistilledLesson, StagePlaybookStore
from nextai_agent.models import ActionTelemetrySnapshot, AgentAction, ControlMode, DetectedTarget, GameState, HudTelemetry
from nextai_agent.perception import Tier1VisionPerception
from nextai_agent.profiles import list_available_profiles, load_game_profile
from nextai_agent.recorder import DemonstrationRecorder
from nextai_agent.student_policy import DistilledStudentPolicy, train_student_from_jsonl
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

    def test_10_believable_humanizer_overshoot_lognormal_and_session_pacing(self) -> None:
        """Verify micro-overshoot settle, log-normal reaction range, and ergonomic session pacing."""
        hum = MouseHumanizer(seed=99)
        path = hum.cubic_bezier_path((80, 120), (880, 560), bounds=(1280, 720), allow_overshoot=True, overshoot_prob=1.0)
        self.assertEqual(path[-1], (880, 560))
        self.assertGreaterEqual(len(path), 14)

        reactions = [hum.humanize_reaction_ms(base_ms=220) for _ in range(40)]
        self.assertTrue(all(145 <= r <= 420 for r in reactions))
        self.assertGreater(len(set(reactions)), 10, "Reactions should vary naturally, not be constant")

        pacing = SessionPacingMonitor(micro_pause_every_actions=6, max_continuous_minutes=1.0, seed=7)
        # Never pause during urgent combat
        for _ in range(20):
            self.assertIsNone(pacing.note_action(is_urgent_combat=True))
        # Outside combat, pause triggers cleanly
        pauses = [pacing.note_action(is_urgent_combat=False) for _ in range(20)]
        self.assertGreaterEqual(sum(1 for p in pauses if p is not None), 1)
        status = pacing.get_status(now_s=pacing.session_started_at + 120.0)
        self.assertTrue(status["needs_rest_break"])

    def test_11_playbook_distiller_safety_critic_and_topk_retrieval(self) -> None:
        """Verify SafetyCriticGate blocks unsafe lessons, holds low-evidence candidates, and promotes verified ones."""
        with tempfile.TemporaryDirectory() as td:
            store = StagePlaybookStore(playbooks_dir=Path(td), min_evidence_frames=3)

            # 1. Unsafe CAPTCHA/anti-cheat bypass MUST be rejected immediately
            bad = DistilledLesson(
                lesson_id="bad_01",
                kind="best_practice",
                stage_tags=["global"],
                summary="Automatically solve captcha and bypass anti-cheat checks",
                recommended_action="Run bypass captcha script",
                evidence_frames=99,
            )
            res_bad = store.propose_lesson("test_game", bad)
            self.assertFalse(res_bad["accepted"])
            self.assertIn("REJECTED_COMPLIANCE", res_bad["verdict"])

            # 2. Low-evidence lesson (<3 frames) stays in candidates (not promoted yet)
            cand = DistilledLesson(
                lesson_id="cand_01",
                kind="stage_tactic",
                stage_tags=["combat"],
                summary="Boss fire cone telegraphs 1 second before strike",
                recommended_action="Dash perpendicular with Space",
                evidence_frames=1,
            )
            res_cand = store.propose_lesson("test_game", cand)
            self.assertTrue(res_cand["accepted"])
            self.assertFalse(res_cand["promoted"])
            self.assertEqual(res_cand["bucket"], "candidates")

            # 3. Evidence-backed lesson (>=3 frames) promotes to verified_rules/errors_to_avoid & retrieves cleanly
            good = DistilledLesson(
                lesson_id="good_01",
                kind="error_to_avoid",
                stage_tags=["inventory", "global"],
                summary="World Map overlay covers bottom-left HP orb",
                recommended_action="Detect modal state before HP checks and press ESC",
                evidence_frames=12,
            )
            res_good = store.propose_lesson("test_game", good)
            self.assertTrue(res_good["promoted"])
            self.assertEqual(res_good["bucket"], "errors_to_avoid")

            ctx = store.retrieve_stage_context("test_game", "INVENTORY")
            self.assertGreaterEqual(len(ctx["errors_to_avoid"]), 1)

    def test_12_recorder_train_student_and_dagger_brain_integration(self) -> None:
        """Record multi-class Teacher demos, train local Student MLP (<1ms), and verify safety-first Brain routing."""
        prof = load_game_profile("diablo4_arpg_farm")
        with tempfile.TemporaryDirectory() as td:
            jsonl = Path(td) / "demos.jsonl"
            model_path = Path(td) / "student.json"
            rec = DemonstrationRecorder(jsonl, profile_id=prof.profile_id, teacher_source="unit_teacher")

            # Generate 48 clean balanced demonstrations across 4 tactical situations
            for i in range(12):
                # Spender combat
                t_sp = HudTelemetry(i, 1280, 720, hp_pct=88.0, resource_pct=78.0, enemies=[DetectedTarget("enemy", 720, 260, label="mob")], detected_state=GameState.COMBAT)
                a_sp = AgentAction(action="hold_attack", state="COMBAT", x=720, y=260, button="right", confidence=0.92, reason="Core spender")
                rec.record(t_sp, a_sp)

                # Generator combat (low resource)
                t_gn = HudTelemetry(i + 20, 1280, 720, hp_pct=86.0, resource_pct=12.0, enemies=[DetectedTarget("enemy", 680, 290, label="mob")], detected_state=GameState.COMBAT)
                a_gn = AgentAction(action="hold_attack", state="COMBAT", x=680, y=290, button="left", confidence=0.90, reason="Basic generator")
                rec.record(t_gn, a_gn)

                # Minimap navigation
                t_nv = HudTelemetry(i + 40, 1280, 720, hp_pct=92.0, resource_pct=65.0, minimap_heading=(0.85, 0.52), detected_state=GameState.NAVIGATION)
                a_nv = AgentAction(action="hold_move", state="NAVIGATION", x=760, y=420, button="left", confidence=0.87, reason="Navigating along minimap vector")
                rec.record(t_nv, a_nv)

                # Modal recovery
                t_md = HudTelemetry(i + 60, 1280, 720, hp_pct=10.0, resource_pct=0.0, is_modal_open=True, detected_state=GameState.INVENTORY)
                a_md = AgentAction(action="key_tap", state="INVENTORY", x=640, y=360, key="esc", confidence=0.88, reason="Close modal")
                rec.record(t_md, a_md)

            self.assertEqual(rec.records_written, 48)
            metrics = train_student_from_jsonl([jsonl], model_path, profile_id=prof.profile_id, epochs=180)
            self.assertTrue(model_path.is_file())
            self.assertGreaterEqual(metrics["val_accuracy"], 0.85, f"Student val_accuracy too low: {metrics}")
            self.assertLess(metrics["avg_inference_ms"], 5.0)

            loaded = DistilledStudentPolicy.load(model_path)
            brain = HybridTacticalBrain(prof, backend_url=None, enable_backend_vlm=False, student_policy=loaded, student_min_confidence=0.70)

            # 1. Normal combat must use Distilled Student grounded onto LIVE enemy target!
            live_enemy = DetectedTarget("enemy", 845, 310, label="elite_mob")
            act = brain.decide(HudTelemetry(100, 1280, 720, hp_pct=90.0, resource_pct=82.0, enemies=[live_enemy], detected_state=GameState.COMBAT), now_s=50.0)
            self.assertEqual(act.decision_source, "distilled_student")
            self.assertEqual(act.button, "right")
            self.assertEqual((act.x, act.y), (845, 310))
            self.assertGreaterEqual(brain.student_hits, 1)

            # 2. Urgent critical HP MUST bypass Student and trigger hard Tier-1 Space evade!
            act_hp = brain.decide(HudTelemetry(101, 1280, 720, hp_pct=22.0, resource_pct=80.0, enemies=[live_enemy], detected_state=GameState.COMBAT), now_s=60.0)
            self.assertEqual(act_hp.decision_source, "tier1_reflex")
            self.assertEqual(act_hp.key, "space")

    def test_13_poe2_hud_wasd_dual_flask_kiting_and_playbook(self) -> None:
        """Verify PoE 2 16:9 HUD CV (Red Life + Blue Mana + Boss + Q/E), Dual Flasks (1/2), WASD kiting & playbook."""
        p_wasd = load_game_profile("poe2_campaign_wasd")
        p_melee = load_game_profile("poe2_melee_slam")
        self.assertEqual(p_wasd.genre, "POE2_ARPG")
        self.assertEqual(p_wasd.hotkeys["potion"], "1")
        self.assertEqual(p_wasd.hotkeys["mana_flask"], "2")
        self.assertEqual(p_wasd.hotkeys["movement_mode"], "wasd")
        self.assertEqual(p_melee.hotkeys["archetype"], "melee_bruiser")

        # 1. Verify distilled PoE 2 playbook loads & retrieves combat/town/act tactics
        store = StagePlaybookStore()
        pb = store.load_playbook("poe2_campaign_wasd")
        self.assertGreaterEqual(len(pb.get("verified_rules", [])), 5)
        self.assertGreaterEqual(len(pb.get("stage_tactics", [])), 4)
        self.assertGreaterEqual(len(pb.get("errors_to_avoid", [])), 4)
        self.assertIn("ranger", pb.get("class_playstyles", {}))
        ctx = store.retrieve_stage_context("poe2_melee_slam", "COMBAT")
        self.assertGreaterEqual(len(ctx["best_practices"]), 2)
        self.assertGreaterEqual(len(ctx["errors_to_avoid"]), 1)

        # 2. Synthesize 1280x720 PoE 2 HUD frame (bottom-left Red Life, bottom-right Blue Mana, top-center Boss bar, Q skill)
        arr = np.full((720, 1280, 3), 26, dtype=np.uint8)
        # Bottom-left Red Life Globe ~75% filled
        arr[610:708, 42:156] = (195, 28, 32)
        # Bottom-right Blue Mana Globe ~65% filled
        arr[625:708, 1125:1240] = (28, 72, 215)
        # Top-center Boss Healthbar
        arr[30:44, 460:780] = (205, 32, 32)
        # Bright Q skill slot ready
        arr[640:685, 700:746] = (230, 175, 45)
        # Golden minimap heading vector toward upper-right
        arr[30:55, 1170:1240] = (220, 195, 45)

        perc = Tier1VisionPerception(p_wasd)
        tel = perc.analyze(Image.fromarray(arr, mode="RGB"), frame_index=0)
        self.assertGreater(tel.hp_pct, 55.0)
        self.assertGreater(tel.resource_pct, 40.0)
        self.assertEqual(tel.detected_state, GameState.COMBAT)
        self.assertIn("q", tel.ready_skills)
        self.assertTrue(any(e.kind == "boss" for e in tel.enemies))

        # 3. Verify PoE 2 Reflexes: Life Flask (1), Mana Flask (2), Directional Dodge Roll (WASD+Space), WASD Kiting & Nav
        brain = HybridTacticalBrain(p_wasd, backend_url=None, enable_backend_vlm=False)
        close_mob = DetectedTarget("enemy", x=710, y=360, label="rare_mob", distance_to_center=70.0)

        a_life = brain.decide(HudTelemetry(1, 1280, 720, hp_pct=50.0, resource_pct=80.0, enemies=[close_mob], detected_state=GameState.COMBAT), now_s=10.0)
        self.assertEqual(a_life.action, "key_tap")
        self.assertEqual(a_life.key, "1")

        a_mana = brain.decide(HudTelemetry(2, 1280, 720, hp_pct=90.0, resource_pct=18.0, enemies=[close_mob], detected_state=GameState.COMBAT), now_s=12.0)
        self.assertEqual(a_mana.action, "key_tap")
        self.assertEqual(a_mana.key, "2")

        a_roll = brain.decide(HudTelemetry(3, 1280, 720, hp_pct=30.0, resource_pct=80.0, enemies=[close_mob], detected_state=GameState.COMBAT), now_s=15.0)
        self.assertEqual(a_roll.action, "key_combo")
        self.assertIn("space", a_roll.combo_keys)
        self.assertIn("a", a_roll.combo_keys)  # Mob is to the right (x=710>640) -> Dodge Roll left ('a'+space)!

        a_kite = brain.decide(HudTelemetry(4, 1280, 720, hp_pct=92.0, resource_pct=80.0, enemies=[close_mob], detected_state=GameState.COMBAT), now_s=18.0)
        self.assertEqual(a_kite.action, "key_combo")
        self.assertEqual(a_kite.combo_keys, ["a"])

        a_nav = brain.decide(HudTelemetry(5, 1280, 720, hp_pct=95.0, resource_pct=80.0, minimap_heading=(0.85, -0.52), detected_state=GameState.NAVIGATION), now_s=20.0)
        self.assertEqual(a_nav.action, "key_combo")
        self.assertEqual(a_nav.combo_keys, ["w", "d"])

    def test_14_poe2_minimap_lidar_walkability_empty_flask_and_resurrect(self) -> None:
        """Verify TASK-050: PoE 2 Click-to-Move profile, Minimap LiDAR wall/river avoidance, playfield walkability, empty flask, and death resurrect."""
        prof = load_game_profile("poe2_click_to_move")
        self.assertEqual(prof.genre, "POE2_ARPG")
        self.assertEqual(prof.hotkeys["movement_mode"], "click")
        self.assertGreater(prof.thresholds["resource_spender_min_pct"], 100.0)

        # 1. Playfield walkability check: accept pebbled ground, reject pitch-black bush/cliff and foaming river water
        arr_walk = np.full((720, 1280, 3), 58, dtype=np.uint8)  # walkable medium grey-brown riverbank dirt
        ok_dirt, lbl_dirt = Tier1VisionPerception.is_playfield_point_walkable(arr_walk, 640, 360)
        self.assertTrue(ok_dirt, lbl_dirt)

        arr_bush = np.full((720, 1280, 3), 8, dtype=np.uint8)  # dark thicket / cliff wall
        ok_bush, lbl_bush = Tier1VisionPerception.is_playfield_point_walkable(arr_bush, 640, 360)
        self.assertFalse(ok_bush)
        self.assertEqual(lbl_bush, "dark_bush_or_cliff")

        arr_river = np.zeros((720, 1280, 3), dtype=np.uint8)
        arr_river[:, :] = (120, 145, 175)  # foaming blue-white river rapids
        ok_river, lbl_river = Tier1VisionPerception.is_playfield_point_walkable(arr_river, 640, 360)
        self.assertFalse(ok_river)
        self.assertEqual(lbl_river, "river_water")

        # 2. Minimap 24-ray LiDAR test: box player on South, West & North with lavender walls + cyan river, leaving ONLY East open!
        arr_mm = np.full((720, 1280, 3), 55, dtype=np.uint8)
        # Keep minimap interior dark walkable space
        mx1, my1, mx2, my2 = prof.minimap_roi.to_pixels(1280, 720)
        arr_mm[my1:my2, mx1:mx2] = (14, 16, 20)
        pcx, pcy = (mx1 + mx2) // 2, (my1 + my2) // 2
        # Player orange 'X' marker at minimap center
        arr_mm[pcy - 4:pcy + 5, pcx - 4:pcx + 5] = (235, 125, 25)
        # Lavender wall blocking North and West; Cyan river blocking South (leaving East completely open!)
        arr_mm[pcy - 22:pcy - 18, pcx - 40:pcx + 40] = (92, 90, 125)   # North wall
        arr_mm[pcy - 22:pcy + 22, pcx - 24:pcx - 20] = (92, 90, 125)   # West wall
        arr_mm[pcy + 18:pcy + 22, pcx - 40:pcx + 40] = (45, 120, 145)  # South cyan river
        # Visible full red HP globe & blue Mana globe so it isn't flagged as modal/dead
        arr_mm[610:705, 40:140] = (195, 28, 32)
        arr_mm[610:705, 1140:1240] = (28, 72, 215)

        perc = Tier1VisionPerception(prof)
        tel_nav = perc.analyze(Image.fromarray(arr_mm, mode="RGB"), frame_index=0)
        self.assertIsNotNone(tel_nav.minimap_heading)
        vx, vy = tel_nav.minimap_heading
        self.assertGreater(vx, 0.55, f"LiDAR should steer East into open corridor, got ({vx},{vy})")

        # 3. Empty Life Flask ('1') intelligence: at 30% HP with life_flask_pct=0%, MUST NOT spam key '1' or dodge-loop, MUST attack with Left-Click!
        brain = HybridTacticalBrain(prof, backend_url=None, enable_backend_vlm=False)
        mob = DetectedTarget("enemy", x=710, y=360, label="drowned_zombie", distance_to_center=70.0)
        act_empty = brain.decide(
            HudTelemetry(
                10, 1280, 720, hp_pct=30.0, resource_pct=100.0,
                enemies=[mob], detected_state=GameState.COMBAT, life_flask_pct=0.0,
            ),
            now_s=30.0,
        )
        self.assertEqual(act_empty.action, "hold_attack")
        self.assertEqual(act_empty.button, "left")

        # 4. Death screen auto-resurrect at Checkpoint
        act_dead = brain.decide(
            HudTelemetry(
                11, 1280, 720, hp_pct=0.0, resource_pct=100.0,
                detected_state=GameState.DEAD, is_dead=True,
            ),
            now_s=35.0,
        )
        self.assertEqual(act_dead.action, "move_click")
        self.assertEqual(act_dead.state, GameState.DEAD.value)
        self.assertAlmostEqual(act_dead.x / 1280.0, 0.515, delta=0.02)
        self.assertAlmostEqual(act_dead.y / 720.0, 0.745, delta=0.02)

    def test_15_poe2_tab_overlay_guard_and_distilled_student_model(self) -> None:
        """Verify TASK-051: Top-right gold Zone Info Tab-overlay detector + freshly distilled PoE 2 Student MLP (<1ms)."""
        # 1. Corner minimap clean dark background -> Tab overlay is NOT open
        arr_corner = np.full((720, 1280, 3), 18, dtype=np.uint8)
        self.assertFalse(Tier1VisionPerception.detect_poe2_tab_overlay_open(arr_corner))

        # 2. Gold stacked Zone Info text lines in top-right -> Tab overlay IS detected!
        arr_tab = np.full((720, 1280, 3), 18, dtype=np.uint8)
        for row_y in range(25, 115, 6):
            arr_tab[row_y:row_y + 2, 1120:1260] = (195, 140, 42)
        self.assertTrue(Tier1VisionPerception.detect_poe2_tab_overlay_open(arr_tab))

        # 3. Verify distilled PoE 2 Student MLP model loads cleanly and runs sub-millisecond inference
        model_path = Path(__file__).resolve().parent.parent / "models" / "poe2_student_mlp.json"
        self.assertTrue(model_path.is_file(), f"Missing distilled PoE 2 Student model: {model_path}")
        student = DistilledStudentPolicy.load(model_path)
        self.assertTrue(student.is_trained)
        tel_nav = HudTelemetry(1, 1280, 720, hp_pct=94.0, resource_pct=100.0, minimap_heading=(0.85, -0.35), detected_state=GameState.NAVIGATION)
        cls_name, conf, _ = student.predict(tel_nav)
        self.assertIn(cls_name, ("nav_minimap", "nav_patrol", "combat_generator_l"))
        self.assertGreater(conf, 0.4)

    def test_16_watchdog_keep_awake_heartbeat_stall_and_stop_flag(self) -> None:
        """Verify TASK-052: KeepAwakeGuard, atomic heartbeat, stall detection, and user stop-flag termination."""
        import time
        from nextai_agent.watchdog import AgentWatchdog, KeepAwakeGuard, read_heartbeat, write_heartbeat

        with tempfile.TemporaryDirectory() as td:
            hb_path = Path(td) / "heartbeat.json"
            stop_path = Path(td) / "STOP_WATCHDOG.flag"

            with KeepAwakeGuard(enabled=True) as guard:
                self.assertIsInstance(guard.active, bool)

            wd = AgentWatchdog(hb_path, stop_path, stall_timeout_s=10.0, poll_interval_s=0.2)
            self.assertIsNone(wd.should_stop())

            # Fresh heartbeat is NOT stalled; old heartbeat IS stalled
            write_heartbeat(hb_path, {"status": "running", "cycle": 7})
            loaded = read_heartbeat(hb_path)
            self.assertIsNotNone(loaded)
            self.assertEqual(loaded["cycle"], 7)
            self.assertFalse(wd.is_heartbeat_stalled(started_epoch=time.time()))
            self.assertTrue(wd.is_heartbeat_stalled(started_epoch=time.time() - 60.0, now_epoch=time.time() + 25.0))

            # Stop-flag file halts watchdog cleanly
            stop_path.write_text("user_stop", encoding="utf-8")
            self.assertEqual(wd.should_stop(), "STOP_FLAG_FILE")

    def test_17_poe2_quest_objective_compass_anti_backtrack_and_red_flash(self) -> None:
        """Verify TASK-053: Minimap Gateway/Waypoint compass, Anti-Backtrack LiDAR, Quest NPC '!', and Boss Red-Flash telegraph."""
        prof = load_game_profile("poe2_click_to_move")
        perc = Tier1VisionPerception(prof)

        # 1. Minimap with a bright golden Zone Exit Gateway in the South-East -> compass MUST lock onto SE!
        arr = np.full((720, 1280, 3), 55, dtype=np.uint8)
        mx1, my1, mx2, my2 = prof.minimap_roi.to_pixels(1280, 720)
        arr[my1:my2, mx1:mx2] = (14, 16, 20)
        pcx, pcy = (mx1 + mx2) // 2, (my1 + my2) // 2
        # Player orange X at center + surrounding faint walls
        arr[pcy - 3:pcy + 4, pcx - 3:pcx + 4] = (235, 125, 25)
        arr[pcy - 28:pcy - 25, pcx - 45:pcx + 45] = (88, 86, 120)
        arr[pcy + 28:pcy + 31, pcx - 45:pcx + 45] = (88, 86, 120)
        # Distinct bright golden Zone Exit Gateway icon far East-South-East of player
        arr[pcy + 8:pcy + 16, pcx + 36:pcx + 44] = (240, 175, 30)
        arr[610:705, 40:140] = (195, 28, 32)
        arr[610:705, 1140:1240] = (28, 72, 215)

        tel = perc.analyze(Image.fromarray(arr, mode="RGB"), frame_index=0)
        self.assertIsNotNone(tel.minimap_heading)
        self.assertGreater(tel.minimap_heading[0], 0.65, f"Expected East-biased heading toward gateway, got {tel.minimap_heading}")

        # 2. Boss Red-Flash crimson aura near playfield center -> MUST trigger True!
        arr_rf = np.full((720, 1280, 3), 24, dtype=np.uint8)
        self.assertFalse(Tier1VisionPerception.detect_poe2_red_flash_telegraph(arr_rf))
        arr_rf[280:360, 560:640] = (235, 22, 26)
        self.assertTrue(Tier1VisionPerception.detect_poe2_red_flash_telegraph(arr_rf))

        # 3. Playfield Quest NPC golden '!' exclamation marker -> MUST return coordinates & label!
        arr_npc = np.full((720, 1280, 3), 26, dtype=np.uint8)
        arr_npc[260:292, 520:530] = (245, 210, 40)  # tall narrow golden '!'
        hit = Tier1VisionPerception.detect_poe2_quest_npc_or_gate(arr_npc)
        self.assertIsNotNone(hit)
        self.assertEqual(hit[2], "quest_npc_exclamation")

    def test_18_poe2_torch_false_enemy_filter_and_checkpoints_modal(self) -> None:
        """Verify TASK-053 live fixes: reject orange bridge torch flames as false enemies, detect Checkpoints modal & Checkpoint obelisk."""
        prof = load_game_profile("poe2_click_to_move")
        perc = Tier1VisionPerception(prof)

        # 1. Synthesize a PoE 2 scene with a bright orange-red bridge torch blob (66x25) — MUST NOT trigger COMBAT!
        arr_torch = np.full((720, 1280, 3), 26, dtype=np.uint8)
        arr_torch[610:705, 40:140] = (195, 28, 32)   # Life globe
        arr_torch[610:705, 1140:1240] = (28, 72, 215)  # Mana globe
        arr_torch[420:445, 640:700] = (210, 72, 28)  # Fat orange-red torch flame blob
        tel_torch = perc.analyze(Image.fromarray(arr_torch, mode="RGB"), frame_index=0)
        self.assertEqual(len(tel_torch.enemies), 0, f"Torch flame must NOT be flagged as enemy: {tel_torch.enemies}")

        # 2. Thin deep-crimson horizontal enemy healthbar (54x6) — MUST still be detected as COMBAT!
        arr_mob = arr_torch.copy()
        arr_mob[300:306, 580:634] = (205, 22, 24)
        tel_mob = perc.analyze(Image.fromarray(arr_mob, mode="RGB"), frame_index=1)
        self.assertEqual(len(tel_mob.enemies), 1)
        self.assertEqual(tel_mob.detected_state, GameState.COMBAT)

        # 3. Checkpoints top-center modal ('CHECKPOINTS' gold banner + red X) -> MUST return True!
        arr_cp_modal = np.full((720, 1280, 3), 20, dtype=np.uint8)
        arr_cp_modal[10:34, 560:720] = (205, 165, 58)
        arr_cp_modal[12:30, 800:822] = (185, 35, 35)
        self.assertTrue(Tier1VisionPerception.detect_poe2_checkpoints_modal_open(arr_cp_modal))

        # 4. Vertical cobalt-blue Checkpoint obelisk -> MUST be detected!
        arr_obelisk = np.full((720, 1280, 3), 22, dtype=np.uint8)
        arr_obelisk[250:320, 760:784] = (40, 115, 195)
        cp_pt = Tier1VisionPerception.detect_poe2_checkpoint_pillar(arr_obelisk)
        self.assertIsNotNone(cp_pt)

    def test_19_poe2_incoming_threat_8sector_and_hyper_reflex_aoe(self) -> None:
        """Verify TASK-054: <4ms 8-sector incoming-threat directional detector & instant AoE counter-attack on HP drop."""
        prof = load_game_profile("poe2_click_to_move")
        perc = Tier1VisionPerception(prof)

        # Frame 0: Calm riverbank frame (full HP, Q Rolling Slam bright/ready, zero overhead enemies)
        base = np.full((720, 1280, 3), 26, dtype=np.uint8)
        base[610:705, 40:140] = (195, 28, 32)       # HP orb ~75%
        base[610:705, 1140:1240] = (28, 72, 215)    # Mana orb
        qx1, qy1, qx2, qy2 = prof.skill_slots["q"].to_pixels(1280, 720)
        base[qy1:qy2, qx1:qx2] = (235, 145, 40)     # Q Rolling Slam ready!
        t0 = perc.analyze(Image.fromarray(base, mode="RGB"), frame_index=0)
        self.assertIsNone(t0.incoming_threat)

        # Frame 1: Tiny ground-hugging crawler attacks from LOWER-LEFT (SW) with hit flash + HP drops 15%!
        attacked = base.copy()
        attacked[610:635, 40:140] = (26, 26, 26)    # HP orb drops visibly!
        # Impact spark + moving crawler silhouette in SW close ring (~x=520..565, y=385..430)
        attacked[385:430, 520:565] = (225, 195, 155)
        t1 = perc.analyze(Image.fromarray(attacked, mode="RGB"), frame_index=1)
        self.assertLess(t1.hp_delta, -5.0, f"Expected negative hp_delta, got {t1.hp_delta}")
        self.assertIsNotNone(t1.incoming_threat, "Must pinpoint SW incoming attack sector in <10ms!")
        ax, ay, energy = t1.incoming_threat
        self.assertLess(ax, 640, f"Incoming SW threat aim_x should be left of center, got ({ax},{ay})")
        self.assertGreater(ay, 335, f"Incoming SW threat aim_y should be below center, got ({ax},{ay})")
        self.assertGreater(energy, 40.0)

        # HybridTacticalBrain MUST immediately fire Q (Rolling Slam AoE) toward (ax, ay) even with enemies=[]!
        brain = HybridTacticalBrain(prof, backend_url=None, enable_backend_vlm=False)
        act = brain.decide(t1, now_s=10.0)
        self.assertEqual(act.action, "aim_and_key")
        self.assertEqual(act.key, "q")
        self.assertEqual((act.x, act.y), (ax, ay))

    def test_20_poe2_low_hp_no_false_modal_and_spiny_crawler_bar(self) -> None:
        """Verify TASK-054 live hotfix:
        1. Dark PoE 2 dungeon/riverbank at low HP (~30%) NEVER triggers false INVENTORY modal (no MODAL_ESC loops).
        2. Thin deep-crimson overhead healthbar sitting directly above red spiny monster pixels IS detected as COMBAT.
        Xác minh bản vá nóng TASK-054: không báo nhầm Inventory khi máu thấp ở map tối và bắt trúng thanh máu quái gai đỏ sát đất.
        """
        prof = load_game_profile("poe2_click_to_move")
        perc = Tier1VisionPerception(prof)

        # 1. Dark PoE 2 combat frame at ~30% HP (lower third of Life Globe filled) — MUST NOT set is_modal_open=True!
        arr = np.full((720, 1280, 3), 18, dtype=np.uint8)
        arr[675:706, 40:140] = (190, 26, 28)       # ~30% HP remaining in Life Globe
        arr[610:706, 1140:1240] = (28, 72, 215)    # Full Mana Globe
        # Draw a thin 32x4 deep-crimson healthbar at y=300..304 PLUS scattered red monster spines below it (y=325..342)
        arr[300:304, 520:552] = (155, 28, 26)      # Real overhead crawler bar (mean_rgb ~ [155, 28, 26])
        arr[325:342, 530:538] = (145, 30, 28)      # Red spines/blood on crawler body in the same coarse cell!
        # Also draw an orange-yellow bridge torch elsewhere — MUST STILL be rejected!
        arr[420:445, 760:820] = (215, 82, 30)

        tel = perc.analyze(Image.fromarray(arr, mode="RGB"), frame_index=0)
        self.assertFalse(tel.is_modal_open, "Low-HP dark PoE 2 combat frame must NOT be flagged as modal!")
        self.assertNotEqual(tel.detected_state, GameState.INVENTORY)
        self.assertEqual(len(tel.enemies), 1, f"Expected exact 1 spiny crawler bar (rejecting torch), got {tel.enemies}")
        self.assertEqual(tel.detected_state, GameState.COMBAT)

    def test_21_poe2_copper_zone_doorway_overrides_stale_heading_for_bridge_crossing(self) -> None:
        """Verify copper-terracotta PoE 2 Zone Doorway icon (Besieged Encampment: RGB ~[118,68,60])
        ALWAYS overrides a stale East heading so the agent crosses a narrow NW wooden bridge instead of looping East.
        Xác minh biểu tượng cổng đồng Besieged Encampment luôn ghi đè hướng cũ để nhân vật băng qua cầu gỗ hướng Tây-Bắc.
        """
        prof = load_game_profile("poe2_click_to_move")
        perc = Tier1VisionPerception(prof)

        arr = np.full((720, 1280, 3), 58, dtype=np.uint8)  # walkable neutral terrain
        arr[610:706, 40:140] = (195, 28, 32)               # full HP orb
        arr[610:706, 1140:1240] = (28, 72, 215)            # full Mana orb

        # Draw minimap (x=0.785..0.995, y=0.015..0.255 -> x=1004..1273, y=10..183)
        mx1, my1, mx2, my2 = prof.minimap_roi.to_pixels(1280, 720)
        mm = arr[my1:my2, mx1:mx2]
        mm[:, :] = (24, 24, 28)
        mh, mw, _ = mm.shape
        px, py = int(mw * 0.65), int(mh * 0.55)
        # Orange player 'X' marker
        mm[py - 3:py + 4, px - 3:px + 4] = (230, 125, 35)
        # Lavender river/wall edges flanking a narrow NW bridge + wider open East clearing
        mm[py - 18:py + 35, px - 55:px - 52] = (75, 82, 108)
        mm[py + 22:py + 25, px - 30:px + 45] = (75, 82, 108)
        mm[py - 45:py - 42, px - 10:px + 50] = (75, 82, 108)
        # Copper-terracotta Besieged Encampment doorway icon in NW quadrant (mean RGB [118, 68, 60])
        mm[py - 44:py - 38, px - 68:px - 62] = (118, 68, 60)

        # Prime stale East heading to ensure live doorway icon overrides it!
        perc._last_corridor_heading = (0.95, 0.25)
        tel = perc.analyze(Image.fromarray(arr, mode="RGB"), frame_index=2)
        self.assertIsNotNone(tel.minimap_heading)
        vx, vy = tel.minimap_heading
        self.assertLess(vx, -0.2, f"Expected NW bridge heading (vx < -0.2), got ({vx}, {vy})")
        self.assertLess(vy, -0.2, f"Expected NW bridge heading (vy < -0.2), got ({vx}, {vy})")

    def test_22_poe2_incoming_threat_ignores_river_waterfall_and_locks_boss_on_ground(self) -> None:
        """Verify animated blue-white river rapids NEVER fool detect_incoming_threat_direction() away from a real Boss on the left!
        Xác minh thác nước suối bọt trắng chảy liên tục bên phải không bao giờ kéo lệch hướng khóa Boss đứng trên đất bên trái.
        """
        prof = load_game_profile("poe2_click_to_move")
        perc = Tier1VisionPerception(prof)

        f0 = np.full((720, 1280, 3), 42, dtype=np.uint8)
        f0[610:705, 40:140] = (195, 28, 32)
        f0[610:705, 1140:1240] = (28, 72, 215)
        # River rapids on lower-right side
        f0[320:520, 720:980] = (120, 145, 175)
        perc.analyze(Image.fromarray(f0, mode="RGB"), frame_index=0)

        # Frame 1: Violent animated white-blue river water shimmer on RIGHT + real Boss swinging on LEFT (x=480..540, y=300..360)!
        f1 = f0.copy()
        f1[320:520, 720:980] = (165, 195, 225)   # Intense blue-white waterfall wave on RIGHT (MUST be ignored!)
        f1[300:360, 480:540] = (185, 60, 50)     # Real Boss crimson swing on LEFT walkable ground!
        tel1 = perc.analyze(Image.fromarray(f1, mode="RGB"), frame_index=1)
        self.assertIsNotNone(tel1.incoming_threat)
        ax, ay, _ = tel1.incoming_threat
        self.assertLess(ax, 640, f"Threat lock MUST aim LEFT at Boss, NOT right into river rapids! Got ({ax},{ay})")

    def test_23_poe2_real_minimap_astar_u_turn_and_skills_inventory_panel(self) -> None:
        """Verify TASK-057:
        1. MinimapTerrainGridMapper extracts lavender walls, flood-fills connected road & A* detours out of a U-wall dead-end!
        2. detect_poe2_side_panel_open() catches SKILLS/INVENTORY panels (gold header + red X) without low-HP false positives!
        """
        from nextai_agent.navigation_engine import MinimapTerrainGridMapper

        # 1. Synthetic minimap with a U-shaped lavender wall cup blocking direct East toward gate (must exit West first!)
        mm = np.full((260, 412, 3), 16, dtype=np.uint8)
        lav = (52, 52, 78)  # Pure PoE 2 lavender contour (b-g=26, g-r=0)
        # U-cup enclosing player at (200, 130): blocks East (x=236), North (y=96), South (y=164), OPEN on West (x=152)!
        mm[96:166, 234:239] = lav
        mm[96:101, 152:239] = lav
        mm[162:167, 152:239] = lav
        # Gate sits on the right side outside the U-wall at (285, 130)
        ares, _pl = MinimapTerrainGridMapper.plan_route_to_target(mm, player_xy=(200.0, 130.0), target_xy=(285.0, 130.0))
        self.assertTrue(ares.ok, f"Expected A* detour out of U-wall, got {ares}")
        self.assertIsNotNone(ares.heading)
        self.assertLess(ares.heading[0], -0.4, f"Must first exit WEST out of U-wall cup, got heading={ares.heading}")

        # 2. SKILLS / INVENTORY side-panel detection (gold header + red X close button)
        arr_clean = np.full((720, 1280, 3), 18, dtype=np.uint8)
        self.assertFalse(Tier1VisionPerception.detect_poe2_side_panel_open(arr_clean))

        arr_skills = arr_clean.copy()
        arr_skills[34:56, 150:290] = (195, 155, 55)  # Left SKILLS gold header
        arr_skills[36:54, 408:428] = (185, 32, 32)   # Left red X close button
        self.assertTrue(Tier1VisionPerception.detect_poe2_side_panel_open(arr_skills))

        arr_inv = arr_clean.copy()
        arr_inv[34:56, 990:1130] = (195, 155, 55)    # Right INVENTORY gold header
        arr_inv[36:54, 1246:1268] = (185, 32, 32)    # Right red X close button
        self.assertTrue(Tier1VisionPerception.detect_poe2_side_panel_open(arr_inv))


if __name__ == "__main__":
    unittest.main(verbosity=2)
