"""Coordinate exclusive controller leases. Điều phối quyền điều khiển giữa hai bộ chơi."""
from __future__ import annotations

import argparse
import json
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Optional

ROOT = Path.home() / "Library/Application Support/AutoGame/poe2_click_to_move/progress"


class SkyAdapter:
    """Call an installed, trusted Skydive bridge. Gọi cầu nối Skydive đã cài trên máy."""

    def __init__(self, executable: Path):
        self.executable = executable.resolve()

    def request(self, operation: str) -> dict[str, Any]:
        """Require an explicit response. Luôn cần phản hồi xác nhận."""
        payload: dict[str, Any] = {"protocol": 1}
        if operation == "start":
            from .core_loader import StagePlaybookStore
            from .poe2_memory import briefing
            payload["briefing"] = briefing(StagePlaybookStore(), "poe2_click_to_move")
        result = subprocess.run([str(self.executable), operation], input=json.dumps(payload), capture_output=True,
                                text=True, timeout=30, check=True)
        response = json.loads(result.stdout)
        if not isinstance(response, dict) or type(response.get("active")) is not bool:
            raise ValueError("invalid bridge response")
        if operation == "stop" and not response["active"]:
            from .core_loader import StagePlaybookStore
            from .poe2_memory import read_observations
            from .poe2_sync import ExperienceSync
            rows = response.get("observations", [])
            if not isinstance(rows, list) or len(rows) > 200000:
                raise ValueError("invalid observations")
            if rows:
                clean = read_observations(json.dumps(row) for row in rows)
                allowed = {"NAVIGATION", "COMBAT", "WAIT_TARGET", "LOOT", "DEAD", "LOADING"}
                clean = [row for row in clean if row["state"] in allowed]
                if clean:
                    StagePlaybookStore().distill_episode_reflection("poe2_click_to_move", clean, persist=True)
                    sync = ExperienceSync()
                    if sync.enabled():
                        sync.publish()
        return response


def should_switch(report: dict[str, Any], previous: Optional[dict[str, Any]], stagnant: int) -> bool:
    """Use observed failures and lack of progress. Dựa vào lỗi và tiến độ đã quan sát."""
    issue = report.get("well", {}).get("issue", "")
    if issue.startswith(("well_timeout", "well_survey_aborted", "well_interrupted")):
        return True
    if not previous:
        return False
    return stagnant >= 3 and report.get("inputs") == previous.get("inputs")


def read_report(path: Path) -> dict[str, Any]:
    """Ignore incomplete reports. Bỏ báo cáo chưa đọc được."""
    try:
        data = json.loads(path.read_text())
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def sky_process_running() -> bool:
    """Check process ownership independently. Kiểm tra tiến trình độc lập."""
    result = subprocess.run(["/usr/bin/pgrep", "-ix", "Skydive"], stdout=subprocess.DEVNULL,
                            stderr=subprocess.PIPE, timeout=3)
    if result.returncode not in (0, 1) or result.stderr:
        raise RuntimeError("cannot verify Skydive process")
    return result.returncode == 0


def stop_auto(child: subprocess.Popen[Any]) -> None:
    """Request a graceful stop so learning is saved. Dừng có trật tự để lưu kinh nghiệm."""
    if child.poll() is None:
        child.send_signal(signal.SIGTERM)
        child.wait(timeout=90)


def run(bridge: SkyAdapter, minutes: float, report_path: Path, turn_seconds: float) -> None:
    """Never start the next controller before the previous one releases input.
    Chỉ chuyển lượt sau khi bên trước xác nhận đã nhả quyền.
    """
    end = time.monotonic() + minutes * 60
    child: Optional[subprocess.Popen[Any]] = None
    sky_owned = False
    try:
        if bridge.request("status")["active"] or sky_process_running():
            raise RuntimeError("Skydive already active or open")
        while time.monotonic() < end:
            child = subprocess.Popen([sys.executable, "-B", "-m", "nextai_macos.poe2_handoff_worker",
                                      str(min(720., (end-time.monotonic())/60))])
            start = time.monotonic()
            previous: Optional[dict[str, Any]] = None
            stagnant = 0
            initial_mtime = report_path.stat().st_mtime_ns if report_path.exists() else 0
            last_mtime = initial_mtime
            while child.poll() is None and time.monotonic() < end:
                time.sleep(15)
                try:
                    mtime = report_path.stat().st_mtime_ns
                except OSError:
                    mtime = 0
                if mtime != last_mtime and mtime:
                    report = read_report(report_path)
                    stagnant = stagnant + 1 if previous and report.get("inputs") == previous.get("inputs") else 0
                    switch = should_switch(report, previous, stagnant)
                    previous, last_mtime = report, mtime
                    if report.get("pause_reason") and not str(report["pause_reason"]).startswith("well_timeout"):
                        raise RuntimeError("AutoGame requires human review")
                    if report.get("control_status") not in (None, "AI_CONTROLLING", "ai_controlling") and not switch:
                        raise RuntimeError("AutoGame released input")
                    if switch:
                        break
                if time.monotonic()-start >= turn_seconds:
                    break
            if child.poll() is not None:
                raise RuntimeError("AutoGame exited unexpectedly")
            stop_auto(child)
            child = None
            if time.monotonic() >= end:
                break
            # A worker crash or missing telemetry requires review. Lỗi không rõ cần kiểm tra.
            if previous is None:
                raise RuntimeError("AutoGame produced no fresh telemetry")
            if bridge.request("status")["active"]:
                raise RuntimeError("Skydive ownership changed")
            sky_owned = True
            if not bridge.request("start")["active"]:
                raise RuntimeError("Skydive did not confirm start")
            sky_end = min(end, time.monotonic()+turn_seconds)
            while time.monotonic() < sky_end:
                time.sleep(min(15, max(0, sky_end-time.monotonic())))
                if not bridge.request("status")["active"]:
                    break
            if bridge.request("stop")["active"] or bridge.request("status")["active"]:
                raise RuntimeError("Skydive did not confirm release")
            sky_owned = False
            if sky_process_running():
                raise RuntimeError("Skydive must quit before AutoGame resumes")
    finally:
        if child is not None:
            stop_auto(child)
        if sky_owned:
            bridge.request("stop")


def main() -> None:
    """Start with a trusted bridge executable. Dùng cầu nối đã xác minh."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sky-bridge", type=Path, help="Optional external bridge instead of the built-in Mac controller")
    parser.add_argument("--minutes", type=float, default=720)
    parser.add_argument("--turn-minutes", type=float, default=30)
    parser.add_argument("--report", type=Path, default=ROOT / "summary.json")
    args = parser.parse_args()
    if not 0 < args.minutes <= 720 or args.turn_minutes < 1:
        parser.error("invalid duration")
    try:
        if args.sky_bridge is None:
            from .poe2_hybrid import launch
            launch(args.minutes, args.turn_minutes)
        else:
            run(SkyAdapter(args.sky_bridge), args.minutes, args.report, args.turn_minutes*60)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        raise SystemExit(type(exc).__name__) from exc


if __name__ == "__main__":
    main()
