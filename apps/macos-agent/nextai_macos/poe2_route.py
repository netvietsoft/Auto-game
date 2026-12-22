"""Offline Mac route decisions for PoE 2. Dò đường trên máy, không lưu ảnh hoặc chữ OCR."""

from __future__ import annotations

import json
import math
import os
import re
import tempfile
from collections import Counter, deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Deque, Dict, List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image

from .core_loader import AgentAction, GameState, HudTelemetry, Tier1VisionPerception as Vision
from nextai_agent.navigation_engine import (
    FinalActionSafetyGate, project_heading_to_playfield, verify_corridor_and_endpoint_walkable,
)


# More specific main objectives take precedence over side quests.
# Ưu tiên yêu cầu cụ thể của mạch chính khi nhiều nhiệm vụ cùng hiện.
DESTINATIONS = ("Red Vale", "Vile Nest", "Grelwood", "Grim Tangle", "Mud Burrow", "Clearfell Encampment", "Clearfell")
Label = Tuple[str, int, int]
Point = Tuple[int, int]
_NAV = (GameState.NAVIGATION, GameState.WAIT_TARGET, GameState.LOOT)
_SIZE = (960, 568)
_VECTORS = [(math.cos(i * math.pi / 8), math.sin(i * math.pi / 8)) for i in range(16)]
_VALE_SEARCH = "Search the Red Vale for Obelisks of Rust"
_VALE_STEPS = (
    "Defeat the monsters guarding the Rune of Power",
    "Investigate the Obelisks of Rust",
    "Collect the Rune of Power",
    "Collect all 3 Runes of Power",
    "Collect the last Rune of Power",
    "Defeat the Rust King to obtain the final Rune of Power",
)
_MUD_KILL = "Kill the Devourer"
_GUARDS, _INVESTIGATE, _COLLECT, _ALL_RUNES, _LAST_RUNE, _RUST_KING = _VALE_STEPS
_MARK_LIMIT = 32
_MARK_STEPS = 96


def _words(text: str) -> str:
    """Normalize only visible labels. Chuẩn hóa chữ đang thấy."""
    return " ".join(re.findall("[a-z0-9]+", text.lower()))


def _name(text: str) -> Optional[str]:
    """Exact whitelist, never substring-match a gate. Chỉ khớp toàn bộ tên cổng."""
    key = _words(text).removeprefix("the ")
    return next((s for s in DESTINATIONS if s.lower() == key), None)


def quest_destination(text: str, priority: Optional[str] = None) -> Optional[str]:
    """Resolve travel instructions, not every mention of a place. Chỉ đọc yêu cầu di chuyển."""
    return _quest_plan(text, priority)[0]


def _quest_plan(text: str, priority: Optional[str]) -> Tuple[Optional[str], Optional[str]]:
    """Distinguish travel from an in-zone search. Tách nhiệm vụ tìm kiếm trong vùng khỏi đi cổng."""
    line = _words(text)
    options = []
    for dest in DESTINATIONS:
        verb = r"\b(?:travel to|travel through clearfell to|go to|return to|enter|reach|find (?:the )?(?:entrance|way) to) (?:the )?"
        suffix = r"(?! encampment)" if dest == "Clearfell" else ""
        if re.search(verb + dest.lower() + r"\b" + suffix, line):
            options.append(dest)
        elif dest == "Vile Nest" and "find the devourer" in line:
            options.append(dest)
    preferred = _name(priority or "")
    if preferred in options:
        return preferred, None
    # Before entry both steps are present. After entry even a truncated search line
    # must keep us in the Vale. Khi vào vùng, dòng tìm kiếm bị cắt vẫn ưu tiên hơn nhiệm vụ phụ.
    # A guard label sometimes reads "Rane". Chỉ sửa lỗi OCR này trong tên nhiệm vụ.
    local = line.replace("rane of power", "rune of power")
    if "Red Vale" not in options:
        # A current subtask takes precedence over its heading. Ưu tiên nhiệm vụ con hơn tiêu đề.
        for step in (_RUST_KING, _GUARDS, _COLLECT, _LAST_RUNE, _ALL_RUNES, _INVESTIGATE):
            if f" {step.lower()} " in f" {local} ":
                return None, step
        if re.search(r"\bsearch (?:the )?red va(?:le|k) for\b", line):
            return None, _VALE_SEARCH
    # Stay in Mud Burrow when already hunting the boss. Giữ vùng hiện tại khi đang săn boss.
    if "Mud Burrow" not in options and re.search(r"\b(?:kill|defeat|slay) the devourer\b", line):
        return None, _MUD_KILL
    return (options[0] if options else None), None


def _tile(x: int, y: int) -> Point:
    """Quantize relative motion, ignoring jitter. Gom ô để bỏ rung bản đồ."""
    return round(x / 12), round(y / 12)


