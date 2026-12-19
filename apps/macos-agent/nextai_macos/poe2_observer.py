"""Passive PoE 2 observations during a verified Skydive turn.
Chỉ đọc game khi Skydive đã nhận lượt điều khiển.
"""
from __future__ import annotations

import ctypes as c
import math
import plistlib
import subprocess
import time
from collections import Counter
from contextlib import ExitStack
from functools import lru_cache
from typing import Any, Optional

from PIL import Image

from .core_loader import GameState, StagePlaybookStore, Tier1VisionPerception, load_macos_profile
from .macos_input import MacOSFocusGuard
from .poe2_focus import observed_game
from .poe2_memory import passive_death
from .poe2_ocr import HudReader
from .poe2_sync import ExperienceSync
from .poe2_well import verified_town

Rect = tuple[int, int, int, int]
_PROFILE = "poe2_click_to_move"
_GAME = "path of exile 2"
_TITLES = {_GAME, "path of exile"}
_PLAY = {GameState.NAVIGATION, GameState.COMBAT, GameState.LOOT, GameState.WAIT_TARGET}
_P = c.c_void_p
_U = c.c_uint32
_SIZE = c.c_size_t


class _Rect(c.Structure):
    """Quartz geometry in logical points. Tọa độ cửa sổ theo điểm."""
    _fields_ = [(k, c.c_double) for k in ("x", "y", "width", "height")]


