"""A verified round trip to the Clearfell well. Hồi bình ở trại và xác nhận đúng đường về."""

from __future__ import annotations

import math
from typing import Any, Dict, Optional, Sequence, Tuple

import numpy as np
from PIL import Image

from .core_loader import AgentAction, GameState, HudTelemetry
from .poe2_loadout import panel_open
from .poe2_ocr import Labels
from .poe2_route import _tracker

Point = Tuple[int, int]
_TOWN = "clearfell encampment"
_FIELD = (GameState.NAVIGATION, GameState.LOOT, GameState.WAIT_TARGET)
_SURVEY_SECONDS = 30.
_BUTTON = (737, 518)
# Measured brightness and text contrast at 960 × 568. Mẫu độ sáng và nét chữ ở cửa sổ đã đo.
_BUTTON_LIGHT = (48, 46, 29, 26, 36, 66, 86, 72, 76, 83, 52, 30, 26, 36, 65)
_WELL = (12, 86, 96, 98, 50, 52, 77, 56, 66, 48, 70, 14)
_SPENT = (20, 48, 46, 62, 48, 46, 32, 60, 43, 54, 45, 19)
_PLATES = {
    _TOWN: (8, 76, 64, 30, 73, 30, 87, 38, 80, 64, 80, 63, 42, 56, 34, 55, 32, 50, 34, 44, 30, 10, 71, 40,
            63, 66, 58, 59, 56, 34, 66, 61, 72, 78, 83, 28, 74, 58, 80, 86, 92, 22, 80, 32, 84, 96, 35, 74, 47, 9),
    "red vale": (9, 12, 28, 82, 53, 70, 55, 77, 39, 56, 18, 16, 82, 58, 34, 46, 28, 52, 55, 20, 56, 68, 43,
                 47, 80, 51, 57, 36, 60, 14, 8, 15),
    "grelwood": (15, 58, 64, 34, 66, 83, 14, 78, 20, 12, 58, 48, 32, 82, 44, 52, 38, 56, 42, 44, 46, 64, 36,
                 57, 54, 64, 54, 70, 37, 58, 70, 7),
    "mud burrow": (6, 6, 38, 76, 56, 95, 36, 47, 60, 52, 48, 52, 17, 50, 66, 30, 52, 48, 34, 86, 42, 82, 59,
                   54, 50, 64, 55, 68, 80, 45, 8, 7),
}


def _normal(text: str) -> str:
    """Compare whole names only. Chỉ khớp tên đầy đủ."""
    return " ".join(text.lower().split()).removeprefix("the ")


def _match(view: np.ndarray, ref: Sequence[int], center: Point, rx: int, ry: int, minimum: float) -> Optional[Point]:
    """Find a unique local text peak. Bỏ qua nếu nhiều nhãn khớp ở vị trí khác nhau."""
    x, y = center
    n = len(ref)
    g = view[y-ry-4:y+ry+4, x-rx-n:x+rx+n, 1].astype(np.float32)
    pairs = (g[:, :-1] + g[:, 1:]) * .5
    windows = np.lib.stride_tricks.sliding_window_view
    contrast = np.ptp(windows(pairs, 8, axis=0), axis=-1)
    patches = windows(contrast, 2*n-1, axis=1)[:, :, ::2]
    centered = patches - patches.mean(axis=2, keepdims=True)
    pattern = np.asarray(ref, dtype=np.float32)
    dots = (centered * (pattern - pattern.mean())).mean(axis=2)
    score = dots / (np.maximum(centered.std(axis=2), 8) * pattern.std())
    ys, xs = np.nonzero(score >= minimum)
    if not len(xs) or np.ptp(xs) > 6 or np.ptp(ys) > 6:
        return None
    j, i = np.unravel_index(score.argmax(), score.shape)
    return x + int(i) - rx, y + int(j) - ry


