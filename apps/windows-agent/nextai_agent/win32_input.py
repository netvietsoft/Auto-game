"""
Win32 Native Input Driver (SendInput Hardware Scancodes + Smooth Mouse), FocusGuard & HumanTakeoverMonitor.
Trình điều khiển chuột/phím Win32 chuẩn (SendInput Scancode phần cứng + Chuột mượt Bézier),
Bảo vệ tiêu điểm cửa sổ (FocusGuard) và Cơ chế Nhường quyền Con người tức thì (HumanTakeoverMonitor).

Compliance Notice / Nguyên tắc tuân thủ:
- Pure OS-level user32.dll SendInput + GetForegroundWindow + GetAsyncKeyState.
- Zero memory injection, zero hooking, zero anti-cheat or CAPTCHA bypass.
- In `dry_run=True` mode, ZERO OS input events are emitted while recording full telemetry trails.
"""

from __future__ import annotations

import ctypes
import math
import os
import threading
import time
from collections import deque
from ctypes import wintypes
from typing import Deque, Dict, List, Optional, Sequence, Tuple

from .humanizer import MouseHumanizer

# Hardware DirectInput Scancodes (US QWERTY) for DirectX / PC game compatibility
# Mã Scancode phần cứng DirectInput giúp game PC (DirectX/Unreal) nhận phím ổn định
SCANCODE_MAP: Dict[str, int] = {
    "esc": 0x01, "escape": 0x01,
    "1": 0x02, "2": 0x03, "3": 0x04, "4": 0x05, "5": 0x06,
    "6": 0x07, "7": 0x08, "8": 0x09, "9": 0x0A, "0": 0x0B,
    "tab": 0x0F, "backspace": 0x0E,
    "q": 0x10, "w": 0x11, "e": 0x12, "r": 0x13, "t": 0x14,
    "y": 0x15, "u": 0x16, "i": 0x17, "o": 0x18, "p": 0x19,
    "enter": 0x1C, "ctrl": 0x1D,
    "a": 0x1E, "s": 0x1F, "d": 0x20, "f": 0x21, "g": 0x22,
    "h": 0x23, "j": 0x24, "k": 0x25, "l": 0x26,
    "shift": 0x2A,
    "z": 0x2C, "x": 0x2D, "c": 0x2E, "v": 0x2F, "b": 0x30,
    "n": 0x31, "m": 0x32,
    "alt": 0x38, "space": 0x39,
    "f1": 0x3B, "f2": 0x3C, "f3": 0x3D, "f4": 0x3E,
    "f5": 0x3F, "f6": 0x40, "f7": 0x41, "f8": 0x42,
    "f9": 0x43, "f10": 0x44, "f11": 0x57, "f12": 0x58,
    "home": 0x47, "up": 0x48, "pageup": 0x49,
    "left": 0x4B, "right": 0x4D,
    "end": 0x4F, "down": 0x50, "pagedown": 0x51,
}

EXTENDED_KEYS = {"home", "up", "pageup", "left", "right", "end", "down", "pagedown"}

VK_MAP: Dict[str, int] = {
    "f8": 0x77,
    "f9": 0x78,
    "f10": 0x79,
    "pause": 0x13,
    "esc": 0x1B,
}

INPUT_MOUSE = 0
INPUT_KEYBOARD = 1
KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_SCANCODE = 0x0008
MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_WHEEL = 0x0800
MOUSEEVENTF_ABSOLUTE = 0x8000
MOUSEEVENTF_VIRTUALDESK = 0x4000
WHEEL_DELTA = 120

ULONG_PTR = ctypes.c_uint64 if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_uint32


class _MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class _HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [("mi", _MOUSEINPUT), ("ki", _KEYBDINPUT), ("hi", _HARDWAREINPUT)]


class _INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("union", _INPUT_UNION)]


class _POINT(ctypes.Structure):
    _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]


class _RECT(ctypes.Structure):
    _fields_ = [
        ("left", wintypes.LONG),
        ("top", wintypes.LONG),
        ("right", wintypes.LONG),
        ("bottom", wintypes.LONG),
    ]


