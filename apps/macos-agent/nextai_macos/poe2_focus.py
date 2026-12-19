"""Read-only macOS foreground checks. Xác minh cửa sổ macOS trực tiếp, không gửi lệnh."""

from __future__ import annotations

import ctypes as c
import math
import os
import subprocess
import sys
from contextlib import ExitStack
from functools import lru_cache
from typing import Any, Optional, Sequence


_PTR = c.c_void_p
_UTF8 = 0x08000100  # kCFStringEncodingUTF8


class _MissingFocus(ValueError):
    """No system-wide AX focus in this process. Không đọc được tiêu điểm từ đối tượng toàn hệ thống."""


class _AX:
    """Bind public Accessibility APIs once. Chỉ giữ thư viện, luôn đọc mới từng cửa sổ."""

    def __init__(self) -> None:
        """Declare pointer widths explicitly. Khai báo kiểu con trỏ cho cả Intel và Apple Silicon."""
        ax = c.CDLL("/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices")
        cf = c.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
        proc = c.CDLL("/usr/lib/libproc.dylib")
        self.ax, self.cf, self.proc = ax, cf, proc
        bindings: tuple[tuple[Any, Any, list[Any]], ...] = (
            (ax.AXIsProcessTrusted, c.c_bool, []),
            (ax.AXUIElementCreateSystemWide, _PTR, []),
            (ax.AXUIElementCreateApplication, _PTR, [c.c_int]),
            (ax.AXUIElementGetTypeID, c.c_ulong, []),
            (ax.AXUIElementCopyAttributeValue, c.c_int, [_PTR, _PTR, c.POINTER(_PTR)]),
            (ax.AXUIElementGetPid, c.c_int, [_PTR, c.POINTER(c.c_int)]),
            (ax.AXUIElementSetMessagingTimeout, c.c_int, [_PTR, c.c_float]),
            (ax.AXValueGetTypeID, c.c_ulong, []),
            (ax.AXValueGetValue, c.c_bool, [_PTR, c.c_int, _PTR]),
            (cf.CFGetTypeID, c.c_ulong, [_PTR]),
            (cf.CFBooleanGetTypeID, c.c_ulong, []),
            (cf.CFBooleanGetValue, c.c_bool, [_PTR]),
            (cf.CFStringGetTypeID, c.c_ulong, []),
            (cf.CFStringCreateWithCString, _PTR, [_PTR, c.c_char_p, c.c_uint32]),
            (cf.CFStringGetCString, c.c_bool, [_PTR, _PTR, c.c_long, c.c_uint32]),
            (cf.CFEqual, c.c_bool, [_PTR, _PTR]),
            (cf.CFRelease, None, [_PTR]),
            (proc.proc_pidpath, c.c_int, [c.c_int, _PTR, c.c_uint32]),
            (proc.proc_listallpids, c.c_int, [_PTR, c.c_int]),
            (proc.proc_name, c.c_int, [c.c_int, _PTR, c.c_uint32]),
        )
        for fn, result, args in bindings:
            fn.argtypes = args
            fn.restype = result

    def _own(self, stack: ExitStack, value: Optional[int]) -> int:
        """Release all copied CF objects. Thu hồi đối tượng cả khi phải hủy giữa chừng."""
        if not value:
            raise ValueError("missing CF value")
        stack.callback(self.cf.CFRelease, value)
        return value

    def _attribute(self, stack: ExitStack, element: int, name: bytes, expected: int) -> int:
        """Reject missing or wrong types before decoding. Kiểm tra kiểu dữ liệu trước khi giải mã."""
        key = self._own(stack, self.cf.CFStringCreateWithCString(None, name, _UTF8))
        value = _PTR()
        status = self.ax.AXUIElementCopyAttributeValue(element, key, c.byref(value))
        if name == b"AXFocusedApplication" and status in (-25204, -25212):
            raise _MissingFocus()
        if status != 0:
            raise ValueError(f"unavailable AX attribute {name!r} ({status})")
        handle = self._own(stack, value.value)
        if self.cf.CFGetTypeID(handle) != expected:
            raise ValueError("unexpected AX type")
        return handle

    def _pid(self, element: int) -> int:
        """Require a valid owner. Xác định tiến trình đang sở hữu cửa sổ."""
        pid = c.c_int()
        if self.ax.AXUIElementGetPid(element, c.byref(pid)) != 0 or pid.value <= 0:
            raise ValueError("invalid AX owner")
        return pid.value

    def _pair(self, stack: ExitStack, window: int, name: bytes, kind: int) -> tuple[int, int]:
        """Read CGPoint or CGSize in screen points. Chỉ dùng tọa độ logical hợp lệ."""
        handle = self._attribute(stack, window, name, self.ax.AXValueGetTypeID())
        pair = (c.c_double * 2)()
        if not self.ax.AXValueGetValue(handle, kind, pair) or not all(math.isfinite(n) and n.is_integer() for n in pair):
            raise ValueError("ambiguous AX bounds")
        return int(pair[0]), int(pair[1])

    def _process(self, pid: int) -> str:
        """Use the complete executable basename. Xác minh tên thật khi proc_name bị cắt ngắn."""
        path = c.create_string_buffer(4096)
        if self.proc.proc_pidpath(pid, path, len(path)) <= 0:
            raise ValueError("unknown executable")
        return os.path.basename(os.fsdecode(path.value)).lower().removesuffix(".app")

    def _front(self, stack: ExitStack, app: int) -> bool:
        """Ask the app for current ownership. Đọc lại trạng thái tiền cảnh qua AX của ứng dụng."""
        flag = self._attribute(stack, app, b"AXFrontmost", self.cf.CFBooleanGetTypeID())
        return bool(self.cf.CFBooleanGetValue(flag))

    def _game(self, stack: ExitStack, names: Sequence[str], timeout: float = .05) -> Optional[int]:
        """CLI fallback for a missing AXFocusedApplication. Chỉ truy vấn AX của tiến trình game đã xác minh."""
        count = self.proc.proc_listallpids(None, 0)
        if not 0 < count < 100000:
            raise ValueError("invalid process count")
        pids = (c.c_int * (count+64))()
        found = self.proc.proc_listallpids(pids, c.sizeof(pids))
        if not 0 < found < len(pids):
            raise ValueError("incomplete process list")
        buf = c.create_string_buffer(256)
        matches = []
        for pid in pids[:found]:
            if pid <= 0 or self.proc.proc_name(pid, buf, len(buf)) <= 0:
                continue
            short = os.fsdecode(buf.value).lower().removesuffix(".app")
            if not short or not any(name.startswith(short) for name in names) or self._process(pid) not in names:
                continue
            app = self._own(stack, self.ax.AXUIElementCreateApplication(pid))
            if self.ax.AXUIElementSetMessagingTimeout(app, timeout) != 0:
                raise ValueError("cannot limit AX query")
            if self._front(stack, app):
                matches.append(app)
        return matches[0] if len(matches) == 1 else None

    def focused(self, process_names: Sequence[str], *, timeout: float = .05) -> dict[str, object]:
        """Inspect only the permitted application. Không đọc tiêu đề của ứng dụng khác."""
        with ExitStack() as stack:
            system = self._own(stack, self.ax.AXUIElementCreateSystemWide())
            element = self.ax.AXUIElementGetTypeID()
            try:
                app = self._attribute(stack, system, b"AXFocusedApplication", element)
            except _MissingFocus:
                candidate = self._game(stack, process_names, timeout)
                if candidate is None:
                    return {"rect": (0, 0, 0, 0)}
                app = candidate
            pid = self._pid(app)
            process = self._process(pid)
            if process not in process_names:
                return {"rect": (0, 0, 0, 0)}
            if self.ax.AXUIElementSetMessagingTimeout(app, timeout) != 0:
                raise ValueError("cannot limit AX query")
            win = self._attribute(stack, app, b"AXFocusedWindow", element)
            if self._pid(win) != pid or self.ax.AXUIElementSetMessagingTimeout(win, timeout) != 0:
                raise ValueError("window owner mismatch")
            name = self._attribute(stack, win, b"AXTitle", self.cf.CFStringGetTypeID())
            title = c.create_string_buffer(2048)
            if not self.cf.CFStringGetCString(name, title, len(title), _UTF8) or not title.value:
                raise ValueError("invalid window title")
            position = self._pair(stack, win, b"AXPosition", 1)
            size = self._pair(stack, win, b"AXSize", 2)
            if not self._front(stack, app) or not self.cf.CFEqual(win, self._attribute(stack, app, b"AXFocusedWindow", element)):
                raise ValueError("focus changed")
            return {"app_name": process, "process_name": process, "title": title.value.decode("utf-8"),
                    "rect": (*position, *size), "pid": pid}


