"""Bounded in-client recovery. Khôi phục trong game, giới hạn lần bấm và thời gian chờ."""

from __future__ import annotations

import math
import re
import plistlib
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from PIL import Image

from .core_loader import AgentAction, GameState, HudTelemetry
from .poe2_ocr import Labels


def _norm(value: str) -> str:
    """Normalize UI labels only. Chuẩn hóa nhãn để đối chiếu chính xác."""
    return " ".join(value.strip(" .!").casefold().split())


def _hold(reason: str, stop: bool = False) -> AgentAction:
    """Never type credentials. Dừng an toàn nếu phải đăng nhập thủ công."""
    return AgentAction("pause_human" if stop else "wait", hold_ms=120, reason=reason,
                       safety_hold=stop, decision_source="poe2_recovery")


class Recovery:
    """Recognize a lost connection or a frozen view. Phân biệt mất kết nối, màn tải và hình đứng."""

    def __init__(self, character: str = ""):
        """Keep a character hint in memory only. Không ghi tên nhân vật ra nhật ký."""
        self._name = _norm(character)
        self.clicks = self.rejoins = self.stalls = 0
        self.reset()

    def reset(self) -> None:
        """Forget stale prompts. Hủy xác nhận cũ khi người chơi tiếp quản."""
        self._candidate: Optional[Tuple[str, int, int]] = None
        self._candidate_at = -1e9
        self._last_click = -1e9
        self._attempts = 0
        self._started: Optional[float] = None
        self._frozen: Optional[float] = None
        self._last_view = b""
        self._ok_frames = 0
        self._loading_since: Optional[float] = None
        self._last_stage = ""
        self.reason = ""

    @property
    def pending(self) -> bool:
        """A reconnect is in progress. Đang chờ máy chủ phản hồi."""
        return self._started is not None

    def begin_rejoin(self, now: float) -> None:
        """Require full re-entry checks on restart. Kiểm tra lại nhân vật sau khi mở lại game."""
        self.reset()
        self._started = now

    def summary(self) -> Dict[str, Any]:
        """No screen text. Chỉ ghi số lần xử lý."""
        return dict(reconnect_clicks=self.clicks, rejoined=self.rejoins,
                    stalls=self.stalls, pending=self.pending, reason=self.reason)

    def _prompt(self, labels: Labels, w: int, h: int) -> Optional[Tuple[str, int, int]]:
        """Anchor each button to its own panel. Đúng thông báo, đúng nút, đúng vùng."""
        center = [(_norm(t), x, y) for t, x, y in labels if .18*w < x < .82*w and .12*h < y < .91*h]
        lost = any(re.search(r"\b(disconnected|disconnection|connection (?:lost|failed)|"
                             r"failed to connect|unable to connect|lost connection)\b", s)
                   for s, _, _ in center)
        words = {_norm(t) for t, _, _ in labels}
        if lost:
            stage, names = "retry", {"reconnect", "retry", "ok", "try again"}
        elif self.pending and ("gateway" in words or "select gateway" in words):
            stage, names = "login", {"login", "log in", "connect"}
        elif self.pending and words.intersection({"character selection", "select character", "characters"}):
            # Require exactly the saved identity on the selected row. Không chọn theo thứ tự danh sách.
            selected = [t for t, x, y in labels if x > .5*w and .13*h < y < .80*h
                        and _norm(t) in {"selected: " + self._name, "selected character: " + self._name}]
            if not self._name or len(selected) != 1:
                return ("identity", 0, 0)
            stage, names = "play", {"play", "enter game"}
        else:
            return None
        buttons = [(stage, x, y) for s, x, y in center if s in names
                   and (.30*w < x < .7*w if stage == "retry" else True) and y > .36*h]
        return buttons[0] if len(buttons) == 1 else ("ambiguous", 0, 0)

    def decide(self, tel: HudTelemetry, frame: Image.Image, labels: Labels, now: float,
               sampled: bool = True) -> Optional[AgentAction]:
        """Confirm two fresh observations. Cần hai lần đọc mới trước mỗi thao tác kết nối."""
        w, h = frame.size
        if tel.captcha_detected or tel.detected_state == GameState.CAPTCHA_HOLD or any(
            re.search(r"\b(captcha|verification code|two.factor|verify you|password|passcode|authentication code)\b",
                      t.casefold()) for t, _, _ in labels
        ):
            self.reset()
            self.reason = "verification_required"
            return _hold(self.reason, True)
        if tel.pause_menu_open or tel.checkpoints_modal_open or tel.tab_overlay_open:
            self._candidate = None
            self._last_view = b""
            return _hold("overlay") if self.pending else None

        prompt = self._prompt(labels, w, h)
        if prompt:
            if self._started is None:
                self._started = now
            self._ok_frames = 0
            self._last_view = b""
        if self.pending:
            if self._started is not None and now - self._started >= 100:
                self.reason = "reconnect_timeout"
                return _hold(self.reason, True)
            if prompt:
                stage, x, y = prompt
                if stage == "identity":
                    self.reason = "confirm_character"
                    return _hold(self.reason, True)
                if stage == "ambiguous":
                    self._candidate = None
                    return _hold("wait_for_button")
                if self._attempts >= 5 or (stage == self._last_stage and self._attempts >= 3):
                    self.reason = "retry_limit"
                    return _hold(self.reason, True)
                if now - self._last_click < min(16, 2 ** self._attempts):
                    return _hold("reconnect_backoff")
                prev = self._candidate
                elapsed = now - self._candidate_at
                if (not prev or prev[0] != stage or math.hypot(x - prev[1], y - prev[2]) > w * .012
                        or elapsed > 4):
                    self._candidate, self._candidate_at = prompt, now
                    return _hold("verify_prompt")
                if elapsed < .35 or not sampled:
                    return _hold("verify_prompt")
                self._candidate = None
                self._last_click, self._last_stage = now, stage
                self._attempts += 1
                self.clicks += 1
                return AgentAction("move_click", x=x, y=y, button="left", hold_ms=75,
                                   decision_source="poe2_recovery", reason=stage)
            if sampled or tel.is_loading:
                self._candidate = None
            ready = (not tel.is_loading and not tel.is_modal_open and tel.hp_pct > 0 and tel.resource_pct > 0
                     and bool(tel.ready_skills) and tel.detected_state in
                     (GameState.NAVIGATION, GameState.WAIT_TARGET, GameState.LOOT, GameState.COMBAT))
            # Fast ticks between OCR reads cannot establish that the dialog disappeared.
            # Không lấy khung chưa đọc chữ làm bằng chứng hộp thoại đã biến mất.
            if not ready:
                self._ok_frames = 0
            elif sampled:
                self._ok_frames += 1
            if self._ok_frames >= 3:
                self.rejoins += 1
                self.reset()
            return _hold("verify_game_hud")

        # Stop sending inputs to a frozen client. Chờ hình thay đổi, không ép đóng ứng dụng.
        if tel.is_loading:
            self._loading_since = now if self._loading_since is None else self._loading_since
            if now - self._loading_since > 90:
                self.reason = "loading_timeout"
                return _hold(self.reason, True)
        else:
            self._loading_since = None
        if tel.is_loading or tel.is_dead:
            self._last_view = b""
            return None
        view = frame.resize((64, 36)).convert("L").tobytes()
        if view != self._last_view:
            self._frozen, self._last_view = now, view
            self.reason = ""
        elif self._frozen is not None and now - self._frozen >= 12:
            if self.reason != "frozen":
                self.stalls += 1
            self.reason = "frozen"
            return _hold(self.reason, now - self._frozen >= 60)
        return None


