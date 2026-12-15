"""
Keep-Awake Guard & Continuous Auto-Loop Process Watchdog (TASK-052).
Bộ canh gác (Watchdog) chống ngủ quên màn hình/hệ thống và giám sát vòng lặp chạy auto liên tục
cho đến khi người dùng tự dừng (phím F9 hoặc tệp tín hiệu dừng).
"""

from __future__ import annotations

import ctypes
import json
import os
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from .win32_input import is_hotkey_pressed


# Windows SetThreadExecutionState flags to keep display & system awake during auto-play
# Cờ Windows API giữ màn hình và hệ thống luôn tỉnh trong quá trình chạy auto
ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001
ES_DISPLAY_REQUIRED = 0x00000002


class KeepAwakeGuard:
    """Context manager preventing Windows display/system sleep while the AI Agent is running.
    Trình bảo vệ chống ngủ màn hình và chống sleep hệ thống Windows trong suốt phiên auto.
    """

    def __init__(self, enabled: bool = True):
        self.enabled = bool(enabled)
        self.active = False

    def acquire(self) -> bool:
        """Enable keep-awake execution state / Kích hoạt chế độ giữ máy luôn tỉnh."""
        if not self.enabled or os.name != "nt":
            self.active = False
            return False
        try:
            res = ctypes.windll.kernel32.SetThreadExecutionState(
                ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED
            )
            self.active = bool(res)
            return self.active
        except Exception:
            self.active = False
            return False

    def release(self) -> None:
        """Restore normal Windows power management / Khôi phục chế độ tiết kiệm điện bình thường."""
        if os.name == "nt" and self.active:
            try:
                ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS)
            except Exception:
                pass
        self.active = False

    def __enter__(self) -> "KeepAwakeGuard":
        self.acquire()
        return self

    def __exit__(self, _exc_type: Any, _exc_val: Any, _exc_tb: Any) -> None:
        self.release()


def write_heartbeat(heartbeat_path: Path, payload: Dict[str, Any]) -> None:
    """Atomically write worker heartbeat telemetry JSON with Windows sharing-lock retry.
    Ghi tệp nhịp tim JSON nguyên tử có cơ chế thử lại an toàn khi Windows khóa đọc đồng thời.
    """
    heartbeat_path.parent.mkdir(parents=True, exist_ok=True)
    enriched = dict(payload)
    enriched["updated_epoch"] = round(time.time(), 3)
    text = json.dumps(enriched, indent=2, ensure_ascii=False)
    tmp_path = heartbeat_path.with_suffix(".tmp")
    for attempt in range(5):
        try:
            tmp_path.write_text(text, encoding="utf-8")
            tmp_path.replace(heartbeat_path)
            return
        except OSError:
            time.sleep(0.025 * (attempt + 1))
    try:
        heartbeat_path.write_text(text, encoding="utf-8")
    except OSError:
        pass


def read_heartbeat(heartbeat_path: Path) -> Optional[Dict[str, Any]]:
    """Read latest heartbeat JSON safely / Đọc tệp nhịp tim mới nhất một cách an toàn."""
    if not heartbeat_path.is_file():
        return None
    try:
        return json.loads(heartbeat_path.read_text(encoding="utf-8"))
    except Exception:
        return None


