"""Count wallet balances, XP and explicit receipts independently of ground labels.
Tách số dư, kinh nghiệm và thông báo đã nhận khỏi nhãn vật rơi.
"""
from __future__ import annotations

import importlib
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageOps

from .core_loader import AgentAction, GameState, HudTelemetry
from .poe2_loadout import _cells, _gold, _highlight, _INVENTORY, _match, _patch, panel_open
from .poe2_ocr import Labels
from .poe2_journal import TOWN
from .poe2_well import verified_town

_GEMS = ("skill", "support", "spirit")
_NUMBER = r"(?:0|[1-9]\d{0,8}|[1-9]\d{0,2}(?:,\d{3}){1,2})"
_RECEIPT = re.compile(rf"\+\s*({_NUMBER}) (gold|uncut (?:skill|support|spirit) gem[s]?)", re.I)
_XP = re.compile(rf"current exp:?\s*({_NUMBER})\s*/\s*next level:?\s*({_NUMBER})", re.I)
_GEM = re.compile(r"uncut (skill|support|spirit) gem\s*\(?level ([1-9]\d?)\)?", re.I)


def _number(value: str) -> int:
    """Read English HUD numbers. Chỉ chuẩn hóa số tiếng Anh đã qua kiểm tra."""
    return int(value.replace(",", ""))


def _inventory(view: np.ndarray) -> bool:
    """Check both header color and glyphs. Xác nhận tiêu đề túi đồ bằng cả màu và hình."""
    return _gold(_patch(view, (790, 64), 43, 6)) and _match(view, 793, 63, _INVENTORY)


class CounterReader:
    """Second OCR engine for the two tiny numeric crops. OCR vùng số nhỏ độc lập với bộ đọc bản đồ."""

    def __init__(self) -> None:
        """Avoid initializing any native library in the game loop until needed. Nạp khi cần."""
        self.api: Any = None
        self.available = True

    def close(self) -> None:
        """Release native references. Giải phóng bộ nhớ OCR."""
        if self.api is not None:
            self.api.End()
            self.api = None

    def _line(self, crop: Image.Image, scale: int, digits: bool) -> str:
        """Reject weak readings instead of rounding inventory totals. Bỏ số liệu không chắc chắn."""
        if not self.available:
            return ""
        try:
            if self.api is None:
                tr = importlib.import_module("tesserocr")
                self.api = tr.PyTessBaseAPI(path=str(Path(sys.prefix) / "share" / "tessdata"),
                                           lang="eng", psm=tr.PSM.SINGLE_LINE)
            w, h = crop.size
            enlarged = crop.resize((w*scale, h*scale), Image.Resampling.LANCZOS)
            low = 26 if digits else 25
            ink = enlarged.point(lambda v: 255 - min(255, max(0, (v-low)*3)))
            self.api.SetVariable("tessedit_char_whitelist", "0123456789," if digits else "")
            self.api.SetImage(ImageOps.expand(ink, 30 if digits else 20, fill=255))
            text = self.api.GetUTF8Text().strip()
            return text if self.api.MeanTextConf() >= 70 else ""
        except (ImportError, OSError, ValueError, RuntimeError, UnicodeError):
            self.available = False
            return ""
        finally:
            if self.api is not None:
                self.api.Clear()

    def values(self, image: Image.Image) -> Tuple[Optional[int], Optional[int]]:
        """Require agreement across two scales. Cần hai lần phóng to cho cùng kết quả."""
        if image.size != (960, 568) or image.mode != "RGB":
            return None, None
        gold = xp = None
        if _inventory(np.asarray(image)):
            patch = image.crop((651, 463, 686, 474))
            a = self._line(patch.getchannel("R"), 7, True)
            b = self._line(patch.convert("L"), 10, True)
            if a == b and re.fullmatch(_NUMBER, a):
                # Detect omitted leading digits from the width. Chặn lỗi mất chữ số đầu.
                bright = np.where(np.asarray(patch.getchannel("G")).max(0) >= 49)[0]
                if len(bright) and abs(int(bright[-1] - bright[0]) + 1 - 4.5*len(a)) < 3:
                    gold = _number(a)
        crop = image.crop((336, 545, 494, 557)).getchannel("G")
        if np.asarray(crop).max() >= 65:
            hits = [_XP.fullmatch(self._line(crop, scale, False)) for scale in (6, 10)]
            one, two = hits
            if one and two and one.groups() == two.groups() and _number(one[1]) < _number(one[2]):
                xp = _number(one[1])
        return gold, xp


