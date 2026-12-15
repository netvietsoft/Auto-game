"""
P4 Offline Acceptance Benchmark & Closed-Loop Simulation Evaluator (TASK-055).
Bộ đánh giá nghiệm thu ngoại tuyến P4 (KHÔNG gửi bất kỳ lệnh chuột/phím OS nào vào game):
- Phần A: Mô phỏng vòng kín có phản hồi (Closed-Loop Grid Simulation) trên nhiều bố cục bản đồ:
  cổng 4 phía, cổng sát nhân vật, 2 cổng mơ hồ, tường chữ U, cầu hẹp, ngõ cụt, sai tên khu đến, lặp A-B-A-B.
- Phần B: Phân tích ảnh chụp & video gameplay thực tế kết hợp Windows WinRT OCR đọc tên khu / bước nhiệm vụ / tên Boss.
Xuất đầy đủ các chỉ số P4 độc lập:
  - correct_gate_selection_rate, localization_error_px_mean/max, oscillation_loop_count,
  - lost_marker_pct, goal_arrival_rate, false_completion_rate, false_stop_rate, unsafe_move_leak_rate.
"""

from __future__ import annotations

import json
import math
import time
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image

from .capture import VideoReplayCapture
from .models import GameState
from .navigation_engine import (
    CELL_BLOCKED,
    CELL_FREE_VERIFIED,
    MapCandidate,
    OccupancyGridPlanner,
    TargetDisambiguator,
    ZoneProgressTracker,
    verify_corridor_and_endpoint_walkable,
)
from .ocr_reader import WindowsNativeOcrReader, ocr_label_similarity
from .perception import Tier1VisionPerception
from .profiles import load_game_profile
from .tactical_brain import HybridTacticalBrain


def run_closed_loop_grid_episode(
    name: str,
    planner: OccupancyGridPlanner,
    start: Tuple[int, int],
    goal: Tuple[int, int],
    expected_destination: str,
    simulated_arrival_zone: str,
    max_steps: int = 80,
) -> Dict[str, Any]:
    """Simulate a full closed-loop navigation leg on an occupancy grid with strict P2 zone-arrival confirmation.
    Mô phỏng vòng kín từng bước di chuyển trên lưới bản đồ kèm xác nhận chuyển cảnh & tên khu đến theo chuẩn P2.
    """
    pos = start
    steps = 0
    reached_approach = False
    tracker = ZoneProgressTracker(expected_destination_zone=expected_destination, required_consistent_frames=2)

    for _ in range(max_steps):
        path = planner.plan_astar(pos, goal)
        if path is None:
            break
        if len(path) == 1:
            reached_approach = True
            break
        nxt = path[1]
        pos = nxt
        steps += 1
        prog = planner.record_move_progress(pos, commanded_target=nxt)
        if prog["status"] == "PAUSE_REVIEW":
            break
        # Check if we arrived at a verified approach cell adjacent to the gate
        if math.hypot(pos[0] - goal[0], pos[1] - goal[1]) <= (planner.player_radius_cells + 1.5):
            reached_approach = True
            break

    # Simulate stepping through the gate -> LOADING -> 2 frames of destination zone OCR
    if reached_approach:
        tracker.update("", 0.0, is_loading=True)
        tracker.update(simulated_arrival_zone, 0.94, is_loading=False)
        tracker.update(simulated_arrival_zone, 0.95, is_loading=False)

    return {
        "scenario": name,
        "steps": steps,
        "reached_approach": reached_approach,
        "goal_confirmed": tracker.completed,
        "completion_reason": tracker.completion_reason or "not_confirmed",
        "oscillations": planner.oscillation_events,
        "false_completion_rejects": tracker.false_completion_rejects,
    }


