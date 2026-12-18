"""
Native macOS Quartz CoreGraphics (`CGEvent`) Input Driver, FocusGuard & HumanTakeoverMonitor.
Trình điều khiển chuột/phím chuẩn macOS Quartz CoreGraphics (`CGEvent`), Bảo vệ tiêu điểm (`FocusGuard`)
và Cơ chế Nhường quyền Con người tức thì (`HumanTakeoverMonitor`).

Compliance Notice / Nguyên tắc tuân thủ:
- Pure official Apple CoreGraphics (`CGEventCreateMouseEvent`, `CGEventCreateScrollWheelEvent`,
  `CGEventCreateKeyboardEvent`, `CGEventPost(kCGHIDEventTap)`) + AppleScript window inspection.
- Zero memory injection, zero kernel extensions, zero SIP/TCC/anti-cheat/CAPTCHA bypass.
- In `dry_run=True` mode, ZERO OS events are emitted while recording full telemetry trails.
"""

from __future__ import annotations

import ctypes
import math
import subprocess
import sys
import threading
import time
from collections import deque
from typing import Any, Callable, Deque, Dict, List, Optional, Protocol, Sequence, Tuple

from .core_loader import MouseHumanizer
from .poe2_focus import foreground

# Apple Carbon HIToolbox ANSI Virtual Keycodes (`Events.h`)
# Bảng mã phím ảo phần cứng chuẩn Apple Carbon cho bàn phím ANSI trên macOS
MACOS_KEYCODE_MAP: Dict[str, int] = {
    "a": 0x00, "s": 0x01, "d": 0x02, "f": 0x03, "h": 0x04, "g": 0x05,
    "z": 0x06, "x": 0x07, "c": 0x08, "v": 0x09, "b": 0x0B, "q": 0x0C,
    "w": 0x0D, "e": 0x0E, "r": 0x0F, "y": 0x10, "t": 0x11,
    "1": 0x12, "2": 0x13, "3": 0x14, "4": 0x15, "6": 0x16, "5": 0x17,
    "9": 0x19, "7": 0x1A, "8": 0x1C, "0": 0x1D,
    "o": 0x1F, "u": 0x20, "[": 0x21, "i": 0x22, "p": 0x23,
    "enter": 0x24, "return": 0x24,
    "l": 0x25, "j": 0x26, "k": 0x28, "n": 0x2D, "m": 0x2E,
    "tab": 0x30, "space": 0x31,
    "backspace": 0x33, "delete": 0x33,
    "esc": 0x35, "escape": 0x35,
    # Modifiers
    "cmd": 0x37, "command": 0x37, "meta": 0x37,
    "shift": 0x38,
    "alt": 0x3A, "option": 0x3A, "opt": 0x3A,
    "ctrl": 0x3B, "control": 0x3B,
    # Function keys (F8 = toggle AI/Human, F9 = emergency stop)
    "f1": 0x7A, "f2": 0x78, "f3": 0x63, "f4": 0x76, "f5": 0x60, "f6": 0x61,
    "f7": 0x62, "f8": 0x64, "f9": 0x65, "f10": 0x6D, "f11": 0x67, "f12": 0x6F,
    # Navigation cluster
    "home": 0x73, "pageup": 0x74, "end": 0x77, "pagedown": 0x79,
    "left": 0x7B, "right": 0x7C, "down": 0x7D, "up": 0x7E,
}

# Quartz CGEventType constants
kCGEventLeftMouseDown = 1
kCGEventLeftMouseUp = 2
kCGEventRightMouseDown = 3
kCGEventRightMouseUp = 4
kCGEventMouseMoved = 5
kCGEventLeftMouseDragged = 6
kCGEventRightMouseDragged = 7
kCGEventKeyDown = 10
kCGEventKeyUp = 11

# Quartz CGMouseButton & Tap constants
kCGMouseButtonLeft = 0
kCGMouseButtonRight = 1
kCGHIDEventTap = 0
kCGScrollEventUnitLine = 1
kCGEventSourceStateHIDSystemState = 1