class Ledger:
    """Store numeric observations only. Chỉ giữ số đã đối chiếu, không lưu tên hay ảnh."""

    def __init__(self) -> None:
        """Missing evidence is distinct from zero. Không quy số chưa biết thành số không."""
        self.reader = CounterReader()
        self.samples: Dict[str, List[Tuple[float, int]]] = {"gold": [], "xp": []}
        self.receipts: Counter[str] = Counter()
        self.loot_frames = 0
        self.scans = 0
        self.gems: Dict[str, int] = {}
        self.seen_cells: Dict[Tuple[int, int], str] = {}
        self._counted: set[Tuple[str, int]] = set()
        self._previous: set[Tuple[str, int]] = set()
        self._visible: Dict[Tuple[str, int], float] = {}
        self._was_inventory = False

    def interrupt(self) -> None:
        """Do not pair observations across interruptions. Không nối hai ảnh qua gián đoạn."""
        self._previous.clear()
        self._was_inventory = False

    @property
    def receipt_pending(self) -> bool:
        """Schedule a prompt second observation. Đọc lại sớm khi vừa thấy thông báo cộng."""
        return bool(self._previous - self._counted)

    def snapshot(self, key: str, amount: int, at: float) -> None:
        """Keep first and most recent numeric samples. Giữ đầu và cuối khoảng đo."""
        points = self.samples[key]
        if not points:
            points.append((at, amount))
        elif at > points[-1][0]:
            points[1:] = [(at, amount)]

    def observe(self, tel: HudTelemetry, frame: Image.Image, labels: Labels, sampled: bool, now: float,
                inspecting: bool = False) -> None:
        """Count only repeated, explicitly positive receipts. Chỉ đếm thông báo cộng đã xác minh."""
        if (tel.is_dead or tel.is_loading or tel.captcha_detected or tel.pause_menu_open or
                tel.tab_overlay_open or tel.checkpoints_modal_open or
                frame.size not in ((960, 568), (1920, 1136))):
            self.interrupt()
            return
        if tel.detected_state == GameState.LOOT:
            self.loot_frames += 1
        if not sampled:
            return
        if frame.size != (960, 568):
            labels = [(s, round(x/2), round(y/2)) for s, x, y in labels]
            frame = frame.resize((960, 568))
        view = np.asarray(frame.convert("RGB"))
        bag = _inventory(view)
        if bag or inspecting or any("exp" in s.lower() and 330 <= x <= 505 and y >= 536 for s, x, y in labels):
            gold, xp = self.reader.values(frame)
            for key, value in (("gold", gold), ("xp", xp)):
                if value is not None:
                    self.snapshot(key, value, now)
        if bag:
            if not self._was_inventory:
                self.seen_cells.clear()
                self.scans += 1
            for text, x, y in labels:
                gem = _GEM.fullmatch(text.strip())
                if not gem:
                    continue
                cells = [(u, v) for u, v in _cells(view) if abs(u-x) < 12 and 44 <= v-y <= 64
                         and _highlight(_patch(view, (u, v)))]
                if len(cells) == 1:
                    self.seen_cells[cells[0]] = gem[1].lower()
            self.gems = dict(Counter(self.seen_cells.values()))
        self._was_inventory = bag
        if bag or panel_open(frame) or tel.is_modal_open or tel.detected_state == GameState.INVENTORY:
            self._previous.clear()
            return
        current = set()
        for text, x, y in labels:
            if not (342 <= x <= 620 and 100 < y < 417):
                continue
            receipt = _RECEIPT.fullmatch(text.strip())
            if receipt and _number(receipt[1]) > 0:
                kind = receipt[2].lower().split()
                current.add((kind[0] if len(kind) == 1 else kind[1], _number(receipt[1])))
        # A label visible for many samples still represents one event.
        # Nhãn hiện nhiều khung liên tiếp chỉ là một sự kiện.
        self._visible = {k: t for k, t in self._visible.items()
                         if 0 <= now-t < 4 or (k in self._previous and k in current and t <= now)}
        self._counted.intersection_update(self._visible)
        for item in current:
            last = self._visible.get(item, -100.)
            if item in self._previous and 0 < now-last <= 2.5 and item not in self._counted:
                self.receipts[item[0]] += item[1]
                self._counted.add(item)
            self._visible[item] = now
        self._previous = current

    def summary(self) -> Dict[str, Any]:
        """Rates use the observed interval for each balance. Tính tốc độ theo hai mốc thực đọc."""
        data: Dict[str, Any] = dict(loot_frames=self.loot_frames, inventories=self.scans,
                                   verified_gem_cells=dict(self.gems),
                                   credited={k: self.receipts.get(k) for k in ("gold", *_GEMS)})
        for key, points in self.samples.items():
            seconds = points[-1][0] - points[0][0] if len(points) == 2 else 0
            delta = points[-1][1] - points[0][1] if seconds > 0 else None
            data[key] = dict(first=points[0][1] if points else None, latest=points[-1][1] if points else None,
                             delta=delta, seconds=round(seconds, 2),
                             per_hour=round(3600*delta/seconds, 1) if seconds >= 60 and delta is not None else None)
        return data