class _Window:
    """Acquire only one WindowServer surface in memory. Chỉ lấy ảnh một cửa sổ trong RAM."""

    def __init__(self) -> None:
        """Use explicit ABI types for retained references. Khai báo kiểu rõ ràng cho tham chiếu cần nhả."""
        cg = self.cg = c.CDLL("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
        cf = self.cf = c.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
        bindings: tuple[tuple[Any, Any, list[Any]], ...] = (
            (cg.CGWindowListCopyWindowInfo, _P, [_U, _U]),
            (cf.CFPropertyListCreateData, _P, [_P, _P, c.c_long, c.c_ulong, _P]),
            (cf.CFDataGetLength, c.c_long, [_P]),
            (cf.CFDataGetBytePtr, _P, [_P]),
            (cf.CFRelease, None, [_P]),
            (cg.CGWindowListCreateImage, _P, [_Rect, _U, _U, _U]),
            (cg.CGImageGetWidth, _SIZE, [_P]),
            (cg.CGImageGetHeight, _SIZE, [_P]),
            (cg.CGColorSpaceCreateDeviceRGB, _P, []),
            (cg.CGBitmapContextCreate, _P, [_P, _SIZE, _SIZE, _SIZE, _SIZE, _P, _U]),
            (cg.CGContextDrawImage, None, [_P, _Rect, _P]),
        )
        for fn, result, args in bindings:
            fn.argtypes, fn.restype = args, result

    def _own(self, stack: ExitStack, ref: Optional[int]) -> int:
        """Fail on missing references and release in reverse order. Nhả tài nguyên theo thứ tự ngược."""
        if not ref:
            raise RuntimeError("missing_window_data")
        stack.callback(self.cf.CFRelease, ref)
        return ref

    def front(self, rect: Rect) -> Optional[tuple[int, int]]:
        """Match the first normal window, excluding desktop elements. Xác nhận đúng cửa sổ trước cùng."""
        with ExitStack() as stack:
            info = self._own(stack, self.cg.CGWindowListCopyWindowInfo(17, 0))
            data = self._own(stack, self.cf.CFPropertyListCreateData(None, info, 200, 0, None))
            size, buf = self.cf.CFDataGetLength(data), self.cf.CFDataGetBytePtr(data)
            if not buf or not 0 < size <= 16_000_000:
                return None
            badge_pid = None
            for item in plistlib.loads(c.string_at(buf, size)):
                if item.get("kCGWindowLayer") != 0:
                    continue
                bounds = item.get("kCGWindowBounds", {})
                owner = str(item.get("kCGWindowOwnerName", "")).casefold()
                pid, wid = item.get("kCGWindowOwnerPID"), item.get("kCGWindowNumber")
                if (owner != _GAME or not item.get("kCGWindowIsOnscreen", False)
                        or type(pid) is not int or type(wid) is not int or min(pid, wid) <= 0):
                    return None
                # Allow only the exact macOS sharing badge on this title bar.
                # Chỉ nhận đúng biểu tượng chia sẻ macOS trên thanh tiêu đề cùng tiến trình.
                box = tuple(bounds.get(k) for k in ("X", "Y", "Width", "Height"))
                if badge_pid is None and box == (rect[0]+12, rect[1]+4, 66, 20):
                    badge_pid = pid
                    continue
                if box != rect or (badge_pid is not None and badge_pid != pid):
                    return None
                return pid, wid
        return None

    def grab(self, wid: int, rect: Rect) -> Image.Image:
        """Include only the game, excluding overlapping applications. Loại mọi lớp ứng dụng khác khỏi ảnh."""
        w, h = rect[2:]
        with ExitStack() as stack:
            # IncludingWindow, IgnoreFraming, NominalResolution. Chỉ cửa sổ chỉ định, bỏ viền và bóng.
            native = self._own(stack, self.cg.CGWindowListCreateImage(_Rect(*rect), 8, wid, 17))
            if (self.cg.CGImageGetWidth(native), self.cg.CGImageGetHeight(native)) != (w, h):
                raise ValueError("window_size")
            pixels = c.create_string_buffer(w*h*4)
            rgb = self._own(stack, self.cg.CGColorSpaceCreateDeviceRGB())
            ctx = self._own(stack, self.cg.CGBitmapContextCreate(pixels, w, h, 8, 4*w, rgb, 5))
            self.cg.CGContextDrawImage(ctx, _Rect(0, 0, w, h), native)
            return Image.frombytes("RGB", (w, h), pixels.raw, "raw", "RGBX")


@lru_cache(maxsize=1)
def _api() -> _Window:
    """Cache only library bindings. Chỉ giữ con trỏ hàm, luôn xác minh lại cửa sổ."""
    return _Window()


def _valid_rect(rect: Rect) -> bool:
    """Bound memory use before capture. Giới hạn kích thước trước khi chụp."""
    return (isinstance(rect, tuple) and len(rect) == 4 and all(type(v) is int for v in rect)
            and 720 <= rect[2] <= 3840 and 400 <= rect[3] <= 2200)


def grab_poe2(rect: Rect) -> Image.Image:
    """Capture a pre-authorized game window, failing closed if ID or API changes.
    Chụp đúng cửa sổ vừa được xác minh, từ chối nếu đổi cửa sổ hoặc thiếu API.
    """
    if not _valid_rect(rect):
        raise ValueError("unsupported_rect")
    try:
        api = _api()
        identity = api.front(rect)
        if not identity:
            raise RuntimeError("unverified_window")
        image = api.grab(identity[1], rect)
        if image.size != rect[2:] or image.mode != "RGB" or api.front(rect) != identity:
            raise RuntimeError("window_changed")
        return image
    except (AttributeError, OSError, TypeError, ValueError, plistlib.InvalidFileException, c.ArgumentError) as exc:
        raise RuntimeError("capture_unavailable") from exc


class Observer:
    """One owner per accepted Skydive task. Mỗi lượt Skydive đã nhận dùng một bộ quan sát."""

    def __init__(self) -> None:
        """Accumulate numeric evidence only. Chỉ lưu các tín hiệu đã lọc."""
        profile = load_macos_profile(_PROFILE)
        self.guard = MacOSFocusGuard(process_names=[_GAME], title_keywords=profile.window_title_keywords,
                                     exclusive_game=False, require_both=True, window_inspector=observed_game)
        self.vision = Tier1VisionPerception(profile)
        self._window: Optional[_Window] = None
        self._identity: Optional[tuple[int, int]] = None
        self._rows: list[tuple[str, float]] = []
        self._counts: Counter[str] = Counter()
        self._ticks = self._changes = self._skipped = 0
        self._last: Optional[float] = None
        self._seconds = 0.
        self._dead = False
        self._live = False
        self._issue = ""
        self._closed = False
        self._reflections = 0
        self._sync = "not_run"
        self._reader = HudReader()
        self._pending_step = self._step = ""
        self._read_at = -math.inf

    def _read_step(self, frame: Image.Image, now: float) -> None:
        """Pair nearby readings for reports only. Không dùng kết quả để phát phím hay xác nhận nhặt đồ."""
        elapsed = now - self._read_at
        if 0 <= elapsed < 4:
            return
        step = self._reader.vale_step(frame)
        self._step = step if step == self._pending_step and 4 <= elapsed <= 12 else ""
        self._pending_step, self._read_at = step, now

    def _skip(self, reason: str) -> bool:
        """Never credit interruptions. Không cộng thời gian gián đoạn."""
        self._last = None
        self._skipped += 1
        if reason != "idle":
            self._pending_step = self._step = ""
        self._issue = reason
        return False

    def _verified(self, rect: Rect) -> Optional[tuple[int, int]]:
        """Require matching app, title, rectangle and owner. Xác minh cả tiến trình, tên và vùng chụp."""
        ok, info = self.guard.is_target_foreground()
        if (not ok or str(info.get("process_name", "")).casefold() != _GAME or info.get("rect") != rect
                or str(info.get("title", "")).casefold() not in _TITLES):
            return None
        if self._window is None:
            self._window = _api()
        identity = self._window.front(rect)
        # Both APIs must identify the same process. Hai API phải cùng xác nhận mã tiến trình.
        pid = info.get("pid")
        if identity and type(pid) is int and pid > 0 and pid == identity[0]:
            return identity
        return None

    def sample(self, rect: Rect) -> bool:
        """Call only after confirmed submission. Chỉ gọi sau khi xác minh Skydive đã nhận việc."""
        if self._closed or self._issue == "verification_required":
            return False
        if not _valid_rect(rect):
            return self._skip("unsupported_rect")
        try:
            identity = self._verified(rect)
            if not identity or not self._window or (self._identity and self._identity != identity):
                return self._skip("unverified_window")
            self._identity = identity
            now = time.monotonic()
            pic = self._window.grab(identity[1], rect)
            if pic.size != rect[2:] or pic.mode != "RGB" or self._verified(rect) != identity:
                return self._skip("window_changed")
            self._ticks += 1
            tel = self.vision.analyze(pic, frame_index=self._ticks, captured_monotonic_s=now)
            state, hp = tel.detected_state, float(tel.hp_pct)
            if tel.captcha_detected or state in (GameState.CAPTCHA_HOLD, GameState.PAUSE_REVIEW):
                return self._skip("verification_required")
            if (tel.is_modal_open or tel.pause_menu_open or tel.tab_overlay_open or tel.checkpoints_modal_open
                    or tel.is_loading or state == GameState.LOADING):
                return self._skip("overlay_or_loading")
            if not math.isfinite(hp) or not 0 <= hp <= 100:
                return self._skip("invalid_hud")
            dead = tel.is_dead or state == GameState.DEAD or passive_death(
                {"state": state.value, "hp_pct": hp}, pic)
            if dead:
                self._pending_step = self._step = ""
                if self._dead or not self._live:
                    return self._skip("waiting_for_revival")
                self._dead = True
                state, hp = GameState.DEAD, 0.
            elif (state not in _PLAY or hp <= 0 or (not tel.ready_skills and not tel.enemies
                  and (not self._live or self._dead or verified_town(pic, [])))):
                return self._skip("unverified_hud")
            else:
                self._live, self._dead = True, False
                self._read_step(pic, now)
            # Motion without a health or state change is a weak activity signal, never a kill.
            # Chuyển động đơn lẻ chỉ là tín hiệu hoạt động, không chứng minh hạ quái.
            if self._rows:
                previous, previous_hp = self._rows[-1]
                if previous == state.value and abs(previous_hp-hp) < 2 and not tel.motion_delta > 3:
                    return self._skip("idle")
                self._changes += 1
            if self._last is not None and 0 < now-self._last <= 5:
                self._seconds += now-self._last
            self._last = None if dead else now
            self._rows.append((state.value, hp))
            self._counts[state.value] += 1
            self._issue = ""
            return True
        except (AttributeError, OSError, ValueError, RuntimeError, TypeError, plistlib.InvalidFileException,
                subprocess.SubprocessError, c.ArgumentError):
            return self._skip("capture_failed")

    def summary(self) -> dict[str, Any]:
        """No raw observations in reports. Báo cáo chỉ chứa chỉ số tổng hợp."""
        return dict(samples=len(self._rows), active_seconds=round(self._seconds, 2), states=dict(self._counts),
                    deaths=self._counts["DEAD"], changes=self._changes, skipped=self._skipped,
                    last_state=self._rows[-1][0] if self._rows else None, issue=self._issue,
                    reflections=self._reflections, sync=self._sync, quest_step=self._step or None)

    def finish(self) -> dict[str, Any]:
        """Distill once, syncing only when enabled. Chưng cất đúng một lần theo cấu hình đồng bộ."""
        if self._closed:
            return self.summary()
        self._closed = True
        self._reader.close()
        if not self._changes:
            return self.summary()
        try:
            # Watching a stationary player cannot establish a navigation error.
            # Quan sát thụ động không đủ để xác nhận người chơi kẹt đường.
            rows = (dict(state=state, hp_pct=hp, is_dead=state == "DEAD", is_loading=False,
                         is_modal_open=False, is_stuck=False) for state, hp in self._rows)
            results = StagePlaybookStore().distill_episode_reflection(_PROFILE, rows, persist=True)
            self._reflections = len(results)
            sync = ExperienceSync()
            self._sync = str(sync.publish()["status"]) if sync.enabled() else "disabled"
        except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as exc:
            self._sync = "failed"
            self._issue = type(exc).__name__
        return self.summary()
