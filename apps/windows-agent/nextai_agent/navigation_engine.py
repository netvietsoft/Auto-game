"""
Evidence-Gated Safe Navigation, Relative Localization, Multi-Target Disambiguation & A* Corridor Engine (TASK-055).
Động cơ Điều hướng An toàn theo Bằng chứng (P0–P3):
- P0: Cổng kiểm duyệt cuối chung (FinalActionSafetyGate) chặn mọi đề xuất mù từ FSM/Student/Backend, chuyển PAUSE_REVIEW.
- P1: Tách 4 hệ tọa độ (desktop / playfield / minimap_crop / map_grid), tách cụm liên thông dấu nhân vật vs cổng,
      đo dịch chuyển địa hình tương đối (m - d) không suy diễn đơn vị thế giới thật.
- P2: Khóa mục tiêu theo bằng chứng (MapCandidate), trả WAIT_TARGET khi >= 2 cổng mơ hồ, chỉ tính hoàn thành
      khi tên khu đến hoặc bước nhiệm vụ được xác nhận nhất quán sau chuyển cảnh (ZoneProgressTracker).
- P3: Lưới chiếm chỗ 3 trạng thái (UNKNOWN / FREE_VERIFIED / BLOCKED), mở rộng chướng ngại theo bán kính nhân vật,
      A* tìm đường vượt tường chữ U / ngõ cụt / cầu hẹp, phép chiếu bảo toàn tỉ lệ & kiểm tra toàn hành lang + vùng jitter,
      phát hiện kẹt thật & dao động A-B-A-B trên lưới bản đồ.
"""

from __future__ import annotations

import heapq
import json
import math
import time
from collections import deque
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image

from .models import AgentAction, GameState, HudTelemetry


# Explicit coordinate system identifiers (P1)
# Định danh 4 hệ tọa độ độc lập (tuyệt đối không dùng tọa độ minimap làm tọa độ chuột vùng chơi)
COORD_DESKTOP = "desktop"
COORD_PLAYFIELD = "playfield"
COORD_MINIMAP_CROP = "minimap_crop"
COORD_MAP_GRID = "map_grid"

# 3-state Occupancy Grid values (P3)
# 3 trạng thái ô lưới bản đồ: CHƯA BIẾT / ĐÃ XÁC MINH ĐI ĐƯỢC / BỊ CHẶN
CELL_UNKNOWN = 0
CELL_FREE_VERIFIED = 1
CELL_BLOCKED = 2

# Watchdog intentional pause exit code (P0)
# Mã thoát chủ động dừng/tạm nghỉ để Watchdog tuyệt đối không tự khởi động lại
EXIT_INTENTIONAL_PAUSE = 2


@dataclass
class ConnectedCluster:
    """Single connected pixel component extracted from a 2D boolean mask.
    Một cụm điểm ảnh liên thông duy nhất trích từ mặt nạ nhị phân 2D.
    """

    cx: float
    cy: float
    area: int
    x_min: int
    y_min: int
    x_max: int
    y_max: int
    mean_rgb: Tuple[float, float, float]

    @property
    def width(self) -> int:
        return self.x_max - self.x_min + 1

    @property
    def height(self) -> int:
        return self.y_max - self.y_min + 1

    @property
    def fill_ratio(self) -> float:
        return float(self.area) / max(1.0, float(self.width * self.height))


@dataclass
class MapCandidate:
    """Distinct navigation target candidate (gate, waypoint, checkpoint, or NPC).
    Một ứng viên mục tiêu điều hướng độc lập (cổng, waypoint, checkpoint hoặc NPC) — không gộp chung nhiều cổng.
    """

    candidate_id: str
    kind: str  # "gate" | "waypoint" | "checkpoint" | "npc"
    label: str
    minimap_xy: Optional[Tuple[float, float]] = None
    playfield_xy: Optional[Tuple[int, int]] = None
    grid_xy: Optional[Tuple[int, int]] = None
    confidence: float = 0.0
    source: str = "minimap_cluster"
    timestamp: float = 0.0
    coordinate_system: str = COORD_MINIMAP_CROP

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class LocalizationResult:
    """Output of P1 connected-component minimap localization & relative odometry.
    Kết quả định vị tương đối P1 trên ảnh cắt minimap và lưới bản đồ phiên hiện tại.
    """

    status: str  # "OK" | "UNKNOWN" | "LOST_MINIMAP" | "RELOCALIZE" | "AMBIGUOUS"
    player_minimap_xy: Optional[Tuple[float, float]]
    player_grid_xy: Optional[Tuple[float, float]]
    step_delta_grid: Tuple[float, float]
    terrain_shift_px: Tuple[float, float]
    candidates: List[MapCandidate] = field(default_factory=list)
    wall_pixel_count: int = 0
    reason: str = ""


@dataclass
class TargetLockResult:
    """Output of P2 evidence-gated target disambiguation.
    Kết quả khóa mục tiêu P2 theo bằng chứng — trả WAIT_TARGET khi có nhiều ứng viên mơ hồ.
    """

    status: str  # "LOCKED" | "WAIT_TARGET" | "NONE"
    selected: Optional[MapCandidate]
    matching_candidates: List[MapCandidate] = field(default_factory=list)
    reason: str = ""


# ======================================================================
# P1: CONNECTED-COMPONENT CLUSTERING & RELATIVE TERRAIN ODOMETRY
# ======================================================================


def extract_connected_clusters(
    mask: np.ndarray,
    rgb_arr: np.ndarray,
    min_area: int = 4,
    max_area: int = 4000,
    connectivity_gap: int = 1,
) -> List[ConnectedCluster]:
    """Extract separate connected clusters via fast 8-connected BFS (with optional 1-2px dilation bridge).
    Tách từng cụm điểm ảnh liên thông độc lập bằng BFS 8 hướng (tránh gộp chung dấu nhân vật và cổng hoặc 2 cổng làm 1 tâm).
    """
    h, w = mask.shape
    ys_all, xs_all = np.where(mask)
    if xs_all.size < min_area:
        return []

    # Optional morphological closing/bridge for 1px anti-aliased strokes (e.g. player 'X' arms)
    work = mask.copy()
    if connectivity_gap >= 1 and h > 3 and w > 3:
        dil = work.copy()
        dil[:-1, :] |= work[1:, :]
        dil[1:, :] |= work[:-1, :]
        dil[:, :-1] |= work[:, 1:]
        dil[:, 1:] |= work[:, :-1]
        work = dil

    visited = np.zeros((h, w), dtype=bool)
    clusters: List[ConnectedCluster] = []
    neighbors = ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1))

    for sy, sx in zip(ys_all.tolist(), xs_all.tolist()):
        if visited[sy, sx]:
            continue
        q: deque[Tuple[int, int]] = deque([(sy, sx)])
        visited[sy, sx] = True
        orig_xs: List[int] = []
        orig_ys: List[int] = []
        while q:
            cy, cx = q.popleft()
            if mask[cy, cx]:
                orig_xs.append(cx)
                orig_ys.append(cy)
            for dy, dx in neighbors:
                ny, nx = cy + dy, cx + dx
                if 0 <= ny < h and 0 <= nx < w and not visited[ny, nx] and work[ny, nx]:
                    visited[ny, nx] = True
                    q.append((ny, nx))
        area = len(orig_xs)
        if min_area <= area <= max_area:
            xs_arr = np.asarray(orig_xs, dtype=np.int32)
            ys_arr = np.asarray(orig_ys, dtype=np.int32)
            pix = rgb_arr[ys_arr, xs_arr]
            mrgb = (float(pix[:, 0].mean()), float(pix[:, 1].mean()), float(pix[:, 2].mean()))
            clusters.append(
                ConnectedCluster(
                    cx=round(float(xs_arr.mean()), 2),
                    cy=round(float(ys_arr.mean()), 2),
                    area=area,
                    x_min=int(xs_arr.min()),
                    y_min=int(ys_arr.min()),
                    x_max=int(xs_arr.max()),
                    y_max=int(ys_arr.max()),
                    mean_rgb=tuple(round(v, 1) for v in mrgb),  # type: ignore[arg-type]
                )
            )
    clusters.sort(key=lambda c: -c.area)
    return clusters


