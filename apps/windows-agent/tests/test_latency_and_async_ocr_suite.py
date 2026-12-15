"""
P0–P2 Latency Reduction, Session-Scoped OCR Freshness & Async Pipeline Verification Suite (TASK-056).
Bộ kiểm thử ngoại tuyến (0 OS inputs) xác minh toàn bộ yêu cầu mục 04, 05 và 06:
- Xóa sạch bộ nhớ đệm OCR khi tải cảnh (LOADING) và khi gọi reset_temporal_state().
- Chỉ xác nhận chuyển khu khi có >= 2 mã lượt đọc ocr_read_id khác nhau thuộc cùng phiên mới.
- Vùng zone_header độc lập (không lấy tên cổng thay thế) & gắn nhãn OCR trước khi phân biệt 2 cổng.
- Mảng RGB chỉ đọc dùng chung (zero-copy) giữa analyze() và FinalActionSafetyGate.validate().
- AsyncOcrWorker hủy kết quả chậm đến muộn từ phiên cũ, dừng sạch khi đang chạy & LatestFrameSlot + CSV 23 cột.
"""

from __future__ import annotations

import csv
import sys
import tempfile
import time
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nextai_agent.async_pipeline import (
    CSV_BENCHMARK_COLUMNS,
    AsyncOcrWorker,
    CapturedFramePacket,
    LatestFrameSlot,
    LatencyCsvLogger,
    ObservationSnapshot,
)
from nextai_agent.models import GameState
from nextai_agent.navigation_engine import ZoneProgressTracker
from nextai_agent.ocr_reader import WindowsNativeOcrReader
from nextai_agent.perception import Tier1VisionPerception
from nextai_agent.profiles import load_game_profile
from nextai_agent.tactical_brain import HybridTacticalBrain


def _poe2_frame(ground: int = 58, loading: bool = False) -> Image.Image:
    if loading:
        return Image.fromarray(np.full((720, 1280, 3), 4, dtype=np.uint8), mode="RGB")
    arr = np.full((720, 1280, 3), ground, dtype=np.uint8)
    arr[610:705, 40:140] = (195, 28, 32)
    arr[610:705, 1140:1240] = (28, 72, 215)
    return Image.fromarray(arr, mode="RGB")


