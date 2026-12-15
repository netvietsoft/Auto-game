"""
P2 Asynchronous Latest-Frame Pipeline, Session-Scoped Background OCR Worker & 23-Column Latency CSV Logger (TASK-056).
Kiến trúc tách luồng P2 không chặn vòng quan sát chính:
- LatestFrameSlot: bộ đệm 1 khung mới nhất (nếu bộ phân tích bận thì ghi đè khung chờ & đếm dropped_frames, không sửa buffer đang xử lý).
- AsyncOcrWorker: luồng nền đọc OCR độc lập (giới hạn 1 tác vụ chờ, chỉ đọc lại khi vùng chữ thay đổi / hết hạn / đổi phiên,
  tự hủy kết quả đến muộn thuộc phiên cũ và dừng sạch ngay khi có lệnh stop).
- ObservationSnapshot: bản ghi trạng thái chuẩn hóa theo đồng hồ đơn điệu (frame_age_ms, ocr_read_id, ocr_age_ms, session_id).
- LatencyCsvLogger: ghi CSV 23 cột chuẩn theo phụ lục (không ghi tài khoản, khóa API hay nội dung chat).
"""

from __future__ import annotations

import csv
import hashlib
import threading
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image

from .models import HudTelemetry
from .ocr_reader import OcrHudReading, WindowsNativeOcrReader


CSV_BENCHMARK_COLUMNS: Tuple[str, ...] = (
    "run_id",
    "revision",
    "profile",
    "source",
    "session_id",
    "frame_id",
    "video_pts_ms",
    "capture_ms",
    "queue_ms",
    "analyze_ms",
    "ocr_ms",
    "ocr_read_id",
    "ocr_age_ms",
    "remote_ms",
    "decide_ms",
    "validate_ms",
    "wait_ms",
    "frame_age_ms",
    "dropped_frames",
    "target_status",
    "expected_target",
    "confirmed_zone",
    "stop_reason",
)


@dataclass(frozen=True)
class CapturedFramePacket:
    """Immutable captured frame packet tagged with monotonic capture time & video PTS.
    Gói khung hình bất biến gắn mã khung, thời điểm thu đơn điệu và mốc thời gian video.
    """

    frame_id: int
    image: Image.Image
    captured_monotonic_s: float
    capture_ms: float = 0.0
    video_pts_ms: float = 0.0
    source: str = "offline_replay"


@dataclass
class ObservationSnapshot:
    """Unified state snapshot for a single observation (Section 05 schema).
    Bản ghi trạng thái thống nhất cho mỗi lượt quan sát (trường trống = None biểu thị chưa xác minh).
    """

    session_id: str
    frame_id: int
    source: str
    frame_age_ms: float
    ocr_read_id: Optional[int]
    ocr_age_ms: Optional[float]
    zone_name: Optional[str]
    quest_step: Optional[str]
    target_status: str
    reason: str
    ocr_status: str = "DISABLED"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_telemetry(
        cls,
        tel: HudTelemetry,
        source: str = "offline_replay",
        reason: str = "",
        decision_monotonic_s: Optional[float] = None,
    ) -> "ObservationSnapshot":
        """Build ObservationSnapshot from HudTelemetry using a single monotonic clock for frame_age_ms.
        Tạo bản ghi trạng thái chuẩn từ HudTelemetry dùng chung đồng hồ đơn điệu cho tuổi ảnh tại thời điểm quyết định.
        """
        now_m = time.monotonic() if decision_monotonic_s is None else float(decision_monotonic_s)
        cap_m = tel.frame_captured_monotonic_s if tel.frame_captured_monotonic_s is not None else now_m
        age_ms = round(max(0.0, (now_m - cap_m) * 1000.0), 2)
        zone_val = tel.zone_name.strip() if tel.zone_name and tel.zone_name.strip() else None
        quest_val = tel.quest_step.strip() if tel.quest_step and tel.quest_step.strip() else None
        eff_reason = reason
        if not eff_reason and zone_val is None and tel.ocr_read_id is None:
            eff_reason = "awaiting_fresh_zone_read"
        return cls(
            session_id=tel.map_session_id or "session_0",
            frame_id=tel.frame_index,
            source=source,
            frame_age_ms=age_ms,
            ocr_read_id=tel.ocr_read_id,
            ocr_age_ms=tel.ocr_age_ms,
            zone_name=zone_val,
            quest_step=quest_val,
            target_status=tel.target_status,
            reason=eff_reason or tel.detected_state.value,
            ocr_status=tel.ocr_status,
        )