def _enable_dpi_awareness() -> None:
    """Enable per-monitor DPI awareness on Windows so capture, GetClientRect, and SendInput align 1:1.
    Bật chế độ DPI thực trên Windows để tọa độ chụp màn hình và tọa độ gửi chuột khớp tuyệt đối 1:1.
    """
    if os.name != "nt":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


_enable_dpi_awareness()


def _get_user32():
    if os.name != "nt":
        return None
    return ctypes.windll.user32


def get_cursor_pos() -> Tuple[int, int]:
    """Read current physical Windows cursor coordinates / Đọc tọa độ chuột vật lý hiện tại."""
    u32 = _get_user32()
    if u32 is None:
        return (0, 0)
    pt = _POINT()
    if u32.GetCursorPos(ctypes.byref(pt)):
        return (int(pt.x), int(pt.y))
    return (0, 0)


def is_hotkey_pressed(key_name: str) -> bool:
    """Poll global hotkey state via GetAsyncKeyState / Kiểm tra trạng thái phím nóng toàn cục."""
    u32 = _get_user32()
    if u32 is None:
        return False
    vk = VK_MAP.get(key_name.lower())
    if vk is None:
        return False
    return bool(u32.GetAsyncKeyState(vk) & 0x8000)


class FocusGuard:
    """Verifies the authorized target game window is in the foreground and resolves its client rect.
    Bảo vệ tiêu điểm: xác minh đúng cửa sổ game đang ở tiền cảnh và lấy vùng tọa độ cửa sổ game.
    """

    def __init__(
        self,
        process_names: Optional[Sequence[str]] = None,
        title_keywords: Optional[Sequence[str]] = None,
        allow_any_window: bool = False,
        require_both: bool = False,
    ):
        self.process_names = [p.lower().removesuffix(".exe") for p in (process_names or []) if p.strip()]
        self.title_keywords = [k.lower() for k in (title_keywords or []) if k.strip()]
        self.allow_any_window = allow_any_window
        self.require_both = bool(require_both)

    def get_foreground_info(self) -> Dict[str, object]:
        """Inspect current foreground window title, PID, process name, and client screen rect.
        Kiểm tra cửa sổ đang focus: tiêu đề, PID, tên tiến trình và tọa độ vùng hiển thị.
        """
        u32 = _get_user32()
        if u32 is None:
            return {"hwnd": 0, "title": "", "pid": 0, "process_name": "", "rect": (0, 0, 1280, 720)}

        hwnd = u32.GetForegroundWindow()
        if not hwnd:
            return {"hwnd": 0, "title": "", "pid": 0, "process_name": "", "rect": (0, 0, 1280, 720)}

        length = u32.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(length + 1)
        u32.GetWindowTextW(hwnd, buf, length + 1)
        title = buf.value

        pid = wintypes.DWORD(0)
        u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        proc_name = self._query_process_name(int(pid.value))

        rect = _RECT()
        pt_tl = _POINT(0, 0)
        pt_br = _POINT(0, 0)
        if u32.GetClientRect(hwnd, ctypes.byref(rect)):
            pt_tl.x, pt_tl.y = rect.left, rect.top
            pt_br.x, pt_br.y = rect.right, rect.bottom
            u32.ClientToScreen(hwnd, ctypes.byref(pt_tl))
            u32.ClientToScreen(hwnd, ctypes.byref(pt_br))
            client_rect = (int(pt_tl.x), int(pt_tl.y), max(1, int(pt_br.x - pt_tl.x)), max(1, int(pt_br.y - pt_tl.y)))
        else:
            client_rect = (0, 0, int(u32.GetSystemMetrics(0) or 1280), int(u32.GetSystemMetrics(1) or 720))

        return {
            "hwnd": int(hwnd),
            "title": title,
            "pid": int(pid.value),
            "process_name": proc_name,
            "rect": client_rect,
        }

    @staticmethod
    def _query_process_name(pid: int) -> str:
        """Read process executable basename using OpenProcess + QueryFullProcessImageNameW.
        Đọc tên tiến trình Windows từ PID mà không cần phụ thuộc thư viện ngoài.
        """
        if os.name != "nt" or pid <= 0:
            return ""
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        k32 = ctypes.windll.kernel32
        handle = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not handle:
            return ""
        try:
            size = wintypes.DWORD(512)
            buf = ctypes.create_unicode_buffer(512)
            if k32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
                full = buf.value
                base = os.path.basename(full)
                return base.lower().removesuffix(".exe")
            return ""
        finally:
            k32.CloseHandle(handle)

    def is_target_foreground(self) -> Tuple[bool, Dict[str, object]]:
        """Return (is_authorized, window_info) / Trả về (hợp lệ hay không, thông tin cửa sổ)."""
        info = self.get_foreground_info()
        if self.allow_any_window or (not self.process_names and not self.title_keywords):
            return True, info
        rect = info.get("rect") or (0, 0, 0, 0)
        if int(rect[2]) < 500 or int(rect[3]) < 350:
            return False, info
        pname = str(info.get("process_name") or "").lower()
        title = str(info.get("title") or "").lower()
        if self.require_both and self.process_names and self.title_keywords:
            proc_ok = any(p == pname or p in pname for p in self.process_names)
            title_ok = any(k in title for k in self.title_keywords)
            return (proc_ok and title_ok), info
        if any(p == pname or p in pname for p in self.process_names):
            return True, info
        if any(k in title for k in self.title_keywords):
            return True, info
        return False, info

    def find_target_window(self) -> Optional[Dict[str, object]]:
        """Locate the first visible top-level window matching this FocusGuard's process/title rules.
        Tìm cửa sổ đầu tiên đang mở khớp với tiến trình và tiêu đề mục tiêu của FocusGuard.
        """
        u32 = _get_user32()
        if u32 is None:
            return None
        matches: List[Dict[str, object]] = []
        WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def _enum_cb(hwnd: int, _lparam: int) -> bool:
            if not u32.IsWindowVisible(hwnd):
                return True
            length = u32.GetWindowTextLengthW(hwnd)
            if length <= 0:
                return True
            buf = ctypes.create_unicode_buffer(length + 1)
            u32.GetWindowTextW(hwnd, buf, length + 1)
            title = buf.value
            pid = wintypes.DWORD(0)
            u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            pname = self._query_process_name(int(pid.value))
            tl = title.lower()
            pl = pname.lower()
            proc_ok = (not self.process_names) or any(p == pl or p in pl for p in self.process_names)
            title_ok = (not self.title_keywords) or any(k in tl for k in self.title_keywords)
            matched = (proc_ok and title_ok) if (self.require_both and self.process_names and self.title_keywords) else (
                (bool(self.process_names) and proc_ok) or (bool(self.title_keywords) and title_ok)
            )
            if matched:
                rect = _RECT()
                pt_tl, pt_br = _POINT(0, 0), _POINT(0, 0)
                if u32.GetClientRect(hwnd, ctypes.byref(rect)):
                    pt_tl.x, pt_tl.y = rect.left, rect.top
                    pt_br.x, pt_br.y = rect.right, rect.bottom
                    u32.ClientToScreen(hwnd, ctypes.byref(pt_tl))
                    u32.ClientToScreen(hwnd, ctypes.byref(pt_br))
                    crect = (int(pt_tl.x), int(pt_tl.y), max(1, int(pt_br.x - pt_tl.x)), max(1, int(pt_br.y - pt_tl.y)))
                else:
                    crect = (0, 0, 1280, 720)
                if crect[2] >= 500 and crect[3] >= 350:
                    matches.append({"hwnd": int(hwnd), "title": title, "pid": int(pid.value), "process_name": pname, "rect": crect})
            return True

        u32.EnumWindows(WNDENUMPROC(_enum_cb), 0)
        if not matches:
            return None
        # Choose the largest visible matching window (skips tiny notification bubbles/popups)
        matches.sort(key=lambda m: m["rect"][2] * m["rect"][3], reverse=True)
        return matches[0]

    def activate_target_window(self) -> Optional[Dict[str, object]]:
        """Safely restore and foreground the matched target window (handles Windows Foreground Lock via AttachThreadInput).
        Đưa cửa sổ mục tiêu lên tiền cảnh an toàn khi người dùng bấm bật AI từ bảng Actions.
        """
        u32 = _get_user32()
        k32 = ctypes.windll.kernel32 if os.name == "nt" else None
        if u32 is None or k32 is None:
            return None
        target = self.find_target_window()
        if not target:
            return None
        hwnd = int(target["hwnd"])
        fg = u32.GetForegroundWindow()
        cur_tid = k32.GetCurrentThreadId()
        fg_tid = u32.GetWindowThreadProcessId(fg, None) if fg else 0
        tgt_tid = u32.GetWindowThreadProcessId(hwnd, None)
        attached_fg = False
        attached_tgt = False
        try:
            if fg_tid and fg_tid != cur_tid:
                attached_fg = bool(u32.AttachThreadInput(cur_tid, fg_tid, True))
            if tgt_tid and tgt_tid != cur_tid:
                attached_tgt = bool(u32.AttachThreadInput(cur_tid, tgt_tid, True))
            u32.ShowWindow(hwnd, 9)  # SW_RESTORE
            u32.BringWindowToTop(hwnd)
            u32.SetForegroundWindow(hwnd)
        finally:
            if attached_tgt:
                u32.AttachThreadInput(cur_tid, tgt_tid, False)
            if attached_fg:
                u32.AttachThreadInput(cur_tid, fg_tid, False)
        return target