# Quartz CGEventFlags modifier bitmasks
kCGEventFlagMaskShift = 0x00020000
kCGEventFlagMaskControl = 0x00040000
kCGEventFlagMaskAlternate = 0x00080000
kCGEventFlagMaskCommand = 0x00100000

MODIFIER_FLAG_MAP: Dict[str, int] = {
    "shift": kCGEventFlagMaskShift,
    "ctrl": kCGEventFlagMaskControl,
    "control": kCGEventFlagMaskControl,
    "alt": kCGEventFlagMaskAlternate,
    "opt": kCGEventFlagMaskAlternate,
    "option": kCGEventFlagMaskAlternate,
    "cmd": kCGEventFlagMaskCommand,
    "command": kCGEventFlagMaskCommand,
    "meta": kCGEventFlagMaskCommand,
}


class _CGPoint(ctypes.Structure):
    _fields_ = [("x", ctypes.c_double), ("y", ctypes.c_double)]


class QuartzBackendProtocol(Protocol):
    """Abstract Quartz HID event emitter interface (real macOS CoreGraphics or deterministic test mock).
    Giao diện trừu tượng phát sự kiện Quartz (CoreGraphics thật trên Mac hoặc giả lập khi unit test).
    """

    def post_mouse_move(self, x: float, y: float, left_drag: bool = False, right_drag: bool = False) -> bool: ...
    def post_mouse_button(self, x: float, y: float, button: str, down: bool) -> bool: ...
    def post_scroll_wheel(self, lines: int) -> bool: ...
    def post_key(self, keycode: int, down: bool, modifier_flags: int = 0) -> bool: ...
    def get_cursor_pos(self) -> Tuple[int, int]: ...
    def is_keycode_pressed(self, keycode: int) -> bool: ...