class InventorySurvey:
    """Read-only town inspection using hover and the bag toggle, never click an item.
    Kiểm tra ở trại bằng rê chuột và phím mở túi, không nhấp vật phẩm.
    """

    def __init__(self) -> None:
        """Throttle consecutive town visits. Giới hạn tần suất khi vào trại liên tục."""
        self.cooldown = 0.
        self.issue = ""
        self.completed = 0
        self.reset()

    def reset(self) -> None:
        """An interruption revokes ownership of the panel. Mất tiêu điểm thì bỏ quyền đóng túi."""
        self.phase = "idle"
        self.pending: Optional[AgentAction] = None
        self.next_phase = ""
        self.since = 0.
        self.candidate: Optional[float] = None
        self.cells: List[Tuple[int, int]] = []
        self.last_frame = -1

    @property
    def active(self) -> bool:
        """Request fresh observations while scanning. Đọc lại mỗi bước."""
        return self.phase != "idle" or self.pending is not None

    def expired(self) -> None:
        """Keep phase and timeout; require another clean sample. Đọc lại đúng bước khi ảnh hết hạn."""
        if self.phase == "idle":
            self.cooldown = 0.
            self.candidate = None
        if self.next_phase == "inspect" and self.pending and self.pending.x and self.pending.y:
            self.cells.insert(0, (self.pending.x, self.pending.y))
        self.pending = None

    def confirmed(self, action: AgentAction, now: float) -> None:
        """Advance only once per dispatched command. Chỉ chuyển bước khi đã gửi lệnh."""
        if self.pending is action:
            self.phase, self.since, self.pending = self.next_phase, now, None

    def _propose(self, stage: str, point: Optional[Tuple[int, int]] = None) -> AgentAction:
        """No item activation. Không kích hoạt vật phẩm."""
        self.next_phase = stage
        self.pending = AgentAction("hover" if point else "key_tap", key=None if point else "i",
                                   x=point[0] if point else None, y=point[1] if point else None,
                                   decision_source="poe2_survey", state=GameState.INVENTORY.value,
                                   reason=stage, hold_ms=75)
        return self.pending

    def decide(self, tel: HudTelemetry, frame: Image.Image, labels: Labels, now: float, sampled: bool,
               zone: str) -> Optional[AgentAction]:
        """Never open an inventory in combat, on a prompt, or away from the confirmed camp.
        Chỉ mở túi trong trại đã xác minh khi không có nguy hiểm hoặc hộp thoại.
        """
        if not self.active and (now < self.cooldown or not sampled):
            return None
        wait = AgentAction("wait", reason="inventory survey")
        if (zone != TOWN or frame.size != (960, 568) or frame.size != (tel.screen_width, tel.screen_height)
                or tel.enemies or tel.incoming_threat or tel.is_dead or tel.captcha_detected or tel.is_loading
                or tel.pause_menu_open or tel.tab_overlay_open or tel.checkpoints_modal_open or tel.hp_pct < 65
                or tel.hp_delta < -1 or tel.ready_skills or tel.debug_meta.get("fire_warning")
                or tel.debug_meta.get("bramble_flash") is not None
                or tel.detected_state in (GameState.LOADING, GameState.DEAD, GameState.CAPTCHA_HOLD, GameState.BLACKSMITH)
                or not 0 <= (tel.frame_age_ms or 0) < 450 or (self.active and now - self.since > 7)
                or any(t.lower().strip() in ("trade", "sell", "buy", "destroy", "purchase", "confirm", "stash tabs",
                                                "discard", "shop", "password")
                       for t, _, _ in labels)):
            engaged = self.active
            self.reset()
            if engaged:
                self.issue = "survey_interrupted"
                return AgentAction("pause_human", safety_hold=True, reason=self.issue)
            return None
        if self.pending is not None or not sampled or tel.frame_index <= self.last_frame:
            return wait
        self.last_frame = tel.frame_index
        if self.phase == "idle":
            if tel.is_modal_open or panel_open(frame) or not verified_town(frame, labels):
                self.candidate = None
                return None
            if self.candidate is None or now - self.candidate > 3:
                self.candidate = now
                return wait
            if now - self.candidate < .35:
                return wait
            self.cooldown = now + 300
            self.issue = ""
            return self._propose("xp", (370, 562))
        if now - self.since < .32:
            return wait
        view = np.asarray(frame.convert("RGB"))
        if self.phase == "xp":
            if tel.is_modal_open or panel_open(frame) or not verified_town(frame, labels):
                self.reset()
                return wait
            return self._propose("bag")
        if self.phase == "closing":
            if not tel.is_modal_open and not panel_open(frame):
                self.completed += 1
                self.reset()
            return wait
        if not _inventory(view):
            return wait
        if self.phase == "bag":
            # Limit scan duration on large packs. Không giữ bảng quá lâu khi có nhiều đồ.
            self.cells = _cells(view)[:18]
        if self.cells:
            available = set(_cells(view))
            self.cells = [cell for cell in self.cells if cell in available]
        if self.cells:
            return self._propose("inspect", self.cells.pop(0))
        return self._propose("closing")