class HumanTakeoverMonitor:
    """Detects manual human mouse override and global F8/F9 kill-switch hotkeys.
    Giám sát chiếm quyền con người: phát hiện người dùng tự di chuột hoặc bấm F8/F9 để dừng AI ngay lập tức.
    """

    def __init__(
        self,
        toggle_hotkey: str = "f8",
        emergency_hotkey: str = "f9",
        mouse_override_px: float = 42.0,
    ):
        self.toggle_hotkey = toggle_hotkey.lower()
        self.emergency_hotkey = emergency_hotkey.lower()
        self.mouse_override_px = float(mouse_override_px)
        self._last_toggle_down = False
        self._last_ai_screen_pos: Optional[Tuple[int, int]] = None

    def record_ai_cursor(self, screen_x: int, screen_y: int) -> None:
        """Record the last physical cursor coordinates commanded by AI.
        Ghi nhận tọa độ chuột vật lý gần nhất do AI điều khiển.
        """
        self._last_ai_screen_pos = (int(screen_x), int(screen_y))

    def reset_ai_cursor(self) -> None:
        """Clear last AI cursor anchor when resuming AI control after human takeover.
        Xóa neo tọa độ AI cũ khi bật lại quyền AI sau lúc người dùng điều khiển tay.
        """
        self._last_ai_screen_pos = None

    def poll_events(self, dry_run: bool = False) -> Dict[str, bool]:
        """Check kill-switch hotkeys and manual mouse movement override.
        Kiểm tra phím tắt dừng/chuyển quyền và phát hiện người dùng tự giật chuột.
        """
        toggle_down = is_hotkey_pressed(self.toggle_hotkey)
        toggle_triggered = toggle_down and not self._last_toggle_down
        self._last_toggle_down = toggle_down

        emergency_triggered = is_hotkey_pressed(self.emergency_hotkey)

        human_moved_mouse = False
        if not dry_run and self._last_ai_screen_pos is not None:
            cur_x, cur_y = get_cursor_pos()
            dist = math.hypot(cur_x - self._last_ai_screen_pos[0], cur_y - self._last_ai_screen_pos[1])
            if dist >= self.mouse_override_px:
                human_moved_mouse = True

        return {
            "toggle_triggered": toggle_triggered,
            "emergency_triggered": emergency_triggered,
            "human_moved_mouse": human_moved_mouse,
        }