class NativeQuartzBackend:
    """Direct ctypes bindings to Apple CoreGraphics.framework & CoreFoundation.framework.
    Liên kết trực tiếp bằng ctypes tới CoreGraphics.framework (không cần cài PyObjC hay compiler C).
    """

    def __init__(self) -> None:
        self._cg: Any = None
        self._cf: Any = None
        if sys.platform == "darwin":
            self._load_frameworks()

    def _load_frameworks(self) -> None:
        cg = ctypes.CDLL("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
        cf = ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")

        cg.CGEventCreate.argtypes = [ctypes.c_void_p]
        cg.CGEventCreate.restype = ctypes.c_void_p

        cg.CGEventGetLocation.argtypes = [ctypes.c_void_p]
        cg.CGEventGetLocation.restype = _CGPoint

        cg.CGEventCreateMouseEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint32, _CGPoint, ctypes.c_uint32]
        cg.CGEventCreateMouseEvent.restype = ctypes.c_void_p

        cg.CGEventCreateScrollWheelEvent.argtypes = [
            ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_int32
        ]
        cg.CGEventCreateScrollWheelEvent.restype = ctypes.c_void_p

        cg.CGEventCreateKeyboardEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint16, ctypes.c_bool]
        cg.CGEventCreateKeyboardEvent.restype = ctypes.c_void_p

        cg.CGEventSetFlags.argtypes = [ctypes.c_void_p, ctypes.c_uint64]
        cg.CGEventSetFlags.restype = None

        cg.CGEventPost.argtypes = [ctypes.c_uint32, ctypes.c_void_p]
        cg.CGEventPost.restype = None

        cg.CGEventSourceKeyState.argtypes = [ctypes.c_int32, ctypes.c_uint16]
        cg.CGEventSourceKeyState.restype = ctypes.c_bool

        cf.CFRelease.argtypes = [ctypes.c_void_p]
        cf.CFRelease.restype = None

        self._cg = cg
        self._cf = cf

    @property
    def available(self) -> bool:
        return self._cg is not None and self._cf is not None

    def post_mouse_move(self, x: float, y: float, left_drag: bool = False, right_drag: bool = False) -> bool:
        if not self.available:
            return False
        ev_type = (
            kCGEventLeftMouseDragged if left_drag
            else kCGEventRightMouseDragged if right_drag
            else kCGEventMouseMoved
        )
        btn = kCGMouseButtonRight if right_drag else kCGMouseButtonLeft
        ev = self._cg.CGEventCreateMouseEvent(None, ev_type, _CGPoint(float(x), float(y)), btn)
        if not ev:
            return False
        try:
            self._cg.CGEventPost(kCGHIDEventTap, ev)
            return True
        finally:
            self._cf.CFRelease(ev)

    def post_mouse_button(self, x: float, y: float, button: str, down: bool) -> bool:
        if not self.available:
            return False
        if button == "left":
            ev_type = kCGEventLeftMouseDown if down else kCGEventLeftMouseUp
            btn_code = kCGMouseButtonLeft
        else:
            ev_type = kCGEventRightMouseDown if down else kCGEventRightMouseUp
            btn_code = kCGMouseButtonRight
        ev = self._cg.CGEventCreateMouseEvent(None, ev_type, _CGPoint(float(x), float(y)), btn_code)
        if not ev:
            return False
        try:
            self._cg.CGEventPost(kCGHIDEventTap, ev)
            return True
        finally:
            self._cf.CFRelease(ev)

    def post_scroll_wheel(self, lines: int) -> bool:
        if not self.available or lines == 0:
            return False
        ev = self._cg.CGEventCreateScrollWheelEvent(None, kCGScrollEventUnitLine, 1, int(lines))
        if not ev:
            return False
        try:
            self._cg.CGEventPost(kCGHIDEventTap, ev)
            return True
        finally:
            self._cf.CFRelease(ev)

    def post_key(self, keycode: int, down: bool, modifier_flags: int = 0) -> bool:
        if not self.available:
            return False
        ev = self._cg.CGEventCreateKeyboardEvent(None, int(keycode), bool(down))
        if not ev:
            return False
        try:
            # Clear inherited modifiers on both edges. Fn + Q otherwise opens Quick Note.
            # Đặt cả giá trị 0 khi nhấn và nhả, tránh kế thừa Fn khiến Q mở Ghi chú nhanh.
            self._cg.CGEventSetFlags(ev, int(modifier_flags))
            self._cg.CGEventPost(kCGHIDEventTap, ev)
            return True
        finally:
            self._cf.CFRelease(ev)

    def get_cursor_pos(self) -> Tuple[int, int]:
        if not self.available:
            return (0, 0)
        ev = self._cg.CGEventCreate(None)
        if not ev:
            return (0, 0)
        try:
            pt = self._cg.CGEventGetLocation(ev)
            return (int(round(pt.x)), int(round(pt.y)))
        finally:
            self._cf.CFRelease(ev)

    def is_keycode_pressed(self, keycode: int) -> bool:
        if not self.available:
            return False
        return bool(self._cg.CGEventSourceKeyState(kCGEventSourceStateHIDSystemState, int(keycode)))