class AgentWatchdog:
    """Supervises a continuous or timed auto-play worker: prevents sleep, detects stalls/crashes, and restarts cleanly.
    Bộ giám sát Watchdog điều phối worker chạy liên tục hoặc theo thời lượng: chống ngủ quên,
    phát hiện treo/sập qua heartbeat và tự khởi động lại an toàn cho tới khi người dùng dừng (F9 / stop-flag).
    """

    def __init__(
        self,
        heartbeat_path: Path,
        stop_flag_path: Path,
        stall_timeout_s: float = 55.0,
        poll_interval_s: float = 2.0,
        emergency_hotkey: str = "f9",
        max_restarts: int = 20,
    ):
        self.heartbeat_path = Path(heartbeat_path)
        self.stop_flag_path = Path(stop_flag_path)
        self.stall_timeout_s = max(5.0, float(stall_timeout_s))
        self.poll_interval_s = max(0.2, float(poll_interval_s))
        self.emergency_hotkey = emergency_hotkey.lower()
        self.max_restarts = max(0, int(max_restarts))
        self.restarts = 0
        self.events: List[Dict[str, Any]] = []

    def should_stop(self) -> Optional[str]:
        """Check explicit user stop triggers (stop flag file or global emergency hotkey F9).
        Kiểm tra tín hiệu dừng từ người dùng (tệp cờ dừng hoặc phím tắt khẩn cấp F9).
        """
        if self.stop_flag_path.is_file():
            return "STOP_FLAG_FILE"
        if is_hotkey_pressed(self.emergency_hotkey):
            return f"HOTKEY_{self.emergency_hotkey.upper()}"
        return None

    def is_heartbeat_stalled(self, started_epoch: float, now_epoch: Optional[float] = None) -> bool:
        """Return True if worker has failed to update heartbeat within stall_timeout_s.
        Trả về True nếu worker không cập nhật nhịp tim vượt quá ngưỡng thời gian chờ.
        """
        now = time.time() if now_epoch is None else float(now_epoch)
        hb = read_heartbeat(self.heartbeat_path)
        last_ts = float(hb.get("updated_epoch", started_epoch)) if hb else started_epoch
        return (now - last_ts) > self.stall_timeout_s

    def run_supervised_command(
        self,
        cmd: Sequence[str],
        cwd: Optional[Path] = None,
        segment_timeout_s: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Launch one worker command under Watchdog supervision; auto-restart on crash or heartbeat stall.
        Khởi chạy một tiến trình worker dưới sự giám sát của Watchdog; tự khởi động lại khi sập hoặc treo.
        """
        seg_start = time.monotonic()
        stop_reason: Optional[str] = None
        last_returncode = 0

        with KeepAwakeGuard(enabled=True):
            while True:
                stop_reason = self.should_stop()
                if stop_reason:
                    break
                if segment_timeout_s is not None and (time.monotonic() - seg_start) >= segment_timeout_s:
                    break

                # Refresh heartbeat baseline right before spawn
                launch_epoch = time.time()
                write_heartbeat(self.heartbeat_path, {"status": "launching", "cmd": list(cmd)[:4]})
                proc = subprocess.Popen(list(cmd), cwd=str(cwd) if cwd else None)
                self.events.append({"t": round(time.time(), 1), "event": "WORKER_STARTED", "pid": proc.pid})

                stalled = False
                while proc.poll() is None:
                    stop_reason = self.should_stop()
                    if stop_reason:
                        proc.terminate()
                        try:
                            proc.wait(timeout=8)
                        except subprocess.TimeoutExpired:
                            proc.kill()
                        break
                    if segment_timeout_s is not None and (time.monotonic() - seg_start) >= (segment_timeout_s + 45.0):
                        proc.terminate()
                        try:
                            proc.wait(timeout=8)
                        except subprocess.TimeoutExpired:
                            proc.kill()
                        break
                    if self.is_heartbeat_stalled(launch_epoch):
                        stalled = True
                        self.events.append({"t": round(time.time(), 1), "event": "WORKER_STALLED_RESTART", "pid": proc.pid})
                        proc.terminate()
                        try:
                            proc.wait(timeout=6)
                        except subprocess.TimeoutExpired:
                            proc.kill()
                        break
                    time.sleep(self.poll_interval_s)

                last_returncode = int(proc.returncode or 0)
                if stop_reason:
                    break
                if not stalled and last_returncode == 0:
                    self.events.append({"t": round(time.time(), 1), "event": "WORKER_COMPLETED_OK", "pid": proc.pid})
                    break
                # P0 Rule: NEVER auto-restart a session that intentionally stopped/paused for human review!
                # Luật P0: Tuyệt đối không khởi động lại phiên đã chủ động dừng hoặc chuyển sang PAUSE_REVIEW.
                hb_after = read_heartbeat(self.heartbeat_path) or {}
                hb_status = str(hb_after.get("status") or "").lower()
                if last_returncode == 2 or hb_status in ("paused_review", "user_stopped", "completed_goal", "stopped"):
                    stop_reason = f"INTENTIONAL_STOP({hb_status or f'rc={last_returncode}'})"
                    self.events.append({"t": round(time.time(), 1), "event": "WORKER_INTENTIONAL_STOP_NO_RESTART", "pid": proc.pid, "reason": stop_reason})
                    break

                # Worker crashed or stalled -> restart if budget remains
                self.restarts += 1
                self.events.append({
                    "t": round(time.time(), 1),
                    "event": "WORKER_RESTARTING",
                    "returncode": last_returncode,
                    "stalled": stalled,
                    "restart_count": self.restarts,
                })
                if self.restarts > self.max_restarts:
                    stop_reason = "MAX_RESTARTS_EXCEEDED"
                    break
                time.sleep(2.0)

        return {
            "ok": stop_reason is None and last_returncode == 0,
            "stop_reason": stop_reason,
            "returncode": last_returncode,
            "restarts": self.restarts,
            "elapsed_s": round(time.monotonic() - seg_start, 2),
            "events": list(self.events),
        }