def _portal(view: np.ndarray, labels: Labels, destination: str) -> Optional[Point]:
    """Confirm the floating name and blue-white arc. Kiểm tra cả tên cổng lẫn vòng sáng xanh."""
    point = _match(view, _PLATES[destination], (465, 162), 82, 53, .80)
    if point is None:
        return None
    x, y = point
    # Reject a conflicting exact OCR name even if the visual template matches.
    # Hủy khi chữ đọc được ở cổng khác tên đích đã xác nhận.
    for text, u, v in labels:
        if abs(x-u) < 50 and abs(y-v) < 10 and _normal(text) in _PLATES and _normal(text) != destination:
            return None
    r, g, b = view[y+9:y+100, x-51:x+51].astype(np.int16).transpose(2, 0, 1)
    blue = (b > 145) & (b > r+21)
    white = (r > 145) & (g > 145) & (b > 150)
    if not (.06 < blue.mean() < .65 and .05 < white.mean() < .56):
        return None
    return point


def _basin(view: np.ndarray) -> Optional[Point]:
    """Locate the usable Well plus its water. Xác nhận tên giếng và nước đang sáng."""
    point = _match(view, _WELL, (676, 148), 5, 5, .91)
    if point is not None:
        x, y = point
        r, g, b = view[y+12:y+60, x-30:x+30].astype(np.int16).transpose(2, 0, 1)
        if ((b > 75) & (g > 75) & (g > r+12)).mean() > .25:
            return point
    return None


def _origin(tel: HudTelemetry, view: np.ndarray, zone: str) -> str:
    """Resolve local evidence only. Không suy ra vị trí từ dòng nhiệm vụ di chuyển."""
    hint = _normal(tel.zone_name) if tel.zone_confidence >= .9 else ""
    if zone and hint and _normal(zone) != hint:
        return ""
    name = _normal(zone) or hint
    if name:
        return name
    goals = _tracker(view)
    if "Obelisks of Rust" in goals or "Rune of Power" in goals or "Runes of Power" in goals:
        if "Find the entrance" not in goals:
            return "red vale"
    return ""


def _disabled(view: np.ndarray) -> bool:
    """Check disabled attack icon. Xác minh biểu tượng tấn công đã chuyển xám."""
    bar = view[505:523, 769:787]
    return bool(40 < bar.mean() < 118 and bar.std() > 12 and np.ptp(bar, axis=2).mean() < 27)


def verified_town(frame: Image.Image, labels: Labels) -> bool:
    """Identify the camp with three markers. Chỉ nhận trại khi có đủ ba mốc độc lập."""
    if frame.size != (960, 568) or panel_open(frame):
        return False
    view = np.asarray(frame.convert("RGB"))
    if not _disabled(view) or not (_basin(view) or _match(view, _SPENT, (628, 173), 5, 5, .86)):
        return False
    return sum(_portal(view, labels, name) is not None for name in _PLATES if name != _TOWN) == 1