class MacOSFocusGuard:
    """Verifies the authorized macOS game/browser window is frontmost and resolves logical point bounds.
    Bảo vệ tiêu điểm trên macOS: kiểm tra đúng ứng dụng/tiêu đề đang ở tiền cảnh và lấy tọa độ logical points.
    """

    def __init__(
        self,
        process_names: Optional[Sequence[str]] = None,
        title_keywords: Optional[Sequence[str]] = None,
        allow_any_window: bool = False,
        require_both: bool = False,
        window_inspector: Optional[Any] = None,
        exclusive_game: bool = False,
    ):
        self.process_names = [p.lower().removesuffix(".app") for p in (process_names or []) if p.strip()]
        self.title_keywords = [k.lower() for k in (title_keywords or []) if k.strip()]
        self.allow_any_window = bool(allow_any_window)
        self.require_both = bool(require_both)
        self._inspector = window_inspector
        self.exclusive_game = exclusive_game

    def get_foreground_info(self) -> Dict[str, object]:
        """Inspect frontmost macOS application name, window title, and logical bounds (x, y, w, h).
        Đọc tên ứng dụng, tiêu đề cửa sổ và khung tọa độ logical points của cửa sổ đang focus trên macOS.
        """
        if self._inspector is not None:
            return dict(self._inspector())
        if sys.platform != "darwin":
            return {"app_name": "", "process_name": "", "title": "", "rect": (0, 0, 1440, 900)}

        if self.exclusive_game:
            info = foreground(self.process_names)
            if info is not None:
                return info

        script = (
            'tell application "System Events"\n'
            '  set frontApp to first application process whose frontmost is true\n'
            '  set appName to name of frontApp\n'
            '  set winTitle to ""\n'
            '  set posX to 0\n'
            '  set posY to 0\n'
            '  set winW to 1440\n'
            '  set winH to 900\n'
            '  try\n'
            '    tell front window of frontApp\n'
            '      set winTitle to name\n'
            '      set {posX, posY} to position\n'
            '      set {winW, winH} to size\n'
            '    end tell\n'
            '  end try\n'
            '  return appName & "|||" & winTitle & "|||" & posX & "," & posY & "," & winW & "," & winH\n'
            'end tell'
        )
        if self.exclusive_game:
            # Skydive may hold input even if PoE is frontmost. Không để hai bộ phát lệnh cùng lúc.
            script = script.replace("  set frontApp", '  if exists application process "Skydive" then return "SKYDIVE"\n  set frontApp')
        try:
            proc = subprocess.run(
                ["osascript", "-e", script],
                capture_output=True,
                text=True,
                timeout=1.5,
                check=False,
            )
            raw = (proc.stdout or "").strip()
            if self.exclusive_game and raw == "SKYDIVE":
                return {"skydive": True, "rect": (0, 0, 0, 0)}
            parts = raw.split("|||")
            if len(parts) == 3:
                app_name = parts[0].strip()
                title = parts[1].strip()
                nums = [int(float(v.strip())) for v in parts[2].split(",")]
                rect = (nums[0], nums[1], max(1, nums[2]), max(1, nums[3])) if len(nums) == 4 else (0, 0, 1440, 900)
                return {
                    "app_name": app_name,
                    "process_name": app_name.lower(),
                    "title": title,
                    "rect": rect,
                }
        except Exception:
            pass
        return {"app_name": "", "process_name": "", "title": "", "rect": (0, 0, 1440, 900)}

    def is_target_foreground(self) -> Tuple[bool, Dict[str, object]]:
        """Return (is_authorized, window_info), filtering tiny notification/permission popups (<500x350).
        Trả về (hợp lệ hay không, thông tin cửa sổ), tự động bỏ qua popup thông báo nhỏ (<500x350).
        """
        info = self.get_foreground_info()
        if self.exclusive_game and (info.get("skydive") or any(
                str(info.get(field, "")).lower().removesuffix(".app") == "skydive"
                for field in ("app_name", "process_name"))):
            return False, {**info, "skydive": True, "rect": info.get("rect", (0, 0, 0, 0))}
        if self.allow_any_window or (not self.process_names and not self.title_keywords):
            return True, info

        rect = info.get("rect") or (0, 0, 0, 0)
        # Reject missing or malformed geometry before indexing. Dừng nếu thiếu kích thước hợp lệ.
        if not isinstance(rect, (tuple, list)) or len(rect) != 4 or not all(isinstance(v, int) for v in rect):
            return False, info
        if int(rect[2]) < 500 or int(rect[3]) < 350:
            return False, info

        pname = str(info.get("process_name") or info.get("app_name") or "").lower()
        title = str(info.get("title") or "").lower()
        proc_ok = any(p == pname or p in pname for p in self.process_names)
        title_ok = any(k in title for k in self.title_keywords)

        if self.require_both and self.process_names and self.title_keywords:
            return (proc_ok and title_ok), info
        return (proc_ok or title_ok), info

    def activate_target_window(self) -> bool:
        """Bring the first configured macOS target application to front via AppleScript `activate`.
        Đưa ứng dụng mục tiêu lên tiền cảnh trên macOS khi người dùng bật AI từ bảng Actions.
        """
        # Never change focus under another driver or a simulated inspector.
        # Không đổi tiêu điểm khi Skydive đang giữ quyền hoặc dùng cửa sổ mô phỏng.
        if sys.platform != "darwin" or not self.process_names or self._inspector is not None:
            return False
        if self.exclusive_game:
            info = self.get_foreground_info()
            if info.get("skydive") or info.get("focus_error"):
                return False
        for app in self.process_names:
            try:
                res = subprocess.run(
                    ["osascript", "-e", f'tell application "{app}" to activate'],
                    capture_output=True,
                    text=True,
                    timeout=1.5,
                    check=False,
                )
                if res.returncode == 0:
                    return True
            except Exception:
                continue
        return False