def _quest_object(a: np.ndarray, labels: Sequence[Label], step: Optional[str]) -> Optional[Tuple[str, Point]]:
    """Match a green field plate to the active subtask. Đối chiếu tên xanh trên sân với nhiệm vụ con."""
    if step not in (_VALE_SEARCH, _INVESTIGATE, _COLLECT, _ALL_RUNES, _LAST_RUNE):
        return None
    plates = [(_words(s), (x, y)) for s, x, y in labels if 225 <= x <= 706 and 96 <= y <= 390
              and _words(s) in ("rune of power", "obelisk of rust")]
    if len(plates) != 1:
        return None
    name, (x, y) = plates[0]
    if name == "rune of power" and step not in (_COLLECT, _ALL_RUNES, _LAST_RUNE):
        return None
    # Keep the chat pane and a covered label out of play. Loại vùng chat và nhãn bị che.
    if (x < 360 and y >= 216) or any(
        _words(s) != name and abs(lx - x) < 44 and abs(ly - y) < 9 for s, lx, ly in labels
    ):
        return None
    r, g, b = a[y-5:y+6, x-36:x+37].astype(np.int16).transpose(2, 0, 1)
    green = (g > 55) & (g > r + 9) & (g > b + 8)
    if not (.045 < green.mean() < .39 and (g < 40).mean() > .45 and green.any(axis=0).sum() >= 26):
        return None
    return name, (x, y)


def _near_checkpoint(a: np.ndarray) -> bool:
    """Check two compact blue map icons and the pillar itself near the player.
    Xác nhận cả hai biểu tượng xanh trên bản đồ và trụ trong tầm nhìn.
    """
    r, g, b = a[79:120, 869:910].astype(np.int16).transpose(2, 0, 1)
    y, x = np.nonzero((b > 110) & (b > r * 1.3) & (b > g * 1.12))
    radius = np.hypot(x - 20, y - 20)
    for group, minimum in ((radius <= 10, 4), (radius > 10, 8)):
        if not (minimum <= group.sum() <= 24 and np.ptp(x[group]) <= 6 and np.ptp(y[group]) <= 7):
            return False
    pillar = Vision.detect_poe2_checkpoint_pillar(a)
    return pillar is not None and math.dist((480, 267), pillar) <= 125


def _field(a: np.ndarray, *, allow_dim: bool = False) -> bool:
    """Require a distinct warm marker, terrain and combat slots. Kiểm tra dấu người, địa hình và phím."""
    if a.shape != (568, 960, 3) or not Vision._poe2_title_bar(a[:28]):
        return False
    if (a[506:525, 767:789, 0] > 108).mean() < .50:
        return False
    slot = a[537:554, 744:762].astype(np.int16)
    if (slot[:, :, 0] - slot[:, :, 2] > 32).mean() < .18:
        return False
    red, green, blue = a[98:100, 888:890].mean(axis=(0, 1))
    contrast = red - a[96:102, 885:893, 0].mean()
    bright = red >= 80 and contrast > 15
    if red - blue < 8 or red <= green:
        return False
    dim = allow_dim and 64 <= red < 80 and (
        contrast >= 24 or (contrast >= 14 and red - green >= 2 and _near_checkpoint(a))
    )
    if not (bright or dim):
        return False
    r, g, b = a[40:160, 823:955].astype(np.int16).transpose(2, 0, 1)
    return 55 < np.count_nonzero((b >= 40) & (b > g + 1) & (b > r + 1) & (r >= 30) & (b < 145)) < 6900


def _gate_offset(a: np.ndarray) -> Optional[Point]:
    """Only a single compact orange icon. Bỏ cụm lửa và nhiều cổng chưa phân biệt."""
    r, g, b = a[38:164, 819:957].astype(np.int16).transpose(2, 0, 1)
    y, x = np.nonzero((r > 109) & (g > 40) & (g < 144) & (r > g * 1.32) & (r > b * 2.1))
    if 6 <= len(x) <= 36 and np.ptp(x) < 7 and np.ptp(y) < 8:
        return int(np.median(x)) - 70, int(np.median(y)) - 62
    return None


# Two-column maxima of confirmed doors. Dấu tương phản của các nhãn đã xác nhận.
_PLATES = {
    "Red Vale": (12, 72, 114, 44, 114, 97, 46, 110, 44, 8, 88, 111, 59, 110, 42, 99, 100, 44, 26, 130,
                 111, 96, 128, 96, 96, 49, 110, 46),
    "Grelwood": (66, 122, 90, 102, 92, 115, 80, 108, 52, 76, 114, 118, 84, 122, 88, 116, 75, 114, 70, 114, 112,
                 98, 96, 102, 124, 102, 106, 112, 104, 106, 93, 42),
    "Mud Burrow": (36, 67, 127, 108, 122, 74, 96, 108, 96, 94, 100, 65, 100, 107, 74, 106, 108, 83, 129, 83,
                   120, 116, 90, 88, 104, 95, 118, 113, 64, 28),
    "Grim Tangle": (26, 52, 114, 75, 93, 80, 108, 71, 98, 46, 74, 96, 108, 82, 127, 90, 100, 79, 120, 101, 100,
                    63, 74, 104, 72, 108, 116, 96, 116, 122, 86, 86, 90, 90, 64, 92, 66, 28),
}


