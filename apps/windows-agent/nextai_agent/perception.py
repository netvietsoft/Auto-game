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
        self._low_motion_streak = 0

    def reset_temporal_state(self) -> None:
        """Reset inter-frame motion tracking / Đặt lại bộ nhớ chuyển động giữa các khung hình."""
        self._prev_thumb = None
        self._low_motion_streak = 0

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

        # 2. Health Orb & Resource Orb liquid fill %
        # Đo mức bình máu (đỏ) và bình tài nguyên (xanh lá/xanh dương/vàng/tím)
        hp_pct = self._measure_orb_fill(arr, self.profile.hp_orb_roi, color="red")
        resource_pct = self._measure_orb_fill(arr, self.profile.resource_orb_roi, color=self.profile.resource_color)

        # 3. Skill Slots 1-4 cooldown readiness
        # Kiểm tra độ sẵn sàng của các ô kỹ năng 1-4
        ready_skills = self._detect_ready_skills(arr)

        # 4. Modal / Blacksmith / Inventory UI detection (dark framed side panels with dimmed center)
        # Nhận diện màn hình cửa hàng thợ rèn / túi đồ (hai bảng khung tối cân xứng trái-phải)
        is_modal_open, modal_state = self._detect_town_modal(arr, hp_pct)

        # 5. Enemy healthbars (boss top bar + playfield red health bars)
        # Quét thanh máu đỏ của boss và quái vật trên chiến trường
        enemies: List[DetectedTarget] = []
        if not is_loading and not is_modal_open:
            enemies = self._detect_enemies(arr)

        # 6. Ground loot label highlights (only when not loading/modal)
        # Quét nhãn vật phẩm rơi trên mặt đất
        loot_items: List[DetectedTarget] = []
        if not is_loading and not is_modal_open:
            loot_items = self._detect_loot_labels(arr)

        # 7. Minimap yellow/gold path heading vector
        # Tính vector hướng di chuyển từ vệt đường màu vàng trên minimap góc trên-phải
        minimap_heading = None if (is_loading or is_modal_open) else self._compute_minimap_heading(arr)

        # 8. Classify high-level GameState
        # Phân loại trạng thái FSM hiện tại của game
        if is_loading:
            state = GameState.LOADING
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

        # 2. Fullscreen World Map / Season / Collections overlay: solid dark top & bottom nav ribbons
        #    covering the HP orb (requires hp_pct < 36% so dark PoE 2 dungeons with visible Life Globe never false-trigger!)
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
            red_mask = ((pr - np.maximum(pg, pb)) > 58) & (pr > 110) & (pg < 85) & (pb < 85)

            # Downsample into a coarse 16x10 cell grid and require true horizontal healthbar geometry
            # Chia lưới 16x10 và kiểm tra tỷ lệ ngang (width >= 10px, width/height >= 2.0) để loại bỏ biểu tượng HUD tròn/vuông
            gy_cells, gx_cells = 10, 16
            cell_h = max(1, pf_h // gy_cells)
            cell_w = max(1, pf_w // gx_cells)
            for gy in range(gy_cells):
                for gx in range(gx_cells):
                    sub = red_mask[gy * cell_h:(gy + 1) * cell_h, gx * cell_w:(gx + 1) * cell_w]
                    cnt = int(sub.sum())
                    if cnt >= 14:
                        ys, xs = np.where(sub)
                        bw = int(xs.max() - xs.min() + 1)
                        bh = int(ys.max() - ys.min() + 1)
                        # Reject compact square/circular HUD badges (Helltide icon, event crest)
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
                    found.append(
                        DetectedTarget(
                            kind="loot",
                            x=lx,
                            y=ly,
                            width=int(xs.max() - xs.min() + 1),
                            height=int(ys.max() - ys.min() + 1),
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