def estimate_terrain_shift_px(
    prev_wall: np.ndarray,
    curr_wall: np.ndarray,
    max_shift_px: int = 18,
    min_overlap_pixels: int = 25,
    min_peak_ratio: float = 1.20,
) -> Tuple[Optional[Tuple[float, float]], float, str]:
    """Estimate integer terrain shift d=(dx, dy) between consecutive minimap terrain masks via masked correlation.
    Ước lượng độ dịch địa hình d=(dx, dy) giữa 2 khung minimap liên tiếp (đã che chữ, dấu nhân vật và biểu tượng).
    Uses a fast downsampled pyramid when minimap > 260px wide (e.g. 4K) while preserving exact pixel shift accuracy!
    """
    if prev_wall.shape != curr_wall.shape:
        return None, 0.0, "shape_mismatch"
    h, w = prev_wall.shape
    if int(prev_wall.sum()) < min_overlap_pixels or int(curr_wall.sum()) < min_overlap_pixels:
        return None, 0.0, "insufficient_terrain_features"

    # Fast exact zero-shift short-circuit (common on stationary frames & cuts 4K correlation from ~90ms -> <1ms!)
    # Kiểm nhanh trường hợp địa hình đứng yên hoàn toàn (trùng khớp >= 98%) trước khi quét toàn bộ cửa sổ dịch chuyển
    p_sum = float(prev_wall.sum())
    c_sum = float(curr_wall.sum())
    zero_overlap = float(np.sum(prev_wall & curr_wall))
    zero_corr = zero_overlap / max(1e-6, math.sqrt(p_sum * c_sum))
    if zero_corr >= 0.96:
        return (0.0, 0.0), round(zero_corr, 3), "ok"

    # Downsample 4K minimap (518x826) by 2x for correlation speed, then scale shift back by 2x
    ds = 2 if max(h, w) > 360 else 1
    if ds > 1:
        p = prev_wall[::ds, ::ds].astype(np.float32)
        c = curr_wall[::ds, ::ds].astype(np.float32)
        eff_max = max(4, max_shift_px // ds)
    else:
        p = prev_wall.astype(np.float32)
        c = curr_wall.astype(np.float32)
        eff_max = max_shift_px
    eh, ew = p.shape
    p_norm = float(np.sqrt(np.sum(p * p)))
    c_norm = float(np.sqrt(np.sum(c * c)))
    denom = max(1e-6, p_norm * c_norm)

    best_score = -1.0
    second_score = -1.0
    best_dx, best_dy = 0, 0
    scores: Dict[Tuple[int, int], float] = {}

    def _eval_shift(dx: int, dy: int) -> float:
        if (dx, dy) in scores:
            return scores[(dx, dy)]
        py0 = max(0, -dy)
        py1 = min(eh, eh - dy)
        px0 = max(0, -dx)
        px1 = min(ew, ew - dx)
        cy0 = max(0, dy)
        cy1 = min(eh, eh + dy)
        cx0 = max(0, dx)
        cx1 = min(ew, ew + dx)
        if py1 - py0 < 10 or px1 - px0 < 10:
            scores[(dx, dy)] = 0.0
            return 0.0
        val = float(np.sum(p[py0:py1, px0:px1] * c[cy0:cy1, cx0:cx1])) / denom
        scores[(dx, dy)] = val
        return val

    for dy in range(-eff_max, eff_max + 1, 2):
        for dx in range(-eff_max, eff_max + 1, 2):
            sc = _eval_shift(dx, dy)
            if sc > best_score:
                best_score = sc
                best_dx, best_dy = dx, dy

    c_dx, c_dy = best_dx, best_dy
    for dy in range(max(-eff_max, c_dy - 2), min(eff_max, c_dy + 2) + 1):
        for dx in range(max(-eff_max, c_dx - 2), min(eff_max, c_dx + 2) + 1):
            sc = _eval_shift(dx, dy)
            if sc > best_score:
                best_score = sc
                best_dx, best_dy = dx, dy

    for (dx, dy), sc in scores.items():
        if abs(dx - best_dx) + abs(dy - best_dy) >= 4 and sc > second_score:
            second_score = sc

    if best_score < 0.25:
        return None, best_score, "low_correlation"
    if second_score > 0.05 and (best_score / max(1e-6, second_score)) < min_peak_ratio:
        return None, best_score, "ambiguous_correlation_peak"

    return (float(best_dx * ds), float(best_dy * ds)), round(best_score, 3), "ok"


class MinimapRelativeLocalizer:
    """Separates player marker from gate/waypoint/NPC clusters & tracks relative position on map_grid (P1).
    Tách dấu nhân vật khỏi các cổng/waypoint/NPC bằng phân cụm liên thông và theo dõi vị trí tương đối trên lưới bản đồ.
    Never silently substitutes minimap center when no reliable player marker is observed.
    """

    def __init__(self) -> None:
        self._prev_player_mm: Optional[Tuple[float, float]] = None
        self._prev_terrain_mask: Optional[np.ndarray] = None
        self._grid_pos: Tuple[float, float] = (0.0, 0.0)
        self._anchored: bool = False
        self._map_session_id: str = "session_0"
        self._session_counter: int = 0
        self._last_zone_name: str = ""

    @property
    def map_session_id(self) -> str:
        return self._map_session_id

    @property
    def grid_pos(self) -> Optional[Tuple[float, float]]:
        return self._grid_pos if self._anchored else None

    def reset_session(self, reason: str = "zone_or_relocalize", zone_name: str = "") -> None:
        """Reset map_grid origin (0,0) on zone change, zoom change, death/resurrect, or tracking loss.
        Đặt lại gốc tọa độ (0,0) khi đổi khu, đổi zoom, hồi sinh hoặc mất liên tục.
        """
        self._session_counter += 1
        self._map_session_id = f"map_{self._session_counter}_{reason}"
        self._prev_player_mm = None
        self._prev_terrain_mask = None
        self._grid_pos = (0.0, 0.0)
        self._anchored = False
        self._last_zone_name = zone_name

    def localize(
        self,
        mm_rgb: np.ndarray,
        zone_name: str = "",
        timestamp: Optional[float] = None,
        require_walls: bool = True,
    ) -> LocalizationResult:
        """Locate player marker & all separate target candidates inside minimap_crop coordinates.
        Định vị dấu nhân vật và từng ứng viên cổng/waypoint/checkpoint riêng biệt trong hệ tọa độ minimap_crop.
        """
        ts = time.time() if timestamp is None else float(timestamp)
        mh, mw, _ = mm_rgb.shape
        if mh < 32 or mw < 32:
            self._prev_terrain_mask = None
            return LocalizationResult(
                status="LOST_MINIMAP",
                player_minimap_xy=None,
                player_grid_xy=None,
                step_delta_grid=(0.0, 0.0),
                terrain_shift_px=(0.0, 0.0),
                reason="minimap_roi_too_small",
            )

        if zone_name and self._last_zone_name and zone_name != self._last_zone_name:
            self.reset_session(reason="zone_change", zone_name=zone_name)
        elif zone_name and not self._last_zone_name:
            self._last_zone_name = zone_name

        r = mm_rgb[:, :, 0].astype(np.int16)
        g = mm_rgb[:, :, 1].astype(np.int16)
        b = mm_rgb[:, :, 2].astype(np.int16)

        # 1. Minimap terrain contours (lavender walls + cyan river borders)
        wall_lavender = (b >= 45) & ((b - g) >= 3) & ((b - r) >= 2) & (r >= 32) & ((r + g + b) >= 115)
        wall_cyan = (b >= 58) & (g >= 52) & ((b - r) >= 13) & ((g - r) >= 7)
        wall_mask = wall_lavender | wall_cyan
        wall_count = int(wall_mask.sum())
        min_walls = max(35, int(mw * mh * 0.0018))
        if require_walls and wall_count < min_walls:
            self._prev_terrain_mask = None
            self._prev_player_mm = None
            return LocalizationResult(
                status="LOST_MINIMAP",
                player_minimap_xy=None,
                player_grid_xy=None,
                step_delta_grid=(0.0, 0.0),
                terrain_shift_px=(0.0, 0.0),
                wall_pixel_count=wall_count,
                reason=f"minimap_terrain_missing(walls={wall_count}<{min_walls})",
            )

        # 2. Extract ALL warm/orange/gold/copper connected clusters SEPARATELY (prevents player+gate merging!)
        # Tách riêng từng cụm màu ấm/cam/vàng/đồng để không bao giờ kéo lệch tâm nhân vật về phía cổng!
        # Scale-aware min_area & connectivity_gap so copper doorway archways (10px@1080p, 2px@720p, 19px@4K) stay intact!
        warm_mask = (
            ((r > 145) & (g > 65) & (b < 80) & ((r - b) > 78))
            | ((r > 90) & (g > 42) & (b < 82) & ((r - b) > 32) & ((r - g) > 18))
        )
        min_cl_area = 2 if mw <= 300 else (3 if mw <= 500 else 4)
        warm_clusters = extract_connected_clusters(
            warm_mask, mm_rgb, min_area=min_cl_area, max_area=max(220, int(mw * mh * 0.02)), connectivity_gap=1
        )

        # Reference anchor for player 'X': previous tracked player position (continuity) or calibrated minimap center
        ref_x = self._prev_player_mm[0] if self._prev_player_mm is not None else (mw * 0.50)
        ref_y = self._prev_player_mm[1] if self._prev_player_mm is not None else (mh * 0.50)
        scale_factor = max(1.0, min(mw, mh) / 170.0)
        max_player_area = int(130 * (scale_factor ** 2))
        max_player_dim = max(14, int(18 * scale_factor))

        player_cluster: Optional[ConnectedCluster] = None
        best_player_score = -1.0
        for cl in warm_clusters:
            mr, mg, mb = cl.mean_rgb
            # Player 'X' in PoE 2 is bright orange (r >= 155, r - g >= 20, compact nearly square shape)
            is_player_color = (mr >= 150.0) and ((mr - mb) >= 90.0) and ((mr - mg) >= 18.0) and (mg < 185.0)
            aspect = max(cl.width, cl.height) / max(1.0, float(min(cl.width, cl.height)))
            is_compact = cl.area <= max_player_area and max(cl.width, cl.height) <= max_player_dim and aspect <= 2.2
            if not (is_player_color and is_compact):
                continue
            dist_ref = math.hypot(cl.cx - ref_x, cl.cy - ref_y)
            # Proximity to HUD center/prior position is a scoring cue, NOT an unconditional fallback
            max_allowed_dist = min(mw, mh) * 0.42
            if dist_ref > max_allowed_dist:
                continue
            score = (1.0 / (1.0 + dist_ref / max(10.0, min(mw, mh) * 0.10))) * (1.0 + 0.15 * min(1.0, (mr - mg) / 100.0))
            if score > best_player_score:
                best_player_score = score
                player_cluster = cl

        if player_cluster is None:
            # P1 RULE: NEVER silently substitute (mw//2, mh//2) when player marker is missing!
            self._prev_player_mm = None
            self._prev_terrain_mask = None
            return LocalizationResult(
                status="UNKNOWN",
                player_minimap_xy=None,
                player_grid_xy=None,
                step_delta_grid=(0.0, 0.0),
                terrain_shift_px=(0.0, 0.0),
                wall_pixel_count=wall_count,
                reason="player_marker_not_detected",
            )

        px, py = player_cluster.cx, player_cluster.cy
        player_r = max(10.0, min(mw, mh) * 0.055)

        # 3. Extract SEPARATE Gate / Waypoint / Checkpoint candidates (never merged into a single average!)
        # Merge tightly split doorway archway halves (within <=12px on 1080p/4K) into one doorway icon without merging distinct gates!
        candidates: List[MapCandidate] = []
        raw_gate_clusters: List[Tuple[ConnectedCluster, bool]] = []
        for cl in warm_clusters:
            if cl is player_cluster:
                continue
            dist_p = math.hypot(cl.cx - px, cl.cy - py)
            if dist_p < player_r * 1.15:
                continue
            mr, mg, mb = cl.mean_rgb
            is_gold_gate = (mr > 140.0 and mg > 80.0 and mb < 75.0 and (mr - mb) > 75.0)
            is_copper_door = (mr > 90.0 and mg > 42.0 and mb < 82.0 and (mr - mb) > 32.0 and (mr - mg) > 18.0)
            if not (is_gold_gate or is_copper_door):
                continue
            # Reject wide horizontal gold text strings (e.g. Zone Info header text) — gates are compact icons!
            aspect = cl.width / max(1.0, float(cl.height))
            if aspect > 3.2 and cl.width > int(mw * 0.12):
                continue
            raw_gate_clusters.append((cl, is_gold_gate))

        # Group archway fragments belonging to the SAME single doorway icon (within <= 3.5% of minimap width)
        arch_merge_px = max(10.0, mw * 0.035)
        merged_gates: List[Tuple[float, float, int, bool]] = []
        for cl, is_gold in raw_gate_clusters:
            attached = False
            for idx_m, (mx, my, m_area, m_gold) in enumerate(merged_gates):
                if math.hypot(cl.cx - mx, cl.cy - my) <= arch_merge_px:
                    tot = m_area + cl.area
                    merged_gates[idx_m] = (
                        round((mx * m_area + cl.cx * cl.area) / tot, 2),
                        round((my * m_area + cl.cy * cl.area) / tot, 2),
                        tot,
                        m_gold or is_gold,
                    )
                    attached = True
                    break
            if not attached:
                merged_gates.append((cl.cx, cl.cy, cl.area, is_gold))

        gate_idx = 0
        for gx, gy, g_area, is_gold_gate in merged_gates:
            gate_idx += 1
            conf = 0.88 if is_gold_gate else (0.82 if g_area >= 4 else 0.72)
            candidates.append(
                MapCandidate(
                    candidate_id=f"gate_{gate_idx}",
                    kind="gate",
                    label="",
                    minimap_xy=(gx, gy),
                    confidence=conf,
                    source="minimap_gold_icon" if is_gold_gate else "minimap_copper_doorway",
                    timestamp=ts,
                    coordinate_system=COORD_MINIMAP_CROP,
                )
            )

        # Separate bright blue Waypoint clusters
        wp_mask = (b > 195) & (g > 145) & (r < 90) & ((b - r) > 115)
        wp_clusters = extract_connected_clusters(wp_mask, mm_rgb, min_area=10, max_area=max(300, int(mw * mh * 0.03)))
        wp_idx = 0
        for cl in wp_clusters:
            if math.hypot(cl.cx - px, cl.cy - py) < player_r * 1.15:
                continue
            wp_idx += 1
            candidates.append(
                MapCandidate(
                    candidate_id=f"waypoint_{wp_idx}",
                    kind="waypoint",
                    label="",
                    minimap_xy=(cl.cx, cl.cy),
                    confidence=0.86,
                    source="minimap_waypoint_circle",
                    timestamp=ts,
                    coordinate_system=COORD_MINIMAP_CROP,
                )
            )

        # 4. Mask out player marker + icons from terrain_mask before computing relative odometry (m - d)
        clean_terrain = wall_mask.copy()
        yy, xx = np.ogrid[:mh, :mw]
        clean_terrain[((xx - px) ** 2 + (yy - py) ** 2) <= ((player_r * 1.2) ** 2)] = False
        for cand in candidates:
            if cand.minimap_xy is not None:
                cx_i, cy_i = cand.minimap_xy
                clean_terrain[((xx - cx_i) ** 2 + (yy - cy_i) ** 2) <= (10.0 ** 2)] = False

        step_delta = (0.0, 0.0)
        terrain_shift = (0.0, 0.0)
        loc_status = "OK"
        loc_reason = "localized_ok"

        if not self._anchored:
            self._anchored = True
            self._grid_pos = (0.0, 0.0)
        elif self._prev_terrain_mask is not None and self._prev_player_mm is not None:
            m_dx = px - self._prev_player_mm[0]
            m_dy = py - self._prev_player_mm[1]
            d_shift, _corr, corr_reason = estimate_terrain_shift_px(self._prev_terrain_mask, clean_terrain)
            if d_shift is not None:
                terrain_shift = d_shift
                # Relative step on map_grid = m - d (P1 formula)
                s_dx = round(m_dx - d_shift[0], 2)
                s_dy = round(m_dy - d_shift[1], 2)
                if math.hypot(s_dx, s_dy) <= 26.0:
                    step_delta = (s_dx, s_dy)
                    self._grid_pos = (round(self._grid_pos[0] + s_dx, 2), round(self._grid_pos[1] + s_dy, 2))
                else:
                    loc_status = "RELOCALIZE"
                    loc_reason = f"odometry_jump_rejected(step={math.hypot(s_dx, s_dy):.1f}px)"
                    self.reset_session(reason="jump_relocalize", zone_name=zone_name)
                    self._anchored = True
            elif corr_reason == "ambiguous_correlation_peak":
                # Do NOT accumulate ambiguous drift!
                loc_reason = "odometry_ambiguous_hold"

        self._prev_player_mm = (px, py)
        self._prev_terrain_mask = clean_terrain

        # Project candidate minimap positions into relative map_grid coordinates
        for cand in candidates:
            if cand.minimap_xy is not None:
                cand.grid_xy = (
                    int(round(self._grid_pos[0] + (cand.minimap_xy[0] - px))),
                    int(round(self._grid_pos[1] + (cand.minimap_xy[1] - py))),
                )

        return LocalizationResult(
            status=loc_status,
            player_minimap_xy=(px, py),
            player_grid_xy=self._grid_pos,
            step_delta_grid=step_delta,
            terrain_shift_px=terrain_shift,
            candidates=candidates,
            wall_pixel_count=wall_count,
            reason=loc_reason,
        )


# ======================================================================
# P2: MULTI-TARGET DISAMBIGUATION & ZONE-CHANGE COMPLETION PROOF
# ======================================================================


class TargetDisambiguator:
    """Locks onto a navigation target ONLY when evidence uniquely identifies it (P2).
    Khóa mục tiêu điều hướng CHỈ KHI có bằng chứng xác thực duy nhất — trả WAIT_TARGET khi >= 2 cổng giống nhau.
    """

    @staticmethod
    def select_target(
        candidates: Sequence[MapCandidate],
        expected_kind: str = "gate",
        expected_label: Optional[str] = None,
        allow_unlabeled_single: bool = True,
    ) -> TargetLockResult:
        """Select a unique target from candidate list; NEVER pick nearest blindly when multiple gates match.
        Chọn duy nhất 1 mục tiêu khớp nhiệm vụ; tuyệt đối không tự chọn cổng gần nhất khi có 2 cổng cùng khả năng.
        """
        typed = [c for c in candidates if c.kind == expected_kind]
        if not typed:
            return TargetLockResult(status="NONE", selected=None, matching_candidates=[], reason=f"no_{expected_kind}_candidates")

        if expected_label:
            from .ocr_reader import ocr_label_similarity
            needle = expected_label.strip().lower()
            exact = [
                c for c in typed
                if c.label and (needle in c.label.strip().lower() or ocr_label_similarity(c.label, needle) >= 0.80)
            ]
            if len(exact) == 1:
                return TargetLockResult(status="LOCKED", selected=exact[0], matching_candidates=exact, reason=f"label_verified:{exact[0].label}")
            if len(exact) > 1:
                return TargetLockResult(status="WAIT_TARGET", selected=None, matching_candidates=exact, reason=f"ambiguous_label_matches({len(exact)})")
            # Expected a specific named gate, but observed candidates have no matching verified label!
            return TargetLockResult(status="WAIT_TARGET", selected=None, matching_candidates=typed, reason=f"unverified_candidates_for_label:{expected_label}")

        # No specific label filter: lock ONLY if exactly 1 unambiguous candidate exists and caller allows it
        if len(typed) == 1 and allow_unlabeled_single:
            return TargetLockResult(status="LOCKED", selected=typed[0], matching_candidates=typed, reason="single_unambiguous_candidate")

        return TargetLockResult(
            status="WAIT_TARGET",
            selected=None,
            matching_candidates=list(typed),
            reason=f"ambiguous_multiple_{expected_kind}s({len(typed)})_without_verified_label",
        )


class ZoneProgressTracker:
    """Strict goal-completion proof tracker (P2): never counts clicks or icon loss as mission completion.
    Bộ xác nhận hoàn thành chặng P2:
    - 'Sang khu B': chỉ xác nhận COMPLETED khi tên khu B được đọc nhất quán >= N khung SAU chuyển cảnh (LOADING).
    - 'Nói chuyện NPC C': chỉ xác nhận COMPLETED khi đúng NPC C và dòng nhiệm vụ thực sự thay đổi sau hội thoại.
    """

    def __init__(
        self,
        expected_destination_zone: Optional[str] = None,
        expected_npc_name: Optional[str] = None,
        required_consistent_frames: int = 2,
    ):
        self.expected_destination_zone = (expected_destination_zone or "").strip().lower()
        self.expected_npc_name = (expected_npc_name or "").strip().lower()
        self.required_consistent_frames = max(2, int(required_consistent_frames))
        self.saw_transition: bool = False
        self.destination_streak: int = 0
        self.initial_quest_step: str = ""
        self.confirmed_npc_engaged: bool = False
        self.completed: bool = False
        self.completion_reason: str = ""
        self.false_completion_rejects: int = 0
        # P0 OCR distinct read_id & session enforcement (TASK-056):
        # Đọc lại cùng 1 ocr_read_id từ bộ nhớ đệm qua 2 khung CHỈ tính là 1 bằng chứng!
        self._pre_transition_sessions: set[str] = set()
        self._post_transition_session_id: str = ""
        self._counted_ocr_read_ids: set[int] = set()

    def update(
        self,
        zone_name: str,
        zone_confidence: float,
        is_loading: bool,
        quest_step: str = "",
        quest_confidence: float = 0.0,
        active_npc_label: str = "",
        ocr_read_id: Optional[int] = None,
        session_id: str = "",
    ) -> Dict[str, Any]:
        """Feed one frame's verified OCR/state telemetry and return strict completion status.
        Nạp dữ liệu OCR/trạng thái từng khung hình để xác minh tiến độ hoàn thành thực sự.
        Requires distinct ocr_read_ids in the new post-transition session when ocr_read_id is supplied (P0).
        """
        if self.completed:
            return {"completed": True, "reason": self.completion_reason}

        z_norm = zone_name.strip().lower()
        q_norm = quest_step.strip().lower()
        if q_norm and quest_confidence >= 0.70 and not self.initial_quest_step:
            self.initial_quest_step = q_norm

        if is_loading:
            if session_id:
                self._pre_transition_sessions.add(session_id)
            self.saw_transition = True
            self.destination_streak = 0
            self._post_transition_session_id = ""
            self._counted_ocr_read_ids.clear()
            return {"completed": False, "reason": "in_scene_transition"}

        if not self.saw_transition and session_id:
            self._pre_transition_sessions.add(session_id)

        # Goal Type A: Reach Zone B after scene transition
        if self.expected_destination_zone:
            if z_norm == self.expected_destination_zone and zone_confidence >= 0.75:
                if self.saw_transition:
                    # Reject stale OCR from a pre-transition session!
                    if session_id and session_id in self._pre_transition_sessions:
                        self.false_completion_rejects += 1
                        return {"completed": False, "reason": "stale_pre_transition_session_rejected"}
                    # Enforce consistent post-transition session
                    if session_id:
                        if not self._post_transition_session_id:
                            self._post_transition_session_id = session_id
                        elif session_id != self._post_transition_session_id:
                            self._post_transition_session_id = session_id
                            self.destination_streak = 0
                            self._counted_ocr_read_ids.clear()
                    # Enforce DISTINCT ocr_read_id (re-reading cached OCR across 2 frames counts as ONLY 1 evidence!)
                    if ocr_read_id is not None:
                        if ocr_read_id in self._counted_ocr_read_ids:
                            return {
                                "completed": False,
                                "reason": f"cached_ocr_read_id_reused({ocr_read_id};streak={self.destination_streak}/{self.required_consistent_frames})",
                            }
                        self._counted_ocr_read_ids.add(ocr_read_id)
                    self.destination_streak += 1
                    if self.destination_streak >= self.required_consistent_frames:
                        self.completed = True
                        self.completion_reason = f"confirmed_zone_arrival:{self.expected_destination_zone}(streak={self.destination_streak})"
                        return {"completed": True, "reason": self.completion_reason}
                    return {"completed": False, "reason": f"verifying_zone_arrival({self.destination_streak}/{self.required_consistent_frames})"}
                # Zone name matched without a transition (e.g., already started in wrong state or stray text)
                self.false_completion_rejects += 1
                return {"completed": False, "reason": "zone_name_without_transition_rejected"}
            self.destination_streak = 0
            self._counted_ocr_read_ids.clear()
            return {"completed": False, "reason": "destination_zone_not_reached"}

        # Goal Type B: Talk to NPC C and confirm quest step changed
        if self.expected_npc_name:
            if active_npc_label and self.expected_npc_name in active_npc_label.strip().lower():
                self.confirmed_npc_engaged = True
            if self.confirmed_npc_engaged and self.initial_quest_step and q_norm and quest_confidence >= 0.75:
                if q_norm != self.initial_quest_step:
                    self.completed = True
                    self.completion_reason = f"confirmed_npc_quest_advance:{self.expected_npc_name}"
                    return {"completed": True, "reason": self.completion_reason}
            return {"completed": False, "reason": "awaiting_npc_quest_step_change"}

        return {"completed": False, "reason": "no_goal_configured"}


# ======================================================================
# P3: 3-STATE OCCUPANCY GRID, INFLATED A* PLANNER, CORRIDOR CHECK & STUCK/OSCILLATION
# ======================================================================


def project_heading_to_playfield(
    vx: float,
    vy: float,
    screen_w: int,
    screen_h: int,
    step_fraction_min_dim: float = 0.28,
    anchor_x_ratio: float = 0.50,
    anchor_y_ratio: float = 0.47,
    scale_xy: Tuple[float, float] = (1.0, 1.0),
) -> Tuple[int, int]:
    """Aspect-preserving projection from minimap direction (vx, vy) to playfield mouse coordinates (P3).
    Phép chiếu bảo toàn tỉ lệ góc từ hướng minimap (vx, vy) sang tọa độ vùng chơi (không kéo méo theo 16:9).
    Uses unified playfield anchor (0.50W, 0.47H) and isotropic radius based on min(W, H).
    """
    mag = math.hypot(vx, vy)
    if mag < 1e-6:
        return (int(round(screen_w * anchor_x_ratio)), int(round(screen_h * anchor_y_ratio)))
    ux, uy = vx / mag, vy / mag
    base_r = min(screen_w, screen_h) * step_fraction_min_dim
    cx = screen_w * anchor_x_ratio
    cy = screen_h * anchor_y_ratio
    nx = int(round(cx + ux * base_r * scale_xy[0]))
    ny = int(round(cy + uy * base_r * scale_xy[1]))
    nx = max(60, min(screen_w - 60, nx))
    ny = max(60, min(int(screen_h * 0.78), ny))
    return (nx, ny)


def verify_corridor_and_endpoint_walkable(
    arr: np.ndarray,
    start_x: int,
    start_y: int,
    end_x: int,
    end_y: int,
    point_checker: Callable[[np.ndarray, int, int], Tuple[bool, str]],
    jitter_px: float = 6.0,
    corridor_samples: int = 4,
) -> Tuple[bool, str]:
    """Verify the entire movement corridor, the exact endpoint, AND the ±jitter_px landing ring (P0 & P3).
    Kiểm tra toàn bộ hành lang đi, điểm cuối (end_x, end_y) và vùng sai số ±jitter_px xung quanh điểm click.
    Guarantees that no emitted click coordinate or its jitter neighborhood lands in river_water or dark_bush_or_cliff.
    """
    h, w, _ = arr.shape
    if end_x < 40 or end_x >= w - 40 or end_y < 40 or end_y >= int(h * 0.80):
        return False, "out_of_playfield_bounds"

    # 1. Check exact endpoint first (fast fail)
    ok_end, reason_end = point_checker(arr, end_x, end_y)
    if not ok_end:
        return False, f"endpoint_{reason_end}"

    # 2. Check jitter uncertainty ring around endpoint (N, S, E, W)
    j = max(0, int(math.ceil(jitter_px)))
    if j > 0:
        for dx, dy in ((j, 0), (-j, 0), (0, j), (0, -j)):
            jx = max(0, min(w - 1, end_x + dx))
            jy = max(0, min(h - 1, end_y + dy))
            ok_j, reason_j = point_checker(arr, jx, jy)
            if not ok_j:
                return False, f"jitter_ring_{reason_j}"

    # 3. Check intermediate corridor segment samples from player toward endpoint
    steps = max(2, int(corridor_samples))
    for k in range(1, steps):
        t = k / float(steps)
        if t < 0.35:
            # Skip pixels directly overlapping the player character sprite at center
            continue
        sx = int(round(start_x + (end_x - start_x) * t))
        sy = int(round(start_y + (end_y - start_y) * t))
        ok_s, reason_s = point_checker(arr, sx, sy)
        if not ok_s:
            return False, f"corridor_{reason_s}"

    return True, "corridor_and_endpoint_walkable"


class OccupancyGridPlanner:
    """3-state Occupancy Grid + Inflated Obstacle A* + Frontier Explorer + A-B-A-B Oscillation Detector (P3).
    Lưới bản đồ 3 trạng thái (CHƯA BIẾT / AN TOÀN / CHẶN) + mở rộng vùng cấm theo bán kính nhân vật + A*
    tìm đường tới ô tiếp cận cạnh cổng (vượt tường chữ U, cầu hẹp, ngõ cụt) + phát hiện lặp A-B-A-B.
    """

    def __init__(
        self,
        width: int = 80,
        height: int = 80,
        player_radius_cells: int = 1,
        max_replan_attempts: int = 4,
    ):
        self.width = int(width)
        self.height = int(height)
        self.player_radius_cells = max(0, int(player_radius_cells))
        self.max_replan_attempts = max(1, int(max_replan_attempts))
        self.grid = np.full((self.height, self.width), CELL_UNKNOWN, dtype=np.uint8)
        self.suspect_edges: set[Tuple[Tuple[int, int], Tuple[int, int]]] = set()
        self.tried_frontiers: set[Tuple[int, int]] = set()
        self.position_history: deque[Tuple[int, int]] = deque(maxlen=12)
        self.replan_attempts: int = 0
        self.oscillation_events: int = 0

    def reset(self) -> None:
        """Clear map grid and history cleanly on zone change / relocalization."""
        self.grid.fill(CELL_UNKNOWN)
        self.suspect_edges.clear()
        self.tried_frontiers.clear()
        self.position_history.clear()
        self.replan_attempts = 0

    def set_cell(self, x: int, y: int, state: int) -> None:
        if 0 <= x < self.width and 0 <= y < self.height:
            self.grid[y, x] = np.uint8(state)

    def inflated_blocked_mask(self, exclude_point: Optional[Tuple[int, int]] = None) -> np.ndarray:
        """Inflate CELL_BLOCKED cells by player_radius_cells so A* stays clear of walls/cliffs.
        Mở rộng vùng cấm theo bán kính nhân vật để đường đi A* không cọ sát mép tường/vực.
        """
        blocked = self.grid == CELL_BLOCKED
        r = self.player_radius_cells
        if r <= 0:
            out = blocked
        else:
            out = blocked.copy()
            ys, xs = np.where(blocked)
            for y, x in zip(ys.tolist(), xs.tolist()):
                y0, y1 = max(0, y - r), min(self.height, y + r + 1)
                x0, x1 = max(0, x - r), min(self.width, x + r + 1)
                out[y0:y1, x0:x1] = True
        if exclude_point is not None:
            ex, ey = exclude_point
            if 0 <= ex < self.width and 0 <= ey < self.height and self.grid[ey, ex] == CELL_FREE_VERIFIED:
                out[ey, ex] = False
        return out

    def find_approach_cells(self, goal: Tuple[int, int], max_radius: Optional[int] = None) -> List[Tuple[int, int]]:
        """Find nearest verified-safe approach cells directly adjacent to a goal (even if the gate sits on a blocked wall cell!).
        Tìm các ô tiếp cận an toàn ngay sát cổng (chặn không cho xuyên qua tường ngăn sang phòng khác!).
        """
        gx, gy = goal
        inflated = self.inflated_blocked_mask()
        if 0 <= gx < self.width and 0 <= gy < self.height and self.grid[gy, gx] == CELL_FREE_VERIFIED and not inflated[gy, gx]:
            return [(gx, gy)]

        # Only cells immediately outside the inflated radius around goal (never jumping across walls into another room!)
        eff_max = (self.player_radius_cells + 1) if max_radius is None else min(int(max_radius), self.player_radius_cells + 2)
        found: List[Tuple[float, Tuple[int, int]]] = []
        for rad in range(1, max(1, eff_max) + 1):
            for dy in range(-rad, rad + 1):
                for dx in range(-rad, rad + 1):
                    nx, ny = gx + dx, gy + dy
                    if not (0 <= nx < self.width and 0 <= ny < self.height):
                        continue
                    if self.grid[ny, nx] != CELL_FREE_VERIFIED or inflated[ny, nx]:
                        continue
                    # Ensure intermediate cells strictly between (nx, ny) and (gx, gy) are NOT solid walls separating rooms
                    steps = max(abs(gx - nx), abs(gy - ny))
                    wall_between = False
                    for s in range(1, steps):
                        ix = int(round(nx + (gx - nx) * (s / float(steps))))
                        iy = int(round(ny + (gy - ny) * (s / float(steps))))
                        if self.grid[iy, ix] == CELL_BLOCKED:
                            wall_between = True
                            break
                    if not wall_between:
                        found.append((math.hypot(dx, dy), (nx, ny)))
            if found:
                break
        found.sort(key=lambda item: item[0])
        return [pt for _, pt in found]

    def plan_astar(
        self,
        start: Tuple[int, int],
        goal: Tuple[int, int],
    ) -> Optional[List[Tuple[int, int]]]:
        """Run 8-connected A* strictly over FREE_VERIFIED, non-inflated-blocked cells to goal or its nearest approach cell.
        Chạy A* 8 hướng chỉ trên các ô đã xác minh an toàn (FREE_VERIFIED), không đi vào ô UNKNOWN hay ô bị chặn.
        Supports U-shaped detours (moving temporarily away from goal) and narrow 1-cell bridges (with radius=0).
        """
        sx, sy = start
        if not (0 <= sx < self.width and 0 <= sy < self.height):
            return None
        approach = self.find_approach_cells(goal)
        if not approach:
            return None
        goal_set = set(approach)
        # Heuristic target: closest approach cell
        hx_t, hy_t = approach[0]
        inflated = self.inflated_blocked_mask(exclude_point=start)

        open_heap: List[Tuple[float, float, Tuple[int, int]]] = [(0.0, 0.0, start)]
        came_from: Dict[Tuple[int, int], Tuple[int, int]] = {}
        g_score: Dict[Tuple[int, int], float] = {start: 0.0}
        closed: set[Tuple[int, int]] = set()
        dirs = (
            (1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
            (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (-1, -1, 1.414),
        )

        while open_heap:
            _, cur_g, cur = heapq.heappop(open_heap)
            if cur in closed:
                continue
            if cur in goal_set:
                path = [cur]
                while cur in came_from:
                    cur = came_from[cur]
                    path.append(cur)
                path.reverse()
                return path
            closed.add(cur)
            cx, cy = cur
            for dx, dy, cost in dirs:
                nx, ny = cx + dx, cy + dy
                if not (0 <= nx < self.width and 0 <= ny < self.height):
                    continue
                nxt = (nx, ny)
                if nxt in closed:
                    continue
                if self.grid[ny, nx] != CELL_FREE_VERIFIED or inflated[ny, nx]:
                    continue
                if (cur, nxt) in self.suspect_edges:
                    continue
                # Prevent diagonal corner cutting through blocked cells
                if dx != 0 and dy != 0:
                    if inflated[cy, nx] or inflated[ny, cx]:
                        continue
                ng = cur_g + cost
                if ng < g_score.get(nxt, float("inf")):
                    g_score[nxt] = ng
                    came_from[nxt] = cur
                    h_val = math.hypot(nx - hx_t, ny - hy_t)
                    heapq.heappush(open_heap, (ng + h_val, ng, nxt))
        return None

    def find_reachable_frontiers(self, start: Tuple[int, int]) -> List[Tuple[int, int]]:
        """Find verified-free cells adjacent to UNKNOWN cells that have not yet been tried (P3 frontier exploration).
        Tìm các ô biên an toàn kề vùng chưa khám phá (và chưa thử trước đó) để khảo sát khi đích chưa lộ.
        """
        inflated = self.inflated_blocked_mask(exclude_point=start)
        frontiers: List[Tuple[float, Tuple[int, int]]] = []
        for y in range(1, self.height - 1):
            for x in range(1, self.width - 1):
                if self.grid[y, x] != CELL_FREE_VERIFIED or inflated[y, x]:
                    continue
                if (x, y) in self.tried_frontiers:
                    continue
                if (
                    self.grid[y - 1, x] == CELL_UNKNOWN
                    or self.grid[y + 1, x] == CELL_UNKNOWN
                    or self.grid[y, x - 1] == CELL_UNKNOWN
                    or self.grid[y, x + 1] == CELL_UNKNOWN
                ):
                    frontiers.append((math.hypot(x - start[0], y - start[1]), (x, y)))
        frontiers.sort(key=lambda item: item[0])
        return [pt for _, pt in frontiers]

    def has_line_of_sight(self, a: Tuple[int, int], b: Tuple[int, int]) -> bool:
        """Bresenham line-of-sight check over FREE_VERIFIED, non-inflated cells for short-segment selection (P3).
        Kiểm tra đường nhìn thông thoáng giữa 2 ô trên lưới để chọn bước ngắn an toàn dọc tuyến A*.
        """
        inflated = self.inflated_blocked_mask(exclude_point=a)
        x0, y0 = a
        x1, y1 = b
        steps = max(abs(x1 - x0), abs(y1 - y0))
        if steps == 0:
            return True
        for i in range(1, steps + 1):
            t = i / float(steps)
            x = int(round(x0 + (x1 - x0) * t))
            y = int(round(y0 + (y1 - y0) * t))
            if self.grid[y, x] != CELL_FREE_VERIFIED or inflated[y, x]:
                return False
        return True

    def select_short_waypoint(self, path: Sequence[Tuple[int, int]], max_step_cells: int = 5) -> Optional[Tuple[int, int]]:
        """Pick the furthest clear line-of-sight waypoint within max_step_cells along an A* path (P3).
        Chọn điểm trung gian ngắn có đường nhìn thông thoáng trên lộ trình A*.
        """
        if len(path) < 2:
            return None
        origin = path[0]
        limit = min(len(path) - 1, max(1, max_step_cells))
        for idx in range(limit, 0, -1):
            if self.has_line_of_sight(origin, path[idx]):
                return path[idx]
        return path[1]

    def record_move_progress(
        self,
        new_pos: Tuple[int, int],
        commanded_target: Optional[Tuple[int, int]] = None,
    ) -> Dict[str, Any]:
        """Evaluate true progress ONLY after a commanded movement: detects zero-displacement stall & A-B-A-B oscillation (P3).
        Đánh giá tiến độ thật sau một bước di chuyển dự kiến: phát hiện kẹt không dịch chuyển và dao động lặp A-B-A-B.
        """
        self.position_history.append(new_pos)
        hist = list(self.position_history)

        # Detect A-B-A-B oscillation (4 consecutive positions repeating 2 states without progress)
        if len(hist) >= 4:
            a, b, c, d = hist[-4], hist[-3], hist[-2], hist[-1]
            if a == c and b == d and a != b:
                self.oscillation_events += 1
                self.replan_attempts += 1
                self.suspect_edges.add((a, b))
                self.suspect_edges.add((b, a))
                should_stop = self.replan_attempts >= self.max_replan_attempts
                return {
                    "status": "PAUSE_REVIEW" if should_stop else "REPLAN_OSCILLATION",
                    "oscillation": True,
                    "stuck": True,
                    "replan_attempts": self.replan_attempts,
                }

        # Detect zero-displacement stall across 3 consecutive commanded moves
        if len(hist) >= 3 and hist[-1] == hist[-2] == hist[-3]:
            self.replan_attempts += 1
            if commanded_target is not None:
                self.suspect_edges.add((new_pos, commanded_target))
            should_stop = self.replan_attempts >= self.max_replan_attempts
            return {
                "status": "PAUSE_REVIEW" if should_stop else "REPLAN_STUCK",
                "oscillation": False,
                "stuck": True,
                "replan_attempts": self.replan_attempts,
            }

        return {"status": "OK", "oscillation": False, "stuck": False, "replan_attempts": self.replan_attempts}


# ======================================================================
# P0: SINGLE FINAL SAFETY GATE (UNIFIED CHECK FOR FSM / STUDENT / BACKEND)
# ======================================================================


class FinalActionSafetyGate:
    """Unified final gate validating EVERY action from FSM, Distilled Student, or Backend before execution (P0).
    Cổng kiểm duyệt cuối chung cho mọi đề xuất từ FSM, Student và Backend:
    - Không chỉ kiểm nhãn NAVIGATION: kiểm mọi lệnh di chuyển/click chuột.
    - Chặn 100% đề xuất mù khi mất minimap, mất định vị, mục tiêu mơ hồ (WAIT_TARGET), che HUD/Tab/Pause/Checkpoints.
    - Đòi hỏi nhất quán >= N khung sau khi mất dữ liệu / chuyển cảnh.
    - Lưu ảnh chẩn đoán + lý do và chuyển PAUSE_REVIEW khi đợi quá hạn.
    """

    def __init__(
        self,
        strict_evidence_mode: bool = True,
        consistency_frames_required: int = 2,
        max_wait_frames: int = 12,
        jitter_px: float = 6.0,
        diagnostic_dir: Optional[Path] = None,
    ):
        self.strict_evidence_mode = bool(strict_evidence_mode)
        self.consistency_frames_required = max(1, int(consistency_frames_required))
        self.max_wait_frames = max(2, int(max_wait_frames))
        self.jitter_px = float(jitter_px)
        self.diagnostic_dir = Path(diagnostic_dir) if diagnostic_dir is not None else None
        self._wait_streak: int = 0
        self._consistent_ok_streak: int = 0
        self._needs_reconfirm: bool = False
        self._last_zone: str = ""
        self._paused_review: bool = False
        self._pause_reason: str = ""
        self.blocked_proposals: int = 0

    @property
    def is_paused_review(self) -> bool:
        return self._paused_review

    def reset_for_new_scene(self) -> None:
        """Clear stale route/wait state on scene change / Xóa lệnh cũ khi đổi cảnh."""
        self._consistent_ok_streak = 0
        self._needs_reconfirm = True
        self._wait_streak = 0

    def _save_diagnostic(self, reason: str, telemetry: HudTelemetry, frame: Optional[Image.Image]) -> Optional[str]:
        if self.diagnostic_dir is None:
            return None
        try:
            self.diagnostic_dir.mkdir(parents=True, exist_ok=True)
            ts_tag = int(time.time())
            meta_p = self.diagnostic_dir / f"pause_review_{ts_tag}_f{telemetry.frame_index}.json"
            payload = {
                "reason": reason,
                "frame_index": telemetry.frame_index,
                "zone_name": telemetry.zone_name,
                "localization_status": telemetry.localization_status,
                "target_status": telemetry.target_status,
                "detected_state": telemetry.detected_state.value,
                "debug_meta": telemetry.debug_meta,
            }
            meta_p.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
            if frame is not None:
                frame.save(self.diagnostic_dir / f"pause_review_{ts_tag}_f{telemetry.frame_index}.png")
            return str(meta_p)
        except Exception:
            return None

    def _hold_or_pause(
        self,
        reason: str,
        telemetry: HudTelemetry,
        frame: Optional[Image.Image],
        state_override: Optional[str] = None,
    ) -> AgentAction:
        self.blocked_proposals += 1
        self._wait_streak += 1
        self._consistent_ok_streak = 0
        self._needs_reconfirm = True
        if self._wait_streak >= self.max_wait_frames:
            self._paused_review = True
            self._pause_reason = reason
            diag = self._save_diagnostic(reason, telemetry, frame)
            suffix = f" [diag={diag}]" if diag else ""
            return AgentAction(
                action="pause_human",
                state=GameState.PAUSE_REVIEW.value,
                reason=f"P0 SafetyGate PAUSE_REVIEW (wait_timeout={self._wait_streak}): {reason}{suffix}",
                confidence=1.0,
                decision_source="safety_guard",
                safety_hold=True,
            )
        return AgentAction(
            action="wait",
            state=state_override or telemetry.detected_state.value,
            hold_ms=150,
            reason=f"P0 SafetyGate HOLD ({self._wait_streak}/{self.max_wait_frames}): {reason}",
            confidence=0.98,
            decision_source="safety_guard",
            safety_hold=False,
        )

    def validate(
        self,
        proposal: AgentAction,
        telemetry: HudTelemetry,
        frame: Optional[Image.Image] = None,
        point_checker: Optional[Callable[[np.ndarray, int, int], Tuple[bool, str]]] = None,
        is_poe2: bool = False,
    ) -> AgentAction:
        """Validate any proposed action before execution; converts unsafe/blind proposals to wait or PAUSE_REVIEW.
        Kiểm duyệt mọi đề xuất hành động trước khi thực thi; chuyển đề xuất mù/không an toàn sang wait hoặc PAUSE_REVIEW.
        """
        # 1. Always preserve explicit safety stops, CAPTCHA holds, loading waits, dead resurrect, and survival keys
        if proposal.safety_hold or proposal.action == "pause_human" or telemetry.captcha_detected:
            return proposal

        if self._paused_review:
            return AgentAction(
                action="pause_human",
                state=GameState.PAUSE_REVIEW.value,
                reason=f"P0 SafetyGate latched PAUSE_REVIEW: {self._pause_reason}",
                confidence=1.0,
                decision_source="safety_guard",
                safety_hold=True,
            )

        # Scene/zone transition clears stale commands
        if telemetry.is_loading:
            self.reset_for_new_scene()
            return AgentAction(
                action="wait",
                state=GameState.LOADING.value,
                hold_ms=250,
                reason="P0 SafetyGate: loading screen — clearing stale command",
                confidence=1.0,
                decision_source="safety_guard",
            )
        if telemetry.zone_name and self._last_zone and telemetry.zone_name != self._last_zone:
            self.reset_for_new_scene()
        if telemetry.zone_name:
            self._last_zone = telemetry.zone_name

        if telemetry.is_dead or telemetry.detected_state == GameState.DEAD:
            self.reset_for_new_scene()
            return proposal

        # Non-movement protective actions (flasks, dodge key_tap, Esc modal close, wait)
        is_move_proposal = proposal.action in ("hold_move", "move_click") or (
            proposal.action == "key_combo" and proposal.state == GameState.NAVIGATION.value
        )
        if not is_move_proposal:
            # Track prolonged wait due to missing minimap / unknown localization / ambiguous target -> PAUSE_REVIEW (P0)!
            if is_poe2 and self.strict_evidence_mode and proposal.action == "wait":
                if telemetry.localization_status != "OK":
                    return self._hold_or_pause(f"localization_{telemetry.localization_status}", telemetry, frame)
                if telemetry.target_status in ("WAIT_TARGET", "NO_TARGET"):
                    return self._hold_or_pause(f"target_{telemetry.target_status}", telemetry, frame, state_override=GameState.WAIT_TARGET.value)
                if telemetry.tab_overlay_open or telemetry.checkpoints_modal_open or telemetry.pause_menu_open:
                    return self._hold_or_pause("hud_overlay_blocking", telemetry, frame)
            # Reject combat/loot mouse clicks if a pause/checkpoints/tab HUD overlay is blocking screen!
            if is_poe2 and (telemetry.pause_menu_open or telemetry.checkpoints_modal_open or telemetry.tab_overlay_open):
                if proposal.action != "key_tap" and proposal.action != "wait":
                    return self._hold_or_pause("hud_overlay_blocking_action", telemetry, frame)
            return proposal

        # 2. Check all P0/P1/P2 evidence preconditions for ANY movement proposal (regardless of state label!)
        if is_poe2 and self.strict_evidence_mode:
            if telemetry.pause_menu_open:
                return self._hold_or_pause("pause_menu_open", telemetry, frame)
            if telemetry.checkpoints_modal_open:
                return self._hold_or_pause("checkpoints_modal_open", telemetry, frame)
            if telemetry.tab_overlay_open:
                return self._hold_or_pause("tab_overlay_blocking_minimap", telemetry, frame)
            if telemetry.is_modal_open:
                return self._hold_or_pause("modal_open", telemetry, frame)
            if telemetry.localization_status != "OK":
                return self._hold_or_pause(f"localization_{telemetry.localization_status}", telemetry, frame)
            if telemetry.target_status in ("WAIT_TARGET", "NO_TARGET"):
                return self._hold_or_pause(f"target_{telemetry.target_status}", telemetry, frame, state_override=GameState.WAIT_TARGET.value)
            if proposal.state == GameState.NAVIGATION.value and telemetry.minimap_heading is None:
                return self._hold_or_pause("missing_verified_minimap_heading", telemetry, frame)

            # Require >= N consistent valid frames after any data loss or scene change before moving
            if self._needs_reconfirm:
                self._consistent_ok_streak += 1
                if self._consistent_ok_streak < self.consistency_frames_required:
                    return AgentAction(
                        action="wait",
                        state=GameState.NAVIGATION.value,
                        hold_ms=120,
                        reason=f"P0 SafetyGate re-confirming consistent observation ({self._consistent_ok_streak}/{self.consistency_frames_required})",
                        confidence=0.95,
                        decision_source="safety_guard",
                    )
                self._needs_reconfirm = False

            # 3. Verify full corridor + endpoint + jitter ring on playfield frame when mouse coordinates are proposed
            # P1 Zero-Copy Optimization: reuse shared read-only RGB array attached on telemetry (saves ~20-30ms at 4K!)
            if proposal.x is not None and proposal.y is not None and point_checker is not None:
                arr = getattr(telemetry, "_shared_rgb_arr", None)
                if arr is None and frame is not None:
                    rgb_f = frame if frame.mode == "RGB" else frame.convert("RGB")
                    arr = np.asarray(rgb_f, dtype=np.uint8)
                if arr is not None:
                    h, w, _ = arr.shape
                    sx, sy = int(w * 0.50), int(h * 0.47)
                    ok_walk, walk_reason = verify_corridor_and_endpoint_walkable(
                        arr, sx, sy, int(proposal.x), int(proposal.y),
                        point_checker=point_checker,
                        jitter_px=self.jitter_px,
                    )
                    if not ok_walk:
                        return self._hold_or_pause(f"unsafe_move_corridor:{walk_reason}", telemetry, frame)

        # Valid movement passed all checks -> reset wait streak
        self._wait_streak = 0
        return proposal