def _doors(a: np.ndarray, labels: Sequence[Label]) -> List[Tuple[str, Point]]:
    """Only exact labels or a strong visual match near a partial OCR reading.
    Khi OCR đọc thiếu, cần khớp hình dạng toàn nhãn tại vị trí đang thấy.
    """
    found: Dict[Point, str] = {}
    for text, x, y in labels:
        if not (190 <= x <= 707 and 86 <= y <= 386):
            continue
        name = _name(text)
        if name is not None:
            found[(x, y)] = name
            continue
        words = _words(text)
        reo_vale = words.removeprefix("the ") == "reo vale"
        if not (reo_vale or words == "the" or "burrow" in words or "grim" in words or "grel" in words):
            continue
        # An OCR fragment may be off-center. Compare both pixel alignments.
        # Bù sai số vị trí của đoạn chữ bằng cách so cửa sổ trượt quanh nhãn.
        strip = a[y-4:y+5, x-72:x+73, 1].max(axis=0)
        for gate, ref in _PLATES.items():
            if gate == "Red Vale":
                if not reo_vale:
                    continue
            elif words != "the" and not any(part in words and part in gate.lower()
                                           for part in ("grim", "grel", "burrow")):
                continue
            if words == "the" and gate == "Mud Burrow":
                continue
            width = len(ref)
            windows = np.lib.stride_tricks.sliding_window_view(strip, 2*width)
            signal = windows.reshape(len(windows), width, 2).mean(axis=2)
            signal -= signal.mean(axis=1, keepdims=True)
            expected = np.asarray(ref) - np.mean(ref)
            score = (signal * expected).sum(axis=1) / np.maximum(
                np.linalg.norm(signal, axis=1) * np.linalg.norm(expected), 1.)
            best = int(np.argmax(score))
            if score[best] >= .93:
                found[(x - 72 + width + best, y)] = gate
    return [(name, pt) for pt, name in found.items()]


def _landmark(a: np.ndarray) -> int:
    """256-bit terrain descriptor for re-entry. Dấu địa hình rút gọn, không chứa ảnh hoặc nhãn."""
    tile = a[42:154, 833:945, 1:].mean(axis=2).reshape(16, 7, 16, 7).max(axis=(1, 3))
    bits = tile > np.roll(tile, (5, 9), axis=(0, 1))
    return int.from_bytes(np.packbits(bits).tobytes(), "big")


@dataclass
class _Chart:
    """One layout, not a global route per zone. Mỗi sơ đồ thuộc một lần tạo bản đồ."""
    zone: str
    visits: Counter[Point] = field(default_factory=Counter)
    anchors: Dict[Point, int] = field(default_factory=dict)
    gates: Dict[str, Point] = field(default_factory=dict)
    # Death tile and entry bearing -> count, remaining verified steps.
    # Ô tử vong và hướng đi vào -> số lần, số bước còn giữ cảnh báo.
    hazards: Dict[Tuple[int, int, int], Tuple[int, int]] = field(default_factory=dict)

    def mark(self, cell: Point, bearing: int) -> None:
        """Merge by local tile and direction. Gộp cảnh báo cùng vị trí và hướng."""
        key = (*cell, bearing)
        count, _ = self.hazards.pop(key, (0, 0))
        self.hazards[key] = (min(3, count + 1), _MARK_STEPS)
        if len(self.hazards) > _MARK_LIMIT:
            del self.hazards[next(iter(self.hazards))]

    def risk(self, cell: Point, dest: Point, heading: int) -> int:
        """Discourage entering the hazard, keep retreats free. Giảm ưu tiên đường vào, giữ đường lui."""
        danger = 0
        midpoint = ((cell[0] + dest[0]) / 2, (cell[1] + dest[1]) / 2)
        for (x, y, bearing), (count, _) in self.hazards.items():
            distance = math.dist(cell, (x, y))
            if distance > 4:
                continue
            turn = abs(heading - bearing)
            if distance <= 1 and min(turn, 16 - turn) <= count:
                danger = max(danger, count)
            # A step may cross a tile and end beyond it. Không đi xuyên ô chết rồi dừng ở phía bên kia.
            elif min(math.dist(midpoint, (x, y)), math.dist(dest, (x, y))) < min(distance - .45, 1.5 + .5 * count):
                danger = max(danger, count)
        return danger

    def public(self) -> Dict[str, Any]:
        """Bound the local file. Giới hạn ô và mốc lưu lại."""
        return dict(zone=self.zone, visits=[[x, y, n] for (x, y), n in self.visits.most_common(2048)],
                    anchors=[[x, y, f"{h:064x}"] for (x, y), h in list(self.anchors.items())[-48:]],
                    gates={k: list(v) for k, v in self.gates.items()},
                    hazards=[[*key, *value] for key, value in self.hazards.items()])

    @classmethod
    def read(cls, obj: Dict[str, Any]) -> _Chart:
        """Validate even a local cache. Giới hạn dữ liệu đọc lại."""
        zone = obj["zone"]
        if zone and zone not in DESTINATIONS:
            raise ValueError("unknown zone")
        out = cls(zone or "")
        for x, y, n in obj["visits"][:2048]:
            out.visits[int(x), int(y)] = min(999, max(1, int(n)))
        for x, y, h in obj["anchors"][:48]:
            if re.fullmatch("[a-f0-9]{64}", h):
                out.anchors[int(x), int(y)] = int(h, 16)
        for k, (x, y) in obj["gates"].items():
            if k in DESTINATIONS:
                out.gates[k] = int(x), int(y)
        # Older charts do not have hazards. Sơ đồ cũ chưa có ô nguy hiểm.
        for row in obj.get("hazards", [])[-_MARK_LIMIT:]:
            if not isinstance(row, list) or len(row) != 5 or any(type(n) is not int for n in row):
                continue
            x, y, direction, count, ttl = row
            if max(abs(x), abs(y)) <= 100000 and 0 <= direction < 16 and 1 <= count <= 3 and 1 <= ttl <= _MARK_STEPS:
                out.hazards[x, y, direction] = count, ttl
        return out


