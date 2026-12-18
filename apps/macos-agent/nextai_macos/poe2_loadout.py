"""Evidence-gated PoE 2 inventory decisions. Chọn đồ và nâng ngọc theo từng ảnh đã xác minh."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image

from .core_loader import AgentAction, GameState, HudTelemetry


Point = Tuple[int, int]
Labels = List[Tuple[str, int, int]]
# Layout measured on the Mac window. Tọa độ tham chiếu trên cửa sổ 960 × 568.
SLOTS = {"boots": (857, 226), "gloves": (728, 226), "helmet": (793, 108), "belt": (793, 240)}
SKILLS = {"Earthquake": 519, "Rolling Slam": 438}


@dataclass(frozen=True)
class Item:
    """A tooltip bound to one source cell. Ghép thông số với ô đang trỏ."""

    slot: str
    cell: Point
    name: str
    score: int


def _patch(frame: np.ndarray, xy: Point, width: int = 10, height: int = 10) -> np.ndarray:
    """Read a centred patch. Đọc vùng quanh tâm ô."""
    x, y = xy
    return frame[y-height:y+height, x-width:x+width]


def _gold(patch: np.ndarray) -> bool:
    """Check the gold panel heading. Xác nhận nền vàng của tiêu đề."""
    red, green, blue = patch.astype(int).transpose(2, 0, 1)
    return bool(((red > 90) & (green > 80) & (green > blue + 19)).mean() > .56)


def _highlight(patch: np.ndarray) -> bool:
    """Use the green compatibility signal. Xác minh dấu xanh khi trỏ vào ô."""
    red, green, blue = patch.astype(int).transpose(2, 0, 1)
    return bool(((green > red + 4) & (green > blue + 6)).mean() > .062)


def _vacant(patch: np.ndarray) -> bool:
    """Avoid replacing equipped gear. Chỉ dùng ô trống, tối và đồng đều."""
    return bool(4 < patch.mean() < 23 and patch.std() < 6 and patch.max() < 45)


def _cells(frame: np.ndarray) -> List[Point]:
    """Probe visible items and skip red cells. Bỏ ô trống và vật phẩm có nền đỏ."""
    points = []
    for row in range(5):
        for col in range(12):
            cell = (round(648.75 + col * 26.25), 337 + row * 26)
            patch = _patch(frame, cell)
            red, green, blue = patch.astype(int).transpose(2, 0, 1)
            if ((red > green + 12) & (red > blue + 12)).mean() > .23:
                continue
            if patch.std() > 8 and (patch > 38).mean() > .025:
                points.append(cell)
    return points


# Column contrast for tiny, stable labels in the measured layout. Độ tương phản theo cột của chữ nhỏ.
_INVENTORY = (7, 12, 12, 14, 10, 12, 17, 8, 11, 15, 10, 9, 16, 9, 17, 9, 12, 12,
              10, 15, 10, 4, 11, 11, 7, 7, 13, 10, 11, 4, 11, 14, 9, 4)
_CUTTING = (10, 8, 9, 7, 6, 8, 14, 11, 9, 11, 7, 11, 12, 10, 9, 9, 8)
_SKILLS = (6, 5, 10, 7, 11, 14, 16, 15, 15, 13, 7, 17, 8, 14, 10, 15, 13, 10, 11, 9, 5, 4, 5, 4, 4, 4)
_BINDING = (0, 0, 1, 1, 6, 10, 8, 7, 4, 8, 2, 7, 7, 7, 4, 8, 10, 6, 8, 2, 1, 1)
_SKILL_TILE = {519: (1, 1, 1, 1, 8, 4, 5, 7, 10, 6, 6, 5, 9, 9, 7, 8, 10, 5, 6, 7, 5, 11, 5, 9, 1, 1, 1, 1),
               438: (1, 1, 7, 8, 6, 5, 6, 6, 4, 4, 6, 4, 8, 9, 6, 6, 1, 6, 9, 7, 4, 7, 5, 9, 7, 8, 1, 0)}
_LEVEL = {519: (4, 5, 4, 6, 5, 8, 5, 8, 2, 7, 3, 3, 2, 7, 10, 1, 1, 9, 1, 3, 12, 5, 1),
          438: (1, 6, 3, 8, 4, 8, 5, 6, 4, 6, 4, 3, 1, 4, 11, 1, 1, 8, 2, 1, 11, 9, 1)}
_STATS = {"straw sandals": ("boots", 14, (2, 8, 6, 6, 7, 9, 4, 7, 3, 8, 5, 7, 7, 4, 7, 2, 2, 8,
                                        7, 6, 6, 8, 4, 4, 8, 4, 6, 4, 7, 7, 4, 2, 2, 13, 6, 11, 16)),
          "stocky mitts": ("gloves", 15, (9, 5, 7, 6, 4, 7, 5, 6, 7, 6, 6, 6, 6, 5, 8, 6, 4, 1, 6, 14, 2, 11))}


def _match(view: np.ndarray, x: int, y: int, ref: Tuple[int, ...], minimum: float = .91) -> bool:
    """Validate label shape without retaining pixels. Đối chiếu chữ, không lưu khung hình."""
    crop = _patch(view, (x, y), len(ref), 5)
    if crop.shape != (10, len(ref) * 2, 3):
        return False
    signal = np.ptp(crop[:, :, 1].reshape(10, len(ref), 2).mean(2), axis=0)
    return bool(signal.std() > 5 and np.corrcoef(signal, ref)[0, 1] > minimum)


def panel_open(frame: Image.Image) -> bool:
    """Block movement even between OCR reads. Chặn di chuyển khi còn bảng đồ hoặc kỹ năng."""
    if frame.size not in ((960, 568), (1920, 1136)):
        return False
    if frame.size != (960, 568):
        frame = frame.resize((960, 568))
    view = np.asarray(frame if frame.mode == "RGB" else frame.convert("RGB"))
    return ((_gold(_patch(view, (790, 64), 43, 6)) and _match(view, 793, 63, _INVENTORY))
            or (_gold(_patch(view, (168, 65), 45, 6)) and _match(view, 168, 63, _SKILLS))
            or (_gold(_patch(view, (450, 57), 20, 5)) and _match(view, 457, 57, _CUTTING))
            or _match(view, 778, 366, _BINDING))


def _tooltip(view: np.ndarray, labels: Labels, cell: Point) -> Optional[Item]:
    """Read only the aligned tooltip. Không lấy chỉ số từ món khác hoặc chat."""
    x, y = cell
    near = sorted((v, text) for text, u, v in labels if abs(u-x) < 65 and y-160 < v <= y-13)
    if not near or any(re.search(r"unidentified|corrupted|cannot|requires|unusable", t) for _, t in near):
        return None
    # A level two uncut gem must have a matching instruction. Kiểm tra cả tên và lời nhắc khắc.
    for text, u, v in labels:
        if abs(x-u) <= 12 and 44 <= y-v <= 64 and re.fullmatch(r"uncut skill gem\s*\(?level 2\)?", text):
            if any("to engrave" in t or ("creates a skill gem" in t and t.endswith("to level 2"))
                   for y2, t in near if v < y2 < v+44):
                return Item("gem", cell, "uncut skill gem", 2)
    # Match the full stat line when OCR drops the item class. Kiểm tra toàn dòng chỉ số khi OCR thiếu chữ.
    for raw, u, v in labels:
        name = "straw sandals" if raw == "traw sandals" else raw
        if name in _STATS and abs(x-u) < 24 and 44 < y-v < 93:
            kind, score, ref = _STATS[name]
            if any(_match(view, u+dx, v+29, ref, .81) for dx in range(-5, 6)):
                return Item(kind, cell, name, score)
    # Rank only comparable stats for the same slot. Chỉ so các món cùng loại.
    for i, (v, slot) in enumerate(near):
        if not i or slot not in SLOTS or not 16 <= y-v <= 108:
            continue
        name_y, name = near[i-1]
        if not 6 <= v-name_y <= 25 or not re.fullmatch(r"[a-z][a-z' -]{2,38}", name):
            continue
        stats: Dict[str, int] = {}
        for line_y, line in near[i+1:]:
            if line_y - v > 80:
                continue
            hit = re.fullmatch(r"(armour|evasion rating|energy shield)\s*:?\s*(\d{1,4})", line)
            if hit and slot != "belt":
                stats[hit[1]] = int(hit[2])
            belt = re.fullmatch(r"(\d{1,3})% increased life recovery from flasks", line)
            if belt and slot == "belt":
                stats["recovery"] = int(belt[1])
        if sum(stats.values()) > 0:
            return Item(slot, cell, name, sum(stats.values()))
    return None


def _town(frame: np.ndarray, labels: Labels) -> bool:
    """Require two town landmarks and disabled skills. Kiểm tra hai mốc trại và thanh chiêu xám."""
    signs = {t for t, x, y in labels if 50 < x < 795 and 32 < y < 468}
    known = signs & {"well", "waypoint", "stash", "renly", "finn", "varric", "una", "proclamation"}
    bar = _patch(frame, (778, 514), 9, 9)
    return bool(len(known) >= 2 and known - {"waypoint", "una"} and 40 < bar.mean() < 118
                and bar.std() > 12 and np.ptp(bar.astype(int), axis=2).mean() < 27)


class Loadout:
    """Opt-in actions with a one-gem budget. Mỗi lượt chỉ cho phép nâng tối đa một ngọc."""

    def __init__(self, equip: bool = False, upgrade: Optional[str] = None):
        """Limit consumables to a named skill. Giới hạn nâng đúng chiêu đã chọn."""
        if upgrade is not None and upgrade not in SKILLS:
            raise ValueError("Expected Earthquake or Rolling Slam")
        self.equip = equip
        self.upgrade = upgrade
        self.attempted = False
        self.confirmed = False
        self.equipped: List[str] = []
        self.probes = 0
        self.cooldown = 0.0
        self.phase = "idle"
        self.last_issue = ""
        self.reset()

    @property
    def active(self) -> bool:
        """Request fresh OCR while inspecting. Ưu tiên OCR khi kiểm đồ."""
        return self.phase != "idle"

    def reset(self) -> None:
        """Cancel pending actions, never refund an attempt. Hủy thao tác chờ, không cấp lại ngân sách."""
        self.phase = "idle"
        self.pending: List[Point] = []
        self.best: Dict[str, Item] = {}
        self.empty: set[str] = set()
        self.opened = False
        self.current: Optional[Item] = None
        self.source = (0, 0)
        self.since = 0.0
        self.scale = 1.0

    def summary(self) -> Dict[str, Any]:
        """Export only fixed values. Không xuất chữ trên màn hình hoặc tên nhân vật."""
        return {"equipped": list(self.equipped), "skill": self.upgrade, "attempted": self.attempted,
                "confirmed": self.confirmed, "probes": self.probes, "phase": self.phase, "issue": self.last_issue}

    def _act(self, action: str, point: Optional[Point] = None, key: Optional[str] = None,
             button: str = "left") -> AgentAction:
        """Map measured points to the capture. Đổi tọa độ về kích thước cửa sổ."""
        x, y = (round(point[0]*self.scale), round(point[1]*self.scale)) if point else (None, None)
        return AgentAction(action=action, state=GameState.INVENTORY.value, x=x, y=y, key=key,
                           button=button if action == "move_click" else None, hold_ms=80,
                           safety_hold=action == "pause_human", decision_source="poe2_loadout",
                           reason=self.last_issue if action == "pause_human" else self.phase)

    def _abort(self, issue: str) -> AgentAction:
        """Require review on ambiguous transitions. Dừng ngay khi giao diện thay đổi bất ngờ."""
        self.last_issue = issue
        self.reset()
        return self._act("pause_human")

    def _next(self, now: float) -> AgentAction:
        """Finish inspection before taking anything. So các món trước khi chọn."""
        self.since = now
        if self.pending:
            self.phase = "inspect"
            self.source = self.pending.pop()
            self.probes += 1
            return self._act("hover", self.source)
        if self.best:
            slot = next((k for k in self.best if k != "gem"), "gem")
            self.current = self.best.pop(slot)
            self.phase = "recheck"
            return self._act("hover", self.current.cell)
        self.cooldown = now + 120
        opened = self.opened
        self.reset()
        if opened:
            return self._act("key_tap", key="i")
        return self._abort("inventory_checked")

    def _skill(self, frame: np.ndarray, labels: Labels, now: float) -> AgentAction:
        """Select only an explicit level 1 to 2 upgrade. Kiểm tra tên và cấp trước khi khắc."""
        assert self.upgrade is not None
        skill = self.upgrade.lower()
        x = SKILLS[self.upgrade]
        # Reject unrelated panels and unlearned skills. Không chọn kỹ năng mới hay bảng khác.
        if not _gold(_patch(frame, (450, 57), 20, 5)):
            return self._act("wait")
        tile = any(t == skill and abs(u-x) < 23 and 112 <= y <= 128 for t, u, y in labels)
        tile = tile or _match(frame, x, 121, _SKILL_TILE[x])
        if self.phase == "choose":
            if not tile or not (_match(frame, 457, 57, _CUTTING) or any(
                    t.replace(" ", "") == "gemcutting" and 45 < y < 73 for t, _, y in labels)):
                return self._act("wait")
            self.phase, self.since = "upgrade", now
            return self._act("hover", (x, 100))
        title = any((t == skill or t.endswith(" " + skill)) and x+35 < u < x+162 and 28 < y < 55 for t, u, y in labels)
        level = any(re.fullmatch(r"level\s*:?\s*1\s*(?:>|→|»|›|->)\s*2", t)
                    and x+35 < u < x+170 and 60 < y < 98 for t, u, y in labels)
        level = level or _match(frame, 592 if x == 519 else 510, 77, _LEVEL[x])
        other = next(name.lower() for name in SKILLS if name.lower() != skill)
        notice = any("will upgrade your" in t and other not in t
                     and 93 <= y <= 120 and 182 < u < x for t, u, y in labels)
        if not (tile and title and level and notice) or self.attempted:
            return self._act("wait")
        self.phase, self.since = "verify_skill", now
        self.attempted = True
        return self._act("move_click", (x, 100))

    def decide(self, tel: HudTelemetry, frame: Image.Image, labels: Labels, now: float) -> Optional[AgentAction]:
        """One observed step at a time. Mỗi thao tác cần khung hình mới và trạng thái an toàn."""
        if not self.active and (now < self.cooldown or not (self.equip or self.upgrade and not self.attempted)):
            return None
        if (tel.is_loading or tel.is_dead or tel.captcha_detected or tel.pause_menu_open
                or tel.checkpoints_modal_open or tel.tab_overlay_open or tel.enemies
                or tel.detected_state in (GameState.DEAD, GameState.LOADING, GameState.CAPTCHA_HOLD, GameState.BLACKSMITH)
                or tel.hp_pct < 65 or tel.hp_delta < -3 or tel.debug_meta.get("fire_warning")):
            return self._abort("interrupted") if self.active else None
        if frame.size not in ((960, 568), (1920, 1136)) or frame.size != (tel.screen_width, tel.screen_height):
            return self._abort("layout_changed") if self.active else None
        if self.active and now - self.since > 10:
            return self._abort("verification_timeout")
        if not labels or (self.active and now - self.since < .32):
            return self._act("wait") if self.active else None
        self.scale = frame.width/960
        rows = [(" ".join(s.lower().split()), round(x/self.scale), round(y/self.scale)) for s, x, y in labels]
        view = np.asarray(frame.convert("RGB").resize((960, 568)))
        # Exclude trade, stash and purchase screens. Không thao tác trong kho, giao dịch và cửa hàng.
        if ((self.phase != "verify_skill" and _gold(_patch(view, (168, 65), 45, 6))) or any(t in {"trade", "buy", "sell", "purchase",
                "shop", "confirm", "destroy", "stash tabs", "discard"} for t, _, _ in rows)):
            return self._abort("other_panel") if self.active else None
        inventory = (_gold(_patch(view, (790, 64), 43, 6))
                     and (_match(view, 793, 63, _INVENTORY) or any(
                         t == "inventory" and 748 <= x <= 839 and 49 <= y <= 77 for t, x, y in rows)))
        if self.phase in ("choose", "upgrade"):
            return self._skill(view, rows, now)
        if self.phase == "verify_skill":
            assert self.upgrade
            if any(t == self.upgrade.lower() and 38 < x < 237 and 95 < y < 450
                   and any(re.fullmatch(r"level\s*:?\s*2", v) and 155 < u < 225 and abs(j-y) < 7
                           for v, u, j in rows) for t, x, y in rows):
                self.confirmed = True
                self.cooldown = now + 120
                self.reset()
                return self._act("wait")
            return self._act("wait")
        if not inventory:
            if self.active:
                return self._act("wait")
            if not tel.is_modal_open and _town(view, rows) and not panel_open(frame):
                self.opened = True
                self.phase, self.since = "open", now
                self.cooldown = now + 120
                return self._act("key_tap", key="i")
            return None
        if self.phase in ("idle", "open"):
            self.empty = {name for name, xy in SLOTS.items() if _vacant(_patch(view, xy, 20, 9))}
            if self.equip and self.empty or self.upgrade and not self.attempted:
                self.pending = list(reversed(_cells(view)))
            return self._next(now)
        if self.phase == "inspect":
            found = _tooltip(view, rows, self.source)
            if (found and found.slot == "gem" and self.upgrade and not self.attempted
                    and _highlight(_patch(view, self.source))):
                self.best["gem"] = found
                if not self.equip:
                    self.pending.clear()
            elif found and self.equip and found.slot in self.empty and _highlight(_patch(view, self.source)):
                previous = self.best.get(found.slot)
                if not previous or previous.score < found.score:
                    self.best[found.slot] = found
            return self._next(now)

        # Every pickup is independently rechecked. Xác nhận lại ô và chỉ số trước khi cầm.
        item = self.current
        assert item
        if self.phase == "recheck":
            if item != _tooltip(view, rows, item.cell) or item.cell not in _cells(view):
                return self._abort("source_changed")
            self.since = now
            if item.slot == "gem":
                if not _highlight(_patch(view, item.cell)):
                    return self._abort("gem_not_highlighted")
                self.phase = "choose"
                return self._act("move_click", item.cell, button="right")
            if not _vacant(_patch(view, SLOTS[item.slot], 20, 9)) or not _highlight(_patch(view, item.cell)):
                return self._abort("slot_changed")
            self.phase = "pickup"
            return self._act("move_click", item.cell)

        # Only place when the source is clear and the destination glows green.
        # Chỉ đặt khi ô cũ trống và ô đích sáng xanh, không nhấp ra ngoài túi.
        dest = SLOTS[item.slot]
        if self.phase == "pickup":
            # Move the held icon off its source before inspection. Dời biểu tượng khỏi ô cũ trước khi kiểm tra.
            self.phase, self.since = "place", now
            return self._act("hover", dest)
        if not _vacant(_patch(view, item.cell)):
            return self._abort("source_not_empty")
        if self.phase == "place":
            if not _highlight(_patch(view, dest, 20, 9)):
                return self._abort("destination_not_compatible")
            self.phase, self.since = "verify_item", now
            return self._act("move_click", dest)
        if (not _vacant(_patch(view, dest, 20, 9))
                and _tooltip(view, rows, dest) == Item(item.slot, dest, item.name, item.score)):
            self.equipped.append(item.slot)
            return self._next(now)
        return self._act("wait")