class MacOSHumanTakeoverMonitor:
    """Detects manual human mouse override and global F8/F9 kill-switch hotkeys via Quartz HID state.
    Giám sát chiếm quyền con người trên macOS: phát hiện tự di chuột hoặc bấm F8/F9 qua Quartz HID.
    """

    def __init__(
        self,
        backend: QuartzBackendProtocol,
        toggle_hotkey: str = "f8",
        emergency_hotkey: str = "f9",
        mouse_override_px: float = 55.0,
    ):
        self.backend = backend
        self.toggle_keycode: Optional[int] = MACOS_KEYCODE_MAP.get(toggle_hotkey.lower(), 0x64)
        self.emergency_keycode = MACOS_KEYCODE_MAP.get(emergency_hotkey.lower(), 0x65)
        self.mouse_override_px = float(mouse_override_px)
        self._last_toggle_down = False
        self._last_ai_screen_pos: Optional[Tuple[int, int]] = None
        self._entry: Optional[Tuple[Tuple[int, int], float]] = None

    def record_ai_cursor(self, screen_x: int, screen_y: int, *,
                         viewport: Optional[Tuple[int, int, int, int]] = None) -> None:
        """Recognize only a large first jump into the window. Chỉ theo dõi bước dài đầu tiên vào cửa sổ."""
        previous = self._last_ai_screen_pos
        self._last_ai_screen_pos = (int(screen_x), int(screen_y))
        self._entry = None
        if viewport and previous and math.dist(previous, self._last_ai_screen_pos) >= self.mouse_override_px:
            left, top, width, height = viewport
            if (not (left <= previous[0] < left+width and top <= previous[1] < top+height)
                    and left <= screen_x < left+width and top <= screen_y < top+height):
                self._entry = (previous, time.monotonic() + .020)

    def reset_ai_cursor(self) -> None:
        """Clear pending input on takeover. Xóa mốc chuột khi chuyển quyền."""
        self._entry = None
        self._last_ai_screen_pos = None

    def poll_events(self, dry_run: bool = False) -> Dict[str, bool]:
        """Check takeover without issuing any input. Kiểm tra quyền mà không phát thêm lệnh."""
        entry, self._entry = self._entry, None
        human_moved_mouse = False
        for attempt in range(9):
            # The optional toggle is independent of emergency stop. Phím chuyển quyền tách biệt với dừng khẩn cấp.
            toggle_down = self.toggle_keycode is not None and self.backend.is_keycode_pressed(self.toggle_keycode)
            toggle_triggered = toggle_down and not self._last_toggle_down
            self._last_toggle_down = toggle_down
            emergency_triggered = self.backend.is_keycode_pressed(self.emergency_keycode)
            if dry_run or self._last_ai_screen_pos is None:
                break
            actual = self.backend.get_cursor_pos()
            if entry is None:
                human_moved_mouse = math.dist(actual, self._last_ai_screen_pos) >= self.mouse_override_px
                break
            # A single Quartz sample may still show the exact old position. Never send while waiting.
            # Quartz có thể còn báo đúng vị trí cũ. Chỉ đọc lại, không phát lệnh trong lúc chờ.
            previous, deadline = entry
            human_moved_mouse = actual != self._last_ai_screen_pos
            remaining = deadline - time.monotonic()
            if (actual != previous or remaining <= 0 or attempt == 8
                    or toggle_triggered or emergency_triggered):
                break
            time.sleep(min(.002, remaining))

        return {
            "toggle_triggered": toggle_triggered,
            "emergency_triggered": emergency_triggered,
            "human_moved_mouse": human_moved_mouse,
        }