class RouteMemory:
    """Match successive maps, remember branches and check doors. Theo dấu đường và xác nhận cổng."""

    def __init__(self, root: Path, persist: bool, priority: Optional[str] = None):
        """Keep replay isolated from live state. Tách kho bản đồ thật khỏi phát lại."""
        self.path = Path(root) / "poe2_routes.json"
        self.persist = persist
        self.priority = priority
        self.charts: List[_Chart] = []
        self.stats: Counter[str] = Counter(death_marks=0, danger_detours=0, confirmed_steps=0)
        if persist and self.path.is_file():
            try:
                if self.path.stat().st_size > 1_500_000:
                    raise ValueError("route cache too large")
                data = json.loads(self.path.read_text(encoding="utf-8"))
                if data["version"] == 1:
                    self.charts = [_Chart.read(item) for item in data["charts"][-24:]]
            except (OSError, AttributeError, KeyError, TypeError, ValueError, OverflowError):
                self.stats["cache_errors"] += 1
        self.gate = FinalActionSafetyGate()
        self.reset()

    def save(self) -> None:
        """Publish only complete snapshots. Thay tệp nguyên tử bằng số liệu đã lọc."""
        if self.persist and self.charts:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            f = tempfile.NamedTemporaryFile(mode="w", dir=self.path.parent, encoding="utf-8", newline="\n", delete=False)
            tmp_path = Path(f.name)
            try:
                with f:
                    json.dump(dict(version=1, charts=[c.public() for c in self.charts]), f, separators=(",", ":"))
                os.replace(tmp_path, self.path)
            finally:
                tmp_path.unlink(missing_ok=True)

    def summary(self) -> Dict[str, Any]:
        """No OCR or images in reports. Không đưa ảnh và chữ thô vào báo cáo."""
        return dict(self.stats, destination=self.destination,
                    zone=self.zone, maps=len(self.charts), hazards=sum(len(c.hazards) for c in self.charts),
                    local_search=self.search_zone, quest_step=self.quest_step,
                    visited=sum(len(c.visits) for c in self.charts),
                    gates=sorted({g for c in self.charts for g in c.gates}))

    def reset(self) -> None:
        """Detach coordinates on takeover or scene change. Cắt chuỗi định vị khi đổi cảnh."""
        self.zone = ""
        self.session = ""
        self.destination: Optional[str] = None
        self.pending: Optional[Tuple[str, Point, float, int]] = None
        self.gate_until = self.loot_until = self.next_step = 0.
        self.last_direction: Optional[int] = None
        self.stall = 0
        self.penalties: Dict[int, float] = {}
        self.chart: Optional[_Chart] = None
        self.pos: Point = (0, 0)
        self.recent: Deque[Point] = deque(maxlen=16)
        self.signature: Optional[np.ndarray] = None
        self.stable = 0
        self.previous: Optional[Point] = None
        self.frame_id = -1
        self.loot: Optional[Point] = None
        self.gate.reset_for_new_scene()
        self.doors: List[Tuple[str, Point]] = []
        self.last_quest = -math.inf
        self.search_until = 0.
        self.search_zone: Optional[str] = None
        self.quest_step: Optional[str] = None
        self._objective: Optional[Tuple[str, Point, float, int]] = None
        self._plate: Optional[Tuple[str, Point]] = None
        self._object_until = 0.
        self._proposed_step: Optional[Tuple[AgentAction, int, float, bool]] = None
        self._entry: Optional[Tuple[int, float]] = None
        self._last_fix = -math.inf
        self._blocked = 0
        self.dim_marker = False

    def confirmed(self, action: AgentAction, now: float) -> None:
        """Track only a dispatched route step. Chỉ học hướng từ bước đã gửi qua bộ điều khiển."""
        proposal, self._proposed_step = self._proposed_step, None
        if (not proposal or action is not proposal[0] or self.chart is None
                or not 0 <= now - proposal[2] <= 2 or action.safety_hold
                or action.action != "aim_and_key" or action.key != "q"):
            return
        self._entry = proposal[1], now
        self.stats["confirmed_steps"] += 1
        if proposal[3]:
            self.stats["danger_detours"] += 1
        self.chart.hazards = {k: (hits, ttl - 1) for k, (hits, ttl) in self.chart.hazards.items() if ttl > 1}

    def _mark_death(self, tel: HudTelemetry, now: float) -> None:
        """Use the last trusted fix before the banner. Chỉ ghi ô xác định trước màn hình tử vong."""
        if (not tel.is_dead or not 0 <= tel.hp_pct <= 8 or self.chart is None or not self._entry
                or self.stable < 2 or not 0 <= now - self._last_fix <= 4
                or not 0 <= now - self._entry[1] <= 16):
            return
        self.chart.mark(_tile(*self.pos), self._entry[0])
        self.stats["death_marks"] += 1

    def _locate(self, a: np.ndarray, now: float) -> None:
        """Motion via phase correlation, reattach only with a unique landmark.
        Dùng tương quan pha, chỉ nối bản đồ cũ khi mốc khớp rõ ràng.
        """
        sig = Vision.poe2_map_signature(a)
        shift = Vision.match_poe2_map(self.signature, sig) if self.signature is not None else None
        self.signature = sig
        # Dim markers require a stationary match on two successive frames.
        # Dấu mờ chỉ dùng được khi hai khung liên tiếp khớp bản đồ đứng yên.
        if self.dim_marker and shift and (shift[0] < .85 or max(abs(shift[1]), abs(shift[2])) > 1):
            shift = None
        if not shift or max(abs(shift[1]), abs(shift[2])) > 55:
            self.stable = 1
            self.pending = self.previous = None
            self._entry = self._objective = None
            self.last_direction = None
            self.penalties.clear()
            self.recent.clear()
            self.chart = None
            return
        self.stable += 1
        if self.chart is None:
            # Reuse map data as a hint only, never click from stored coordinates.
            # Chỉ dùng mốc cũ làm gợi ý, không bấm theo tọa độ đã lưu.
            key = _landmark(a)
            # Reject sparse false matches even when the absolute bit distance is small.
            # Không ghép hai mốc thưa chỉ vì chúng ít bit khác nhau.
            matches = sorted((bin(h ^ key).count("1"), i, xy)
                             for i, c in enumerate(self.charts) if self.zone == c.zone
                             for xy, h in c.anchors.items())
            matched = False
            if matches and matches[0][0] <= 22 and (len(matches) == 1 or matches[1][0] > matches[0][0] + 9):
                _, idx, xy = matches[0]
                h = self.charts[idx].anchors[xy]
                matched = bin(h & key).count("1") >= max(8., .6 * bin(h | key).count("1"))
            if matched:
                _, idx, self.pos = matches[0]
                self.chart = self.charts.pop(idx)
                self.stats["rejoined"] += 1
            else:
                self.chart = _Chart(self.zone)
                self.pos = (0, 0)
            self.charts.append(self.chart)
            self.charts = self.charts[-24:]
        else:
            self.pos = (self.pos[0] + shift[1], self.pos[1] + shift[2])
        c = self.chart
        self._last_fix = now
        if all(math.dist(xy, self.pos) > 28 for xy in c.anchors):
            c.anchors[self.pos] = _landmark(a)
            if len(c.anchors) > 48:
                del c.anchors[next(iter(c.anchors))]
        cell = _tile(*self.pos)
        if not self.recent or self.recent[-1] != cell:
            c.visits[cell] += 1
            self.recent.append(cell)
            # Penalize the outgoing branch when the route cycles. Đổi nhánh nếu quay lại cùng ô.
            if len(self.recent) >= 4 and self.recent[-4] == self.recent[-2] and self.recent[-3] == cell:
                self._avoid(now)
        if self.previous is not None and now >= self.next_step:
            self.stall = self.stall + 1 if math.dist(self.pos, self.previous) < 2 else 0
            self.previous = None
            if self.stall >= 3:
                self._avoid(now)

    def _avoid(self, now: float) -> None:
        """Temporarily block the failed bearing. Tạm bỏ hướng kẹt, cho phép thử lại sau."""
        if self.last_direction is not None:
            for step in (-1, 0, 1):
                self.penalties[(self.last_direction + step) % 16] = now + 6
            self.stats["detours"] += 1
            self.last_direction = None
        self.stall = 0

    def observe(self, tel: HudTelemetry, frame: Image.Image, labels: Sequence[Label], now: float) -> None:
        """Read fresh evidence once per frame. Đọc mốc và nhiệm vụ một lần mỗi khung."""
        self.frame_id = -1
        self._proposed_step = None
        self._plate = None
        self.doors = []
        if (tel.is_loading or tel.captcha_detected
                or tel.detected_state in (GameState.LOADING, GameState.CAPTCHA_HOLD)):
            self.reset()
            return
        zone = _name(tel.zone_name) if tel.zone_confidence >= .8 else None
        if ((self.session and tel.map_session_id and tel.map_session_id != self.session)
                or (zone and zone != self.zone and (self.zone or self.chart is not None))):
            self.reset()
        self.session = tel.map_session_id or self.session
        if zone:
            self.zone = zone
        obscured = (tel.is_modal_open or tel.pause_menu_open or tel.checkpoints_modal_open or tel.tab_overlay_open
                    or frame.mode != "RGB" or frame.size != _SIZE or (tel.screen_width, tel.screen_height) != _SIZE
                    or not 0 <= (tel.frame_age_ms or 0) <= 450)
        if tel.is_dead or tel.detected_state == GameState.DEAD:
            if not obscured:
                self._mark_death(tel, now)
            self.reset()
            return
        if obscured:
            self._entry = self._objective = None
            self.pending = self.loot = None
            self.signature = None
            return
        a = np.asarray(frame)
        objectives = _tracker(a) if a.shape == (568, 960, 3) else ""
        ordered = sorted(labels, key=lambda item: (item[2], item[1]))
        tracker = " ".join(s for s, x, y in ordered if 708 <= x < 949 and 163 <= y <= 410)
        if tel.quest_confidence >= .85 and tel.ocr_age_ms is not None and 0 <= tel.ocr_age_ms < 500:
            tracker = f"{tracker} {tel.quest_step}"
        goal, step = _quest_plan(f"{tracker} {objectives}", self.priority)
        # Keep local goals through combat and lost markers without authorizing movement.
        # Ghi nhớ mục tiêu cả khi giao tranh hoặc mất dấu, vẫn phải kiểm tra trước khi đi.
        if step:
            if step != self.quest_step:
                self._objective = None
            self.quest_step = step
            self.search_zone = "Mud Burrow" if step == _MUD_KILL else "Red Vale"
            self.destination = self.pending = None
            self.last_quest = -math.inf
            self.search_until = now + 5
        elif now >= self.search_until or goal == self.search_zone:
            self.search_until = 0.
            self.search_zone = self.quest_step = self._objective = None
        elif self.search_zone:
            goal = None
        self.dim_marker = not _field(a)
        if self.dim_marker and (_VALE_SEARCH not in objectives or not _field(a, allow_dim=True)):
            self.pending = self.loot = None
            self._objective = None
            self.signature = None
            return
        self.frame_id = tel.frame_index
        self._locate(a, now)
        if tel.detected_state not in _NAV or tel.enemies or tel.hp_delta < -1:
            self.pending = self.loot = None
            self._objective = None
            self.previous = None
            return
        # Separate tracker language from floating gate labels. Không nhận chữ nhiệm vụ làm cổng.
        offset = _gate_offset(a) if labels else None
        self.doors = _doors(a, labels) if offset is not None else []
        if (step and not self.dim_marker and not offset and self.zone in ("", "Red Vale")
                and (tel.ocr_age_ms is None or 0 <= tel.ocr_age_ms < 500)
                and tel.localization_status == "OK" and not tel.incoming_threat and tel.hp_delta >= 0):
            self._plate = _quest_object(a, labels, step)
        if (labels and not self._plate) or tel.hp_delta < 0 or tel.incoming_threat or self.doors:
            self._objective = None
        if goal or tracker or step or now - self.last_quest > 5:
            if goal != self.destination:
                self.pending = None
            self.destination = goal
            self.last_quest = now if goal else -math.inf
        # Hold a matching exit during map warm-up so Q cannot move it out of view.
        # Đứng chờ khi vừa thấy đúng cổng. Chỉ được bấm sau khi định vị và đọc lại.
        if (self.stable == 1 and len(self.doors) == 1 and offset is not None
                and math.hypot(*offset) <= 26 and self.doors[0][0] == goal and goal != self.zone):
            name, point = self.doors[0]
            self.pending = (name, point, now, tel.frame_index)

    def _checked(self, tel: HudTelemetry, frame: Image.Image, xy: Point, name: str, click: bool) -> AgentAction:
        """Submit local evidence to the final gate. Kiểm duyệt cả đường đi, đích và lệch chuột."""
        x, y = xy
        tel.localization_status = "OK"
        tel.target_status = "LOCKED"
        tel.selected_target_id = name
        tel.verified_move_xy = xy
        tel.minimap_heading = (float(x - 480), float(y - 267))
        proposal = AgentAction(action="move_click" if click else "aim_and_key", x=x, y=y,
                               button="left" if click else None, key=None if click else "q",
                               hold_ms=90 if click else 110, reason=name, decision_source="poe2_route")
        return self.gate.validate(proposal, tel, frame, Vision.is_playfield_point_walkable, is_poe2=True)

    def _objective_action(self, tel: HudTelemetry, frame: Image.Image, now: float) -> Optional[AgentAction]:
        """Require two live readings and spare life before triggering a wave.
        Chỉ chạm trụ khi đọc trùng hai lần và còn đủ máu.
        """
        if (not self.chart or not 85 <= tel.hp_pct <= 100 or not 35 <= tel.life_flask_pct <= 100 or tel.hp_delta < 0
                or tel.incoming_threat or tel.debug_meta.get("bramble_flash") or now < self._object_until):
            self._objective = None
            return None
        old = self._objective
        if self._plate is None:
            if old and 0 <= now - old[2] <= 2.5:
                return _wait("await fresh objective label")
            self._objective = None
            return None
        name, xy = self._plate
        if math.dist(xy, (480, 267)) > 145:
            self._objective = None
            return None
        if (old and old[0] == name and old[3] < tel.frame_index and .15 <= now - old[2] <= 2.5
                and math.dist(xy, old[1]) <= 5):
            action = self._checked(tel, frame, xy, f"quest/{name}", True)
            if action.action == "move_click":
                self._objective = None
                self._object_until = now + 8
                self.next_step = now + 1
                self.stats["objective_attempts"] += 1
            return action
        self._objective = (name, xy, now, tel.frame_index)
        return _wait("confirm objective label")

    def _interaction(self, tel: HudTelemetry, frame: Image.Image, offset: Optional[Point],
                     now: float) -> Optional[AgentAction]:
        """Two distinct fresh observations required. Cần hai lần xác nhận tại cùng vị trí."""
        if self.chart is None:
            return None
        names = self.doors
        # Use the icon only when it is near, and never promote the tracker or another exit.
        # Chỉ dùng biểu tượng ở gần, không bấm nhầm dòng nhiệm vụ hay lối khác.
        if names and offset is not None and math.hypot(*offset) <= 26:
            if len(names) != 1:
                self.pending = None
                return _wait("ambiguous gate")
            gate, xy = names[0]
            self.chart.gates[gate] = (self.pos[0] + offset[0], self.pos[1] + offset[1])
            if gate == self.destination and gate != self.zone and self.last_quest == now:
                if self.pending is not None:
                    old, point, start, index = self.pending
                    if (old == gate and index != tel.frame_index and .15 <= now - start <= 5
                            and math.dist(point, xy) <= 10 and self.stable >= 2):
                        action = self._checked(tel, frame, xy, f"gate/{gate}", True)
                        if action.action == "move_click":
                            self.pending = None
                            self.gate_until = now + 6
                            self.stats["gate_attempts"] += 1
                        return action
                self.pending = (gate, xy, now, tel.frame_index)
                return _wait("confirm named exit")
            self.stats["other_exits"] += 1
            self.pending = None
        if self.pending:
            if now - self.pending[2] <= 5:
                return _wait("await fresh exit label")
            self.pending = None
        if offset is None and not names:
            objective = self._objective_action(tel, frame, now)
            if objective is not None:
                self.loot = None
                return objective
        # Loot needs a stable physical nameplate, separate from a gate or region labels.
        # Chỉ nhặt nhãn đồ đã ổn định, tách khỏi cổng và chữ tên vùng.
        items = [t for t in tel.loot_items if t.label == "magic_ground_label" and t.confidence >= .78
                 and 210 <= t.x <= 706 and 96 <= t.y <= 390 and t.width >= 32]
        if items and not names and not offset and now >= self.loot_until:
            xy = (items[0].x, items[0].y)
            if self.loot is not None and math.dist(self.loot, xy) < 6:
                action = self._checked(tel, frame, xy, "loot/blue", True)
                if action.action == "move_click":
                    self.loot_until = now + 3
                    self.loot = None
                return action
            self.loot = xy
            return _wait("confirm item label")
        self.loot = None
        return None

    def decide(self, tel: HudTelemetry, frame: Image.Image, labels: Sequence[Label],
               now: float) -> Optional[AgentAction]:
        """Pick a verified short branch. Đi nhánh ngắn có bằng chứng, tránh lặp lối."""
        if tel.detected_state not in _NAV:
            return None
        if (self.frame_id != tel.frame_index or not self.chart or self.stable < 2 or tel.hp_pct < 65
                or tel.enemies or tel.hp_delta < -1 or tel.debug_meta.get("active_target_visible")
                or tel.captcha_detected or tel.tab_overlay_open or tel.pause_menu_open or tel.is_dead
                or tel.is_loading or tel.checkpoints_modal_open or tel.is_modal_open):
            self._objective = None
            return _wait("no current route evidence")
        if now < self.gate_until:
            return _wait("verify transition")
        a = np.asarray(frame)
        offset = _gate_offset(a)
        close_to_danger = any(math.dist(_tile(*self.pos), (x, y)) <= 2 for x, y, _ in self.chart.hazards)
        if self.dim_marker:
            # A search marker can only justify exploration. Cấm bấm cổng hoặc nhặt đồ khi dấu mờ.
            self.pending = self.loot = None
            self._objective = None
            if not self.search_until or self.destination:
                return _wait("dim marker without local search")
        elif close_to_danger:
            # Never click a plate to bypass the danger check on movement.
            # Không dùng thao tác bấm nhãn để vượt qua chốt tránh vùng nguy hiểm.
            self.pending = self.loot = self._objective = self._plate = None
        else:
            interaction = self._interaction(tel, frame, offset, now)
            if interaction is not None:
                return interaction
        if now < self.next_step:
            return _wait("measure displacement")
        # Seek named exits or a fresh frontier. Never click a stored position or an orange icon.
        # Ưu tiên cổng đã biết hoặc biên chưa mở. Không bấm theo tọa độ cũ hoặc màu biểu tượng.
        chart = self.chart
        goal = chart.gates.get(self.destination or "")
        heading = Vision.poe2_frontier_heading(a)
        if self._plate and tel.hp_pct >= 85 and tel.life_flask_pct >= 35 and now >= self._object_until:
            _, (ox, oy) = self._plate
            heading = ox - 480, oy - 267
        elif goal is not None:
            delta = (goal[0] - self.pos[0], goal[1] - self.pos[1])
            if math.hypot(*delta) > 8:
                heading = delta
        elif offset and self.destination and math.hypot(*offset) > 12:
            dest = (self.pos[0] + offset[0], self.pos[1] + offset[1])
            if all(math.dist(dest, v) > 12 for v in chart.gates.values()):
                heading = offset
        # Rank open rays using terrain, visit history and last heading, then validate on the playfield.
        # Xếp lối theo địa hình, lịch sử và hướng trước, rồi kiểm tra nền trên ảnh hiện tại.
        tile = a[40:160, 823:955, 1:].mean(2)
        choices = []
        avoided = False
        current = _tile(*self.pos)
        for i, (dx, dy) in enumerate(_VECTORS):
            if self.penalties.get(i, 0) > now:
                continue
            wall = next((d for d in range(5, 29) if tile[round(59 + dy*d), round(66 + dx*d)] > 59), 29)
            if wall < 10:
                continue
            dest = (round(self.pos[0] + 19*dx), round(self.pos[1] + 19*dy))
            cell = _tile(*dest)
            score = wall / 18 - .74 * min(chart.visits[cell], 6) - .5 * self.recent.count(cell)
            if self.last_direction is not None:
                score += .86 * math.cos((i - self.last_direction) * math.pi / 8)
            if heading is not None:
                score += 2.5 * (heading[0]*dx + heading[1]*dy) / max(1., math.hypot(*heading))
            for name, gate_pos in chart.gates.items():
                if self.destination != name and math.dist(gate_pos, dest) < 22:
                    score -= 3
            choices.append((score, i, wall, cell))
        for _, direction, wall, target in sorted(choices, reverse=True):
            vx, vy = _VECTORS[direction]
            # Reject dangerous bearings before approving any movement. Loại hướng nguy hiểm trước khi duyệt.
            if chart.risk(current, target, direction):
                avoided = True
                continue
            point = project_heading_to_playfield(vx, vy, 960, 568, step_fraction_min_dim=min(.23, wall*.011))
            ok, _ = verify_corridor_and_endpoint_walkable(
                a, 480, 267, *point, point_checker=Vision.is_playfield_point_walkable)
            if not ok:
                continue
            action = self._checked(tel, frame, point, "explore/verified", False)
            if action.action == "aim_and_key":
                self._blocked = 0
                self.stats["steps"] += 1
                self._proposed_step = action, direction, now, avoided
                self.previous = self.pos
                self.last_direction = direction
                self.next_step = now + .45
            return action
        # No blind retry when all alternatives are unsafe. Nhường quyền nếu không tìm được nhánh an toàn.
        self._blocked = self._blocked + 1 if avoided else 0
        if self._blocked >= 3:
            return AgentAction("pause_human", reason="no safe route around death site", safety_hold=True)
        return _wait("no safe alternative to marked route" if avoided else "no clear corridor")