class ClientRestart:
    """One optional restart after a verified exit. Chỉ mở lại một lần nếu ứng dụng đã thoát."""

    app = Path("/Applications/Path of Exile 2.app")

    def __init__(self) -> None:
        """Arm only after observing the target. Phải từng thấy đúng cửa sổ game."""
        self.armed = False
        self.attempted = False
        self.reopened = False
        self._next_check = 0.
        self._missing: Optional[float] = None
        self._opened_at: Optional[float] = None

    @staticmethod
    def _absent() -> bool:
        """A failed lookup is not proof of exit. Không chạy thêm game nếu lệnh kiểm tra lỗi."""
        result = subprocess.run(["/usr/bin/pgrep", "-x", "Path of Exile 2"], timeout=2, capture_output=True)
        return result.returncode == 1 and not result.stderr

    def _open(self) -> None:
        """Use only the verified native game bundle. Chỉ mở đúng ứng dụng Mac đã kiểm tra."""
        if sys.platform != "darwin" or self.app.resolve() != self.app:
            raise ValueError("unknown installation")
        with (self.app / "Contents" / "Info.plist").open("rb") as stream:
            info = plistlib.load(stream)
        if info.get("CFBundleIdentifier") != "com.GGG.PathOfExile2" or info.get("CFBundleExecutable") != self.app.stem:
            raise ValueError("unknown client")
        subprocess.run(["/usr/bin/open", str(self.app)], check=True, timeout=5, capture_output=True)

    def poll(self, now: float, active: bool, focused: bool) -> str:
        """Ignore ordinary app switches. Không mở game vì đổi cửa sổ hoặc đang điều khiển thủ công."""
        if not active:
            self.armed = False
            self._missing = self._opened_at = None
        elif focused:
            self.armed = True
            self._missing = None
            if self._opened_at is not None:
                self._opened_at = None
                return "rejoin"
        elif self._opened_at is not None:
            if now - self._opened_at > 120:
                return "stop"
        elif self.armed and now >= self._next_check:
            self._next_check = now + 4
            try:
                if not self._absent():
                    self._missing = None
                elif self._missing is None:
                    self._missing = now
                elif now - self._missing >= 12:
                    if self.attempted:
                        return "stop"
                    self.attempted = True
                    self._open()
                    self.reopened = True
                    self._opened_at = now
            except (OSError, ValueError, subprocess.SubprocessError, plistlib.InvalidFileException):
                return "stop"
        return "wait"