class LatestFrameSlot:
    """Thread-safe latest-frame single-slot buffer: drops stale waiting frames without touching in-flight buffer.
    Bộ đệm 1 khung mới nhất an toàn đa luồng: nếu khung chờ chưa được lấy thì thay bằng khung mới và tăng dropped_frames.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._cond = threading.Condition(self._lock)
        self._pending: Optional[CapturedFramePacket] = None
        self._closed: bool = False
        self.dropped_frames: int = 0

    def put(self, packet: CapturedFramePacket) -> None:
        """Store latest frame packet, overwriting any unconsumed waiting packet (counts dropped_frames)."""
        with self._cond:
            if self._closed:
                return
            if self._pending is not None:
                self.dropped_frames += 1
            self._pending = packet
            self._cond.notify()

    def take(self, timeout_s: float = 0.25) -> Optional[CapturedFramePacket]:
        """Take the newest pending packet (returns None on timeout or close)."""
        with self._cond:
            if self._pending is None and not self._closed:
                self._cond.wait(timeout=timeout_s)
            pkt = self._pending
            self._pending = None
            return pkt

    def close(self) -> None:
        """Close slot and wake any waiting consumer cleanly."""
        with self._cond:
            self._closed = True
            self._pending = None
            self._cond.notify_all()


class AsyncOcrWorker:
    """Session-scoped background OCR worker (max 1 pending job, ROI-change dedup, stale-session discard).
    Luồng nền đọc OCR độc lập theo phiên:
    - Giới hạn tối đa 1 yêu cầu đang chờ (khung mới ghi đè yêu cầu chờ cũ).
    - Chỉ đọc lại khi vùng chữ thay đổi, hết hạn min_refresh_s hoặc đổi phiên session_id.
    - Tự hủy kết quả đến muộn thuộc phiên cũ (discarded_stale_results) và hỗ trợ dừng sạch khi đang chờ.
    """

    def __init__(
        self,
        ocr_reader: WindowsNativeOcrReader,
        min_refresh_s: float = 1.5,
    ):
        self.ocr_reader = ocr_reader
        self.min_refresh_s = max(0.05, float(min_refresh_s))
        self._lock = threading.Lock()
        self._cond = threading.Condition(self._lock)
        self._stop_event = threading.Event()
        self._current_session_id: str = "session_0"
        self._pending_job: Optional[Tuple[int, str, Image.Image, float]] = None
        self._latest_result: Optional[OcrHudReading] = None
        self._last_roi_digest: str = ""
        self._last_submit_ts: float = 0.0
        self.discarded_stale_results: int = 0
        self.completed_reads: int = 0
        self.skipped_unchanged: int = 0
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        """Start background OCR worker thread."""
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run_loop, name="nextai-async-ocr", daemon=True)
        self._thread.start()

    def stop(self, join_timeout_s: float = 1.0) -> None:
        """Signal immediate clean shutdown even if a slow OCR call is currently running."""
        self._stop_event.set()
        with self._cond:
            self._pending_job = None
            self._cond.notify_all()
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=join_timeout_s)

    def set_session(self, new_session_id: str) -> None:
        """Switch to a new map session: immediately invalidates pending & cached OCR from old session!
        Chuyển sang phiên bản đồ mới: xóa ngay bộ nhớ đệm & yêu cầu chờ thuộc phiên cũ.
        """
        with self._cond:
            if new_session_id != self._current_session_id:
                self._current_session_id = new_session_id
                self._latest_result = None
                self._pending_job = None
                self._last_roi_digest = ""
                self._last_submit_ts = 0.0
                self._cond.notify_all()

    @staticmethod
    def _compute_text_roi_digest(img: Image.Image) -> str:
        """Fast lightweight digest over the top-right zone/quest HUD strip to skip identical frames."""
        w, h = img.size
        crop = img.crop((int(w * 0.73), int(h * 0.01), w, int(h * 0.44)))
        small = np.asarray(crop.resize((64, 32), Image.Resampling.NEAREST), dtype=np.uint8)
        # Quantize by 16 to ignore 1-LSB video compression jitter
        quant = (small >> 4).tobytes()
        return hashlib.blake2b(quant, digest_size=8).hexdigest()

    def submit(
        self,
        frame_id: int,
        session_id: str,
        rgb_image: Image.Image,
        captured_monotonic_s: Optional[float] = None,
        force: bool = False,
    ) -> bool:
        """Submit frame to background OCR if text ROI changed, expired, or new session started.
        Gửi khung vào luồng OCR nền nếu vùng chữ thay đổi, hết hạn hoặc phiên mới bắt đầu.
        """
        if self._stop_event.is_set() or not self.ocr_reader.enabled:
            return False
        cap_ts = time.monotonic() if captured_monotonic_s is None else float(captured_monotonic_s)
        digest = self._compute_text_roi_digest(rgb_image)
        now = time.monotonic()

        with self._cond:
            if session_id != self._current_session_id:
                self._current_session_id = session_id
                self._latest_result = None
                self._last_roi_digest = ""
                self._last_submit_ts = 0.0

            expired = (now - self._last_submit_ts) >= self.min_refresh_s
            changed = digest != self._last_roi_digest
            if not force and not changed and not expired:
                self.skipped_unchanged += 1
                return False

            # Copy only tiny image reference (immutable PIL image) into the single pending slot
            self._last_roi_digest = digest
            self._last_submit_ts = now
            self._pending_job = (frame_id, session_id, rgb_image.copy(), cap_ts)
            self._cond.notify()
            return True

    def get_latest_for_session(self, session_id: str) -> Optional[OcrHudReading]:
        """Return latest OCR result ONLY if it matches session_id (never leaks cross-session text!)."""
        with self._lock:
            if self._latest_result is not None and self._latest_result.session_id == session_id:
                return self._latest_result
            return None

    def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            with self._cond:
                while self._pending_job is None and not self._stop_event.is_set():
                    self._cond.wait(timeout=0.15)
                if self._stop_event.is_set():
                    break
                job = self._pending_job
                self._pending_job = None

            if job is None:
                continue
            frame_id, job_session, img, cap_ts = job
            reading = self.ocr_reader.read_hud(
                img,
                source_frame_id=frame_id,
                session_id=job_session,
                captured_monotonic_s=cap_ts,
            )

            with self._lock:
                # Discard late OCR result if session changed OR worker was stopped while OCR was in flight!
                if self._stop_event.is_set() or job_session != self._current_session_id:
                    self.discarded_stale_results += 1
                    continue
                if reading.available:
                    self._latest_result = reading
                    self.completed_reads += 1


class LatencyCsvLogger:
    """Writes the exact 23-column non-overlapping stage-latency CSV specified in Section 06 / Appendix.
    Ghi tệp CSV 23 cột đo độ trễ từng công đoạn (không cộng chồng các bước lồng nhau, không lưu bí mật/chat).
    """

    def __init__(self, csv_path: Path):
        self.csv_path = Path(csv_path)
        self.csv_path.parent.mkdir(parents=True, exist_ok=True)
        self._rows_written = 0
        self._fp = self.csv_path.open("w", newline="", encoding="utf-8")
        self._writer = csv.DictWriter(self._fp, fieldnames=list(CSV_BENCHMARK_COLUMNS))
        self._writer.writeheader()

    def write_row(self, row: Dict[str, Any]) -> None:
        sanitized = {col: row.get(col, "") for col in CSV_BENCHMARK_COLUMNS}
        self._writer.writerow(sanitized)
        self._rows_written += 1

    def close(self) -> None:
        try:
            self._fp.flush()
            self._fp.close()
        except Exception:
            pass

    @property
    def rows_written(self) -> int:
        return self._rows_written

    def __enter__(self) -> "LatencyCsvLogger":
        return self

    def __exit__(self, _exc_type: Any, _exc_val: Any, _exc_tb: Any) -> None:
        self.close()