class TownWell:
    """At most four confirmed clicks per trip. Mỗi chuyến tối đa bốn lượt bấm đã xác minh."""

    def __init__(self) -> None:
        """Keep session budgets across resets. Giữ giới hạn chuyến khi mất tiêu điểm."""
        self.trips = self.refills = self.returned = self.clicks = 0
        self.cooldown = 0.
        self.issue = ""
        self.reset()

    @property
    def active(self) -> bool:
        """Ask for frequent observations. Yêu cầu đọc thường xuyên khi về trại."""
        return self.phase != "idle"

    def reset(self) -> None:
        """Invalidate all pending evidence. Hủy tọa độ và bằng chứng cũ."""
        self.phase = "idle"
        self.origin = ""
        self.since = 0.
        self.last_hp = 0.
        self.last_frame = -1
        self.refill_verified = False
        self.candidate: Optional[Point] = None
        self.at = 0.
        self.pending: Optional[AgentAction] = None

    def summary(self) -> Dict[str, Any]:
        """Report counts only. Không lưu ảnh, tên hay chữ nhận dạng."""
        return dict(phase=self.phase, trips=self.trips, refills=self.refills, returned=self.returned,
                    clicks=self.clicks, issue=self.issue)

    def _stop(self, reason: str) -> AgentAction:
        """Do not navigate blindly after failure. Nhường điều khiển khi thiếu bằng chứng."""
        self.issue = reason
        self.reset()
        return AgentAction("pause_human", safety_hold=True, decision_source="poe2_well", reason=reason)

    def confirmed(self, action: AgentAction, now: float) -> None:
        """Advance on actual dispatch only. Chỉ chuyển bước sau khi lệnh đã được phát."""
        if self.pending is None or action is not self.pending:
            return
        if self.phase == "prepare":
            self.trips += 1
            self.cooldown = now + 120
        self.clicks += 1
        self.phase = {"prepare": "portal", "portal": "town", "town": "refill", "refill": "return"}[self.phase]
        self.since = now
        self.pending = None
        self.candidate = None

    def resume(self, now: float, success: bool) -> AgentAction:
        """Require new portal samples after the bag closes. Xác minh lại cổng sau khi đóng túi."""
        if self.phase != "survey" or not success:
            return self._stop("well_survey_aborted")
        if not 0 <= now-self.since < _SURVEY_SECONDS:
            return self._stop("well_timeout_survey")
        self.phase, self.since = "refill", now
        self.candidate, self.at = None, 0.
        return AgentAction("wait", decision_source="poe2_well", reason="verify refill")

    def decide(self, tel: HudTelemetry, frame: Image.Image, labels: Labels, now: float, sampled: bool = True,
               zone: str = "", *, survey: bool = False) -> Optional[AgentAction]:
        """Propose one verified step. Chỉ đề xuất một bước với ảnh mới và an toàn."""
        wait = AgentAction("wait", decision_source="poe2_well", reason="verify " + self.phase)
        loading = tel.is_loading or tel.detected_state == GameState.LOADING
        needs = 0 < tel.hp_pct < 65 and 0 <= tel.life_flask_pct < 12
        if not self.active and (not needs or now < self.cooldown or loading):
            return None
        scanning = self.phase == "survey"
        blocked = {"trade", "buy", "sell", "purchase", "confirm", "destroy", "discard", "stash tabs", "shop", "password"}
        if not scanning:
            blocked.add("inventory")
        if (frame.size != (960, 568) or frame.size != (tel.screen_width, tel.screen_height)
                or tel.captcha_detected or tel.detected_state == GameState.CAPTCHA_HOLD
                or not 0 <= (tel.frame_age_ms or 0) <= 450 or tel.pause_menu_open or tel.tab_overlay_open
                or tel.checkpoints_modal_open or (not scanning and (tel.is_modal_open or panel_open(frame)))
                or (tel.detected_state not in (*_FIELD, GameState.COMBAT, GameState.DEAD, GameState.LOADING)
                    and not (scanning and tel.detected_state == GameState.INVENTORY))
                or any(_normal(s) in blocked for s, _, _ in labels)):
            return self._stop("well_interrupted") if self.active else None
        if scanning:
            # Never own a click while InventorySurvey owns the panel. Không bấm cổng khi đang kiểm tra túi.
            if not 0 <= now-self.since < _SURVEY_SECONDS:
                return self._stop("well_timeout_survey")
            if (tel.frame_index <= self.last_frame or loading or tel.is_dead or tel.detected_state == GameState.DEAD
                    or tel.enemies or tel.incoming_threat or tel.ready_skills or tel.hp_delta < -1
                    or not 65 <= tel.hp_pct <= 100 or tel.debug_meta.get("fire_warning")
                    or tel.debug_meta.get("bramble_flash") is not None):
                return self._stop("well_survey_interrupted")
            self.last_frame = tel.frame_index
            return wait
        if self.active:
            timeout = 36 if self.phase in ("town", "return") else 12
            if not 0 <= now-self.since < timeout:
                return self._stop("well_timeout_" + self.phase)
            if tel.frame_index <= self.last_frame:
                self.candidate = None
                return wait
        self.last_frame = tel.frame_index
        if loading:
            self.candidate = None
            return wait if self.phase in ("town", "return") else self._stop("unexpected_load")
        if (tel.is_dead or tel.detected_state == GameState.DEAD or tel.enemies or tel.hp_delta < -1
                or tel.debug_meta.get("fire_warning") or tel.debug_meta.get("bramble_flash") is not None
                or (self.phase in ("idle", "prepare", "portal") and tel.detected_state == GameState.COMBAT)):
            self.reset()
            return None
        if tel.incoming_threat or not 0 < tel.hp_pct <= 100 or not 0 <= tel.life_flask_pct <= 100:
            self.candidate = None
            if self.phase == "prepare":
                self.reset()
            return wait if self.active else None
        if self.phase == "prepare" and not needs:
            self.reset()
            return None
        if self.pending is not None or not sampled:
            return wait if self.active else None
        view = np.asarray(frame.convert("RGB"))
        field = bool(tel.ready_skills and tel.detected_state in _FIELD)
        point: Optional[Point] = None
        if self.phase in ("idle", "prepare", "portal"):
            # Never initiate under fire, with charges left, or from a guessed zone.
            # Không mở cổng khi bị đánh, còn liều bình hoặc chưa xác định khu.
            origin = _origin(tel, view, zone)
            if not field or not origin or origin == _TOWN or origin not in _PLATES:
                self.candidate = None
                return wait if self.active else None
            if self.active and self.origin != origin:
                return self._stop("well_zone_changed")
            if self.active and tel.hp_pct < self.last_hp-1:
                self.reset()
                return None
            if self.phase == "portal":
                point = _portal(view, labels, _TOWN)
            else:
                icon = view[513:523, 724:754, 1].reshape(10, 15, 2).mean((0, 2))
                if (np.abs(icon-_BUTTON_LIGHT).max() > 15
                        or view[513:523, 724:754, 1].std(axis=0).mean() < 5):
                    self.reset()
                    return None
                if not self.active:
                    self.phase, self.origin, self.since = "prepare", origin, now
                    self.last_hp = tel.hp_pct
                    self.issue = ""
                self.last_hp = max(self.last_hp, tel.hp_pct)
                point = _BUTTON
        elif self.phase in ("town", "refill"):
            # Town disables skills. Verify the origin on the return portal again after camera motion.
            # Trại làm xám thanh chiêu. Xác nhận lại tên cổng về sau khi camera dịch chuyển.
            if not tel.ready_skills and _disabled(view):
                portal = _portal(view, labels, self.origin)
                if self.phase == "town" and portal:
                    point = _basin(view)
                elif (self.phase == "refill" and tel.hp_pct >= 85 and tel.life_flask_pct >= 25
                      and _match(view, _SPENT, (628, 173), 5, 5, .86)):
                    point = portal
        elif field:
            if _origin(tel, view, zone) == self.origin:
                point = (0, 0)
        # Two fresh samples must agree. Chỉ dùng vị trí vừa đo khi hai lần đọc khớp.
        if point is None:
            self.candidate = None
            return wait
        if not self.candidate or math.dist(self.candidate, point) > 4 or now-self.at > 3:
            self.candidate, self.at = point, now
            return wait
        if now-self.at < .35 or (self.phase == "prepare" and now-self.since < 3):
            return wait
        if self.phase == "refill" and not self.refill_verified:
            # Record the refill once even if the survey fails. Chỉ ghi một lần dù kiểm tra túi bị gián đoạn.
            self.refills += 1
            self.refill_verified = True
            if survey:
                self.phase, self.since = "survey", now
                self.candidate, self.at = None, 0.
                return AgentAction("wait", decision_source="poe2_well", reason="survey")
        if self.phase == "return":
            self.returned += 1
            self.reset()
            return wait
        self.pending = AgentAction("move_click", button="left", x=point[0], y=point[1], hold_ms=75,
                                   decision_source="poe2_well", reason=self.phase)
        return self.pending