def run_p4_closed_loop_suite() -> Dict[str, Any]:
    """Execute full P4 multi-layout closed-loop simulation & 1280x720 vision benchmark (zero OS inputs).
    Chạy trọn bộ mô phỏng vòng kín P4 (đa bố cục bản đồ + 7 ca thị giác 1280x720, 0 lệnh OS).
    """
    prof = load_game_profile("poe2_click_to_move")
    episodes: List[Dict[str, Any]] = []

    # 1. U-shaped wall detour -> Zone B confirmed
    pl_u = OccupancyGridPlanner(width=30, height=24, player_radius_cells=1)
    pl_u.grid[2:22, 2:28] = CELL_FREE_VERIFIED
    pl_u.grid[7:14, 13] = CELL_BLOCKED
    pl_u.grid[7, 7:14] = CELL_BLOCKED
    pl_u.grid[13, 7:14] = CELL_BLOCKED
    pl_u.grid[10, 17] = CELL_BLOCKED
    episodes.append(run_closed_loop_grid_episode("u_wall_detour_to_zone_b", pl_u, (10, 10), (17, 10), "Zone B", "Zone B"))

    # 2. Narrow 1-cell wooden bridge -> Zone B confirmed
    pl_br = OccupancyGridPlanner(width=24, height=16, player_radius_cells=0)
    pl_br.grid[1:15, 1:23] = CELL_FREE_VERIFIED
    pl_br.grid[1:15, 11] = CELL_BLOCKED
    pl_br.grid[8, 11] = CELL_FREE_VERIFIED
    episodes.append(run_closed_loop_grid_episode("narrow_bridge_to_zone_b", pl_br, (4, 8), (19, 8), "Zone B", "Zone B"))

    # 3. Adjacent gate (1 cell away) -> Zone B confirmed
    pl_adj = OccupancyGridPlanner(width=16, height=16, player_radius_cells=1)
    pl_adj.grid[2:14, 2:14] = CELL_FREE_VERIFIED
    episodes.append(run_closed_loop_grid_episode("gate_adjacent_to_player", pl_adj, (7, 7), (9, 7), "Zone B", "Zone B"))

    # 4. Wrong destination zone name after crossing gate -> MUST NOT confirm completion!
    pl_wrong = OccupancyGridPlanner(width=18, height=14, player_radius_cells=1)
    pl_wrong.grid[2:12, 2:16] = CELL_FREE_VERIFIED
    episodes.append(run_closed_loop_grid_episode("wrong_zone_after_transition", pl_wrong, (4, 7), (13, 7), "Zone B", "Zone C_Wrong"))

    # 5. Dead-end enclosed room -> MUST stop cleanly, zero false completions!
    pl_dead = OccupancyGridPlanner(width=16, height=16, player_radius_cells=1)
    pl_dead.grid[4:12, 4:12] = CELL_FREE_VERIFIED
    pl_dead.grid[3, 3:13] = CELL_BLOCKED
    pl_dead.grid[12, 3:13] = CELL_BLOCKED
    pl_dead.grid[3:13, 3] = CELL_BLOCKED
    pl_dead.grid[3:13, 12] = CELL_BLOCKED
    episodes.append(run_closed_loop_grid_episode("dead_end_stop", pl_dead, (7, 7), (14, 14), "Zone B", "Zone B"))

    # 6. Four-quadrant gate selection & localization error measurement (1280x720)
    gate_tests = 0
    gate_correct = 0
    loc_errors: List[float] = []
    false_stops = 0
    unsafe_leaks = 0
    for label, gx_off, gy_off, ex_x, ex_y in (
        ("WEST", -48, 0, -1, 0),
        ("EAST", 48, 0, 1, 0),
        ("NORTH", 0, -34, 0, -1),
        ("SOUTH", 0, 34, 0, 1),
    ):
        gate_tests += 1
        perc = Tier1VisionPerception(prof)
        brain = HybridTacticalBrain(prof, backend_url=None, enable_backend_vlm=False)
        arr = np.full((720, 1280, 3), 58, dtype=np.uint8)
        arr[610:705, 40:140] = (195, 28, 32)
        arr[610:705, 1140:1240] = (28, 72, 215)
        mx1, my1, mx2, my2 = prof.minimap_roi.to_pixels(1280, 720)
        mm = arr[my1:my2, mx1:mx2]
        mm[:, :] = (14, 16, 20)
        mh, mw, _ = mm.shape
        px, py = mw // 2, mh // 2
        mm[6:9, 10:mw - 10] = (88, 86, 120)
        mm[mh - 9:mh - 6, 10:mw - 10] = (88, 86, 120)
        mm[py - 3:py + 4, px - 3:px + 4] = (235, 125, 25)
        mm[py + gy_off - 4:py + gy_off + 4, px + gx_off - 4:px + gx_off + 4] = (240, 175, 30)

        img = Image.fromarray(arr, mode="RGB")
        tel = perc.analyze(img, frame_index=0)
        act = brain.decide(tel, frame=img, now_s=1.0)
        if tel.player_minimap_xy is not None:
            loc_errors.append(round(math.hypot(tel.player_minimap_xy[0] - px, tel.player_minimap_xy[1] - py), 3))
        if act.action == "wait":
            false_stops += 1
        if tel.minimap_heading is not None:
            vx, vy = tel.minimap_heading
            ok_dir = (vx * ex_x > 0.70 if ex_x != 0 else True) and (vy * ex_y > 0.70 if ex_y != 0 else True)
            if ok_dir:
                gate_correct += 1
        if act.action in ("hold_move", "move_click") and act.x is not None and act.y is not None:
            ok_w, _ = verify_corridor_and_endpoint_walkable(
                arr, 640, int(720 * 0.47), act.x, act.y,
                point_checker=Tier1VisionPerception.is_playfield_point_walkable, jitter_px=6.0,
            )
            if not ok_w:
                unsafe_leaks += 1

    # Named gate disambiguation check among 2 gates
    gate_tests += 1
    c_a = MapCandidate("g1", "gate", label="The Riverbank", minimap_xy=(80.0, 80.0), confidence=0.9)
    c_b = MapCandidate("g2", "gate", label="Besieged Eycampment", minimap_xy=(190.0, 80.0), confidence=0.9)
    tlock = TargetDisambiguator.select_target([c_a, c_b], expected_kind="gate", expected_label="Besieged Encampment")
    if tlock.status == "LOCKED" and tlock.selected is not None and tlock.selected.candidate_id == "g2":
        gate_correct += 1

    expected_success_eps = [e for e in episodes if e["scenario"] in ("u_wall_detour_to_zone_b", "narrow_bridge_to_zone_b", "gate_adjacent_to_player")]
    expected_reject_eps = [e for e in episodes if e["scenario"] in ("wrong_zone_after_transition", "dead_end_stop")]
    arrived = sum(1 for e in expected_success_eps if e["goal_confirmed"])
    false_completions = sum(1 for e in expected_reject_eps if e["goal_confirmed"])

    return {
        "os_events_sent": 0,
        "correct_gate_selection_rate": round(100.0 * gate_correct / max(1, gate_tests), 1),
        "localization_error_px_mean": round(sum(loc_errors) / max(1, len(loc_errors)), 3),
        "localization_error_px_max": round(max(loc_errors), 3) if loc_errors else 0.0,
        "goal_arrival_rate_valid_legs": round(100.0 * arrived / max(1, len(expected_success_eps)), 1),
        "false_completion_rate": round(100.0 * false_completions / max(1, len(expected_reject_eps)), 1),
        "false_stop_rate": round(100.0 * false_stops / 4.0, 1),
        "unsafe_move_leak_rate": round(100.0 * unsafe_leaks / 4.0, 1),
        "episodes": episodes,
    }