class MacOSInputController:
    """Thread-safe Quartz CGEvent Mouse/Keyboard Controller with Bezier trajectories & Dry-Run support.
    Bộ điều khiển chuột/phím an toàn đa luồng trên macOS (Quartz CGEvent + Đường cong Bézier + Dry-Run).
    """

    def __init__(
        self,
        dry_run: bool = True,
        backend: Optional[QuartzBackendProtocol] = None,
        humanizer: Optional[MouseHumanizer] = None,
        takeover_monitor: Optional[MacOSHumanTakeoverMonitor] = None,
        viewport_origin: Tuple[int, int] = (0, 0),
        viewport_size: Tuple[int, int] = (1440, 900),
    ):
        self.dry_run = bool(dry_run)
        self.backend: QuartzBackendProtocol = backend or NativeQuartzBackend()
        self.humanizer = humanizer or MouseHumanizer()
        self.takeover = takeover_monitor or MacOSHumanTakeoverMonitor(self.backend)
        self.viewport_origin = viewport_origin
        self.viewport_size = viewport_size

        # A stop inside a movement guard may release held inputs. Cho phép dừng khẩn ngay khi đang rê chuột.
        self._lock = threading.RLock()
        self._cursor_local: Tuple[int, int] = (viewport_size[0] // 2, viewport_size[1] // 2)
        self._trail: Deque[Tuple[int, int]] = deque(maxlen=28)
        self._left_down = False
        self._right_down = False
        self._active_keys: set[str] = set()
        self.os_events_sent = 0
        self.recorded_events: List[Dict[str, object]] = []

    def set_viewport(self, origin_x: int, origin_y: int, width: int, height: int) -> None:
        """Update target macOS window logical point rect / Cập nhật tọa độ logical points cửa sổ mục tiêu."""
        self.viewport_origin = (int(origin_x), int(origin_y))
        self.viewport_size = (max(1, int(width)), max(1, int(height)))

    def sync_cursor_from_os(self) -> Tuple[int, int]:
        """Synchronize internal cursor anchor with real macOS Quartz cursor coordinates."""
        if self.dry_run:
            return self._cursor_local
        sx, sy = self.backend.get_cursor_pos()
        lx = max(0, min(self.viewport_size[0] - 1, sx - self.viewport_origin[0]))
        ly = max(0, min(self.viewport_size[1] - 1, sy - self.viewport_origin[1]))
        with self._lock:
            self._cursor_local = (lx, ly)
        self.takeover.record_ai_cursor(sx, sy)
        return (lx, ly)

    def get_telemetry_state(self) -> Dict[str, object]:
        """Return live cursor, trail, L/R button, and active keys state for Actions UI."""
        with self._lock:
            return {
                "mouse_x": self._cursor_local[0],
                "mouse_y": self._cursor_local[1],
                "mouse_trail": list(self._trail),
                "left_down": self._left_down,
                "right_down": self._right_down,
                "active_keys": sorted(self._active_keys),
                "os_events_sent": self.os_events_sent,
            }

    def _to_screen(self, local_x: int, local_y: int) -> Tuple[int, int]:
        return (self.viewport_origin[0] + int(local_x), self.viewport_origin[1] + int(local_y))

    def move_smooth(self, target_x: int, target_y: int, jitter_px: float = 4.0, step_sleep_s: float = 0.004,
                    step_guard: Optional[Callable[[], bool]] = None) -> List[Tuple[int, int]]:
        """Move macOS cursor along an organic Cubic Bezier trajectory to (target_x, target_y).
        Di chuyển chuột macOS theo đường cong Bézier bậc 3 mượt mà tới tọa độ đích (logical points).
        """
        with self._lock:
            dest = self.humanizer.humanize_point(target_x, target_y, jitter_px, bounds=self.viewport_size)
            path = self.humanizer.cubic_bezier_path(self._cursor_local, dest, bounds=self.viewport_size)
            complete = bool(path)
            for px, py in path:
                sx, sy = self._to_screen(px, py)
                if not self.dry_run:
                    if (step_guard and not step_guard()) or not self.backend.post_mouse_move(
                            sx, sy, left_drag=self._left_down, right_drag=self._right_down):
                        complete = False
                        break
                    self.os_events_sent += 1
                    self.takeover.record_ai_cursor(
                        sx, sy, viewport=(*self.viewport_origin, *self.viewport_size) if step_guard else None)
                    if step_sleep_s > 0:
                        time.sleep(step_sleep_s)
                self._cursor_local = (px, py)
                self._trail.append((px, py))
            self.recorded_events.append({"kind": "move_smooth", "to": dest, "steps": len(path),
                                         "posted": complete and not self.dry_run})
            return path

    def mouse_button(self, button: str, down: bool) -> bool:
        """Press or release Left/Right mouse button via Quartz CGEvent."""
        btn = button.lower()
        if btn not in ("left", "right"):
            return False
        with self._lock:
            sx, sy = self._to_screen(*self._cursor_local)
            posted = not self.dry_run and self.backend.post_mouse_button(sx, sy, btn, down)
            if posted:
                self.os_events_sent += 1
            if posted or self.dry_run:
                if btn == "left":
                    self._left_down = down
                else:
                    self._right_down = down
            self.recorded_events.append({"kind": "mouse_button", "button": btn, "down": down,
                                         "pos": self._cursor_local, "posted": posted})
            return self.dry_run or posted

    def click_at(self, x: int, y: int, button: str = "left", hold_ms: int = 75, jitter_px: float = 4.0,
                 guard: Optional[Callable[[], bool]] = None, step_guard: Optional[Callable[[], bool]] = None) -> bool:
        """Smoothly move along Cubic Bezier curve and click/hold mouse button."""
        before = self.os_events_sent
        path = self.move_smooth(x, y, jitter_px=jitter_px, step_guard=step_guard)
        # Recheck after aiming before mouse-down. Kiểm tra lại sau khi rê, trước khi nhấn.
        if not path or (not self.dry_run and self.os_events_sent - before != len(path)) or (guard and not guard()):
            return False
        if not self.mouse_button(button, True):
            return False
        if not self.dry_run:
            time.sleep(self.humanizer.humanize_delay_ms(hold_ms) / 1000.0)
        return self.mouse_button(button, False)

    def scroll_wheel(self, clicks: int, steps: int = 3, step_sleep_s: float = 0.045,
                     step_guard: Optional[Callable[[], bool]] = None) -> int:
        """Emit smooth multi-step vertical wheel scroll via CGEventCreateScrollWheelEvent.
        Cuộn con lăn chuột mượt theo nhiều bước trên macOS (âm = cuộn xuống, dương = cuộn lên).
        """
        if clicks == 0:
            return 0
        n_steps = max(1, min(abs(int(clicks)) * 2, int(steps)))
        total_lines = int(clicks) * 3
        per_step = int(round(total_lines / n_steps))
        remainder = total_lines - per_step * n_steps
        with self._lock:
            before = self.os_events_sent
            for i in range(n_steps):
                lines = per_step + (remainder if i == n_steps - 1 else 0)
                if lines == 0:
                    continue
                if not self.dry_run:
                    if (step_guard and not step_guard()) or not self.backend.post_scroll_wheel(lines):
                        break
                    self.os_events_sent += 1
                    if step_sleep_s > 0:
                        time.sleep(step_sleep_s)
            self.recorded_events.append({"kind": "scroll_wheel", "clicks": int(clicks), "steps": n_steps,
                                         "posted": self.os_events_sent - before == n_steps})
        return total_lines

    def key_press(self, key_name: str, hold_ms: int = 65) -> bool:
        """Send an Apple ANSI CGKeyCode press & release event."""
        k = key_name.lower().strip()
        keycode = MACOS_KEYCODE_MAP.get(k)
        if keycode is None:
            return False
        mod_flag = MODIFIER_FLAG_MAP.get(k, 0)
        with self._lock:
            if not self.dry_run:
                if not self.backend.post_key(keycode, True, modifier_flags=mod_flag):
                    return False
                self.os_events_sent += 1
            self._active_keys.add(k)
        if not self.dry_run:
            time.sleep(self.humanizer.humanize_delay_ms(hold_ms) / 1000.0)
        with self._lock:
            complete = self._release_key(k)
            self.recorded_events.append({"kind": "key_press", "key": k, "keycode": hex(keycode),
                                         "hold_ms": hold_ms, "posted": complete and not self.dry_run})
            return complete

    def _release_key(self, key: str, flags: int = 0) -> bool:
        """Keep failed releases pending for cleanup. Giữ phím chưa nhả thành công để thử lại khi dừng."""
        if key not in self._active_keys:
            return False
        if not self.dry_run:
            if not self.backend.post_key(MACOS_KEYCODE_MAP[key], False, modifier_flags=flags):
                return False
            self.os_events_sent += 1
        self._active_keys.discard(key)
        return True

    def key_combo(self, keys: Sequence[str], hold_ms: int = 65,
                  step_guard: Optional[Callable[[], bool]] = None) -> bool:
        """Send a macOS key combination with proper CGEventFlags (e.g. ['cmd', 'left'] for browser Back).
        Gửi tổ hợp phím chuẩn macOS kèm cờ CGEventFlags (ví dụ ['cmd', 'left'] để quay lại trên Safari/Chrome).
        """
        norm = [k.lower().strip() for k in keys if k and k.lower().strip() in MACOS_KEYCODE_MAP]
        if not norm or len(norm) != len(keys) or len(set(norm)) != len(norm):
            return False

        flags = 0
        for k in norm:
            flags |= MODIFIER_FLAG_MAP.get(k, 0)

        pressed: List[str] = []
        with self._lock:
            for k in norm:
                kc = MACOS_KEYCODE_MAP[k]
                if not self.dry_run:
                    if (step_guard and not step_guard()) or not self.backend.post_key(kc, True, modifier_flags=flags):
                        break
                    self.os_events_sent += 1
                self._active_keys.add(k)
                pressed.append(k)
                if not self.dry_run:
                    time.sleep(0.02)
        complete = pressed == norm
        if complete and not self.dry_run:
            time.sleep(self.humanizer.humanize_delay_ms(hold_ms) / 1000.0)
        with self._lock:
            for k in reversed(pressed):
                if not self._release_key(k, flags if k not in MODIFIER_FLAG_MAP else 0):
                    complete = False
            self.recorded_events.append({"kind": "key_combo", "keys": norm, "flags": hex(flags),
                                         "hold_ms": hold_ms, "posted": complete and not self.dry_run})
            return complete

    def release_all(self) -> None:
        """Safety cleanup: release any held mouse buttons or keys immediately on stop/takeover."""
        if self._left_down:
            self.mouse_button("left", False)
        if self._right_down:
            self.mouse_button("right", False)
        with self._lock:
            for k in list(self._active_keys):
                self._release_key(k)