class Win32InputController:
    """Thread-safe Input Arbiter + Win32 SendInput Mouse/Keyboard Controller with Dry-Run support.
    Bộ điều phối nhập liệu chuột/phím an toàn đa luồng (SendInput Scancode + Đường cong Bézier + Dry-Run).
    """

    def __init__(
        self,
        dry_run: bool = True,
        humanizer: Optional[MouseHumanizer] = None,
        takeover_monitor: Optional[HumanTakeoverMonitor] = None,
        viewport_origin: Tuple[int, int] = (0, 0),
        viewport_size: Tuple[int, int] = (1280, 720),
    ):
        self.dry_run = bool(dry_run)
        self.humanizer = humanizer or MouseHumanizer()
        self.takeover = takeover_monitor or HumanTakeoverMonitor()
        self.viewport_origin = viewport_origin
        self.viewport_size = viewport_size

        self._lock = threading.Lock()
        self._cursor_local: Tuple[int, int] = (viewport_size[0] // 2, viewport_size[1] // 2)
        self._trail: Deque[Tuple[int, int]] = deque(maxlen=28)
        self._left_down = False
        self._right_down = False
        self._active_keys: set[str] = set()
        self.os_events_sent = 0
        self.recorded_events: List[Dict[str, object]] = []

    def set_viewport(self, origin_x: int, origin_y: int, width: int, height: int) -> None:
        """Update target game client area / Cập nhật tọa độ và kích thước cửa sổ game mục tiêu."""
        self.viewport_origin = (int(origin_x), int(origin_y))
        self.viewport_size = (max(1, int(width)), max(1, int(height)))

    def sync_cursor_from_os(self) -> Tuple[int, int]:
        """Synchronize internal cursor anchor with real physical Windows cursor position.
        Đồng bộ điểm bắt đầu đường cong Bézier theo đúng vị trí chuột Windows thực tế.
        """
        if self.dry_run or os.name != "nt":
            return self._cursor_local
        sx, sy = get_cursor_pos()
        lx = max(0, min(self.viewport_size[0] - 1, sx - self.viewport_origin[0]))
        ly = max(0, min(self.viewport_size[1] - 1, sy - self.viewport_origin[1]))
        with self._lock:
            self._cursor_local = (lx, ly)
        self.takeover.record_ai_cursor(sx, sy)
        return (lx, ly)

    def get_telemetry_state(self) -> Dict[str, object]:
        """Return live cursor, trail, L/R button, and active keys state for Actions UI.
        Trả về trạng thái trực tiếp của chuột, quỹ đạo, nút L/R và phím đang nhấn cho bảng Actions UI.
        """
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

    def _send_inputs(self, inputs: List[_INPUT]) -> None:
        if self.dry_run or not inputs or os.name != "nt":
            return
        arr = (_INPUT * len(inputs))(*inputs)
        sent = ctypes.windll.user32.SendInput(len(inputs), ctypes.byref(arr), ctypes.sizeof(_INPUT))
        self.os_events_sent += int(sent)

    def _local_to_absolute(self, local_x: int, local_y: int) -> Tuple[int, int, int, int]:
        sx = self.viewport_origin[0] + int(local_x)
        sy = self.viewport_origin[1] + int(local_y)
        u32 = _get_user32()
        if u32 is not None:
            vleft = int(u32.GetSystemMetrics(76))   # SM_XVIRTUALSCREEN
            vtop = int(u32.GetSystemMetrics(77))    # SM_YVIRTUALSCREEN
            vwidth = max(1, int(u32.GetSystemMetrics(78) or u32.GetSystemMetrics(0) or 1920))
            vheight = max(1, int(u32.GetSystemMetrics(79) or u32.GetSystemMetrics(1) or 1080))
        else:
            vleft, vtop, vwidth, vheight = 0, 0, 1920, 1080
        abs_x = int(round(((sx - vleft) * 65535.0) / max(1, vwidth - 1)))
        abs_y = int(round(((sy - vtop) * 65535.0) / max(1, vheight - 1)))
        return sx, sy, max(0, min(65535, abs_x)), max(0, min(65535, abs_y))

    def move_smooth(self, target_x: int, target_y: int, jitter_px: float = 4.0, step_sleep_s: float = 0.004) -> List[Tuple[int, int]]:
        """Move mouse smoothly along a Cubic Bezier curve to (target_x, target_y) in viewport coords.
        Di chuyển chuột mượt theo đường cong Bézier bậc 3 đến tọa độ đích trong cửa sổ game.
        """
        with self._lock:
            dest = self.humanizer.humanize_point(target_x, target_y, jitter_px, bounds=self.viewport_size)
            path = self.humanizer.cubic_bezier_path(self._cursor_local, dest, bounds=self.viewport_size)
            for px, py in path:
                self._cursor_local = (px, py)
                self._trail.append((px, py))
                sx, sy, abs_x, abs_y = self._local_to_absolute(px, py)
                if not self.dry_run:
                    inp = _INPUT(
                        type=INPUT_MOUSE,
                        union=_INPUT_UNION(
                            mi=_MOUSEINPUT(
                                dx=abs_x,
                                dy=abs_y,
                                mouseData=0,
                                dwFlags=MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_VIRTUALDESK,
                                time=0,
                                dwExtraInfo=0,
                            )
                        ),
                    )
                    self._send_inputs([inp])
                    self.takeover.record_ai_cursor(sx, sy)
                    if step_sleep_s > 0:
                        time.sleep(step_sleep_s)
            self.recorded_events.append({"kind": "move_smooth", "to": dest, "steps": len(path)})
            return path

    def mouse_button(self, button: str, down: bool) -> None:
        """Press or release Left/Right mouse button / Nhấn hoặc nhả chuột trái/phải."""
        btn = button.lower()
        if btn not in ("left", "right"):
            return
        with self._lock:
            if btn == "left":
                self._left_down = down
                flag = MOUSEEVENTF_LEFTDOWN if down else MOUSEEVENTF_LEFTUP
            else:
                self._right_down = down
                flag = MOUSEEVENTF_RIGHTDOWN if down else MOUSEEVENTF_RIGHTUP
            if not self.dry_run:
                inp = _INPUT(
                    type=INPUT_MOUSE,
                    union=_INPUT_UNION(mi=_MOUSEINPUT(dx=0, dy=0, mouseData=0, dwFlags=flag, time=0, dwExtraInfo=0)),
                )
                self._send_inputs([inp])
            self.recorded_events.append({"kind": "mouse_button", "button": btn, "down": down, "pos": self._cursor_local})

    def click_at(self, x: int, y: int, button: str = "left", hold_ms: int = 75, jitter_px: float = 4.0) -> None:
        """Smoothly move along Bezier curve and click/hold mouse button.
        Di chuyển chuột cong mượt và nhấn/giữ nút chuột tại điểm đích.
        """
        self.move_smooth(x, y, jitter_px=jitter_px)
        self.mouse_button(button, True)
        if not self.dry_run:
            time.sleep(self.humanizer.humanize_delay_ms(hold_ms) / 1000.0)
        self.mouse_button(button, False)

    def scroll_wheel(self, clicks: int, steps: int = 3, step_sleep_s: float = 0.045) -> int:
        """Emit smooth humanized vertical mouse-wheel scrolling via Win32 MOUSEEVENTF_WHEEL.
        Cuộn con lăn chuột mượt theo nhiều bước nhỏ tự nhiên (âm = cuộn xuống, dương = cuộn lên).
        """
        if clicks == 0:
            return 0
        total_delta = int(clicks) * WHEEL_DELTA
        n_steps = max(1, min(abs(int(clicks)) * 2, int(steps)))
        per_step = int(round(total_delta / n_steps))
        remainder = total_delta - per_step * n_steps
        with self._lock:
            for i in range(n_steps):
                delta = per_step + (remainder if i == n_steps - 1 else 0)
                if delta == 0:
                    continue
                if not self.dry_run:
                    inp = _INPUT(
                        type=INPUT_MOUSE,
                        union=_INPUT_UNION(
                            mi=_MOUSEINPUT(
                                dx=0,
                                dy=0,
                                mouseData=ctypes.c_uint32(delta).value,
                                dwFlags=MOUSEEVENTF_WHEEL,
                                time=0,
                                dwExtraInfo=0,
                            )
                        ),
                    )
                    self._send_inputs([inp])
                    if step_sleep_s > 0:
                        time.sleep(step_sleep_s)
            self.recorded_events.append({"kind": "scroll_wheel", "clicks": int(clicks), "steps": n_steps})
        return total_delta

    def key_press(self, key_name: str, hold_ms: int = 65) -> bool:
        """Send a hardware DirectInput scancode keypress / Gửi tổ hợp nhấn-nhả phím bằng scancode phần cứng."""
        k = key_name.lower().strip()
        scancode = SCANCODE_MAP.get(k)
        if scancode is None:
            return False
        ext_flag = KEYEVENTF_EXTENDEDKEY if k in EXTENDED_KEYS else 0
        with self._lock:
            self._active_keys.add(k)
            if not self.dry_run:
                down_inp = _INPUT(
                    type=INPUT_KEYBOARD,
                    union=_INPUT_UNION(
                        ki=_KEYBDINPUT(wVk=0, wScan=scancode, dwFlags=KEYEVENTF_SCANCODE | ext_flag, time=0, dwExtraInfo=0)
                    ),
                )
                self._send_inputs([down_inp])
        if not self.dry_run:
            time.sleep(self.humanizer.humanize_delay_ms(hold_ms) / 1000.0)
        with self._lock:
            if not self.dry_run:
                up_inp = _INPUT(
                    type=INPUT_KEYBOARD,
                    union=_INPUT_UNION(
                        ki=_KEYBDINPUT(
                            wVk=0,
                            wScan=scancode,
                            dwFlags=KEYEVENTF_SCANCODE | ext_flag | KEYEVENTF_KEYUP,
                            time=0,
                            dwExtraInfo=0,
                        )
                    ),
                )
                self._send_inputs([up_inp])
            self._active_keys.discard(k)
            self.recorded_events.append({"kind": "key_press", "key": k, "scancode": hex(scancode), "hold_ms": hold_ms})
        return True

    def key_combo(self, keys: Sequence[str], hold_ms: int = 65) -> bool:
        """Send a simultaneous multi-key shortcut (e.g. ['alt', 'left'] for browser Back).
        Gửi tổ hợp phím đồng thời (ví dụ ['alt', 'left'] để quay lại trang trước trên trình duyệt).
        """
        norm = [k.lower().strip() for k in keys if k and k.lower().strip() in SCANCODE_MAP]
        if not norm:
            return False
        with self._lock:
            for k in norm:
                self._active_keys.add(k)
                sc = SCANCODE_MAP[k]
                ext = KEYEVENTF_EXTENDEDKEY if k in EXTENDED_KEYS else 0
                if not self.dry_run:
                    self._send_inputs([
                        _INPUT(
                            type=INPUT_KEYBOARD,
                            union=_INPUT_UNION(ki=_KEYBDINPUT(wVk=0, wScan=sc, dwFlags=KEYEVENTF_SCANCODE | ext, time=0, dwExtraInfo=0)),
                        )
                    ])
                    time.sleep(0.02)
        if not self.dry_run:
            time.sleep(self.humanizer.humanize_delay_ms(hold_ms) / 1000.0)
        with self._lock:
            for k in reversed(norm):
                sc = SCANCODE_MAP[k]
                ext = KEYEVENTF_EXTENDEDKEY if k in EXTENDED_KEYS else 0
                if not self.dry_run:
                    self._send_inputs([
                        _INPUT(
                            type=INPUT_KEYBOARD,
                            union=_INPUT_UNION(ki=_KEYBDINPUT(wVk=0, wScan=sc, dwFlags=KEYEVENTF_SCANCODE | ext | KEYEVENTF_KEYUP, time=0, dwExtraInfo=0)),
                        )
                    ])
                self._active_keys.discard(k)
            self.recorded_events.append({"kind": "key_combo", "keys": norm, "hold_ms": hold_ms})
        return True

    def release_all(self) -> None:
        """Safety cleanup: release any held mouse buttons or keys immediately.
        Dọn dẹp an toàn: nhả ngay lập tức toàn bộ nút chuột và phím đang giữ khi dừng hoặc chuyển Human Control.
        """
        if self._left_down:
            self.mouse_button("left", False)
        if self._right_down:
            self.mouse_button("right", False)
        with self._lock:
            held = list(self._active_keys)
            self._active_keys.clear()
        for k in held:
            sc = SCANCODE_MAP.get(k)
            if sc is not None and not self.dry_run:
                up_inp = _INPUT(
                    type=INPUT_KEYBOARD,
                    union=_INPUT_UNION(
                        ki=_KEYBDINPUT(wVk=0, wScan=sc, dwFlags=KEYEVENTF_SCANCODE | KEYEVENTF_KEYUP, time=0, dwExtraInfo=0)
                    ),
                )
                self._send_inputs([up_inp])