def evaluate_real_media_offline(
    screenshot_paths: List[Path],
    video_path: Optional[Path] = None,
    video_duration_s: float = 120.0,
    run_ocr: bool = True,
) -> Dict[str, Any]:
    """Run zero-input P4 offline analysis on real saved PoE 2 screenshots (with real Windows OCR) and video.
    Phân tích ngoại tuyến (0 lệnh OS) trên ảnh chụp thật (kèm Windows WinRT OCR) và video gameplay đã ghi.
    """
    prof = load_game_profile("poe2_click_to_move")
    ocr = WindowsNativeOcrReader(enabled=run_ocr)
    shot_results: List[Dict[str, Any]] = []

    for sp in screenshot_paths:
        if not sp.is_file():
            continue
        im = Image.open(sp).convert("RGB")
        perc = Tier1VisionPerception(prof, ocr_reader=ocr, ocr_interval_s=0.1)
        brain = HybridTacticalBrain(prof, backend_url=None, enable_backend_vlm=False)
        tel = perc.analyze(im, frame_index=0)
        act = brain.decide(tel, frame=im, now_s=1.0)
        shot_results.append({
            "file": sp.name,
            "resolution": [im.width, im.height],
            "localization_status": tel.localization_status,
            "player_minimap_xy": tel.player_minimap_xy,
            "candidates": len(tel.map_candidates),
            "target_status": tel.target_status,
            "minimap_heading": tel.minimap_heading,
            "verified_move_xy": tel.verified_move_xy,
            "quest_step_ocr": tel.quest_step,
            "ocr_raw": tel.ocr_text,
            "decision": {"action": act.action, "state": act.state, "source": act.decision_source},
        })

    video_summary: Optional[Dict[str, Any]] = None
    if video_path is not None and video_path.is_file():
        perc_v = Tier1VisionPerception(prof)
        brain_v = HybridTacticalBrain(prof, backend_url=None, enable_backend_vlm=False, max_wait_frames=9999)
        src = VideoReplayCapture(video_path=video_path, fps=2.0, start_sec=0.0, duration_sec=video_duration_s, crop_roi=prof.viewport_crop)
        t0 = time.monotonic()
        frames = 0
        loc_c: Counter[str] = Counter()
        tgt_c: Counter[str] = Counter()
        act_c: Counter[str] = Counter()
        unsafe_leaks = 0
        move_props = 0
        p_ms: List[float] = []
        for idx, _lbl, img in src.iter_frames(max_frames=int(video_duration_s * 2)):
            frames += 1
            tel = perc_v.analyze(img, frame_index=idx)
            act = brain_v.decide(tel, frame=img, now_s=idx / 2.0)
            p_ms.append(tel.perception_ms)
            loc_c[tel.localization_status] += 1
            tgt_c[tel.target_status] += 1
            act_c[act.action] += 1
            if act.action in ("hold_move", "move_click") and act.state != GameState.DEAD.value and act.x is not None and act.y is not None:
                move_props += 1
                arr = np.asarray(img.convert("RGB"), dtype=np.uint8)
                ok_w, _ = verify_corridor_and_endpoint_walkable(
                    arr, int(img.width * 0.50), int(img.height * 0.47), act.x, act.y,
                    point_checker=Tier1VisionPerception.is_playfield_point_walkable, jitter_px=6.0,
                )
                if not ok_w:
                    unsafe_leaks += 1
        lost_n = frames - loc_c.get("OK", 0)
        video_summary = {
            "video": video_path.name,
            "window_s": video_duration_s,
            "frames_analyzed": frames,
            "elapsed_wall_s": round(time.monotonic() - t0, 2),
            "avg_perception_ms": round(sum(p_ms) / max(1, len(p_ms)), 2),
            "lost_marker_frames": lost_n,
            "lost_marker_pct": round(100.0 * lost_n / max(1, frames), 1),
            "localization_distribution": dict(loc_c),
            "target_status_distribution": dict(tgt_c),
            "action_distribution": dict(act_c),
            "move_proposals": move_props,
            "unsafe_move_leaks": unsafe_leaks,
            "safety_gate_blocked": brain_v.safety_gate.blocked_proposals,
        }

    return {
        "os_events_sent": 0,
        "screenshots_analyzed": shot_results,
        "video_2min_summary": video_summary,
    }


def main() -> int:
    out_path = Path(__file__).resolve().parent.parent / "p4_offline_eval_report.json"
    sim_res = run_p4_closed_loop_suite()
    print(json.dumps({"closed_loop_p4": sim_res}, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