def _wait(reason: str) -> AgentAction:
    """Hold with no input. Đứng chờ thêm bằng chứng."""
    return AgentAction(action="wait", state=GameState.WAIT_TARGET.value, hold_ms=100,
                       reason=reason, decision_source="poe2_route")


# Per-column contrast of confirmed English objectives in the 960 x 568 Mac tracker.
# Độ tương phản từng cụm cột của các dòng nhiệm vụ đã xác minh khi OCR khó đọc.
_TRACKER = (
    (229, "Find the entrance to the Red Vale", (32, 41, 34, 68, 65, 13, 61, 60, 34, 49, 55, 65, 57, 62, 73, 52,
                                              64, 32, 61, 36, 49, 70, 62, 22, 57, 64, 67, 35, 52, 68, 64, 24, 65,
                                              41, 47, 70, 62, 24, 77, 60, 52, 53, 64, 58, 55, 51)),
    (199, "Find the Devourer", (44, 30, 72, 67, 14, 58, 61, 36, 44, 64, 65, 68, 54, 62, 69, 68, 22,
                                 71, 72, 64, 15, 58, 77, 58, 18, 60)),
    (229, "Travel to the Grelwood", (43, 42, 68, 56, 70, 41, 47, 58, 58, 60, 56, 58, 64, 27, 52, 46,
                                    68, 70, 85, 58, 53, 18, 72, 38, 52, 72, 68, 26, 78, 66, 57, 58, 66, 58, 57, 55)),
    (199, "Travel to Mud Burrow", (22, 47, 52, 62, 56, 57, 30, 48, 36, 54, 56, 72, 68, 11, 65, 72, 60, 62, 64, 78)),
    (199, _VALE_SEARCH, (40, 57, 44, 55, 18, 62, 56, 47, 46, 58, 53, 45, 33, 53, 58, 61, 15,
                         51, 64, 17, 61, 57, 67, 52, 69, 65, 44, 20, 58, 41, 62, 57, 54, 58,
                         12, 47, 63, 68, 49, 61, 64, 61, 65, 59)),
    (199, _VALE_STEPS[0], (25, 43, 43, 38, 34, 50, 22, 47, 60, 62, 39, 72, 54, 57, 60, 60, 55, 47,
                           54, 45, 65, 74, 68, 45, 50, 61, 60, 27, 50, 62, 32, 75, 49, 66, 58, 35,
                           41, 41, 22, 40, 40, 62, 61, 66)),
    (199, _VALE_STEPS[1], (52, 60, 62, 58, 63, 40, 68, 63, 67, 36, 42, 66, 62, 26, 59,
                           56, 63, 51, 69, 66, 52, 20, 46, 40, 67, 47, 59, 56)),
    (208, _VALE_STEPS[2], (33, 55, 54, 50, 61, 58, 49, 40, 54, 66, 22, 68,
                           57, 69, 64, 30, 47, 53, 32, 52, 57, 73, 58, 52)),
    (199, _VALE_STEPS[3], (38, 52, 68, 62, 44, 30, 70, 54, 13, 34, 57, 57,
                           57, 64, 64, 42, 40, 58, 20, 47, 51, 70, 63, 64)),
)


def _tracker(a: np.ndarray) -> str:
    """Only confirmed layouts, no raw OCR retention. Chỉ dùng mẫu cố định, không lưu chữ nhận được."""
    hits = []
    for row, label, ref in _TRACKER:
        region = a[row-4:row+4, 934 - len(ref)*4:934, 1]
        contrast = np.ptp(region.reshape(8, -1, 4).mean(axis=2), axis=0)
        if contrast.std() > 6 and np.corrcoef(contrast, np.asarray(ref))[0, 1] >= .85:
            hits.append(label)
    return " ".join(hits)
