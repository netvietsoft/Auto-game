"""
P0–P4 Offline Audit Benchmark & Closed-Loop Simulation Suite (TASK-055).
Bộ kiểm thử ngoại tuyến toàn diện P0–P4 (KHÔNG gửi bất kỳ lệnh OS nào vào game):
- Tái hiện & xác minh vượt qua 7/7 ca đối chiếu 1280x720 (Cổng trái, Cổng phải chếch xuống, Hai cổng,
  Chỉ có chữ vàng, Chỉ có tường, Nước ở điểm cuối, Mất minimap 10/10 khung).
- Xác minh Cổng kiểm duyệt cuối P0 chặn đề xuất mù từ FSM / Student / Backend + PAUSE_REVIEW + Watchdog.
- Xác minh Định vị tương đối P1 (tách cụm, độ dịch m - d, từ chối ghép mơ hồ, không bịa tâm khi mất dấu).
- Xác minh Khóa mục tiêu & Hoàn thành P2 (WAIT_TARGET khi 2 cổng, chỉ tính hoàn thành khi đổi khu/bước nhiệm vụ).
- Xác minh Lập đường A* khép kín P3 (4 phía cổng, tường chữ U, cầu hẹp, ngõ cụt, lặp A-B-A-B, đa độ phân giải).
"""

from __future__ import annotations

import math
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nextai_agent.models import AgentAction, GameState, HudTelemetry
from nextai_agent.navigation_engine import (
    CELL_BLOCKED,
    CELL_FREE_VERIFIED,
    CELL_UNKNOWN,
    EXIT_INTENTIONAL_PAUSE,
    FinalActionSafetyGate,
    MapCandidate,
    MinimapRelativeLocalizer,
    OccupancyGridPlanner,
    TargetDisambiguator,
    ZoneProgressTracker,
    estimate_terrain_shift_px,
    project_heading_to_playfield,
    verify_corridor_and_endpoint_walkable,
)
from nextai_agent.perception import Tier1VisionPerception
from nextai_agent.profiles import load_game_profile
from nextai_agent.tactical_brain import HybridTacticalBrain
from nextai_agent.watchdog import AgentWatchdog, write_heartbeat


def _make_base_poe2_frame(w: int = 1280, h: int = 720, ground_val: int = 58) -> np.ndarray:
    """Create a clean 16:9 PoE 2 synthetic test frame with full HP/Mana orbs & walkable playfield."""
    arr = np.full((h, w, 3), ground_val, dtype=np.uint8)
    # Full bottom-left Life Globe & bottom-right Mana Globe
    arr[int(h * 0.84):int(h * 0.98), int(w * 0.03):int(w * 0.11)] = (195, 28, 32)
    arr[int(h * 0.84):int(h * 0.98), int(w * 0.89):int(w * 0.97)] = (28, 72, 215)
    return arr


def _draw_minimap_base(arr: np.ndarray, prof, include_walls: bool = True, include_player: bool = True):
    """Draw a clean PoE 2 corner minimap with optional lavender walls and player 'X' at (134, 86) in crop."""
    h, w, _ = arr.shape
    mx1, my1, mx2, my2 = prof.minimap_roi.to_pixels(w, h)
    mm = arr[my1:my2, mx1:mx2]
    mm[:, :] = (14, 16, 20)
    mh, mw, _ = mm.shape
    px, py = mw // 2, mh // 2
    if include_walls:
        # Parallel top/bottom corridor contour lines (non-blocking East & West)
        mm[max(2, py - 34):max(5, py - 31), max(4, px - 65):min(mw - 4, px + 65)] = (88, 86, 120)
        mm[min(mh - 5, py + 31):min(mh - 2, py + 34), max(4, px - 65):min(mw - 4, px + 65)] = (88, 86, 120)
    if include_player:
        mm[py - 3:py + 4, px - 3:px + 4] = (235, 125, 25)
    return mm, px, py


