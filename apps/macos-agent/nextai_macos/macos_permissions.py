"""
macOS TCC Privacy & Permission Diagnostics (Accessibility + Screen Recording).
Bộ kiểm tra quyền bảo mật TCC trên macOS (Trợ năng / Accessibility & Ghi màn hình / Screen Recording).

Compliance Notice / Nguyên tắc tuân thủ:
- NEVER attempts to bypass macOS SIP or TCC databases.
- Calls official Apple ApplicationServices (`AXIsProcessTrusted`) and CoreGraphics
  (`CGPreflightScreenCaptureAccess`) APIs and guides the user cleanly to System Settings.
"""

from __future__ import annotations

import ctypes
import platform
import subprocess
import sys
from typing import Any, Dict, List


def is_macos() -> bool:
    """Return True when running natively on Darwin/macOS / Kiểm tra đang chạy trên macOS thật hay không."""
    return sys.platform == "darwin"


def check_accessibility_permission() -> bool:
    """Query Apple ApplicationServices `AXIsProcessTrusted()` safely.
    Kiểm tra quyền Trợ năng (Accessibility) qua API chính thức AXIsProcessTrusted().
    """
    if not is_macos():
        return False
    try:
        app_svc = ctypes.CDLL("/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices")
        app_svc.AXIsProcessTrusted.restype = ctypes.c_bool
        return bool(app_svc.AXIsProcessTrusted())
    except Exception:
        return False


def check_screen_recording_permission() -> bool:
    """Query Apple CoreGraphics `CGPreflightScreenCaptureAccess()` (macOS 10.15+).
    Kiểm tra quyền Ghi màn hình (Screen Recording) qua API chính thức CGPreflightScreenCaptureAccess().
    """
    if not is_macos():
        return False
    try:
        cg = ctypes.CDLL("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
        cg.CGPreflightScreenCaptureAccess.restype = ctypes.c_bool
        return bool(cg.CGPreflightScreenCaptureAccess())
    except Exception:
        return False


def request_screen_recording_permission() -> bool:
    """Trigger the official macOS Screen Recording consent prompt if not yet granted.
    Hiển thị hộp thoại xin quyền Screen Recording chính chủ của macOS nếu chưa cấp.
    """
    if not is_macos():
        return False
    try:
        cg = ctypes.CDLL("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
        cg.CGRequestScreenCaptureAccess.restype = ctypes.c_bool
        return bool(cg.CGRequestScreenCaptureAccess())
    except Exception:
        return False


def open_privacy_settings(pane: str = "accessibility") -> bool:
    """Open the exact macOS System Settings privacy pane for the user.
    Mở đúng mục Privacy & Security trong System Settings của macOS để người dùng cấp quyền.
    """
    if not is_macos():
        return False
    uri = (
        "x-apple.systempreferences:com.apple.preference.security?Privacy_ScreenCapture"
        if pane.lower() == "screen_recording"
        else "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility"
    )
    try:
        subprocess.Popen(["open", uri])
        return True
    except Exception:
        return False


def check_macos_permissions() -> Dict[str, Any]:
    """Return structured permission & runtime readiness diagnostics for macOS.
    Trả về báo cáo chi tiết trạng thái quyền và cấu hình máy Mac (Apple Silicon / Intel).
    """
    native = is_macos()
    ax_ok = check_accessibility_permission() if native else False
    scr_ok = check_screen_recording_permission() if native else False
    missing: List[str] = []
    instructions: List[str] = []

    if not native:
        missing.append("macos_host")
        instructions.append(
            f"Running on '{sys.platform}' (non-macOS). Dry-Run Replay & unit tests work anywhere; "
            "live Quartz CGEvent execution requires a macOS 13+ host."
        )
    else:
        if not ax_ok:
            missing.append("accessibility")
            instructions.append(
                "Enable Accessibility: System Settings -> Privacy & Security -> Accessibility -> allow Terminal / Python / NextAI AutoPlay Agent."
            )
        if not scr_ok:
            missing.append("screen_recording")
            instructions.append(
                "Enable Screen Recording: System Settings -> Privacy & Security -> Screen & System Audio Recording -> allow Terminal / Python / NextAI AutoPlay Agent."
            )

    return {
        "is_macos": native,
        "platform": sys.platform,
        "arch": platform.machine(),
        "macos_version": platform.mac_ver()[0] if native else "",
        "accessibility_trusted": ax_ok,
        "screen_recording_granted": scr_ok,
        "ready_for_live": bool(native and ax_ok and scr_ok),
        "missing_permissions": missing,
        "instructions": instructions,
    }