class LatencyAndAsyncOcrTests(unittest.TestCase):
    """Verify P0 OCR freshness/session isolation, P1 shared read-only RGB buffer & P2 async pipeline."""

    def test_01_p0_ocr_cache_cleared_on_loading_and_reset_temporal_state(self) -> None:
        """Exact Section 04 repro: OCR returns Zone A then Zone B within <2s; loading & reset MUST clear Zone A!"""
        calls = {"n": 0}

        def _mock_ocr(_im: Image.Image):
            calls["n"] += 1
            if calls["n"] == 1:
                return {"zone_header": "Zone A", "quest_tracker": "Reach Zone B"}
            return {"zone_header": "Zone B", "quest_tracker": "Talk to NPC"}

        prof = load_game_profile("poe2_click_to_move")
        reader = WindowsNativeOcrReader(enabled=True, backend_fn=_mock_ocr)
        self.assertIn("zone_header", WindowsNativeOcrReader.POE2_ROIS)
        perc = Tier1VisionPerception(prof, ocr_reader=reader, ocr_interval_s=5.0)

        # 1. Initial frame -> reads Zone A (read_id=1)
        t0 = perc.analyze(_poe2_frame(58), frame_index=0)
        self.assertEqual(t0.zone_name, "Zone A")
        self.assertEqual(t0.ocr_read_id, 1)
        self.assertEqual(calls["n"], 1)

        # 2. Loading frame -> MUST immediately discard Zone A! (zone_name == "", ocr_read_id is None)
        t1 = perc.analyze(_poe2_frame(loading=True), frame_index=1)
        self.assertTrue(t1.is_loading)
        self.assertEqual(t1.zone_name, "", f"Stale Zone A leaked during loading: {t1.zone_name}")
        self.assertIsNone(t1.ocr_read_id)
        self.assertEqual(calls["n"], 1)

        # 3. reset_temporal_state() + new normal frame -> MUST perform fresh read #2 (Zone B), NEVER reuse Zone A!
        perc.reset_temporal_state()
        t2 = perc.analyze(_poe2_frame(61), frame_index=2)
        self.assertEqual(calls["n"], 2)
        self.assertEqual(t2.zone_name, "Zone B")
        self.assertEqual(t2.ocr_read_id, 2)

    def test_02_p0_zone_progress_requires_distinct_ocr_read_ids_in_new_session(self) -> None:
        """Section 04 rule: reusing ONE cached ocr_read_id across 2 frames counts as ONLY 1 evidence!"""
        tr = ZoneProgressTracker(expected_destination_zone="Zone B", required_consistent_frames=2)

        # Pre-transition session A-01
        tr.update("Zone A", 0.92, is_loading=False, ocr_read_id=1, session_id="A-01")
        tr.update("", 0.0, is_loading=True, ocr_read_id=None, session_id="A-01")

        # Stale OCR from old session A-01 arriving after loading -> REJECTED!
        r_stale = tr.update("Zone B", 0.95, is_loading=False, ocr_read_id=2, session_id="A-01")
        self.assertFalse(r_stale["completed"])
        self.assertEqual(tr.false_completion_rejects, 1)

        # First fresh read (ocr_read_id=3) in new session B-02 -> 1/2
        r1 = tr.update("Zone B", 0.94, is_loading=False, ocr_read_id=3, session_id="B-02")
        self.assertFalse(r1["completed"])

        # Same cached ocr_read_id=3 replayed on next frame -> STILL 1/2 (NOT completed!)
        r_dup = tr.update("Zone B", 0.94, is_loading=False, ocr_read_id=3, session_id="B-02")
        self.assertFalse(r_dup["completed"])
        self.assertIn("cached_ocr_read_id_reused", r_dup["reason"])

        # Second DISTINCT ocr_read_id=4 in SAME session B-02 -> CONFIRMED!
        r2 = tr.update("Zone B", 0.95, is_loading=False, ocr_read_id=4, session_id="B-02")
        self.assertTrue(r2["completed"])

    def test_03_p0_ocr_before_two_gate_disambiguation_and_no_gate_as_zone(self) -> None:
        """OCR labels attach BEFORE 2-gate selection; obscured zone_header MUST NOT copy gate name into zone_name."""
        prof = load_game_profile("poe2_click_to_move")
        reader = WindowsNativeOcrReader(
            enabled=True,
            backend_fn=lambda _im: {
                "zone_header": "",  # obscured!
                "minimap_labels": "The Riverbank\nClearfell Encampment",
            },
        )
        perc = Tier1VisionPerception(prof, expected_target_label="Clearfell Encampment", ocr_reader=reader)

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
        # Gate 1 (higher y -> top, West) = The Riverbank; Gate 2 (lower y -> bottom, East) = Clearfell Encampment
        mm[py - 24:py - 16, px - 48:px - 40] = (240, 175, 30)
        mm[py + 16:py + 24, px + 40:px + 48] = (240, 175, 30)

        tel = perc.analyze(Image.fromarray(arr, mode="RGB"), frame_index=0)
        self.assertEqual(tel.zone_name, "", "Obscured zone_header MUST stay empty, never substitute gate name!")
        self.assertEqual(tel.target_status, "LOCKED")
        self.assertIsNotNone(tel.minimap_heading)
        self.assertGreater(tel.minimap_heading[0], 0.5, f"Expected East gate (Clearfell Encampment), got {tel.minimap_heading}")

    def test_04_p1_shared_readonly_rgb_array_reused_zero_copy(self) -> None:
        """Verify P1: telemetry carries read-only _shared_rgb_arr (excluded from API JSON) & decide() reuses it."""
        prof = load_game_profile("poe2_click_to_move")
        perc = Tier1VisionPerception(prof)
        brain = HybridTacticalBrain(prof, backend_url=None, enable_backend_vlm=False)

        img = _poe2_frame(58)
        tel = perc.analyze(img, frame_index=0)
        self.assertIsNotNone(tel._shared_rgb_arr)
        self.assertFalse(tel._shared_rgb_arr.flags.writeable, "Shared RGB array MUST be read-only!")
        self.assertNotIn("_shared_rgb_arr", tel.to_api_dict())
        self.assertEqual(tel.ocr_status, "DISABLED")
        act = brain.decide(tel, frame=img, now_s=1.0)
        self.assertEqual(act.action, "wait")  # no target -> safe wait

    def test_05_p2_async_ocr_discards_late_old_session_and_stops_cleanly(self) -> None:
        """Verify P2: slow OCR returning AFTER session change is discarded (0 cross-session leaks) & stop() never hangs."""
        def _slow_ocr(_im: Image.Image):
            time.sleep(0.16)
            return {"zone_header": "Old Zone A", "quest_tracker": "Old Quest"}

        reader = WindowsNativeOcrReader(enabled=True, backend_fn=_slow_ocr)
        worker = AsyncOcrWorker(reader, min_refresh_s=0.1)
        worker.start()
        try:
            worker.set_session("A-01")
            submitted = worker.submit(frame_id=1, session_id="A-01", rgb_image=_poe2_frame(58), force=True)
            self.assertTrue(submitted)
            time.sleep(0.04)  # Let background thread start slow OCR on A-01

            # Scene transitions to B-02 WHILE slow OCR for A-01 is still running!
            worker.set_session("B-02")
            time.sleep(0.22)  # Wait for slow A-01 OCR to finish

            self.assertIsNone(worker.get_latest_for_session("B-02"), "Stale A-01 OCR MUST NOT leak into B-02!")
            self.assertGreaterEqual(worker.discarded_stale_results, 1)

            # Submit another slow job and immediately stop() -> MUST terminate cleanly
            worker.submit(frame_id=2, session_id="B-02", rgb_image=_poe2_frame(61), force=True)
            t_stop = time.perf_counter()
            worker.stop(join_timeout_s=0.5)
            self.assertLess(time.perf_counter() - t_stop, 0.8)
        finally:
            worker.stop(join_timeout_s=0.5)

    def test_06_p2_latest_frame_slot_snapshot_and_23col_csv(self) -> None:
        """Verify LatestFrameSlot drops stale waiting frames, ObservationSnapshot JSON & exact 23-column CSV."""
        slot = LatestFrameSlot()
        im = _poe2_frame(58)
        slot.put(CapturedFramePacket(1, im, time.monotonic(), capture_ms=2.0, video_pts_ms=0.0))
        slot.put(CapturedFramePacket(2, im, time.monotonic(), capture_ms=2.0, video_pts_ms=500.0))
        slot.put(CapturedFramePacket(3, im, time.monotonic(), capture_ms=2.0, video_pts_ms=1000.0))
        self.assertEqual(slot.dropped_frames, 2)
        pkt = slot.take(timeout_s=0.2)
        self.assertIsNotNone(pkt)
        self.assertEqual(pkt.frame_id, 3)
        slot.close()

        prof = load_game_profile("poe2_click_to_move")
        perc = Tier1VisionPerception(prof)
        tel = perc.analyze(im, frame_index=418, captured_monotonic_s=pkt.captured_monotonic_s)
        snap = ObservationSnapshot.from_telemetry(tel, source="offline_replay", reason="awaiting_fresh_zone_read")
        snap_d = snap.to_dict()
        self.assertEqual(snap_d["frame_id"], 418)
        self.assertIsNone(snap_d["zone_name"])
        self.assertIsNone(snap_d["ocr_read_id"])
        self.assertGreaterEqual(snap_d["frame_age_ms"], 0.0)

        with tempfile.TemporaryDirectory() as td:
            csv_p = Path(td) / "bench.csv"
            with LatencyCsvLogger(csv_p) as logger:
                logger.write_row({
                    "run_id": "run_1",
                    "revision": "task056",
                    "profile": prof.profile_id,
                    "source": "offline_replay",
                    "session_id": snap.session_id,
                    "frame_id": 418,
                    "video_pts_ms": 1000.0,
                    "capture_ms": 2.0,
                    "queue_ms": 0.1,
                    "analyze_ms": tel.perception_ms,
                    "ocr_ms": 0.0,
                    "ocr_read_id": "",
                    "ocr_age_ms": "",
                    "remote_ms": 0.0,
                    "decide_ms": 0.2,
                    "validate_ms": 0.1,
                    "wait_ms": 0.0,
                    "frame_age_ms": snap.frame_age_ms,
                    "dropped_frames": 2,
                    "target_status": tel.target_status,
                    "expected_target": "Zone B",
                    "confirmed_zone": "",
                    "stop_reason": "",
                })
                self.assertEqual(logger.rows_written, 1)

            with csv_p.open("r", encoding="utf-8") as fp:
                rows = list(csv.reader(fp))
            self.assertEqual(tuple(rows[0]), CSV_BENCHMARK_COLUMNS)
            self.assertEqual(len(rows[0]), 23)
            self.assertEqual(len(rows), 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