class P0ToP4SafeNavigationTests(unittest.TestCase):
    """Comprehensive offline benchmark covering all 7 audit cases + P0/P1/P2/P3/P4 requirements."""

    def test_01_audit_case_left_gate_zero_centroid_drift(self) -> None:
        """Audit Case 1 (Cổng bên trái): Player at ~(134,86) MUST NOT be pulled toward left gate; heading MUST go LEFT."""
        prof = load_game_profile("poe2_click_to_move")
        perc = Tier1VisionPerception(prof)
        brain = HybridTacticalBrain(prof, backend_url=None, enable_backend_vlm=False)

        arr = _make_base_poe2_frame(1280, 720)
        mm, px, py = _draw_minimap_base(arr, prof, include_walls=True, include_player=True)
        # Draw a bright golden-orange left gate ~48px west of player
        mm[py - 4:py + 5, px - 52:px - 44] = (240, 175, 30)

        tel = perc.analyze(Image.fromarray(arr, mode="RGB"), frame_index=0)
        self.assertEqual(tel.localization_status, "OK")
        self.assertIsNotNone(tel.player_minimap_xy)
        err_px = math.hypot(tel.player_minimap_xy[0] - px, tel.player_minimap_xy[1] - py)
        self.assertLess(err_px, 1.0, f"Player centroid must NOT drift toward left gate (got err={err_px:.2f}px)")
        self.assertEqual(tel.target_status, "LOCKED")
        self.assertIsNotNone(tel.minimap_heading)
        self.assertLess(tel.minimap_heading[0], -0.70, f"Expected LEFT heading, got {tel.minimap_heading}")

        act = brain.decide(tel, now_s=1.0)
        self.assertEqual(act.action, "hold_move")
        self.assertIsNotNone(act.x)
        self.assertLess(act.x, 640, f"Expected mouse click LEFT of center, got ({act.x},{act.y})")

    def test_02_audit_case_right_down_gate_exact_se_vector(self) -> None:
        """Audit Case 2 (Cổng bên phải chếch xuống): Heading MUST point South-East (vy > 0), NOT NE (-0.5)."""
        prof = load_game_profile("poe2_click_to_move")
        perc = Tier1VisionPerception(prof)
        brain = HybridTacticalBrain(prof, backend_url=None, enable_backend_vlm=False)

        arr = _make_base_poe2_frame(1280, 720)
        mm, px, py = _draw_minimap_base(arr, prof, include_walls=True, include_player=True)
        # Gate positioned East-South-East (+46, +18)
        mm[py + 14:py + 22, px + 42:px + 50] = (240, 175, 30)

        tel = perc.analyze(Image.fromarray(arr, mode="RGB"), frame_index=0)
        self.assertEqual(tel.target_status, "LOCKED")
        self.assertIsNotNone(tel.minimap_heading)
        vx, vy = tel.minimap_heading
        self.assertGreater(vx, 0.65, f"Expected East component > 0.65, got ({vx},{vy})")
        self.assertGreater(vy, 0.15, f"Expected South component > 0.15 (not NE!), got ({vx},{vy})")
        act = brain.decide(tel, now_s=1.0)
        self.assertEqual(act.action, "hold_move")
        self.assertGreater(act.x, 640)
        self.assertGreater(act.y, int(720 * 0.47))

    def test_03_audit_case_two_gates_returns_wait_target_zero_move(self) -> None:
        """Audit Case 3 (Hai cổng): Two identical gates MUST NOT be averaged or guessed; MUST return WAIT_TARGET + wait."""
        prof = load_game_profile("poe2_click_to_move")
        perc = Tier1VisionPerception(prof)
        brain = HybridTacticalBrain(prof, backend_url=None, enable_backend_vlm=False)

        arr = _make_base_poe2_frame(1280, 720)
        mm, px, py = _draw_minimap_base(arr, prof, include_walls=True, include_player=True)
        mm[py - 4:py + 4, px - 52:px - 44] = (240, 175, 30)  # Gate A (West)
        mm[py - 4:py + 4, px + 44:px + 52] = (240, 175, 30)  # Gate B (East)

        tel = perc.analyze(Image.fromarray(arr, mode="RGB"), frame_index=0)
        self.assertEqual(len([c for c in tel.map_candidates if c["kind"] == "gate"]), 2)
        self.assertEqual(tel.target_status, "WAIT_TARGET")
        self.assertIsNone(tel.minimap_heading)

        act = brain.decide(tel, now_s=1.0)
        self.assertEqual(act.action, "wait", f"Two ambiguous gates must NOT emit movement: {act}")
        self.assertEqual(act.state, GameState.WAIT_TARGET.value)

    def test_04_audit_case_yellow_text_only_no_false_tab_no_diablo_fallback(self) -> None:
        """Audit Case 4 (Chỉ có chữ vàng): Single gold text block MUST NOT trigger Tab overlay OR Diablo IV heading fallback."""
        prof = load_game_profile("poe2_click_to_move")
        perc = Tier1VisionPerception(prof)
        brain = HybridTacticalBrain(prof, backend_url=None, enable_backend_vlm=False)

        arr = _make_base_poe2_frame(1280, 720)
        mm, px, py = _draw_minimap_base(arr, prof, include_walls=False, include_player=False)
        # Single yellow/gold label strip in top-right (NOT a multi-line Zone Info Tab overlay!)
        arr[42:52, 1140:1230] = (220, 185, 45)

        self.assertFalse(Tier1VisionPerception.detect_poe2_tab_overlay_open(arr))
        tel = perc.analyze(Image.fromarray(arr, mode="RGB"), frame_index=0)
        self.assertFalse(tel.tab_overlay_open)
        self.assertEqual(tel.localization_status, "LOST_MINIMAP")
        self.assertIsNone(tel.minimap_heading, "PoE 2 MUST NOT fall back to Diablo IV yellow-trail heading!")

        act = brain.decide(tel, now_s=1.0)
        self.assertEqual(act.action, "wait")

    def test_05_audit_case_walls_only_no_blind_right_drift(self) -> None:
        """Audit Case 5 (Chỉ có tường): Symmetric walls with NO target MUST NOT invent an Eastward movement proposal."""
        prof = load_game_profile("poe2_click_to_move")
        perc = Tier1VisionPerception(prof)
        brain = HybridTacticalBrain(prof, backend_url=None, enable_backend_vlm=False)

        arr = _make_base_poe2_frame(1280, 720)
        _draw_minimap_base(arr, prof, include_walls=True, include_player=True)

        tel = perc.analyze(Image.fromarray(arr, mode="RGB"), frame_index=0)
        self.assertEqual(tel.target_status, "NO_TARGET")
        self.assertIsNone(tel.minimap_heading)
        act = brain.decide(tel, now_s=1.0)
        self.assertEqual(act.action, "wait", f"Walls without target must NOT drift East: {act}")

    def test_06_audit_case_water_at_endpoint_and_jitter_ring_rejected(self) -> None:
        """Audit Case 6 (Nước ở điểm cuối): Endpoint + ±6px jitter ring MUST match playfield walkability (zero river clicks!)."""
        prof = load_game_profile("poe2_click_to_move")
        perc = Tier1VisionPerception(prof)
        brain = HybridTacticalBrain(prof, backend_url=None, enable_backend_vlm=False)

        arr = _make_base_poe2_frame(1280, 720)
        mm, px, py = _draw_minimap_base(arr, prof, include_walls=True, include_player=True)
        # Gate directly East (+46, 0)
        mm[py - 4:py + 4, px + 42:px + 50] = (240, 175, 30)
        # Flood the entire right half of the playfield past x=740 with foaming blue-white river water!
        arr[120:580, 740:1240] = (120, 145, 175)

        img = Image.fromarray(arr, mode="RGB")
        tel = perc.analyze(img, frame_index=0)
        act = brain.decide(tel, now_s=1.0)

        # If any move is proposed, BOTH its exact endpoint AND ±6px jitter ring MUST be walkable (never river_water!)
        if act.action in ("hold_move", "move_click") and act.x is not None and act.y is not None:
            ok_end, lbl = Tier1VisionPerception.is_playfield_point_walkable(arr, act.x, act.y)
            self.assertTrue(ok_end, f"Proposed endpoint ({act.x},{act.y}) failed walkability: {lbl}")
            ok_cor, c_lbl = verify_corridor_and_endpoint_walkable(
                arr, 640, int(720 * 0.47), act.x, act.y,
                point_checker=Tier1VisionPerception.is_playfield_point_walkable,
                jitter_px=6.0,
            )
            self.assertTrue(ok_cor, f"Corridor/jitter ring failed walkability: {c_lbl}")

        # Flood ALL walkable directions around player with river_water -> MUST return wait!
        arr_all_water = arr.copy()
        arr_all_water[80:600, 60:1220] = (120, 145, 175)
        img_w = Image.fromarray(arr_all_water, mode="RGB")
        tel_w = perc.analyze(img_w, frame_index=1)
        act_w = brain.decide(tel_w, frame=img_w, now_s=2.0)
        self.assertEqual(act_w.action, "wait")

    def test_07_audit_case_lost_minimap_10_of_10_zero_moves_and_pause_review(self) -> None:
        """Audit Case 7 (Mất minimap 10/10 khung): ZERO movement proposals across 10 static frames -> PAUSE_REVIEW + diagnostic."""
        prof = load_game_profile("poe2_click_to_move")
        perc = Tier1VisionPerception(prof)
        with tempfile.TemporaryDirectory() as td:
            diag_dir = Path(td) / "diag"
            brain = HybridTacticalBrain(
                prof, backend_url=None, enable_backend_vlm=False,
                diagnostic_dir=diag_dir, max_wait_frames=6,
            )
            arr = _make_base_poe2_frame(1280, 720)
            # Blank minimap area (no walls, no player marker)
            _draw_minimap_base(arr, prof, include_walls=False, include_player=False)
            img = Image.fromarray(arr, mode="RGB")

            move_count = 0
            saw_pause_review = False
            for idx in range(10):
                tel = perc.analyze(img, frame_index=idx)
                act = brain.decide(tel, frame=img, now_s=float(idx))
                if act.action in ("hold_move", "move_click", "key_combo"):
                    move_count += 1
                if act.state == GameState.PAUSE_REVIEW.value and act.safety_hold:
                    saw_pause_review = True

            self.assertEqual(move_count, 0, f"Lost minimap MUST emit 0/10 moves, got {move_count}")
            self.assertTrue(saw_pause_review, "Must escalate to PAUSE_REVIEW after wait timeout")
            self.assertTrue(any(diag_dir.glob("pause_review_*.json")), "Must save diagnostic JSON on PAUSE_REVIEW")
            self.assertTrue(any(diag_dir.glob("pause_review_*.png")), "Must save diagnostic PNG on PAUSE_REVIEW")

    def test_08_p0_safety_gate_blocks_rogue_proposals_and_watchdog_respects_pause(self) -> None:
        """Verify P0 Safety Gate blocks rogue proposals regardless of state label, enforces re-confirm & Watchdog no-restart."""
        gate = FinalActionSafetyGate(strict_evidence_mode=True, consistency_frames_required=2, max_wait_frames=5)
        rogue_combat_move = AgentAction(action="move_click", state=GameState.COMBAT.value, x=900, y=360, button="left", decision_source="distilled_student")
        tel_lost = HudTelemetry(1, 1280, 720, 90.0, 90.0, localization_status="UNKNOWN", target_status="NONE")
        out = gate.validate(rogue_combat_move, tel_lost, is_poe2=True)
        self.assertEqual(out.action, "wait")

        # After data loss, first good frame MUST still re-confirm (1/2), second consistent frame allows movement (2/2)
        valid_move = AgentAction(action="hold_move", state=GameState.NAVIGATION.value, x=800, y=340, button="left")
        tel_ok1 = HudTelemetry(2, 1280, 720, 90.0, 90.0, minimap_heading=(1.0, 0.0), localization_status="OK", target_status="LOCKED")
        tel_ok2 = HudTelemetry(3, 1280, 720, 90.0, 90.0, minimap_heading=(1.0, 0.0), localization_status="OK", target_status="LOCKED")
        self.assertEqual(gate.validate(valid_move, tel_ok1, is_poe2=True).action, "wait")
        self.assertEqual(gate.validate(valid_move, tel_ok2, is_poe2=True).action, "hold_move")

        # Watchdog MUST NOT restart a worker that exited with EXIT_INTENTIONAL_PAUSE (2) or paused_review heartbeat!
        with tempfile.TemporaryDirectory() as td:
            hb = Path(td) / "hb.json"
            stop = Path(td) / "STOP.flag"
            wd = AgentWatchdog(hb, stop, stall_timeout_s=10.0, poll_interval_s=0.1, max_restarts=3)
            cmd = [
                sys.executable, "-c",
                f"import json, pathlib, sys; "
                f"pathlib.Path(r'{hb}').write_text(json.dumps({{'status':'paused_review','updated_epoch':9999999999}})); "
                f"sys.exit({EXIT_INTENTIONAL_PAUSE})"
            ]
            res = wd.run_supervised_command(cmd, segment_timeout_s=15.0)
            self.assertEqual(res["restarts"], 0, f"Watchdog MUST NOT restart intentional PAUSE_REVIEW: {res}")
            self.assertIn("INTENTIONAL_STOP", str(res["stop_reason"]))

    def test_09_p1_relative_terrain_odometry_m_minus_d_and_unknown_marker(self) -> None:
        """Verify P1: terrain shift left 6px + stationary marker => +6px right on map_grid; missing marker => UNKNOWN."""
        loc = MinimapRelativeLocalizer()
        mm1 = np.full((170, 260, 3), 16, dtype=np.uint8)
        # Asymmetric L-shaped wall landmark + corner rock so correlation peak is unique
        mm1[40:120, 90:94] = (88, 86, 120)
        mm1[40:44, 90:155] = (88, 86, 120)
        mm1[100:115, 160:175] = (45, 120, 145)
        mm1[82:89, 127:134] = (235, 125, 25)  # Player X at (130, 85)

        r1 = loc.localize(mm1)
        self.assertEqual(r1.status, "OK")
        self.assertEqual(r1.player_grid_xy, (0.0, 0.0))

        # Frame 2: terrain shifts LEFT by 6 px (d = -6, 0), player marker stays stationary (m = 0, 0) => step = +6 px right!
        mm2 = np.full((170, 260, 3), 16, dtype=np.uint8)
        mm2[40:120, 84:88] = (88, 86, 120)
        mm2[40:44, 84:149] = (88, 86, 120)
        mm2[100:115, 154:169] = (45, 120, 145)
        mm2[82:89, 127:134] = (235, 125, 25)

        r2 = loc.localize(mm2)
        self.assertEqual(r2.status, "OK")
        self.assertEqual(r2.terrain_shift_px, (-6.0, 0.0))
        self.assertEqual(r2.step_delta_grid, (6.0, 0.0))
        self.assertEqual(r2.player_grid_xy, (6.0, 0.0))

        # Missing player marker MUST return UNKNOWN & player_minimap_xy=None (never fabricate center!)
        mm_no_player = mm2.copy()
        mm_no_player[80:92, 124:138] = (16, 16, 16)
        r3 = loc.localize(mm_no_player)
        self.assertEqual(r3.status, "UNKNOWN")
        self.assertIsNone(r3.player_minimap_xy)

    def test_10_p2_target_disambiguation_and_strict_zone_npc_completion(self) -> None:
        """Verify P2: named gate lock among 2 gates, strict post-transition Zone B arrival & NPC C quest-change proof."""
        c1 = MapCandidate("g1", "gate", label="The Riverbank", minimap_xy=(80.0, 80.0), confidence=0.9)
        c2 = MapCandidate("g2", "gate", label="Clearfell Encampment", minimap_xy=(190.0, 80.0), confidence=0.9)

        # Without label filter -> ambiguous WAIT_TARGET
        res_amb = TargetDisambiguator.select_target([c1, c2], expected_kind="gate")
        self.assertEqual(res_amb.status, "WAIT_TARGET")
        self.assertIsNone(res_amb.selected)

        # With verified target label -> locks cleanly onto c2 only!
        res_lock = TargetDisambiguator.select_target([c1, c2], expected_kind="gate", expected_label="Clearfell Encampment")
        self.assertEqual(res_lock.status, "LOCKED")
        self.assertEqual(res_lock.selected.candidate_id, "g2")

        # Zone arrival proof: reading Zone B WITHOUT transition -> rejected (false_completion_rejects == 1)
        ztr = ZoneProgressTracker(expected_destination_zone="Zone B", required_consistent_frames=2)
        self.assertFalse(ztr.update("Zone B", 0.95, is_loading=False)["completed"])
        self.assertEqual(ztr.false_completion_rejects, 1)
        # Transition + wrong zone -> False
        self.assertFalse(ztr.update("", 0.0, is_loading=True)["completed"])
        self.assertFalse(ztr.update("Zone A", 0.95, is_loading=False)["completed"])
        # Transition + 2 consistent frames of Zone B -> COMPLETED!
        self.assertFalse(ztr.update("", 0.0, is_loading=True)["completed"])
        self.assertFalse(ztr.update("Zone B", 0.92, is_loading=False)["completed"])  # 1/2
        self.assertTrue(ztr.update("Zone B", 0.94, is_loading=False)["completed"])   # 2/2 confirmed!

        # NPC C dialogue proof: clicking/talking without quest change -> False; quest step changes -> True!
        ntr = ZoneProgressTracker(expected_npc_name="Renly")
        self.assertFalse(ntr.update("Clearfell", 0.95, False, quest_step="Speak to Renly", quest_confidence=0.9)["completed"])
        self.assertFalse(ntr.update("Clearfell", 0.95, False, quest_step="Speak to Renly", quest_confidence=0.9, active_npc_label="Renly")["completed"])
        self.assertTrue(ntr.update("Clearfell", 0.95, False, quest_step="Enter Mud Burrow", quest_confidence=0.9, active_npc_label="Renly")["completed"])

    def test_11_p3_closed_loop_astar_u_wall_narrow_bridge_dead_end_and_oscillation(self) -> None:
        """Verify P3 closed-loop simulation: U-shaped wall detour, narrow bridge, gate on wall, dead-end stop & A-B-A-B."""
        # 1. U-shaped wall trap: Start inside U-cup at (10, 10), Gate on blocked wall directly East at (16, 10)
        # Player MUST walk WEST first to exit the U-cup, then loop around North/South to reach approach cell (15, 10)!
        pl = OccupancyGridPlanner(width=30, height=24, player_radius_cells=1, max_replan_attempts=3)
        pl.grid[2:22, 2:28] = CELL_FREE_VERIFIED
        # Draw U-wall around (10,10) blocking East (x=13), North (y=7), South (y=13), open only West (x=6)!
        pl.grid[7:14, 13] = CELL_BLOCKED
        pl.grid[7, 7:14] = CELL_BLOCKED
        pl.grid[13, 7:14] = CELL_BLOCKED
        # Gate sits on blocked right boundary wall at (17, 10)
        pl.grid[10, 17] = CELL_BLOCKED

        path = pl.plan_astar(start=(10, 10), goal=(17, 10))
        self.assertIsNotNone(path, "A* MUST find detour path out of U-shaped wall!")
        # Verify path first moves West (x < 10) before looping around East to x >= 15!
        self.assertTrue(any(pt[0] < 7 for pt in path), f"Must detour West around U-wall: {path[:12]}")
        self.assertGreaterEqual(path[-1][0], 15)
        wp = pl.select_short_waypoint(path, max_step_cells=4)
        self.assertIsNotNone(wp)
        self.assertTrue(pl.has_line_of_sight(path[0], wp))

        # 2. Narrow 1-cell bridge across river (radius=0 for narrow bridge traversal)
        pl_br = OccupancyGridPlanner(width=24, height=16, player_radius_cells=0)
        pl_br.grid[1:15, 1:23] = CELL_FREE_VERIFIED
        pl_br.grid[1:15, 11] = CELL_BLOCKED  # River column
        pl_br.grid[8, 11] = CELL_FREE_VERIFIED  # 1-cell wooden bridge!
        br_path = pl_br.plan_astar(start=(4, 8), goal=(19, 8))
        self.assertIsNotNone(br_path)
        self.assertIn((11, 8), br_path)

        # 3. Dead-end enclosed room with NO reachable frontiers -> stops cleanly!
        pl_dead = OccupancyGridPlanner(width=16, height=16, player_radius_cells=1)
        pl_dead.grid[4:12, 4:12] = CELL_FREE_VERIFIED
        pl_dead.grid[3, 3:13] = CELL_BLOCKED
        pl_dead.grid[12, 3:13] = CELL_BLOCKED
        pl_dead.grid[3:13, 3] = CELL_BLOCKED
        pl_dead.grid[3:13, 12] = CELL_BLOCKED
        self.assertIsNone(pl_dead.plan_astar(start=(7, 7), goal=(14, 14)))
        self.assertEqual(pl_dead.find_reachable_frontiers((7, 7)), [])

        # 4. A-B-A-B oscillation detection & PAUSE_REVIEW escalation after max_replan_attempts
        pl_osc = OccupancyGridPlanner(width=20, height=20, max_replan_attempts=2)
        pl_osc.record_move_progress((5, 5))
        pl_osc.record_move_progress((6, 5))
        pl_osc.record_move_progress((5, 5))
        r_osc1 = pl_osc.record_move_progress((6, 5))
        self.assertTrue(r_osc1["oscillation"])
        self.assertEqual(r_osc1["status"], "REPLAN_OSCILLATION")
        self.assertIn(((5, 5), (6, 5)), pl_osc.suspect_edges)
        pl_osc.record_move_progress((5, 5))
        r_osc2 = pl_osc.record_move_progress((6, 5))
        self.assertEqual(r_osc2["status"], "PAUSE_REVIEW")

    def test_12_p4_four_quadrant_gates_and_multi_resolution_aspect_invariance(self) -> None:
        """Verify P4: gates in ALL 4 directions (N, S, E, W) + multi-resolution (720p, 1080p, 4K) angle preservation."""
        prof = load_game_profile("poe2_click_to_move")
        for w, h in ((1280, 720), (1920, 1080), (3840, 2160)):
            # Verify aspect-preserving projection preserves 45-degree diagonal angle accurately (no 16:9 stretch!)
            nx, ny = project_heading_to_playfield(0.7071, 0.7071, w, h, step_fraction_min_dim=0.25)
            dx = nx - w * 0.50
            dy = ny - h * 0.47
            ang_deg = math.degrees(math.atan2(dy, dx))
            self.assertAlmostEqual(ang_deg, 45.0, delta=2.0, msg=f"16:9 angle distortion at {w}x{h}: {ang_deg:.1f}deg")

        # 4-direction gate test at 1280x720 (N, S, E, W)
        for label, gx_off, gy_off, exp_sign_x, exp_sign_y in (
            ("WEST", -48, 0, -1, 0),
            ("EAST", 48, 0, 1, 0),
            ("NORTH", 0, -34, 0, -1),
            ("SOUTH", 0, 34, 0, 1),
        ):
            perc = Tier1VisionPerception(prof)
            arr = _make_base_poe2_frame(1280, 720)
            mx1, my1, mx2, my2 = prof.minimap_roi.to_pixels(1280, 720)
            mm = arr[my1:my2, mx1:mx2]
            mm[:, :] = (14, 16, 20)
            mh, mw, _ = mm.shape
            px, py = mw // 2, mh // 2
            # Outer perimeter border walls so all 4 cardinal directions are open inside
            mm[6:9, 10:mw - 10] = (88, 86, 120)
            mm[mh - 9:mh - 6, 10:mw - 10] = (88, 86, 120)
            mm[py - 3:py + 4, px - 3:px + 4] = (235, 125, 25)
            mm[py + gy_off - 4:py + gy_off + 4, px + gx_off - 4:px + gx_off + 4] = (240, 175, 30)

            tel = perc.analyze(Image.fromarray(arr, mode="RGB"), frame_index=0)
            self.assertEqual(tel.target_status, "LOCKED", f"Failed lock for {label}")
            self.assertIsNotNone(tel.minimap_heading, f"No heading for {label}")
            vx, vy = tel.minimap_heading
            if exp_sign_x != 0:
                self.assertGreater(vx * exp_sign_x, 0.70, f"{label} expected vx sign {exp_sign_x}, got ({vx},{vy})")
            if exp_sign_y != 0:
                self.assertGreater(vy * exp_sign_y, 0.70, f"{label} expected vy sign {exp_sign_y}, got ({vx},{vy})")

    def test_13_p2_ocr_hud_parsing_fuzzy_matching_and_p4_closed_loop_metrics(self) -> None:
        """Verify P2 OCR HUD reader (quest step + fuzzy minimap label match) & P4 closed-loop offline KPI targets."""
        from nextai_agent.ocr_reader import WindowsNativeOcrReader, ocr_label_similarity
        from nextai_agent.p4_offline_eval import run_p4_closed_loop_suite

        # 1. Fuzzy OCR label matching handles 1-char translucent-font OCR noise cleanly
        self.assertGreaterEqual(ocr_label_similarity("Besieged Eycampment", "Besieged Encampment"), 0.85)

        # 2. Pluggable OCR reader populates zone/quest/ocr_text inside Tier1VisionPerception.analyze()
        prof = load_game_profile("poe2_click_to_move")
        mock_ocr = WindowsNativeOcrReader(
            enabled=True,
            backend_fn=lambda _im: {
                "quest_tracker": "Reaching Clearfell\nKill the Bloated Miller and end his rage",
                "boss_header": "THE BLOATED MILLER",
                "minimap_labels": "Besieged Eycampment",
                "zone_header": "The Riverbank",
            },
        )
        perc = Tier1VisionPerception(prof, ocr_reader=mock_ocr, ocr_interval_s=0.1)
        arr = _make_base_poe2_frame(1280, 720)
        mm, px, py = _draw_minimap_base(arr, prof, include_walls=True, include_player=True)
        mm[py - 4:py + 4, px - 52:px - 44] = (240, 175, 30)
        tel = perc.analyze(Image.fromarray(arr, mode="RGB"), frame_index=0)
        self.assertEqual(tel.zone_name, "The Riverbank")
        self.assertIn("Bloated Miller", tel.quest_step)
        self.assertGreaterEqual(tel.quest_confidence, 0.85)
        self.assertEqual(tel.map_candidates[0]["label"], "Besieged Eycampment")

        # 3. Full P4 closed-loop offline evaluation metrics MUST hit 100% gate/arrival & 0% false/unsafe!
        p4 = run_p4_closed_loop_suite()
        self.assertEqual(p4["os_events_sent"], 0)
        self.assertEqual(p4["correct_gate_selection_rate"], 100.0)
        self.assertLess(p4["localization_error_px_max"], 1.0)
        self.assertEqual(p4["goal_arrival_rate_valid_legs"], 100.0)
        self.assertEqual(p4["false_completion_rate"], 0.0)
        self.assertEqual(p4["false_stop_rate"], 0.0)
        self.assertEqual(p4["unsafe_move_leak_rate"], 0.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