@lru_cache(maxsize=1)
def _native() -> Optional[_AX]:
    """Cache symbols only. Không lưu trạng thái tiến trình hoặc cửa sổ giữa các lần kiểm tra."""
    if sys.platform == "darwin":
        try:
            return _AX()
        except (AttributeError, OSError):
            pass
    return None


def observed_game() -> dict[str, object]:
    """Inspect PoE 2 while Sky owns input. Chỉ quan sát, không dùng để cấp quyền điều khiển."""
    native = _native()
    try:
        # A slow game can exceed the input deadline. Chỉ tăng thời gian chờ khi quan sát.
        if native is not None and native.ax.AXIsProcessTrusted():
            return native.focused(["path of exile 2"], timeout=.25)
    except (OSError, ValueError, c.ArgumentError):
        pass
    return {"focus_error": True, "rect": (0, 0, 0, 0)}


def foreground(process_names: Sequence[str]) -> Optional[dict[str, Any]]:
    """Fall back only for unavailable APIs. Mất quyền, lỗi đọc hay cửa sổ đổi phải dừng an toàn."""
    native = _native()
    if native is None:
        return None
    try:
        # A hidden driver also owns input. Kiểm tra cả Skydive đang ẩn, không ghi danh sách tiến trình.
        probe = subprocess.run(["/usr/bin/pgrep", "-ix", "Skydive"], timeout=.12, check=False,
                               stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        if probe.returncode == 0:
            return {"skydive": True, "rect": (0, 0, 0, 0)}
        if probe.returncode == 1 and native.ax.AXIsProcessTrusted():
            return native.focused(process_names)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        pass
    return {"focus_error": True, "rect": (0, 0, 0, 0)}
