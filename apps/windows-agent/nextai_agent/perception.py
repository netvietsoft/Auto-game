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
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image

from .models import DetectedTarget, GameProfile, GameState, HudTelemetry, ROIBox
from .navigation_engine import (
    COORD_PLAYFIELD,
    MinimapRelativeLocalizer,
    MinimapTerrainGridMapper,
    TargetDisambiguator,
    project_heading_to_playfield,
    verify_corridor_and_endpoint_walkable,
)


from .ocr_reader import OcrHudReading, WindowsNativeOcrReader


class Tier1VisionPerception:
    """Pure NumPy/Pillow real-time game frame analyzer for CPU hosts.
    Bộ phân tích khung hình game thời gian thực bằng NumPy/Pillow tối ưu cho máy CPU.
    """

    def __init__(
        self,
        profile: GameProfile,
        expected_target_label: Optional[str] = None,
        ocr_reader: Optional[WindowsNativeOcrReader] = None,
        ocr_interval_s: float = 2.0,
    ):
        self.profile = profile
        self.expected_target_label = expected_target_label
        self.ocr_reader = ocr_reader
        self.ocr_interval_s = max(0.2, float(ocr_interval_s))
        self._last_ocr_ts: float = 0.0
        self._last_ocr_reading: Optional[OcrHudReading] = None
        self._prev_thumb: Optional[np.ndarray] = None
        self._prev_combat_small: Optional[np.ndarray] = None
        self._prev_hp_pct: Optional[float] = None
        self._low_motion_streak = 0
        self._last_corridor_heading: Optional[Tuple[float, float]] = None
        self.localizer = MinimapRelativeLocalizer()

    def reset_temporal_state(self) -> None:
        """Reset inter-frame motion tracking & invalidate cached OCR immediately (TASK-056 P0).
        Đặt lại bộ nhớ chuyển động và xóa ngay bộ nhớ đệm OCR cũ để tránh lọt tên khu sang phiên mới.
        """
        self._prev_thumb = None
        self._prev_combat_small = None
        self._prev_hp_pct = None
        self._low_motion_streak = 0
        self._last_corridor_heading = None
        self._last_ocr_reading = None
        self._last_ocr_ts = 0.0
        self.localizer.reset_session(reason="temporal_reset")

    def analyze(
        self,
        frame: Image.Image,
        frame_index: int = 0,
        captured_monotonic_s: Optional[float] = None,
        external_ocr_reading: Optional[OcrHudReading] = None,
    ) -> HudTelemetry:
        """Analyze one RGB game viewport frame and return structured HudTelemetry.
        Phân tích một khung hình RGB của cửa sổ game (dùng chung mảng RGB chỉ đọc, giữ nguyên độ nét minimap & OCR).
        """
        t0 = time.perf_counter()
        cap_mono = time.monotonic() if captured_monotonic_s is None else float(captured_monotonic_s)
        rgb = frame if frame.mode == "RGB" else frame.convert("RGB")
        # P1 Zero-Copy Read-Only RGB Array shared between analyze() and FinalActionSafetyGate.validate()
        # Dùng chung một mảng RGB chỉ đọc cho cả phiên phân tích và kiểm tra đường đi (tiết kiệm ~20-30ms ở 4K)
        arr = np.asarray(rgb, dtype=np.uint8)
        arr_ro = arr.view()
        arr_ro.flags.writeable = False
        h, w, _ = arr.shape

        if self.profile.genre == "WEB_NEWS_READER":
            return self._analyze_web_news_page(rgb, arr_ro, frame_index, t0)

        # P1 Zero-Copy Strided Playfield View for large 1080p/4K frames (minimap & OCR remain 100% NATIVE resolution!)
        # Giữ nguyên độ phân giải gốc cho minimap và OCR; chỉ dùng strided view không sao chép cho quét nền/quái ở 1080p/4K
        pf_stride = 3 if w >= 3200 else (2 if w >= 1900 else 1)
        arr_pf = arr_ro[::pf_stride, ::pf_stride] if pf_stride > 1 else arr_ro

        # 1. Global luminance & inter-frame motion delta via zero-copy strided slice (~0.2ms even at 4K!)
        # Độ sáng tổng thể và độ lệch chuyển động bằng cắt bước NumPy không sao chép (~0.2ms kể cả ở 4K)
        sy = max(1, h // 90)
        sx = max(1, w // 160)
        thumb = arr_ro[::sy, ::sx].astype(np.float32)
        mean_luma = float(thumb.mean())
        motion_delta = (
            float(np.mean(np.abs(thumb - self._prev_thumb)))
            if (self._prev_thumb is not None and self._prev_thumb.shape == thumb.shape)
            else 5.0
        )
        self._prev_thumb = thumb

        loading_max = self.profile.thresholds.get("loading_luma_max", 12.0)
        is_loading = mean_luma <= loading_max
        # Normalize macOS title bars for HUD-only checks, preserving all world coordinates.
        # Bỏ thanh tiêu đề khi đo HUD, giữ nguyên tọa độ điều khiển và bản đồ.
        poe2 = self.profile.genre == "POE2_ARPG"
        hud = arr_pf
        if poe2:
            ph, pw = arr_pf.shape[:2]
            extra = ph - round(pw * 9 / 16)
            if 0 < extra <= ph * 0.08 and self._poe2_title_bar(arr_pf[:extra]):
                hud = arr_pf[extra:]
            if not is_loading:
                is_loading = self._poe2_loading_art(hud)


        # P0 OCR Invalidation on Scene Transition: clear stale OCR & start a fresh map session immediately!
        # Xóa ngay kết quả OCR cũ khi vào màn tải cảnh để không bao giờ rò rỉ tên khu cũ sang phiên mới
        if is_loading:
            self._last_ocr_reading = None
            self._last_ocr_ts = 0.0
            if not self.localizer.map_session_id.endswith("_loading"):
                self.localizer.reset_session(reason="loading")

        stuck_thresh = self.profile.thresholds.get("stuck_motion_delta", 1.6)
        stuck_limit = int(self.profile.thresholds.get("stuck_frames_limit", 8.0))
        if not is_loading and motion_delta < stuck_thresh:
            self._low_motion_streak += 1
        else:
            self._low_motion_streak = 0
        is_stuck = self._low_motion_streak >= stuck_limit

        # 2. Health Orb, Resource Orb & PoE 2 Life Flask bottle fill %
        # Đo mức bình máu (đỏ), bình tài nguyên và lượng nước đỏ trong chai Life Flask '1' (PoE 2)
        hp_pct = self._measure_orb_fill(arr_pf, self.profile.hp_orb_roi, color="red")
        resource_pct = self._measure_orb_fill(arr_pf, self.profile.resource_orb_roi, color=self.profile.resource_color)
        life_flask_pct = self._measure_poe2_life_flask(arr_pf) if self.profile.genre == "POE2_ARPG" else 100.0
        if poe2 and hud is not arr_pf:
            hp_pct = self._poe2_window_life(hud)
        is_dead = poe2 and not is_loading and self._detect_poe2_death_screen(hud, hp_pct)
        if is_loading or is_dead:
            self._prev_hp_pct = None
        hp_delta = round(hp_pct - self._prev_hp_pct, 1) if self._prev_hp_pct is not None else 0.0
        self._prev_hp_pct = None if is_loading or is_dead else hp_pct

        # 2b. Fast <2ms 8-sector incoming threat / hit-effect / ground-crawler directional detector (TASK-054/056)
        # Cảm biến hướng lực đánh tới / hiệu ứng đòn đánh / quái nhỏ sát mặt đất siêu nhanh (<2ms CPU kể cả 4K)
        incoming_threat = (
            self.detect_incoming_threat_direction(rgb, w, h, shared_arr=arr_ro)
            if (self.profile.genre == "POE2_ARPG" and not is_loading and not is_dead)
            else None
        )

        # 3. Skill Slots 1-4 cooldown readiness (tiny ROIs, native resolution)
        # Kiểm tra độ sẵn sàng của các ô kỹ năng 1-4
        ready_skills = self._detect_ready_skills(arr_ro)

        # 4. Modal / Blacksmith / Inventory UI detection (strided fast path)
        # Nhận diện màn hình cửa hàng thợ rèn / túi đồ
        is_modal_open, modal_state = (False, GameState.NAVIGATION) if is_loading or is_dead else self._detect_town_modal(arr_pf, hp_pct)

        # 5. Enemy healthbars (boss top bar + playfield red health bars on strided view, scaled back to native coords!)
        # Quét thanh máu đỏ của boss và quái vật trên chiến trường (nhân lại về tọa độ gốc)
        enemies: List[DetectedTarget] = []
        window_target = False
        if not is_loading and not is_modal_open and not is_dead:
            if hud is not arr_pf and self.profile.profile_id == "poe2_click_to_move":
                # Active target UI indicates combat only. Thanh trên chỉ báo giao tranh.
                enemies = self._window_enemy_bars(arr_pf)
                window_target = self._active_target_bar(arr_pf)
            else:
                enemies = self._detect_enemies(arr_pf)
            if pf_stride > 1 and enemies:
                for e in enemies:
                    e.x = min(w - 1, int(round(e.x * pf_stride)))
                    e.y = min(h - 1, int(round(e.y * pf_stride)))
                    e.width = int(round(e.width * pf_stride))
                    e.height = int(round(e.height * pf_stride))
                    e.distance_to_center = round(math.hypot(e.x - w * 0.5, e.y - h * 0.48), 1)

        # 6. Ground loot label highlights (only when not loading/modal)
        # Quét nhãn vật phẩm rơi trên mặt đất
        loot_items: List[DetectedTarget] = []
        if not is_loading and not is_modal_open and not is_dead:
            loot_items = self._detect_loot_labels(arr_pf)
            if hud is not arr_pf and self.profile.profile_id == "poe2_click_to_move" and not window_target:
                loot_items = self._window_magic_loot(arr_pf) + loot_items
            if pf_stride > 1 and loot_items:
                for lt in loot_items:
                    lt.x = min(w - 1, int(round(lt.x * pf_stride)))
                    lt.y = min(h - 1, int(round(lt.y * pf_stride)))
                    lt.width = int(round(lt.width * pf_stride))
                    lt.height = int(round(lt.height * pf_stride))
                    lt.distance_to_center = round(math.hypot(lt.x - w * 0.5, lt.y - h * 0.48), 1)

        # 6b. P0 OCR Reading BEFORE Target Disambiguation (with strict session-matching & cache invalidation!)
        # Đọc/nhận kết quả OCR khớp phiên TRƯỚC bước chọn cổng để gắn nhãn và phân biệt nhiều cổng chuẩn xác
        ocr_status = self.ocr_reader.status_label if self.ocr_reader is not None else "DISABLED"
        ocr_reading: Optional[OcrHudReading] = None
        cur_session_id = self.localizer.map_session_id
        now_ocr = time.monotonic()

        if not is_loading:
            if external_ocr_reading is not None:
                # Only accept async OCR result belonging to the CURRENT session (discard stale cross-session results!)
                if not external_ocr_reading.session_id or external_ocr_reading.session_id == cur_session_id:
                    self._last_ocr_reading = external_ocr_reading
                    self._last_ocr_ts = now_ocr
            elif self.ocr_reader is not None:
                need_fresh = (
                    self._last_ocr_reading is None
                    or self._last_ocr_reading.session_id != cur_session_id
                    or (now_ocr - self._last_ocr_ts) >= self.ocr_interval_s
                )
                if need_fresh:
                    fresh = self.ocr_reader.read_hud(
                        rgb,
                        source_frame_id=frame_index,
                        session_id=cur_session_id,
                        captured_monotonic_s=cap_mono,
                    )
                    if fresh.available:
                        self._last_ocr_reading = fresh
                        self._last_ocr_ts = now_ocr

            if self._last_ocr_reading is not None and self._last_ocr_reading.session_id == cur_session_id:
                ocr_reading = self._last_ocr_reading

        # 7. Minimap navigation heading vector at 100% NATIVE minimap resolution + P1/P2/P3 corridor verification
        # Tính vector hướng đi an toàn trên minimap ĐỘ PHÂN GIẢI GỐC (P1 tách cụm, P2 khóa cổng kèm nhãn OCR, P3 kiểm hành lang)
        tab_overlay_open = False
        checkpoints_modal_open = False
        pause_menu_open = False
        player_minimap_xy: Optional[Tuple[float, float]] = None
        player_grid_xy: Optional[Tuple[float, float]] = None
        localization_status = "OK"
        map_candidates: List[Dict[str, Any]] = []
        selected_target_id: Optional[str] = None
        target_status = "LOCKED"
        verified_move_xy: Optional[Tuple[int, int]] = None
        minimap_heading: Optional[Tuple[float, float]] = None

        if self.profile.genre == "POE2_ARPG" and not is_loading and not is_dead:
            pause_menu_open = self.detect_poe2_pause_menu_open(hud)
            checkpoints_modal_open = self.detect_poe2_checkpoints_modal_open(arr_pf)
            if self.detect_poe2_side_panel_open(hud) or (
                hud is not arr_pf and self._mac_poe2_panel(hud)
            ):
                is_modal_open = True
                modal_state = GameState.INVENTORY
            tab_overlay_open = (not is_modal_open) and self.detect_poe2_tab_overlay_open(arr_ro)

        if is_loading or is_modal_open or is_dead or pause_menu_open or checkpoints_modal_open or tab_overlay_open:
            minimap_heading = None
            localization_status = "LOST_MINIMAP" if tab_overlay_open else "OK"
            target_status = "NONE"
        elif self.profile.genre == "POE2_ARPG":
            # NEVER fall back to Diablo IV golden trail in PoE 2! (TASK-055/056 P0/P1)
            (
                minimap_heading,
                verified_move_xy,
                localization_status,
                player_minimap_xy,
                player_grid_xy,
                map_candidates,
                selected_target_id,
                target_status,
            ) = self._compute_poe2_safe_navigation(
                arr_ro,
                ocr_minimap_labels=ocr_reading.minimap_labels if ocr_reading is not None else None,
            )
        else:
            minimap_heading = self._compute_minimap_heading(arr_ro)

        bramble_flash = None
        if (hud is not arr_pf and self.profile.profile_id == "poe2_click_to_move"
                and not (is_loading or is_dead or is_modal_open or pause_menu_open
                         or checkpoints_modal_open or tab_overlay_open)):
            tree, bramble_flash = self.bramble_signals(arr_pf)
            if tree is not None:
                tree.x *= pf_stride
                tree.y *= pf_stride
                tree.distance_to_center *= pf_stride
                enemies.insert(0, tree)
            if bramble_flash is not None:
                bramble_flash = (bramble_flash[0] * pf_stride, bramble_flash[1] * pf_stride)

        # 8. Classify high-level GameState
        # Phân loại trạng thái FSM hiện tại của game
        if is_loading:
            state = GameState.LOADING
        elif is_dead:
            state = GameState.DEAD
        elif is_modal_open or pause_menu_open or checkpoints_modal_open:
            state = modal_state if is_modal_open else GameState.INVENTORY
        elif enemies or window_target or bramble_flash:
            state = GameState.COMBAT
        elif loot_items:
            state = GameState.LOOT
        elif target_status == "WAIT_TARGET":
            state = GameState.WAIT_TARGET
        else:
            state = GameState.NAVIGATION

        done_mono = time.monotonic()
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        ocr_age_ms = (
            round(max(0.0, (done_mono - ocr_reading.captured_monotonic_s) * 1000.0), 1)
            if (ocr_reading is not None and ocr_reading.captured_monotonic_s > 0.0)
            else None
        )
        frame_age_ms = round(max(0.0, (done_mono - cap_mono) * 1000.0), 1)
        mm_roi = self.profile.minimap_roi
        vp_roi = self.profile.viewport_crop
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
            is_modal_open=is_modal_open or pause_menu_open or checkpoints_modal_open,
            detected_state=state,
            ocr_text=ocr_reading.raw_text if ocr_reading is not None else "",
            perception_ms=round(elapsed_ms, 2),
            life_flask_pct=life_flask_pct,
            is_dead=is_dead,
            hp_delta=hp_delta,
            incoming_threat=incoming_threat,
            zone_name=ocr_reading.zone_name if ocr_reading is not None else "",
            zone_confidence=ocr_reading.zone_confidence if ocr_reading is not None else 0.0,
            quest_step=ocr_reading.quest_step if ocr_reading is not None else "",
            quest_confidence=ocr_reading.quest_confidence if ocr_reading is not None else 0.0,
            map_session_id=self.localizer.map_session_id,
            player_minimap_xy=player_minimap_xy,
            player_grid_xy=player_grid_xy,
            localization_status=localization_status,
            map_candidates=map_candidates,
            selected_target_id=selected_target_id,
            target_status=target_status,
            verified_move_xy=verified_move_xy,
            verified_move_jitter_px=6.0,
            tab_overlay_open=tab_overlay_open,
            checkpoints_modal_open=checkpoints_modal_open,
            pause_menu_open=pause_menu_open,
            ocr_read_id=ocr_reading.ocr_read_id if ocr_reading is not None else None,
            ocr_age_ms=ocr_age_ms,
            ocr_status=ocr_status,
            frame_captured_monotonic_s=cap_mono,
            frame_age_ms=frame_age_ms,
            _shared_rgb_arr=arr_ro,
            debug_meta={
                "profile_id": self.profile.profile_id,
                "frame_size": [w, h],
                "playfield_stride": pf_stride,
                "active_target_visible": window_target,
                "bramble_flash": bramble_flash,
                "fire_warning": bool(poe2 and hud is not arr_pf and self._mac_fire_warning(hud)),
                "slow_mace": bool(poe2 and hud is not arr_pf and self._mac_slow_mace(hud)),
                "viewport_crop": [vp_roi.x1, vp_roi.y1, vp_roi.x2, vp_roi.y2],
                "minimap_roi": [mm_roi.x1, mm_roi.y1, mm_roi.x2, mm_roi.y2],
                "coordinate_system": COORD_PLAYFIELD,
                "checkpoint_xy": (w // 2, h - round(hud.shape[0] * pf_stride * 0.255)) if is_dead else None,
                "ocr_status": ocr_status,
            },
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
        # PoE 2 uses its own panel detector. Không nhận hang tối lúc máu thấp thành thợ rèn.
        if self.profile.genre == "POE2_ARPG":
            return False, GameState.NAVIGATION
        h, w, _ = arr.shape
        left_panel = arr[int(h * 0.15):int(h * 0.78), int(w * 0.03):int(w * 0.26)]
        right_panel = arr[int(h * 0.15):int(h * 0.78), int(w * 0.65):int(w * 0.96)]
        left_dark = float(np.mean(left_panel.mean(axis=2) < 42.0))
        right_dark = float(np.mean(right_panel.mean(axis=2) < 42.0))

        # 1. Blacksmith / Vendor modal: BOTH left & right dark side panels covering bottom-left HP orb
        if hp_pct < 12.0 and left_dark > 0.58 and right_dark > 0.62:
            return True, GameState.BLACKSMITH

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

    @staticmethod
    def _mac_slow_mace(hud: np.ndarray) -> bool:
        """Match the observed two-handed Mace Strike slot. Chỉ dùng để kéo dài nhịp đánh.
        The binding cannot identify an item's exact stats. Không suy ra chỉ số đồ từ biểu tượng.
        """
        if hud.shape != (540, 960, 3):
            return False
        # Compare mean red intensity in 4x4 blocks. Bỏ qua ô tối khi ở thị trấn.
        icon = hud[479:495, 769:785, 0].reshape(4, 4, 4, 4).mean(axis=(1, 3))
        observed = np.array([[120, 200, 249, 220], [208, 134, 172, 201],
                             [165, 228, 139, 175], [126, 177, 201, 192]])
        return bool(np.mean(np.abs(icon - observed)) < 12)

    @staticmethod
    def _mac_fire_warning(hud: np.ndarray) -> bool:
        """Orange status icon only. Cờ cảnh báo ở hàng hiệu ứng xấu, không tự suy ra sát thương."""
        if hud.shape != (540, 960, 3):
            return False
        red, green, blue = hud[46:75, 5:75].transpose(2, 0, 1)
        return bool(np.count_nonzero((red > 120) & (red > 1.5 * green) & (blue < 63)) > 40)

    @staticmethod
    def poe2_frontier_heading(frame: np.ndarray) -> Optional[Tuple[float, float]]:
        """A long blue boundary suggests more terrain. Treat it only as a direction hint.
        Viền xanh dài gợi ý hướng chưa mở. Vẫn phải kiểm tra lối đi và ưu tiên đích đã biết.
        """
        if frame.shape != (568, 960, 3):
            return None
        red, green, blue = frame[40:160, 823:955].astype(np.int16).transpose(2, 0, 1)
        edge = ((blue - red > 20) & (green > 44) & (green < 132) & (green - red >= 8)
                & (blue - green > 5) & (blue < 170))
        y, x = np.nonzero(edge)
        # Reject small checkpoint icons and broad blue backgrounds.
        # Bỏ biểu tượng checkpoint nhỏ và vùng nền xanh quá rộng.
        if not 52 <= x.size <= 630:
            return None
        x, y = x - 66, y - 60
        radii = np.hypot(x, y)
        ok = (radii > 15) & (radii < 67)
        if ok.sum() < 50 or max(np.ptp(x[ok]), np.ptp(y[ok])) < 19:
            return None
        dx, dy = float(np.mean(x[ok] / radii[ok])), float(np.mean(y[ok] / radii[ok]))
        length = math.hypot(dx, dy)
        if length < .57:
            return None
        return dx / length, dy / length

    @staticmethod
    def poe2_map_signature(frame: np.ndarray) -> np.ndarray:
        """Fingerprint the small map only on a normalized Mac viewport.
        Chỉ lấy bản đồ nhỏ từ khung Mac đã chuẩn hóa, bỏ dấu nhân vật ở giữa.
        """
        if frame.shape != (568, 960, 3):
            raise ValueError("Expected a normalized 960 x 568 RGB window")
        tile = frame[40:162, 822:956, 1:3].mean(axis=2)
        lines = np.clip((tile - 25) / 55, 0, 1)
        lines[56:65, 63:72] = 0
        # Pad both axes to avoid wrapping one end of the map onto the other.
        # Đệm cả hai trục để không nhầm lối bên trái với lối bên phải.
        return np.fft.rfft2(lines, s=(256, 288), axes=(0, 1))

    @staticmethod
    def match_poe2_map(reference: np.ndarray, current: np.ndarray) -> Optional[Tuple[float, int, int]]:
        """Return the peak and player offset in map pixels, or abstain on a weak match.
        Trả về độ khớp và độ lệch nhân vật, bỏ kết quả yếu hoặc có hai đỉnh tương đương.
        """
        if reference.shape != (256, 145) or current.shape != reference.shape:
            raise ValueError("Expected two PoE 2 map signatures")
        product = reference * current.conjugate()
        votes = np.fft.irfft2(product / (np.abs(product) + 1.5))
        iy, ix = np.unravel_index(np.argmax(votes), votes.shape)
        strength = float(votes[iy, ix])
        if not math.isfinite(strength) or strength < .125:
            return None
        votes[iy, ix] = 0
        if votes.max() > strength * .87:
            return None
        return round(strength, 3), int((ix + 144) % 288 - 144), int((iy + 128) % 256 - 128)

    @staticmethod
    def _window_enemy_bars(arr: np.ndarray) -> List[DetectedTarget]:
        """Find narrow overhead bars without splitting across grid cells.
        Tìm vạch máu mảnh kể cả khi vạch cắt qua hai ô của lưới.
        """
        h, w = arr.shape[:2]
        scale = w / 960
        x0, y0 = round(w * 0.17), round(h * 0.145)
        region = arr[y0:round(h * 0.736), x0:round(w * 0.815)]
        r, g, b = region.astype(np.int16).transpose(2, 0, 1)
        red = (r > 65) & (r - g > 31) & (3 * r > 5 * g) & (5 * r > 8 * b)
        minimum, maximum = max(8, round(11 * scale)), round(42 * scale)
        rim = max(3, round(4 * scale))
        found: List[DetectedTarget] = []
        for y in np.flatnonzero(red.sum(axis=1) >= minimum):
            if y < rim or y + rim >= len(red):
                continue
            edges = np.diff(np.pad(red[y].astype(np.int8), 1))
            for start, end in zip(np.flatnonzero(edges == 1), np.flatnonzero(edges == -1)):
                length = int(end - start)
                if not minimum <= length <= maximum:
                    continue
                # Exclude fire, minimap, quest text and bulky red effects.
                # Loại lửa, bản đồ nhỏ, chữ nhiệm vụ và mảng đỏ dày.
                # Bars have a narrow vertical peak on both edges. Loại cạnh gỗ sáng có màu đỏ tăng dần.
                peak = r[y:y+2, start:end].mean(axis=1).max()
                border = max(r[y-rim, start:end].mean(), r[y+rim, start:end].mean())
                shoulder = max(r[y-1, start:end].mean(), r[y+min(round(3 * scale), rim), start:end].mean())
                if (peak - shoulder < 18 or peak - border < 21 or red[y-rim:y+rim+1, start:end].mean() > 0.55
                        or r[y, start:end].std() > 17
                        or min(r[y-rim, start:end].mean(), r[y+rim, start:end].mean()) > 51):
                    continue
                x = int(x0 + start + max(round(13 * scale), length // 2))
                top = int(y0 + y)
                if x > w * 0.73 and top < h * 0.49:
                    continue
                body = top + round(32 * scale)
                # A health bar can float over the black cutaway of a cave.
                # Không nhắm xuống phần vách đen trơn bên dưới thanh máu.
                half = max(2, round(8 * scale))
                patch = arr[body-half:body+half, x-half:x+half]
                if not patch.size or (patch.mean() < 9 and patch.std() < 3):
                    continue
                if any(abs(t.x - x) < 8 * scale and abs(t.y - body) < 7 * scale for t in found):
                    continue
                found.append(DetectedTarget(
                    kind="enemy", label="enemy_healthbar", x=x, y=body, width=length,
                    height=2, confidence=0.82,
                    distance_to_center=round(math.hypot(x - w / 2, body - h * 0.48), 1),
                ))
        return sorted(found, key=lambda t: t.distance_to_center)[:6]

    # Contrast across the boss name, measured at 960 x 568. Độ tương phản tên theo từng cặp cột.
    _BRAMBLE_LABEL = (57, 54, 38, 71, 82, 25, 78, 21, 11, 79, 65, 38, 102, 53, 67, 70, 65, 67, 71,
                      31, 75, 61, 37, 51, 41, 57, 57, 48, 56, 59, 59, 77, 39, 85, 49, 73, 32, 78)

    @classmethod
    def bramble_signals(cls, frame: np.ndarray) -> Tuple[Optional[DetectedTarget], Optional[Tuple[int, int]]]:
        """Locate body and bright volleys separately. Chỉ dò chớp tím và thân cây sau khi khớp tên boss."""
        if frame.shape != (568, 960, 3):
            return None, None
        name = frame[40:50, 442:518, 1].reshape(10, 38, 2).mean(axis=2)
        contrast = np.ptp(name, axis=0)
        if contrast.std() < 4 or np.corrcoef(contrast, cls._BRAMBLE_LABEL)[0, 1] < .78:
            return None, None

        r, g, b = frame[128:398, 315:645].astype(np.int16).transpose(2, 0, 1)
        flash = (b > 142) & (b > r + 42) & (r > g + 8) & (r > 58) & (r * 2.5 > b)
        fy, fx = np.nonzero(flash)
        warning = None
        if 33 <= len(fx) <= 9000:
            warning = (315 + int(np.median(fx)), 128 + int(np.median(fy)))

        # Score clusters away from the quest log. Loại góc nhiệm vụ và chớp tím quá sáng.
        r, g, b = frame[93:414, 175:766].astype(np.int16).transpose(2, 0, 1)
        purple = (b > 48) & (b > g + 13) & (r > g + 4) & (b < r * 1.9) & (r > 31) & (b > r + 3) & (b < 150)
        purple[:196, 520:] = False
        yy, xx = np.nonzero(purple)
        if not 24 < len(xx) < 15800:
            return None, warning
        best = 58.0
        target: Optional[DetectedTarget] = None
        for i in range(0, len(xx), max(1, len(xx) // 56)):
            local = (np.abs(xx - xx[i]) < 66) & (np.abs(yy - yy[i]) < 52)
            u, v = xx[local], yy[local]
            if len(u) < 26 or min(np.ptp(u), np.ptp(v)) < 9:
                continue
            weights = np.maximum(1., (b[v, u] - g[v, u]) / 13) ** 1.3
            score = float(weights.sum())
            if score <= best:
                continue
            best = score
            x = 175 + round(float(np.average(u, weights=weights)))
            y = 102 + round(float(np.average(v, weights=weights)))
            target = DetectedTarget("boss", x, y, label="brambleghast_body", confidence=.79,
                                    distance_to_center=round(math.hypot(x - 480, y - 265), 1))
        return target, warning

    def _active_target_bar(self, arr: np.ndarray) -> bool:
        """Top strip is a status indicator. Chỉ nhận diện thanh trạng thái trên cùng."""
        patch, _, _ = self._crop_arr(arr, self.profile.boss_bar_roi)
        if not patch.size:
            return False
        r, g, b = patch.astype(np.int16).transpose(2, 0, 1)
        return bool((((r - np.maximum(g, b)) > 48) & (r > 95)).sum(axis=1).max() >= 18)

    def _detect_enemies(self, arr: np.ndarray) -> List[DetectedTarget]:
        """Detect enemy bars. Quét thanh máu quái vật."""
        h, w, _ = arr.shape
        cx, cy = w * 0.5, h * 0.48
        targets: List[DetectedTarget] = []
        has_boss_bar = self._active_target_bar(arr)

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

    @staticmethod
    def _window_magic_loot(arr: np.ndarray) -> List[DetectedTarget]:
        """Detect thin blue magic item names on dark plates. Nhận nhãn đồ phép màu xanh trên nền tối."""
        h, w = arr.shape[:2]
        scale = w / 960
        left, top = round(.185 * w), round(.15 * h)
        field = arr[top:round(.73 * h), left:round(.77 * w)].astype(np.int16)
        r, g, b = field.transpose(2, 0, 1)
        blue = (b-r >= 26) & (b-g >= 21) & (b > 85) & (g > 37) & (abs(r-g) < 22)
        found: List[DetectedTarget] = []
        extent = max(4, round(5 * scale))
        for y in np.flatnonzero(blue.sum(axis=1) >= 12):
            if y < extent+2 or y + extent+2 >= len(blue):
                continue
            xs = np.flatnonzero(blue[y-1:y+2].any(axis=0))
            for band in np.split(xs, np.flatnonzero(np.diff(xs) > 13 * scale) + 1):
                if len(band) < 16:
                    continue
                lo, hi = int(band[0]), int(band[-1]) + 1
                width = hi - lo
                if not 31 * scale <= width <= 155 * scale:
                    continue
                if not .22 < blue[y-1:y+2, lo:hi].mean() < .68:
                    continue
                # Reject checkpoint glow and water. Loại ánh sáng trụ và nước.
                if max(field[y-extent:y-extent+2, lo:hi].mean(),
                       field[y+extent-1:y+extent+1, lo:hi].mean()) > 33:
                    continue
                x, cy = int((hi + lo) / 2) + left, int(y) + top
                if any(abs(p.x-x) <= width//2 and abs(p.y-cy) < extent*2 for p in found):
                    continue
                found.append(DetectedTarget("loot", x, cy, width, extent*2, .8,
                                           "magic_ground_label", math.hypot(x-w/2, cy-h/2)))
        return sorted(found, key=lambda t: t.distance_to_center)[:4]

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
    def _mac_poe2_panel(hud: np.ndarray) -> bool:
        """Require both a gold heading and close button. Cần cả tiêu đề vàng và nút đóng bảng."""
        h, w = hud.shape[:2]
        for title_x, close_x in ((.17, .328), (.83, .981)):
            title = hud[int(.045*h):int(.080*h), int((title_x-.06)*w):int((title_x+.06)*w)]
            close = hud[int(.052*h):int(.076*h), int((close_x-.006)*w):int((close_x+.006)*w)]
            if not title.size or not close.size:
                continue
            r, g, b = title.astype(np.int16).transpose(2, 0, 1)
            cr, cg, _ = close.astype(np.int16).transpose(2, 0, 1)
            gold = (r > 125) & (g > 95) & (b < 105) & (r-b > 42)
            if gold.mean() > .08 and ((cr > 85) & (cr-cg > 20)).mean() > .07:
                return True
        return False

    @staticmethod
    def _poe2_title_bar(title: np.ndarray) -> bool:
        """Recognize both macOS appearances. Nhận thanh tiêu đề ở giao diện sáng và tối."""
        h, w = title.shape[:2]
        if w < 5 or h == 0:
            return False
        if title[:, :w // 5].mean() > 130:
            return True
        if h < 8 or w < 160:
            return False
        # A dark cave or a black letterbox alone is insufficient.
        # Kiểm tra cả hai lề phẳng và chữ ở giữa để tránh nhận nhầm viền đen.
        band = title[h // 4:3*h // 4, :, 1]
        left, right = band[:, w // 8:w // 3], band[:, 2*w // 3:7*w // 8]
        center = band[:, 2*w // 5:3*w // 5]
        return bool(25 < left.mean() < 112 and abs(left.mean() - right.mean()) < 4
                    and max(left.std(), right.std()) < 4 and center.std() > 10
                    and center.max() > left.mean() + 48)

    @staticmethod
    def _poe2_window_life(hud: np.ndarray) -> float:
        """Read the dark lower half too. Đo cả phần tối ở đáy cầu máu trên cửa sổ Mac."""
        h, w = hud.shape[:2]
        strip = hud[round(.835*h):round(.970*h), round(.054*w):round(.080*w)].astype(np.int16)
        if not strip.size:
            return 0.0
        r, g, b = strip.transpose(2, 0, 1)
        red = r - np.maximum(g, b) > np.linspace(34, 19, len(strip))[:, None]
        return round(float((red.mean(axis=1) >= .45).mean()) * 100, 1)

    @staticmethod
    def _poe2_loading_art(hud: np.ndarray) -> bool:
        """Loading artwork has no orbs or hotbar. Màn tải có tranh nhưng thiếu cả hai cầu và thanh chiêu."""
        h, w = hud.shape[:2]
        base = hud[int(h * .87):]
        left, right = base[:, :int(w * .12)], base[:, int(w * .88):]
        hotbar = base[:, int(w * .74):int(w * .88)]
        return bool(left.size and right.size and hotbar.size and left.mean() < 18 and
                    right.mean() < 18 and hotbar.std() < 10 and hotbar.mean() < 20)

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
        # Require pale gold checkpoint text below the red banner. Xác nhận cả nhãn nút hồi sinh.
        button = arr[int(h * .726):int(h * .765), int(w * .435):int(w * .575)]
        if not button.size or crimson.mean() < .016:
            return False
        r, g, b = button.astype(np.int16).transpose(2, 0, 1)
        text = (r > 119) & (g > 94) & (b > 60) & (r - b > 12)
        return bool(.008 <= text.mean() < .30 and text.mean(axis=1).max() >= .08)

    @staticmethod
    def detect_poe2_tab_overlay_open(arr: np.ndarray) -> bool:
        """Detect when PoE 2 full-screen Tab map overlay replaces top-right Corner Minimap with multi-line gold Zone Info.
        Nhận diện khi bản đồ phủ Tab đang bật: bắt buộc có NHIỀU DÒNG chữ vàng tách biệt (>=3 hàng chữ độc lập)
        VÀ không phải biểu tượng cổng hay dòng chữ vàng đơn lẻ trên nền minimap góc (TASK-055 P0).
        """
        h, w, _ = arr.shape
        patch = arr[int(h * 0.02):int(h * 0.185), int(w * 0.84):int(w * 0.995)]
        if patch.size == 0:
            return False
        r = patch[:, :, 0].astype(np.int16)
        g = patch[:, :, 1].astype(np.int16)
        b = patch[:, :, 2].astype(np.int16)

        # Reject if active corner-minimap wall/river contours dominate the top-right box
        wall_lavender = (b >= 45) & ((b - g) >= 3) & ((b - r) >= 2) & (r >= 32) & ((r + g + b) >= 115)
        wall_cyan = (b >= 58) & (g >= 52) & ((b - r) >= 13) & ((g - r) >= 7)
        if float((wall_lavender | wall_cyan).mean()) > 0.012:
            return False

        gold_text = (r > 110) & (g > 70) & (b < 72) & ((r - b) > 48)
        row_counts = gold_text.sum(axis=1)
        min_cols = max(8, int(patch.shape[1] * 0.06))
        active = row_counts >= min_cols
        rows_with_gold = int(active.sum())
        if rows_with_gold < max(8, int(patch.shape[0] * 0.07)):
            return False

        # Count distinct separated horizontal text lines (transitions False -> True) so a single gold block/icon never triggers!
        # Đếm số dòng chữ vàng tách biệt (>=3 dòng riêng rẽ mới là bảng thông tin Zone Info của Tab overlay)
        line_bands = 0
        in_band = False
        for flag in active.tolist():
            if flag and not in_band:
                line_bands += 1
                in_band = True
            elif not flag:
                in_band = False
        return line_bands >= 3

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

    def _compute_poe2_safe_navigation(
        self,
        arr: np.ndarray,
        preferred_heading: Optional[Tuple[float, float]] = None,
        ocr_minimap_labels: Optional[List[str]] = None,
    ) -> Tuple[
        Optional[Tuple[float, float]],
        Optional[Tuple[int, int]],
        str,
        Optional[Tuple[float, float]],
        Optional[Tuple[float, float]],
        List[Dict[str, Any]],
        Optional[str],
        str,
    ]:
        """Evidence-gated P1/P2/P3 PoE 2 navigation:
        1. Connected-component localization separates player 'X' from gates/waypoints (zero centroid merge drift, never fabricates center).
        2. Attaches fresh OCR labels BEFORE TargetDisambiguator.select_target() so labeled multi-gate checks work cleanly (P0).
        3. Scores 24 nearby-obstacle LiDAR rays with ZERO hardcoded NE bias and ZERO weight for unwalkable points.
        4. Verifies full corridor + exact endpoint + ±6px jitter ring on playfield via aspect-preserving projection.
        """
        mm, _, _ = self._crop_arr(arr, self.profile.minimap_roi)
        loc = self.localizer.localize(mm, require_walls=True)

        if loc.status != "OK" or loc.player_minimap_xy is None:
            cand_dicts = [c.to_dict() for c in loc.candidates]
            return None, None, loc.status, loc.player_minimap_xy, loc.player_grid_xy, cand_dicts, None, "NONE"

        # Attach fresh session-matched OCR minimap labels BEFORE target disambiguation!
        if ocr_minimap_labels:
            gate_objs = [c for c in loc.candidates if c.kind == "gate"]
            if len(gate_objs) == 1 and not gate_objs[0].label:
                gate_objs[0].label = ocr_minimap_labels[0]
            elif len(gate_objs) > 1 and len(ocr_minimap_labels) == len(gate_objs):
                # Pair labels top-to-bottom (matching OCR reading order) with distinct gate clusters
                sorted_gates = sorted(gate_objs, key=lambda c: (c.minimap_xy[1] if c.minimap_xy else 0.0))
                for g_obj, lbl in zip(sorted_gates, ocr_minimap_labels):
                    if not g_obj.label:
                        g_obj.label = lbl

        cand_dicts = [c.to_dict() for c in loc.candidates]
        px, py = loc.player_minimap_xy
        mh, mw, _ = mm.shape

        # P2: Disambiguate gate candidates FIRST (or waypoint if no gates)
        has_any_gate = any(c.kind == "gate" for c in loc.candidates)
        if has_any_gate:
            tlock = TargetDisambiguator.select_target(
                loc.candidates,
                expected_kind="gate",
                expected_label=self.expected_target_label,
                allow_unlabeled_single=(self.expected_target_label is None),
            )
        elif any(c.kind == "waypoint" for c in loc.candidates):
            tlock = TargetDisambiguator.select_target(
                loc.candidates,
                expected_kind="waypoint",
                expected_label=self.expected_target_label,
                allow_unlabeled_single=(self.expected_target_label is None),
            )
        else:
            tlock = TargetDisambiguator.select_target([], expected_kind="gate")

        if tlock.status == "WAIT_TARGET":
            # Multiple ambiguous gates or unverified label -> MUST stop and wait, never pick nearest or average midpoint!
            return None, None, loc.status, loc.player_minimap_xy, loc.player_grid_xy, cand_dicts, None, "WAIT_TARGET"

        selected_id = tlock.selected.candidate_id if tlock.selected is not None else None
        has_objective = tlock.status == "LOCKED" and tlock.selected is not None and tlock.selected.minimap_xy is not None
        obj_heading: Optional[Tuple[float, float]] = None
        obj_dist: Optional[float] = None
        h, w, _ = arr.shape
        cx, cy = int(round(w * 0.50)), int(round(h * 0.47))

        if has_objective and tlock.selected is not None and tlock.selected.minimap_xy is not None:
            dx = tlock.selected.minimap_xy[0] - px
            dy = tlock.selected.minimap_xy[1] - py
            mag = math.hypot(dx, dy)
            if mag >= 4.0:
                obj_heading = (round(dx / mag, 3), round(dy / mag, 3))
                obj_dist = mag

            # TASK-057: Real Minimap-to-Grid BFS Flood-Fill + A* Pathfinding FIRST!
            # Chạy A* trực tiếp trên ảnh minimap thật để tự vòng khỏi góc cụt / vách chữ U / cầu hẹp tới đúng cổng!
            ares, _grid_pl = MinimapTerrainGridMapper.plan_route_to_target(
                mm, loc.player_minimap_xy, tlock.selected.minimap_xy, max_step_cells=6
            )
            if ares.ok and ares.heading is not None:
                avx, avy = ares.heading
                # Verify full playfield corridor + endpoint + ±6px jitter ring along the A* waypoint vector!
                for deg_off in (0, 15, -15, 30, -30):
                    rad = math.radians(deg_off)
                    rvx = avx * math.cos(rad) - avy * math.sin(rad)
                    rvy = avx * math.sin(rad) + avy * math.cos(rad)
                    for step_frac in (0.26, 0.20, 0.14):
                        cand_x, cand_y = project_heading_to_playfield(rvx, rvy, w, h, step_fraction_min_dim=step_frac)
                        ok_seg, _ = verify_corridor_and_endpoint_walkable(
                            arr, cx, cy, cand_x, cand_y,
                            point_checker=self.is_playfield_point_walkable,
                            jitter_px=6.0,
                        )
                        if ok_seg:
                            astar_vec = (round(rvx, 3), round(rvy, 3))
                            self._last_corridor_heading = astar_vec
                            return (
                                astar_vec,
                                (cand_x, cand_y),
                                loc.status,
                                loc.player_minimap_xy,
                                loc.player_grid_xy,
                                cand_dicts,
                                selected_id,
                                "LOCKED",
                            )

        # Rebuild terrain wall mask (excluding player marker radius) for nearby obstacle clearance fallback
        r = mm[:, :, 0].astype(np.int16)
        g = mm[:, :, 1].astype(np.int16)
        b = mm[:, :, 2].astype(np.int16)
        wall_lavender = (b >= 45) & ((b - g) >= 3) & ((b - r) >= 2) & (r >= 32) & ((r + g + b) >= 115)
        wall_cyan = (b >= 58) & (g >= 52) & ((b - r) >= 13) & ((g - r) >= 7)
        wall_mask = wall_lavender | wall_cyan
        yy, xx = np.ogrid[:mh, :mw]
        player_r = max(10, int(min(mw, mh) * 0.055))
        wall_mask[((xx - px) ** 2 + (yy - py) ** 2) <= (player_r ** 2)] = False

        # Cast 24 nearby-obstacle radial rays (every 15 degrees)
        n_rays = 24
        max_dist = max(player_r + 12, int(min(mw, mh) * 0.45))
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

        h, w, _ = arr.shape
        cx, cy = int(round(w * 0.50)), int(round(h * 0.47))
        bias = obj_heading if obj_heading is not None else preferred_heading
        if bias is None and not has_objective and self.profile.profile_id == "poe2_click_to_move":
            bias = self.poe2_frontier_heading(arr)
        if bias is not None:
            b_mag = math.hypot(bias[0], bias[1])
            bias = (bias[0] / b_mag, bias[1] / b_mag) if b_mag > 1e-4 else None

        # When NO objective is locked, check if walls are symmetric/ambiguous (e.g. parallel walls open on both opposite sides)
        # If symmetric with no target, do NOT hallucinate a right-hand bias!
        if not has_objective and bias is None:
            sorted_c = sorted(raw_clear, reverse=True)
            best_i = int(np.argmax(raw_clear))
            opp_i = (best_i + n_rays // 2) % n_rays
            # If opposite direction is nearly equally open (>= 82% of best), there is no unique corridor exit -> NO_TARGET!
            if raw_clear[opp_i] >= sorted_c[0] * 0.82:
                return None, None, loc.status, loc.player_minimap_xy, loc.player_grid_xy, cand_dicts, None, "NO_TARGET"

        best_score = -1.0
        best_vec: Optional[Tuple[float, float]] = None
        best_move_xy: Optional[Tuple[int, int]] = None

        for i in range(n_rays):
            smooth_c = (
                0.22 * raw_clear[(i - 1) % n_rays]
                + 0.56 * raw_clear[i]
                + 0.22 * raw_clear[(i + 1) % n_rays]
            )
            min_clear = (player_r + 2) if has_objective else (player_r + 6)
            if smooth_c <= min_clear:
                continue

            vx, vy = math.cos(angles[i]), math.sin(angles[i])
            # Aspect-preserving playfield projection + FULL corridor, endpoint & ±6px jitter verification (P0 & P3)!
            # Unwalkable points get ZERO score (hard reject, never weight 0.25!).
            verified_xy: Optional[Tuple[int, int]] = None
            for step_frac in (0.28, 0.21, 0.15):
                cand_x, cand_y = project_heading_to_playfield(vx, vy, w, h, step_fraction_min_dim=step_frac)
                ok_seg, _ = verify_corridor_and_endpoint_walkable(
                    arr, cx, cy, cand_x, cand_y,
                    point_checker=self.is_playfield_point_walkable,
                    jitter_px=6.0,
                )
                if ok_seg:
                    verified_xy = (cand_x, cand_y)
                    break
            if verified_xy is None:
                continue

            left_flank = min(raw_clear[(i - 2) % n_rays], raw_clear[(i - 3) % n_rays])
            right_flank = min(raw_clear[(i + 2) % n_rays], raw_clear[(i + 3) % n_rays])
            in_mapped_corridor = (left_flank < max_dist * 0.90) or (right_flank < max_dist * 0.90)
            corridor_mult = 1.0 if in_mapped_corridor else 0.55

            if bias is not None:
                align = vx * bias[0] + vy * bias[1]
                if has_objective and align < 0.0:
                    backtrack_mult = 0.15
                elif align < -0.35:
                    backtrack_mult = 0.28
                else:
                    backtrack_mult = 1.0
                align_weight = 2.40 if has_objective else 0.75
                align_factor = 1.0 + align_weight * max(-0.5, align)
            else:
                backtrack_mult = 1.0
                align_factor = 1.0

            # When heading toward a visible objective at obj_dist, cap clearance credit at obj_dist + 6
            # so a ray that is 100% clear all the way to the gate is not outscored by empty void beyond the gate!
            eff_clear = min(smooth_c, obj_dist + 6.0) if (has_objective and obj_dist is not None) else smooth_c
            score = eff_clear * corridor_mult * backtrack_mult * align_factor
            if score > best_score:
                best_score = score
                best_vec = (round(vx, 3), round(vy, 3))
                best_move_xy = verified_xy

        if best_vec is not None:
            self._last_corridor_heading = best_vec
        final_target_status = "LOCKED" if has_objective else "NO_TARGET"
        return (
            best_vec,
            best_move_xy,
            loc.status,
            loc.player_minimap_xy,
            loc.player_grid_xy,
            cand_dicts,
            selected_id,
            final_target_status,
        )

    def _compute_poe2_minimap_corridor(
        self,
        arr: np.ndarray,
        preferred_heading: Optional[Tuple[float, float]] = None,
    ) -> Optional[Tuple[float, float]]:
        """Backward-compatible wrapper returning the verified heading vector from _compute_poe2_safe_navigation().
        Hàm bao tương thích ngược trả về vector hướng đi an toàn đã kiểm duyệt hành lang & mục tiêu.
        """
        vec, *_ = self._compute_poe2_safe_navigation(arr, preferred_heading=preferred_heading)
        return vec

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
        shared_arr: Optional[np.ndarray] = None,
    ) -> Optional[Tuple[int, int, float]]:
        """Ultra-fast (<2ms CPU even at 4K) 8-sector directional detector for incoming hits, combat effects & ground crawlers.
        Cảm biến siêu nhanh (<2ms CPU kể cả ở 4K) dùng lát cắt bước NumPy không sao chép, loại bỏ nhiễu thác nước.
        """
        if shared_arr is not None:
            ah, aw, _ = shared_arr.shape
            sy = max(1, ah // 180)
            sx = max(1, aw // 320)
            small = shared_arr[::sy, ::sx].astype(np.int16)
            sh, sw, _ = small.shape
        else:
            sw, sh = 320, 180
            small = np.asarray(rgb.resize((sw, sh), Image.Resampling.BILINEAR), dtype=np.int16)
        prev = self._prev_combat_small
        self._prev_combat_small = small
        if prev is None or prev.shape != small.shape:
            return None

        diff = np.abs(small - prev).mean(axis=2)  # [180, 320] frame-to-frame motion/hit burst
        # High-energy combat effects: blood splatter flashes, impact sparks, glowing projectiles/AoE rings
        r_ch, g_ch, b_ch = small[:, :, 0], small[:, :, 1], small[:, :, 2]
        # Mask out foaming blue-white river rapids / waterfalls that constantly animate at 60 FPS
        # Loại bỏ hoàn toàn nhiễu chuyển động của thác nước / sông bọt trắng xanh để không bao giờ kéo lệch chuột chém xuống nước!
        river_water_mask = (b_ch > 108) & ((b_ch - r_ch) > 10)
        hit_fx = (
            ((r_ch > 155) & ((r_ch - np.maximum(g_ch, b_ch)) > 65))  # crimson blood/slash flash
            | ((r_ch > 210) & (g_ch > 185) & (b_ch > 140))            # bright impact spark / spell projectile
        )
        energy_map = np.where(river_water_mask, 0.0, diff + np.where(hit_fx & (diff > 10.0), 22.0, 0.0))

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
    def detect_poe2_side_panel_open(arr: np.ndarray) -> bool:
        """Detect PoE 2 left/right UI side panels ('SKILLS' on left or 'INVENTORY' on right) via gold header + red X button.
        Nhận diện bảng SKILLS (bên trái) hoặc INVENTORY (bên phải) qua biểu ngữ vàng + nút X đỏ (0.00% báo nhầm khi đánh quái máu thấp).
        Calibrated on live seg01_t000s.png: open=[gold 0.08, redX 0.04] vs normal/low-HP=[0.00, 0.00] (TASK-057).
        """
        h, w, _ = arr.shape
        if h < 120 or w < 240:
            return False

        def _box_ratio(y1: float, y2: float, x1: float, x2: float, is_red: bool) -> float:
            patch = arr[int(h * y1):int(h * y2), int(w * x1):int(w * x2)]
            if patch.size == 0:
                return 0.0
            r = patch[:, :, 0].astype(np.int16)
            g = patch[:, :, 1].astype(np.int16)
            b = patch[:, :, 2].astype(np.int16)
            if is_red:
                return float((((r - np.maximum(g, b)) > 45) & (r > 105)).mean())
            return float(((r > 125) & (g > 95) & (b < 85) & ((r - b) > 45)).mean())

        left_open = _box_ratio(0.045, 0.080, 0.11, 0.23, False) > 0.030 and _box_ratio(0.048, 0.078, 0.316, 0.336, True) > 0.015
        right_open = _box_ratio(0.045, 0.080, 0.77, 0.89, False) > 0.030 and _box_ratio(0.048, 0.078, 0.972, 0.992, True) > 0.015
        return bool(left_open or right_open)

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
        if dark_ratio > 0.58 and float(orange_btn.mean()) > 0.28:
            return True
        # Short and tall menu variants share evenly spaced dividers. Hai menu có các vạch cách đều.
        if dark_ratio <= .58:
            return False
        panel = arr[int(.23*h):int(.53*h), int(.425*w):int(.575*w)].astype(np.int16)
        pr, pg, pb = panel.transpose(2, 0, 1)
        lines = ((pr > 44) & (pg > 34) & (pr - pb > 12)).mean(axis=1) > .67
        rows = np.flatnonzero(lines & ~np.roll(lines, 1))
        gaps = np.diff(rows)
        return bool(np.sum((gaps > .031*h) & (gaps < .049*h)) >= 4)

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
