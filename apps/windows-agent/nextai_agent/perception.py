"""
Tier-1 Fast Reflex Computer Vision Engine (<15ms on CPU, zero CUDA required).
Động cơ Thị giác Máy tính Phản xạ Nhanh Tầng 1 (<15ms trên CPU, không cần GPU CUDA).

Extracts real-time HUD & Playfield telemetry calibrated on Diablo IV / ARPG gameplay:
- Health & Resource orb liquid fill percentages (row-wise vertical fill inside circular mask)
- Skill slots 1-4 cooldown readiness
- Enemy & Boss red healthbar clusters with screen-space (x, y) aim points
- Ground loot highlight clusters (legendary orange, rare gold, cinder/gem bright labels)
- Minimap yellow/gold objective path vector (dx, dy)
- Motion delta for anti-stuck detection & screen state classification (COMBAT/LOOT/NAVIGATION/LOADING/BLACKSMITH)
"""

from __future__ import annotations

import math
import time
from typing import List, Optional, Tuple

import numpy as np
from PIL import Image

from .models import DetectedTarget, GameProfile, GameState, HudTelemetry, ROIBox


class Tier1VisionPerception:
    """Pure NumPy/Pillow real-time game frame analyzer for CPU hosts.
    Bộ phân tích khung hình game thời gian thực bằng NumPy/Pillow tối ưu cho máy CPU.
    """

    def __init__(self, profile: GameProfile):
        self.profile = profile
        self._prev_thumb: Optional[np.ndarray] = None
        self._prev_combat_small: Optional[np.ndarray] = None
        self._prev_hp_pct: Optional[float] = None
        self._low_motion_streak = 0
        self._last_corridor_heading: Optional[Tuple[float, float]] = None

    def reset_temporal_state(self) -> None:
        """Reset inter-frame motion tracking / Đặt lại bộ nhớ chuyển động giữa các khung hình."""
        self._prev_thumb = None
        self._prev_combat_small = None
        self._prev_hp_pct = None
        self._low_motion_streak = 0
        self._last_corridor_heading = None

    def analyze(self, frame: Image.Image, frame_index: int = 0) -> HudTelemetry:
        """Analyze one RGB game viewport frame and return structured HudTelemetry.
        Phân tích một khung hình RGB của cửa sổ game và trả về cấu trúc HudTelemetry.
        """
        t0 = time.perf_counter()
        rgb = frame if frame.mode == "RGB" else frame.convert("RGB")
        arr = np.asarray(rgb, dtype=np.uint8)
        h, w, _ = arr.shape

        if self.profile.genre == "WEB_NEWS_READER":
            return self._analyze_web_news_page(rgb, arr, frame_index, t0)

        # 1. Global luminance & inter-frame motion delta (loading / anti-stuck)
        # Độ sáng tổng thể và độ lệch chuyển động giữa 2 khung hình (tải cảnh / chống kẹt)
        thumb = np.asarray(rgb.resize((160, 90), Image.Resampling.BILINEAR), dtype=np.float32)
        mean_luma = float(thumb.mean())
        motion_delta = float(np.mean(np.abs(thumb - self._prev_thumb))) if self._prev_thumb is not None else 5.0
        self._prev_thumb = thumb

        loading_max = self.profile.thresholds.get("loading_luma_max", 12.0)
        is_loading = mean_luma <= loading_max

        stuck_thresh = self.profile.thresholds.get("stuck_motion_delta", 1.6)
        stuck_limit = int(self.profile.thresholds.get("stuck_frames_limit", 8.0))
        if not is_loading and motion_delta < stuck_thresh:
            self._low_motion_streak += 1
        else:
            self._low_motion_streak = 0
        is_stuck = self._low_motion_streak >= stuck_limit

        # 2. Health Orb, Resource Orb & PoE 2 Life Flask bottle fill %
        # Đo mức bình máu (đỏ), bình tài nguyên và lượng nước đỏ trong chai Life Flask '1' (PoE 2)
        hp_pct = self._measure_orb_fill(arr, self.profile.hp_orb_roi, color="red")
        resource_pct = self._measure_orb_fill(arr, self.profile.resource_orb_roi, color=self.profile.resource_color)
        life_flask_pct = self._measure_poe2_life_flask(arr) if self.profile.genre == "POE2_ARPG" else 100.0
        is_dead = self._detect_poe2_death_screen(arr, hp_pct) if self.profile.genre == "POE2_ARPG" else False
        hp_delta = round(hp_pct - self._prev_hp_pct, 1) if self._prev_hp_pct is not None else 0.0
        self._prev_hp_pct = hp_pct

        # 2b. Fast <4ms 8-sector incoming threat / hit-effect / ground-crawler directional detector (TASK-054)
        # Cảm biến hướng lực đánh tới / hiệu ứng đòn đánh / quái nhỏ sát mặt đất siêu nhanh (<4ms CPU)
        incoming_threat = (
            self.detect_incoming_threat_direction(rgb, w, h)
            if (self.profile.genre == "POE2_ARPG" and not is_loading and not is_dead)
            else None
        )

        # 3. Skill Slots 1-4 cooldown readiness
        # Kiểm tra độ sẵn sàng của các ô kỹ năng 1-4
        ready_skills = self._detect_ready_skills(arr)

        # 4. Modal / Blacksmith / Inventory UI detection (dark framed side panels with dimmed center)
        # Nhận diện màn hình cửa hàng thợ rèn / túi đồ (hai bảng khung tối cân xứng trái-phải)
        is_modal_open, modal_state = (False, GameState.DEAD) if is_dead else self._detect_town_modal(arr, hp_pct)

        # 5. Enemy healthbars (boss top bar + playfield red health bars)
        # Quét thanh máu đỏ của boss và quái vật trên chiến trường
        enemies: List[DetectedTarget] = []
        if not is_loading and not is_modal_open and not is_dead:
            enemies = self._detect_enemies(arr)

        # 6. Ground loot label highlights (only when not loading/modal)
        # Quét nhãn vật phẩm rơi trên mặt đất
        loot_items: List[DetectedTarget] = []
        if not is_loading and not is_modal_open and not is_dead:
            loot_items = self._detect_loot_labels(arr)

        # 7. Minimap navigation heading vector (PoE 2 LiDAR wall/river raycaster or Diablo IV golden GPS)
        # Tính vector hướng đi an toàn (LiDAR tránh tường/bụi/sông cho PoE 2 hoặc vệt GPS vàng cho Diablo IV)
        if is_loading or is_modal_open or is_dead:
            minimap_heading = None
        elif self.profile.genre == "POE2_ARPG":
            minimap_heading = self._compute_poe2_minimap_corridor(arr) or self._compute_minimap_heading(arr)
        else:
            minimap_heading = self._compute_minimap_heading(arr)

        # 8. Classify high-level GameState
        # Phân loại trạng thái FSM hiện tại của game
        if is_loading:
            state = GameState.LOADING
        elif is_dead:
            state = GameState.DEAD
        elif is_modal_open:
            state = modal_state
        elif enemies:
            state = GameState.COMBAT
        elif loot_items:
            state = GameState.LOOT
        else:
            state = GameState.NAVIGATION

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return HudTelemetry(
            frame_index=frame_index,
            screen_width=w,
            screen_height=h,
            hp_pct=hp_pct,
            resource_pct=resource_pct,
            ready_skills=ready_skills,
            enemies=enemies,
            loot_items=loot_items,
            minimap_heading=minimap_heading,
            motion_delta=motion_delta,
            mean_luma=mean_luma,
            is_stuck=is_stuck,
            is_loading=is_loading,
            is_modal_open=is_modal_open,
            detected_state=state,
            perception_ms=round(elapsed_ms, 2),
            life_flask_pct=life_flask_pct,
            is_dead=is_dead,
            hp_delta=hp_delta,
            incoming_threat=incoming_threat,
        )

    @staticmethod
    def _crop_arr(arr: np.ndarray, roi: ROIBox) -> Tuple[np.ndarray, int, int]:
        h, w, _ = arr.shape
        x1, y1, x2, y2 = roi.to_pixels(w, h)
        return arr[y1:y2, x1:x2], x1, y1

    def _measure_orb_fill(self, arr: np.ndarray, roi: ROIBox, color: str = "red") -> float:
        """Estimate vertical liquid fill percentage inside a circular orb ROI [0..100].
        Ước lượng phần trăm đầy của bình tròn theo chiều cao chất lỏng trong mặt nạ tròn.
        """
        patch, _, _ = self._crop_arr(arr, roi)
        ph, pw, _ = patch.shape
        if ph < 8 or pw < 8:
            return 100.0

        # Circular mask to exclude dark corner borders / Mặt nạ hình tròn loại bỏ viền góc
        yy, xx = np.ogrid[:ph, :pw]
        cy, cx = (ph - 1) / 2.0, (pw - 1) / 2.0
        r = min(ph, pw) * 0.44
        circle = ((xx - cx) ** 2 + (yy - cy) ** 2) <= (r * r)

        r_ch = patch[:, :, 0].astype(np.int16)
        g_ch = patch[:, :, 1].astype(np.int16)
        b_ch = patch[:, :, 2].astype(np.int16)

        if color == "red":
            mask = circle & ((r_ch - np.maximum(g_ch, b_ch)) > 38) & (r_ch > 70)
        elif color == "green":
            # Diablo IV Druid Spirit orb is emerald/sage green with luminous top shimmer
            mask = circle & ((g_ch - r_ch) > 7) & (g_ch > 42)
        elif color == "blue":
            mask = circle & ((b_ch - np.maximum(r_ch, g_ch)) > 25) & (b_ch > 65)
        elif color == "yellow":
            mask = circle & (r_ch > 130) & (g_ch > 110) & ((r_ch - b_ch) > 45)
        else:  # purple / generic bright liquid
            mask = circle & (r_ch > 75) & (b_ch > 85) & ((np.minimum(r_ch, b_ch) - g_ch) > 15)

        circle_rows = circle.sum(axis=1)
        valid_rows = circle_rows > 0
        if not np.any(valid_rows):
            return 100.0
        row_ratios = np.zeros(ph, dtype=np.float32)
        row_ratios[valid_rows] = mask.sum(axis=1)[valid_rows] / circle_rows[valid_rows]
        filled_rows = int(np.sum(row_ratios[valid_rows] >= 0.22))
        total_rows = int(np.sum(valid_rows))
        pct = 100.0 * filled_rows / max(1, total_rows)
        return round(max(0.0, min(100.0, pct)), 1)

    def _detect_ready_skills(self, arr: np.ndarray) -> List[str]:
        """Detect which hotbar skill slots (1-4) appear bright/colorful (off cooldown).
        Nhận diện các ô kỹ năng (1-4) sáng màu và đã hồi chiêu xong.
        """
        min_luma = self.profile.thresholds.get("skill_ready_min_luma", 58.0)
        ready: List[str] = []
        for slot_key, roi in self.profile.skill_slots.items():
            patch, _, _ = self._crop_arr(arr, roi)
            if patch.size == 0:
                continue
            luma = float(patch.mean())
            sat = float(np.mean(patch.max(axis=2).astype(np.int16) - patch.min(axis=2).astype(np.int16)))
            if luma >= min_luma and sat >= 22.0:
                ready.append(slot_key)
        return ready

    def _detect_town_modal(self, arr: np.ndarray, hp_pct: float) -> Tuple[bool, GameState]:
        """Detect full-height UI panels (Blacksmith / Inventory / Fullscreen Map) obscuring the game HUD.
        Nhận diện giao diện bảng (Thợ rèn / Túi đồ / Bản đồ toàn màn hình) che khuất bình máu HUD.
        """
        h, w, _ = arr.shape
        left_panel = arr[int(h * 0.15):int(h * 0.78), int(w * 0.03):int(w * 0.26)]
        right_panel = arr[int(h * 0.15):int(h * 0.78), int(w * 0.65):int(w * 0.96)]
        left_dark = float(np.mean(left_panel.mean(axis=2) < 42.0))
        right_dark = float(np.mean(right_panel.mean(axis=2) < 42.0))

        # 1. Blacksmith / Vendor modal: BOTH left & right dark side panels covering bottom-left HP orb
        if hp_pct < 12.0 and left_dark > 0.58 and right_dark > 0.62:
            return True, GameState.BLACKSMITH

        # PoE 2 dark zones (Riverbank/Dungeons) naturally have dark top/bottom edges even in live combat;
        # Low HP (e.g. 32/70) MUST NEVER false-trigger INVENTORY modal and spam Esc while being attacked! (TASK-054 hotfix)
        if self.profile.genre == "POE2_ARPG":
            return False, GameState.NAVIGATION

        # 2. Fullscreen World Map / Season / Collections overlay (Diablo IV): solid dark top & bottom nav ribbons
        top_nav_bar = arr[0:int(h * 0.065), int(w * 0.05):int(w * 0.95)]
        bottom_bar = arr[int(h * 0.93):, int(w * 0.15):int(w * 0.85)]
        top_dark = float(np.mean(top_nav_bar.mean(axis=2) < 42.0))
        bottom_dark = float(np.mean(bottom_bar.mean(axis=2) < 42.0))
        if hp_pct < 36.0 and top_dark > 0.65 and bottom_dark > 0.62:
            return True, GameState.INVENTORY

        # 3. Single right-side Character/Inventory panel
        if hp_pct < 12.0 and right_dark > 0.62:
            return True, GameState.INVENTORY
        return False, GameState.NAVIGATION

    def _detect_enemies(self, arr: np.ndarray) -> List[DetectedTarget]:
        """Detect crimson enemy healthbars in playfield + top-center boss/target bar.
        Quét thanh máu đỏ của quái vật trên bản đồ và thanh máu mục tiêu ở giữa trên màn hình.
        """
        h, w, _ = arr.shape
        cx, cy = w * 0.5, h * 0.48
        targets: List[DetectedTarget] = []

        # A. Check top-center active target / boss healthbar
        boss_patch, bx0, by0 = self._crop_arr(arr, self.profile.boss_bar_roi)
        if boss_patch.size > 0:
            br = boss_patch[:, :, 0].astype(np.int16)
            bg = boss_patch[:, :, 1].astype(np.int16)
            bb = boss_patch[:, :, 2].astype(np.int16)
            bmask = ((br - np.maximum(bg, bb)) > 48) & (br > 95)
            # Healthbars are compact horizontal strips (row peak >= 18px)
            row_counts = bmask.sum(axis=1)
            has_boss_bar = bool(row_counts.size > 0 and int(row_counts.max()) >= 18)
        else:
            has_boss_bar = False

        # B. Scan playfield for crimson horizontal enemy healthbar clusters on a fast grid
        pf, px0, py0 = self._crop_arr(arr, self.profile.playfield_roi)
        pf_h, pf_w, _ = pf.shape
        if pf_h > 20 and pf_w > 20:
            pr = pf[:, :, 0].astype(np.int16)
            pg = pf[:, :, 1].astype(np.int16)
            pb = pf[:, :, 2].astype(np.int16)
            if self.profile.genre == "POE2_ARPG":
                # Strict deep-crimson mask rejects orange-yellow bridge torches, campfires & fire reflections (TASK-053/054)
                red_mask = ((pr - np.maximum(pg, pb)) > 65) & (pr > 105) & (pg < 52) & (pb < 52)
            else:
                red_mask = ((pr - np.maximum(pg, pb)) > 58) & (pr > 110) & (pg < 85) & (pb < 85)

            # Downsample into a coarse 16x10 cell grid and require true horizontal healthbar geometry
            # Chia lưới 16x10 và kiểm tra hình học thanh máu phẳng ngang (loại bỏ ngọn đuốc lửa, biểu tượng HUD)
            gy_cells, gx_cells = 10, 16
            cell_h = max(1, pf_h // gy_cells)
            cell_w = max(1, pf_w // gx_cells)
            min_row_px = max(8, int(w * 0.006))
            max_bar_h = max(9, int(h * 0.012)) if self.profile.genre == "POE2_ARPG" else cell_h
            for gy in range(gy_cells):
                for gx in range(gx_cells):
                    sub = red_mask[gy * cell_h:(gy + 1) * cell_h, gx * cell_w:(gx + 1) * cell_w]
                    cnt = int(sub.sum())
                    if cnt >= 14:
                        if self.profile.genre == "POE2_ARPG":
                            # Extract contiguous horizontal crimson bar band around the widest crimson row.
                            # This detects thin overhead bars even when red monster spines/blood sit underneath in the same cell (TASK-054).
                            # Tách dải thanh máu đỏ ngang liên tục quanh hàng rộng nhất để bắt trúng quái nhỏ gai đỏ sát đất.
                            row_sums = sub.sum(axis=1)
                            peak_ry = int(np.argmax(row_sums))
                            if int(row_sums[peak_ry]) < min_row_px:
                                continue
                            y_lo = peak_ry
                            half_row = max(4, min_row_px // 2)
                            while y_lo > 0 and int(row_sums[y_lo - 1]) >= half_row:
                                y_lo -= 1
                            y_hi = peak_ry
                            while y_hi + 1 < sub.shape[0] and int(row_sums[y_hi + 1]) >= half_row:
                                y_hi += 1
                            bh = y_hi - y_lo + 1
                            band = sub[y_lo:y_hi + 1, :]
                            ys, xs = np.where(band)
                            if xs.size == 0:
                                continue
                            bw = int(xs.max() - xs.min() + 1)
                            band_cnt = int(band.sum())
                            fill_density = band_cnt / max(1.0, float(bw * bh))
                            if bw < max(10, int(w * 0.007)) or bh > max_bar_h or (bw / max(1.0, float(bh))) < 2.6 or fill_density < 0.40:
                                continue
                            raw_x = int(px0 + gx * cell_w + float(xs.mean()))
                            raw_y = int(py0 + gy * cell_h + y_lo + float(ys.mean()))
                            cnt = band_cnt
                        else:
                            ys, xs = np.where(sub)
                            bw = int(xs.max() - xs.min() + 1)
                            bh = int(ys.max() - ys.min() + 1)
                            # Reject square HUD icons, wispy torches, and fat fire splashes
                            if bw < 10 or (bw / max(1.0, float(bh))) < 1.8:
                                continue
                            raw_x = int(px0 + gx * cell_w + float(xs.mean()))
                            raw_y = int(py0 + gy * cell_h + float(ys.mean()))
                        # Exclude top-right Helltide/Event HUD badge zone next to minimap
                        if raw_x > int(w * 0.66) and raw_y < int(h * 0.30):
                            continue
                        # Aim slightly BELOW the overhead healthbar (~26px down) onto the enemy body!
                        # Nhắm thấp hơn thanh máu trên đầu ~26px để trúng thân quái vật
                        tx = raw_x
                        ty = min(h - 30, raw_y + 26)
                        dist = math.hypot(tx - cx, ty - cy)
                        conf = min(0.98, 0.65 + cnt / 110.0)
                        targets.append(
                            DetectedTarget(
                                kind="enemy",
                                x=tx,
                                y=ty,
                                width=bw,
                                height=bh,
                                confidence=round(conf, 2),
                                label="enemy_healthbar",
                                distance_to_center=round(dist, 1),
                            )
                        )

        # Merge nearby detections within 65px and sort nearest to player center
        merged = self._dedup_targets(targets, min_dist_px=65.0)
        if has_boss_bar and not merged:
            # Active target bar at top of screen, aim slightly upper-center toward engaged target
            merged.append(
                DetectedTarget(
                    kind="boss",
                    x=int(w * 0.52),
                    y=int(h * 0.42),
                    width=48,
                    height=16,
                    confidence=0.88,
                    label="active_target_bar",
                    distance_to_center=round(math.hypot(w * 0.02, -h * 0.06), 1),
                )
            )
        merged.sort(key=lambda t: t.distance_to_center)
        return merged[:6]

    def _detect_loot_labels(self, arr: np.ndarray) -> List[DetectedTarget]:
        """Detect bright legendary orange / rare yellow / emerald gem loot labels on the playfield.
        Phát hiện cụm nhãn vật phẩm rơi màu cam (Legendary), vàng (Rare) hoặc xanh ngọc trên sàn đấu.
        """
        h, w, _ = arr.shape
        cx, cy = w * 0.5, h * 0.48
        pf, px0, py0 = self._crop_arr(arr, self.profile.playfield_roi)
        pf_h, pf_w, _ = pf.shape
        if pf_h < 20 or pf_w < 20:
            return []

        r = pf[:, :, 0].astype(np.int16)
        g = pf[:, :, 1].astype(np.int16)
        b = pf[:, :, 2].astype(np.int16)
        # Legendary orange/gold pill highlights (high R, medium-high G, low B)
        loot_mask = (r > 195) & (g > 110) & (g < 210) & (b < 75) & ((r - b) > 130)

        found: List[DetectedTarget] = []
        gy_cells, gx_cells = 10, 14
        ch = max(1, pf_h // gy_cells)
        cw = max(1, pf_w // gx_cells)
        for gy in range(gy_cells):
            for gx in range(gx_cells):
                sub = loot_mask[gy * ch:(gy + 1) * ch, gx * cw:(gx + 1) * cw]
                cnt = int(sub.sum())
                if 16 <= cnt <= 900:
                    ys, xs = np.where(sub)
                    lx = int(px0 + gx * cw + float(xs.mean()))
                    ly = int(py0 + gy * ch + float(ys.mean()))
                    bw = int(xs.max() - xs.min() + 1)
                    bh = int(ys.max() - ys.min() + 1)
                    if self.profile.genre == "POE2_ARPG":
                        # PoE 2 item labels are flat horizontal dark-backed boxes (rejects square burning torches/campfires!)
                        if bw < 22 or (bw / max(1.0, float(bh))) < 1.8:
                            continue
                        box = arr[max(0, ly - bh):min(h, ly + bh), max(0, lx - bw // 2):min(w, lx + bw // 2)]
                        if box.size == 0 or float((box.mean(axis=2) < 34.0).mean()) < 0.22:
                            continue
                    found.append(
                        DetectedTarget(
                            kind="loot",
                            x=lx,
                            y=ly,
                            width=bw,
                            height=bh,
                            confidence=round(min(0.95, 0.60 + cnt / 160.0), 2),
                            label="valuable_loot",
                            distance_to_center=round(math.hypot(lx - cx, ly - cy), 1),
                        )
                    )
        merged = self._dedup_targets(found, min_dist_px=70.0)
        merged.sort(key=lambda t: t.distance_to_center)
        return merged[:4]

    def _compute_minimap_heading(self, arr: np.ndarray) -> Optional[Tuple[float, float]]:
        """Extract normalized movement heading (vx, vy) from golden/yellow quest path pixels in the minimap.
        Trích xuất vector hướng đi chuẩn hóa (vx, vy) từ đường dẫn màu vàng trên minimap.
        """
        mm, _, _ = self._crop_arr(arr, self.profile.minimap_roi)
        mh, mw, _ = mm.shape
        if mh < 16 or mw < 16:
            return None

        r = mm[:, :, 0].astype(np.int16)
        g = mm[:, :, 1].astype(np.int16)
        b = mm[:, :, 2].astype(np.int16)
        # Yellow/gold GPS trail line visible in Diablo IV minimap (high R+G, low B)
        yel = (r > 155) & (g > 135) & (b < 95) & ((r - b) > 70) & ((g - b) > 55)
        ys, xs = np.where(yel)
        if xs.size < 12:
            return None

        dx = float(xs.mean()) - (mw / 2.0)
        dy = float(ys.mean()) - (mh / 2.0)
        mag = math.hypot(dx, dy)
        if mag < 4.0:
            return None
        return (round(dx / mag, 3), round(dy / mag, 3))

    def _measure_poe2_life_flask(self, arr: np.ndarray) -> float:
        """Measure red liquid fill % inside PoE 2 Life Flask (key '1') bottle ROI [0..100].
        Đo phần trăm nước đỏ còn lại trong chai Life Flask phím '1' của Path of Exile 2 (phát hiện chai cạn).
        """
        patch, _, _ = self._crop_arr(arr, ROIBox(0.125, 0.895, 0.148, 0.980))
        ph, pw, _ = patch.shape
        if ph < 6 or pw < 4:
            return 100.0
        r = patch[:, :, 0].astype(np.int16)
        g = patch[:, :, 1].astype(np.int16)
        b = patch[:, :, 2].astype(np.int16)
        red_liquid = ((r - np.maximum(g, b)) > 40) & (r > 80)
        # If bottle ROI is completely uniform dark (e.g., synthetic unit test frame without flask graphic), assume full
        if float(patch.std()) < 4.0:
            return 100.0
        filled_rows = int(np.sum(red_liquid.mean(axis=1) >= 0.16))
        pct = 100.0 * filled_rows / max(1, ph)
        return round(max(0.0, min(100.0, pct)), 1)

    @staticmethod
    def _detect_poe2_death_screen(arr: np.ndarray, hp_pct: float) -> bool:
        """Detect PoE 2 'YOU HAVE DIED' crimson banner when Life Globe is empty.
        Nhận diện màn hình tử vong 'YOU HAVE DIED' của Path of Exile 2 để tự hồi sinh tại Checkpoint.
        """
        if hp_pct > 8.0:
            return False
        h, w, _ = arr.shape
        banner = arr[int(h * 0.62):int(h * 0.72), int(w * 0.38):int(w * 0.62)]
        if banner.size == 0:
            return False
        r = banner[:, :, 0].astype(np.int16)
        g = banner[:, :, 1].astype(np.int16)
        b = banner[:, :, 2].astype(np.int16)
        crimson = ((r - np.maximum(g, b)) > 45) & (r > 95)
        return float(crimson.mean()) > 0.03

    @staticmethod
    def detect_poe2_tab_overlay_open(arr: np.ndarray) -> bool:
        """Detect when PoE 2 full-screen Tab map overlay has replaced the top-right Corner Minimap with the gold Zone Info box.
        Nhận diện khi bản đồ phủ Tab đang bật (góc phải-trên hiện bảng chữ vàng thông tin khu vực thay vì Minimap góc).
        Calibrated on live 4K seg01_final.png thin gold League/Area header font (TASK-052).
        """
        h, w, _ = arr.shape
        patch = arr[int(h * 0.02):int(h * 0.185), int(w * 0.84):int(w * 0.995)]
        if patch.size == 0:
            return False
        r = patch[:, :, 0].astype(np.int16)
        g = patch[:, :, 1].astype(np.int16)
        b = patch[:, :, 2].astype(np.int16)
        gold_text = (r > 110) & (g > 70) & (b < 72) & ((r - b) > 48)
        rows_with_gold = int(np.sum(gold_text.sum(axis=1) >= max(3, int(patch.shape[1] * 0.015))))
        return rows_with_gold >= max(8, int(patch.shape[0] * 0.07))

    @staticmethod
    def is_playfield_point_walkable(arr: np.ndarray, x: int, y: int) -> Tuple[bool, str]:
        """Verify a projected playfield click point is walkable ground (not foaming river water or pitch-black cliff/bush).
        Kiểm tra điểm click dự kiến trên màn hình game có phải nền đất đi được không (loại bỏ sông bọt trắng và bụi rậm/tường tối đen).
        """
        h, w, _ = arr.shape
        rad = max(12, int(min(w, h) * 0.015))
        x1, x2 = max(0, x - rad), min(w, x + rad)
        y1, y2 = max(0, y - rad), min(h, y + rad)
        patch = arr[y1:y2, x1:x2]
        if patch.size == 0:
            return False, "out_of_bounds"
        pf = patch.astype(np.float32)
        mean_r = float(pf[:, :, 0].mean())
        mean_g = float(pf[:, :, 1].mean())
        mean_b = float(pf[:, :, 2].mean())
        mean_luma = (mean_r + mean_g + mean_b) / 3.0

        # Reject pitch-black cliffs, tree canopies & dense thickets / Loại bỏ vách đá & bụi rậm tối đen
        if mean_luma < 18.0:
            return False, "dark_bush_or_cliff"
        # Reject foaming blue-white river rapids / Loại bỏ mặt sông bọt trắng xanh không thể đi qua
        water_px = (pf[:, :, 2] > 118.0) & ((pf[:, :, 2] - pf[:, :, 0]) > 12.0)
        if float(water_px.mean()) > 0.38 or (mean_luma > 138.0 and mean_b > mean_r + 6.0):
            return False, "river_water"
        return True, "walkable_ground"

    def _compute_poe2_minimap_corridor(
        self,
        arr: np.ndarray,
        preferred_heading: Optional[Tuple[float, float]] = None,
    ) -> Optional[Tuple[float, float]]:
        """24-Ray Minimap LiDAR over PoE 2 lavender-slate wall contours & cyan water edges + playfield walkability check.
        Quét LiDAR 24 tia trên minimap PoE 2 (viền tường tím-xám & mép sông xanh cyan) kết hợp kiểm tra nền đất đi được
        để chọn tâm hành lang rộng nhất và tránh tuyệt đối việc đâm vào bụi rậm, tường đá, bờ sông.
        """
        mm, _, _ = self._crop_arr(arr, self.profile.minimap_roi)
        mh, mw, _ = mm.shape
        if mh < 32 or mw < 32:
            return None

        r = mm[:, :, 0].astype(np.int16)
        g = mm[:, :, 1].astype(np.int16)
        b = mm[:, :, 2].astype(np.int16)

        # 1. Detect PoE 2 wall/rock/bush lavender-slate contour lines & cyan river edges
        wall_lavender = (b >= 45) & ((b - g) >= 3) & ((b - r) >= 2) & (r >= 32) & ((r + g + b) >= 115)
        wall_cyan = (b >= 58) & (g >= 52) & ((b - r) >= 13) & ((g - r) >= 7)
        wall_mask = wall_lavender | wall_cyan
        if int(wall_mask.sum()) < max(40, int(mw * mh * 0.002)):
            return None

        # 2. Locate player orange 'X' marker centroid (fallback: minimap center) & mask out marker radius
        orange = (r > 155) & (g > 70) & (g < 185) & (b < 75) & ((r - b) > 100)
        ys, xs = np.where(orange)
        px = int(xs.mean()) if xs.size >= 6 else mw // 2
        py = int(ys.mean()) if ys.size >= 6 else mh // 2

        yy, xx = np.ogrid[:mh, :mw]
        player_r = max(10, int(min(mw, mh) * 0.055))
        wall_mask[((xx - px) ** 2 + (yy - py) ** 2) <= (player_r ** 2)] = False

        # 2b. Check if a Zone Exit Gateway / Quest Objective (!) or Waypoint icon is visible on the minimap!
        # Quét biểu tượng Cổng chuyển map (cam-đồng / vàng) hoặc Waypoint (xanh sáng) nằm ngoài bán kính dấu X nhân vật.
        # Luôn ưu tiên tuyệt đối vector Mục tiêu trên minimap hơn hướng đi cũ để nhân vật băng qua cầu sang map mới!
        obj_vec = self._detect_minimap_objective_vector(r, g, b, px, py, player_r)
        has_objective = obj_vec is not None
        if obj_vec is not None:
            preferred_heading = (obj_vec[0], obj_vec[1])

        # 3. Cast 24 radial rays (every 15 degrees) to measure obstacle clearance in pixels
        n_rays = 24
        max_dist = max(player_r + 12, int(min(mw, mh) * 0.48))
        raw_clear: List[float] = []
        angles: List[float] = []
        for i in range(n_rays):
            ang = (2.0 * math.pi * i) / n_rays
            angles.append(ang)
            ca, sa = math.cos(ang), math.sin(ang)
            clear = float(max_dist)
            for d in range(player_r + 2, max_dist, 2):
                rx = int(round(px + ca * d))
                ry = int(round(py + sa * d))
                if rx < 2 or rx >= mw - 2 or ry < 2 or ry >= mh - 2:
                    clear = float(d)
                    break
                if wall_mask[ry - 1:ry + 2, rx - 1:rx + 2].any():
                    clear = float(d)
                    break
            raw_clear.append(clear)

        # 4. Score rays by smoothed corridor width + anti-void + strong objective/bridge compass + walkability
        h, w, _ = arr.shape
        cx, cy = w * 0.5, h * 0.47
        # Default frontier progression vector (East/North-East in Act 1 Riverbank/Clearfell) when no objective icon visible
        bias = preferred_heading or (0.85, -0.42)
        b_mag = math.hypot(bias[0], bias[1])
        if b_mag > 1e-4:
            bias = (bias[0] / b_mag, bias[1] / b_mag)
        best_score = -1.0
        best_vec: Optional[Tuple[float, float]] = None

        for i in range(n_rays):
            smooth_c = (
                0.22 * raw_clear[(i - 1) % n_rays]
                + 0.56 * raw_clear[i]
                + 0.22 * raw_clear[(i + 1) % n_rays]
            )
            # Narrow bridges over rivers have tighter side walls; allow tighter clearance when directly aligned with objective!
            min_clear = (player_r + 2) if has_objective else (player_r + 6)
            if smooth_c <= min_clear:
                continue
            # Anti-void check: real mapped corridors have wall contours flanking within +/-45 deg; open void outside map does not
            left_flank = min(raw_clear[(i - 2) % n_rays], raw_clear[(i - 3) % n_rays])
            right_flank = min(raw_clear[(i + 2) % n_rays], raw_clear[(i + 3) % n_rays])
            in_mapped_corridor = (left_flank < max_dist * 0.90) or (right_flank < max_dist * 0.90)
            corridor_mult = 1.0 if in_mapped_corridor else 0.55

            vx, vy = math.cos(angles[i]), math.sin(angles[i])
            # Check both near-bridge plank step (0.16) and mid step (0.22) so narrow wooden bridges over streams are walkable!
            # Kiểm tra cả bước ngắn lên ván cầu (0.16) lẫn bước trung bình (0.22) để không bị suối bên cầu chặn đường.
            tx_mid = max(80, min(w - 80, int(round(cx + vx * w * 0.22))))
            ty_mid = max(80, min(int(h * 0.78), int(round(cy + vy * h * 0.22))))
            walkable, _ = self.is_playfield_point_walkable(arr, tx_mid, ty_mid)
            if not walkable and has_objective:
                tx_near = max(80, min(w - 80, int(round(cx + vx * w * 0.15))))
                ty_near = max(80, min(int(h * 0.78), int(round(cy + vy * h * 0.15))))
                walkable, _ = self.is_playfield_point_walkable(arr, tx_near, ty_near)
            walk_mult = 1.0 if walkable else 0.25
            align = vx * bias[0] + vy * bias[1]
            # Strong objective-lock & anti-backtrack so narrow bridges toward Zone Exit beat wider dead-end clearings (TASK-054)
            backtrack_mult = 0.18 if (has_objective and align < 0.0) else (0.28 if align < -0.35 else 1.0)
            align_weight = 2.15 if has_objective else 0.75
            score = smooth_c * corridor_mult * walk_mult * backtrack_mult * (1.0 + align_weight * max(-0.5, align))
            if score > best_score:
                best_score = score
                best_vec = (round(vx, 3), round(vy, 3))

        if best_vec is not None:
            self._last_corridor_heading = best_vec
        return best_vec

    @staticmethod
    def _detect_minimap_objective_vector(
        r: np.ndarray,
        g: np.ndarray,
        b: np.ndarray,
        px: int,
        py: int,
        player_r: int,
    ) -> Optional[Tuple[float, float, str]]:
        """Detect a distinct Zone Exit Gateway (copper-terracotta / gold-orange) or Waypoint (bright cyan) on minimap outside player X radius.
        Phát hiện biểu tượng Cổng sang map mới (đồng-cam/vàng như Besieged Encampment) hoặc Waypoint (xanh sáng) trên minimap.
        """
        mh, mw = r.shape
        yy, xx = np.ogrid[:mh, :mw]
        far_mask = ((xx - px) ** 2 + (yy - py) ** 2) > ((player_r * 1.6) ** 2)

        # 1. Golden-orange Quest/Exit icon OR copper-terracotta PoE 2 Zone Doorway icon (calibrated on live 4K Besieged Encampment: RGB ~[117,68,60])
        gate_mask = far_mask & (
            ((r > 145) & (g > 82) & (b < 68) & ((r - b) > 82))
            | ((r > 95) & (g > 45) & (b < 80) & ((r - b) > 36) & ((r - g) > 22))
        )
        gys, gxs = np.where(gate_mask)
        min_gate_px = 6 if mw >= 350 else 4
        if gxs.size >= min_gate_px:
            dx = float(gxs.mean()) - px
            dy = float(gys.mean()) - py
            mag = math.hypot(dx, dy)
            if mag >= player_r * 1.4:
                return (round(dx / mag, 3), round(dy / mag, 3), "minimap_gate_or_quest")

        # 2. Bright glowing blue Waypoint circle on minimap
        wp_mask = far_mask & (b > 195) & (g > 145) & (r < 90) & ((b - r) > 115)
        wys, wxs = np.where(wp_mask)
        if wxs.size >= 14:
            dx = float(wxs.mean()) - px
            dy = float(wys.mean()) - py
            mag = math.hypot(dx, dy)
            if mag >= player_r * 1.4:
                return (round(dx / mag, 3), round(dy / mag, 3), "minimap_waypoint")
        return None

    def detect_incoming_threat_direction(
        self,
        rgb: Image.Image,
        screen_w: int,
        screen_h: int,
    ) -> Optional[Tuple[int, int, float]]:
        """Ultra-fast (<4ms CPU) 8-sector directional detector for incoming hits, combat effects, and tiny ground-hugging monsters.
        Cảm biến siêu nhanh (<4ms CPU) chia 8 hướng quanh nhân vật đo độ biến thiên chuyển động và hiệu ứng đòn đánh tới
        để phát hiện tức thì quái nhỏ sát mặt đất hoặc hướng đạn/lực đánh tới khi đang bị mất máu liên tục (TASK-054).
        """
        sw, sh = 320, 180
        small = np.asarray(rgb.resize((sw, sh), Image.Resampling.BILINEAR), dtype=np.int16)
        prev = self._prev_combat_small
        self._prev_combat_small = small
        if prev is None or prev.shape != small.shape:
            return None

        diff = np.abs(small - prev).mean(axis=2)  # [180, 320] frame-to-frame motion/hit burst
        # High-energy combat effects: blood splatter flashes, impact sparks, glowing projectiles/AoE rings
        r_ch, g_ch, b_ch = small[:, :, 0], small[:, :, 1], small[:, :, 2]
        hit_fx = (
            ((r_ch > 155) & ((r_ch - np.maximum(g_ch, b_ch)) > 65))  # crimson blood/slash flash
            | ((r_ch > 210) & (g_ch > 185) & (b_ch > 140))            # bright impact spark / spell projectile
        )
        energy_map = diff + np.where(hit_fx & (diff > 10.0), 22.0, 0.0)

        # Evaluate annular close-to-mid combat ring around player center (cx=160, cy=85)
        cx, cy = sw * 0.5, sh * 0.47
        yy, xx = np.ogrid[:sh, :sw]
        dx = xx - cx
        dy = yy - cy
        dist_sq = dx * dx + dy * dy
        # Ring from 12px..78px in 320x180 space (~4%..24% of screen) — right where ground crawlers & melee attackers strike!
        ring = (dist_sq >= 12 * 12) & (dist_sq <= 78 * 78)
        # Mask out player's own overhead HP/ES bar directly above head
        ring &= ~((np.abs(dx) <= 16) & (dy >= -26) & (dy <= -6))

        ring_energy = energy_map * ring
        if float(ring_energy.max()) < 14.0:
            return None

        # Bin into 8 directional sectors (45 deg each) and find peak incoming threat sector
        ang_map = np.arctan2(dy, dx)  # [-pi..pi]
        best_score = 0.0
        best_angle = 0.0
        for s_idx in range(8):
            center_a = -math.pi + (s_idx + 0.5) * (math.pi / 4.0)
            # Angular distance wrapped to [-pi..pi]
            da = np.abs(((ang_map - center_a + math.pi) % (2.0 * math.pi)) - math.pi)
            sec_mask = ring & (da <= (math.pi / 8.0))
            if not np.any(sec_mask):
                continue
            vals = energy_map[sec_mask]
            # Emphasize strong localized bursts (small ground crawler lunging or impact spark)
            hot = vals[vals >= 14.0]
            if hot.size < 8:
                continue
            score = float(hot.mean()) * math.sqrt(float(hot.size))
            if score > best_score:
                best_score = score
                best_angle = center_a

        if best_score < 42.0:
            return None

        # Aim at tight ground-crawler / melee strike range (~9.5% screen radius) along threat direction
        aim_x = max(80, min(screen_w - 80, int(round(screen_w * 0.5 + math.cos(best_angle) * screen_w * 0.095))))
        aim_y = max(80, min(int(screen_h * 0.78), int(round(screen_h * 0.47 + math.sin(best_angle) * screen_h * 0.125))))
        return (aim_x, aim_y, round(best_score, 1))

    @staticmethod
    def detect_poe2_checkpoints_modal_open(arr: np.ndarray) -> bool:
        """Detect the PoE 2 full-screen 'CHECKPOINTS' fast-travel overlay (golden banner top-center + red X close button).
        Nhận diện bảng dịch chuyển 'CHECKPOINTS' đang mở (biểu ngữ vàng giữa-trên + nút X đỏ) để tự bấm Esc đóng lại.
        """
        h, w, _ = arr.shape
        banner = arr[int(h * 0.008):int(h * 0.052), int(w * 0.43):int(w * 0.57)]
        close_btn = arr[int(h * 0.012):int(h * 0.044), int(w * 0.622):int(w * 0.646)]
        if banner.size == 0 or close_btn.size == 0:
            return False
        br, bg, bb = banner[:, :, 0].astype(np.int16), banner[:, :, 1].astype(np.int16), banner[:, :, 2].astype(np.int16)
        gold_banner = (br > 125) & (bg > 100) & (bb < 95) & ((br - bb) > 40)
        cr, cg, cb = close_btn[:, :, 0].astype(np.int16), close_btn[:, :, 1].astype(np.int16), close_btn[:, :, 2].astype(np.int16)
        red_x = (cr > 95) & ((cr - np.maximum(cg, cb)) > 35)
        return float(gold_banner.mean()) > 0.08 and float(red_x.mean()) > 0.025

    @staticmethod
    def detect_poe2_checkpoint_pillar(arr: np.ndarray) -> Optional[Tuple[int, int]]:
        """Detect glowing cobalt-blue PoE 2 Checkpoint obelisk on the playfield (auto-activates by proximity, do not spam-click).
        Nhận diện trụ đá Checkpoint phát sáng xanh lam trên màn hình game PoE 2 (tự kích hoạt khi đi ngang qua).
        """
        h, w, _ = arr.shape
        y0, y1 = int(h * 0.22), int(h * 0.72)
        x0, x1 = int(w * 0.20), int(w * 0.80)
        pf = arr[y0:y1, x0:x1]
        if pf.size == 0:
            return None
        r, g, b = pf[:, :, 0].astype(np.int16), pf[:, :, 1].astype(np.int16), pf[:, :, 2].astype(np.int16)
        cobalt = (b > 135) & (g > 75) & (r < 75) & ((b - r) > 75)
        gy_c, gx_c = 8, 12
        ch = max(1, pf.shape[0] // gy_c)
        cw = max(1, pf.shape[1] // gx_c)
        for gy in range(gy_c):
            for gx in range(gx_c):
                sub = cobalt[gy * ch:(gy + 1) * ch, gx * cw:(gx + 1) * cw]
                cnt = int(sub.sum())
                if 60 <= cnt <= 2600:
                    ys, xs = np.where(sub)
                    bw = int(xs.max() - xs.min() + 1)
                    bh = int(ys.max() - ys.min() + 1)
                    # Vertical glowing rune obelisk (taller than wide)
                    if bh >= 24 and (bh / max(1.0, float(bw))) >= 1.25:
                        return (int(x0 + gx * cw + float(xs.mean())), int(y0 + gy * ch + float(ys.mean())))
        return None

    @staticmethod
    def detect_poe2_pause_menu_open(arr: np.ndarray) -> bool:
        """Detect the center-screen PoE 2 'GAME PAUSED' menu (so the agent clicks RESUME GAME and NEVER clicks REFER A FRIEND / EXIT).
        Nhận diện bảng tạm dừng 'GAME PAUSED' giữa màn hình PoE 2 để tự bấm RESUME GAME, tránh click nhầm REFER A FRIEND hay EXIT.
        """
        h, w, _ = arr.shape
        box = arr[int(h * 0.20):int(h * 0.61), int(w * 0.42):int(w * 0.58)]
        if box.size == 0:
            return False
        dark_ratio = float((box.mean(axis=2) < 38.0).mean())
        # Bottom copper-orange 'REFER A FRIEND' button signature at y=[0.565..0.600], x=[0.43..0.57] (calibrated RGB ~[80,49,25])
        ref_btn = arr[int(h * 0.565):int(h * 0.600), int(w * 0.43):int(w * 0.57)]
        r = ref_btn[:, :, 0].astype(np.int16)
        g = ref_btn[:, :, 1].astype(np.int16)
        b = ref_btn[:, :, 2].astype(np.int16)
        orange_btn = (r > 65) & (g > 32) & (b < 48) & ((r - b) > 36)
        return dark_ratio > 0.58 and float(orange_btn.mean()) > 0.28

    @staticmethod
    def detect_poe2_red_flash_telegraph(arr: np.ndarray) -> bool:
        """Detect unblockable Boss Red-Flash crimson aura near playfield center (observed in Spud Warrior Act 1).
        Nhận diện hào quang chớp đỏ (Red-Flash) của Boss sắp ra đòn không thể đỡ để lăn né Spacebar tức thì.
        """
        h, w, _ = arr.shape
        center = arr[int(h * 0.22):int(h * 0.68), int(w * 0.28):int(w * 0.72)]
        if center.size == 0:
            return False
        r = center[:, :, 0].astype(np.int16)
        g = center[:, :, 1].astype(np.int16)
        b = center[:, :, 2].astype(np.int16)
        # Intense neon crimson aura around boss body (far larger & brighter than a thin healthbar)
        crimson_aura = (r > 195) & ((r - np.maximum(g, b)) > 120) & (g < 70) & (b < 75)
        return float(crimson_aura.mean()) >= 0.0045

    @staticmethod
    def detect_poe2_quest_npc_or_gate(arr: np.ndarray) -> Optional[Tuple[int, int, str]]:
        """Detect clickable Golden Quest '!' NPCs, Glowing Blue Waypoints, or Dark-Box Zone Exit Gates on playfield.
        Phát hiện NPC có dấu chấm than vàng (!), vòng tròn Waypoint xanh sáng hoặc cổng chuyển map trên màn hình game.
        """
        h, w, _ = arr.shape
        y0, y1 = int(h * 0.14), int(h * 0.76)
        x0, x1 = int(w * 0.14), int(w * 0.80)
        pf = arr[y0:y1, x0:x1]
        if pf.size == 0:
            return None
        r = pf[:, :, 0].astype(np.int16)
        g = pf[:, :, 1].astype(np.int16)
        b = pf[:, :, 2].astype(np.int16)

        # 1. Golden Quest Exclamation Mark '!' above Town/Campaign NPCs (e.g. Renly, Una, Finn)
        quest_gold = (r > 215) & (g > 175) & (b < 80) & ((r - b) > 140)
        gy_c, gx_c = 10, 14
        ch = max(1, pf.shape[0] // gy_c)
        cw = max(1, pf.shape[1] // gx_c)
        for gy in range(gy_c):
            for gx in range(gx_c):
                sub = quest_gold[gy * ch:(gy + 1) * ch, gx * cw:(gx + 1) * cw]
                cnt = int(sub.sum())
                if 28 <= cnt <= 900:
                    ys, xs = np.where(sub)
                    bw = int(xs.max() - xs.min() + 1)
                    bh = int(ys.max() - ys.min() + 1)
                    # Tall narrow '!' marker (height >= width * 1.4)
                    if bh >= 14 and (bh / max(1.0, float(bw))) >= 1.35:
                        nx = int(x0 + gx * cw + float(xs.mean()))
                        # Aim slightly below '!' onto the NPC body
                        ny = min(int(h * 0.75), int(y0 + gy * ch + float(ys.mean()) + int(h * 0.05)))
                        if not (nx > w * 0.70 and ny < h * 0.42):
                            return (nx, ny, "quest_npc_exclamation")

        # 2. Glowing Blue Waypoint / Zone Portal Circle on floor
        wp_blue = (b > 195) & (g > 155) & (r < 95) & ((b - r) > 110)
        for gy in range(gy_c):
            for gx in range(gx_c):
                sub = wp_blue[gy * ch:(gy + 1) * ch, gx * cw:(gx + 1) * cw]
                cnt = int(sub.sum())
                if 120 <= cnt <= 6000:
                    ys, xs = np.where(sub)
                    wx = int(x0 + gx * cw + float(xs.mean()))
                    wy = int(y0 + gy * ch + float(ys.mean()))
                    # Exclude player's own overhead ES blue bar & right Mana orb
                    if abs(wx - w * 0.5) < w * 0.06 and abs(wy - h * 0.36) < h * 0.09:
                        continue
                    return (wx, wy, "waypoint_or_portal")
        return None

    @staticmethod
    def _dedup_targets(targets: List[DetectedTarget], min_dist_px: float) -> List[DetectedTarget]:
        kept: List[DetectedTarget] = []
        for cand in sorted(targets, key=lambda t: -t.confidence):
            if all(math.hypot(cand.x - k.x, cand.y - k.y) >= min_dist_px for k in kept):
                kept.append(cand)
        return kept

    def _analyze_web_news_page(
        self,
        rgb: Image.Image,
        arr: np.ndarray,
        frame_index: int,
        t0: float,
    ) -> HudTelemetry:
        """Pure-vision detector for web news feeds & articles (no DOM/browser extension required).
        Bộ thị giác thuần ảnh cho trang báo điện tử: phát hiện thẻ bài báo/ảnh đại diện và độ cuộn trang.
        """
        h, w, _ = arr.shape
        cx, cy = w / 2.0, h / 2.0

        thumb = np.asarray(rgb.resize((160, 90), Image.Resampling.BILINEAR), dtype=np.float32)
        mean_luma = float(thumb.mean())
        motion_delta = float(np.mean(np.abs(thumb - self._prev_thumb))) if self._prev_thumb is not None else 6.0
        self._prev_thumb = thumb

        is_loading = mean_luma < 10.0 or (mean_luma > 250.0 and float(thumb.std()) < 4.0)
        stuck_thresh = self.profile.thresholds.get("stuck_motion_delta", 1.1)
        stuck_limit = int(self.profile.thresholds.get("stuck_frames_limit", 2.0))
        if not is_loading and motion_delta < stuck_thresh:
            self._low_motion_streak += 1
        else:
            self._low_motion_streak = 0
        is_stuck = self._low_motion_streak >= stuck_limit

        # Detect rich photographic article thumbnail cards strictly inside editorial content ROI
        # Quét các khối ảnh thumbnail bài báo giàu chi tiết trong vùng nội dung chính (tránh thanh tab/quảng cáo)
        pf, px0, py0 = self._crop_arr(arr, self.profile.playfield_roi)
        pf_h, pf_w, _ = pf.shape
        cards: List[DetectedTarget] = []

        if not is_loading and pf_h >= 60 and pf_w >= 80:
            gy_cells, gx_cells = 8, 10
            ch = max(1, pf_h // gy_cells)
            cw = max(1, pf_w // gx_cells)
            for gy in range(gy_cells):
                for gx in range(gx_cells):
                    tile = pf[gy * ch:(gy + 1) * ch, gx * cw:(gx + 1) * cw]
                    if tile.size == 0:
                        continue
                    t_f = tile.astype(np.float32)
                    std_val = float(t_f.std())
                    sat = float(np.mean(np.max(t_f, axis=2) - np.min(t_f, axis=2)))
                    # Photographic article thumbnails have both strong texture variance and color richness
                    if std_val >= 24.0 and sat >= 14.0:
                        tx = int(px0 + (gx + 0.5) * cw)
                        ty = int(py0 + (gy + 0.5) * ch)
                        conf = round(min(0.96, 0.58 + (std_val / 120.0) + (sat / 180.0)), 2)
                        cards.append(
                            DetectedTarget(
                                kind="article_card",
                                x=tx,
                                y=ty,
                                width=cw,
                                height=ch,
                                confidence=conf,
                                label="news_article_card",
                                distance_to_center=round(math.hypot(tx - cx, ty - cy), 1),
                            )
                        )

        merged = self._dedup_targets(cards, min_dist_px=130.0)
        # Prefer natural top-to-bottom reading order
        merged.sort(key=lambda t: (t.y // 90, t.x))

        state = GameState.LOADING if is_loading else GameState.WEB_FEED
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return HudTelemetry(
            frame_index=frame_index,
            screen_width=w,
            screen_height=h,
            hp_pct=100.0,
            resource_pct=100.0,
            ready_skills=[],
            enemies=[],
            loot_items=merged[:6],
            minimap_heading=None,
            motion_delta=round(motion_delta, 2),
            mean_luma=round(mean_luma, 1),
            is_stuck=is_stuck,
            is_loading=is_loading,
            is_modal_open=False,
            detected_state=state,
            captcha_detected=False,
            ocr_text="",
            perception_ms=round(elapsed_ms, 2),
        )
