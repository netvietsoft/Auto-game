"""Verified PoE 2 encounters and bounded policy hints.
Ghi kết quả có bằng chứng và gợi ý chiến thuật giới hạn cho PoE 2.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import numpy as np
from PIL import Image

from .core_loader import AgentAction, GameState, HudTelemetry, Tier1VisionPerception

# Only these IDs can leave memory. Chỉ lưu mã cố định, không lưu OCR hay tên người chơi.
BOSS_NAMES = {
    "brambleghast": "the brambleghast",
    "devourer": "the devourer",
    "beira": "beira of the rotten pack",
    "miller": "the bloated miller",
    "rust_king": "the rust king",
    "pack": "",
}
_SKILLS = ("r", "e", "w")
_OUTCOMES = ("wins", "losses")
METRICS = frozenset(_OUTCOMES) | {
    f"{action}_{outcome}" for action in (*_SKILLS, "dodge", "burst") for outcome in _OUTCOMES
}
# Horizontal contrast of two other observed titles on Mac. Độ tương phản tên đo ở thanh boss 960 × 568.
_TITLES = {
    "devourer": (-7, -7, -7, -7, -3, 22, -9, 15, -2, 19, 7, 14, -5, -5, 30, 15, 2, 27, -4,
                 17, -1, 16, 0, 9, 19, 2, 7, 30, 12, 22, -3, 20, 19, -3, -5, -7, -7, -7),
    "beira": (-18, -35, -17, -24, -38, -20, -41, -32, -17, -49, -46, -29, -32, -25, -44, -20,
              -33, -31, -46, -44, -14, -24, -31, -37, -25, -24, -32, -26, -34, -21, -44, -25,
              -31, -13, -40, -39, -11, -30),
}
Labels = List[Tuple[str, int, int]]


def valid_fights(data: object) -> bool:
    """Strict import and sync schema. Kiểm tra toàn bộ cấu trúc trước khi đọc hoặc đồng bộ."""
    if not isinstance(data, dict) or set(data) != {"version", "fights"}:
        return False
    if type(data["version"]) is not int or data["version"] != 1 or not isinstance(data["fights"], dict):
        return False
    for name, row in data["fights"].items():
        if name not in BOSS_NAMES or not isinstance(row, dict) or set(row) != METRICS:
            return False
        if any(type(value) is not int or not 0 <= value <= 100_000_000 for value in row.values()):
            return False
        if any(row[key] > row[key.split("_")[-1]] for key in row):
            return False
    return True


def _banner(frame: Image.Image, labels: Labels, tel: HudTelemetry) -> Tuple[Optional[str], Optional[float]]:
    """Read a named health bar, never a body coordinate. Đo thanh máu đã nhận tên, không nhắm vào chữ."""
    w, h = frame.size
    names = {key for text, x, y in labels if .38 * w < x < .62 * w and 0 < y < .12 * h
             for key, title in BOSS_NAMES.items() if title and " ".join(text.lower().split()) == title}
    if tel.debug_meta.get("bramble_flash") or any(t.label == "brambleghast_body" for t in tel.enemies):
        names.add("brambleghast")
    # No HP estimate for unsupported aspect ratios. Từ chối đo máu ngoài khung đã hiệu chỉnh.
    title_height = h - round(w * 9 / 16)
    if w < 800 or not 0 <= title_height <= .08 * h:
        return (next(iter(names)) if len(names) == 1 else None), None
    scale = w / 960
    crop = frame.crop((round(298 * scale), title_height + round(12 * scale),
                       round(662 * scale), title_height + round(22 * scale)))
    bar = np.asarray(crop.convert("RGB").resize((364, 10)), dtype=np.int16)
    center = bar[:, 144:220, 1].reshape(10, 38, 2).mean(2)
    if not names and (w, h) == (960, 568):
        contrast = np.ptp(center, axis=0)
        if contrast.std() >= 4 and np.corrcoef(contrast, Tier1VisionPerception._BRAMBLE_LABEL)[0, 1] >= .78:
            names.add("brambleghast")
        else:
            signature = center[2:8].mean(0) - center[0]
            if signature.std() > 4:
                names.update(key for key, ref in _TITLES.items() if np.corrcoef(signature, ref)[0, 1] > .82)
    if len(names) != 1:
        return None, None
    name = next(iter(names))
    if center.std() < 5:
        return name, None
    r, g, b = bar.transpose(2, 0, 1)
    red = ((r > 54) & (r > g * 1.66) & (r > b * 1.55)).mean(0) > .38
    # Treat a hidden title or a damaged crop as unknown. Loại khung bị khuất, tránh nhầm boss đã chết.
    if not red[:12].any() and (red[12:].any() or bar[:, :80].mean() > 27):
        return name, None
    return name, float(red.mean() * 100)


def _lesson(counts: Dict[str, int]) -> Dict[str, Any]:
    """Consider repeated outcomes, not cast counts. Dùng kết quả của nhiều trận, không đếm lần bấm phím."""
    hints: Dict[str, Any] = {}
    if counts["burst_losses"] >= 2 and counts["burst_losses"] > counts["burst_wins"]:
        hints["evade_burst"] = True
    if counts["w_losses"] >= 2 and counts["w_losses"] > counts["w_wins"] * 2:
        hints["cautious_slam"] = True
    # A preference is bounded to attacks already deemed legal by the combat policy.
    # Chỉ đổi ưu tiên trong danh sách kỹ năng đã được phép ở cự ly hiện tại.
    choices = {key: counts[key + "_wins"] - counts[key + "_losses"] for key in _SKILLS}
    best = max(choices, key=lambda key: choices[key])
    if choices[best] >= 2 and list(choices.values()).count(choices[best]) == 1:
        hints["prefer"] = best
    return hints


@dataclass
class _Encounter:
    """Transient evidence only. Bằng chứng đang xử lý chỉ tồn tại trong phiên."""
    name: str
    last_seen: float
    frame_size: Tuple[int, int]
    samples: int = 0
    highest: float = 0
    hp: Optional[float] = None
    last_bar: float = -1e9
    attempts: Set[str] = field(default_factory=set)
    attacked: bool = False
    loot_before: bool = False
    reward_frames: int = 0
    gold: bool = False


class FightMemory:
    """Resolve only confirmed outcomes. Chỉ chưng cất khi thấy đủ bằng chứng kết thúc trận."""

    def __init__(self, root: Path, persist: bool):
        """Load aggregate tactics. Đọc thống kê theo tên boss trước trận."""
        self.path = root / "poe2_fights.json"
        self.persist = persist
        self.history: Dict[str, Dict[str, int]] = {}
        self._dirty = False
        self._fight: Optional[_Encounter] = None
        self._last: Optional[float] = None
        self._map = ""
        self._had_loot = False
        self._session: Counter[str] = Counter()
        self.error: Optional[str] = None
        if self.path.exists():
            try:
                if self.path.is_symlink() or self.path.stat().st_size > 32768:
                    raise ValueError("unexpected fight file")
                data = json.loads(self.path.read_text(encoding="utf-8"))
                if not valid_fights(data):
                    raise ValueError("invalid fight history")
                self.history = data["fights"]
            except (OSError, ValueError) as exc:
                self.error = type(exc).__name__
                self.persist = False

    def save(self) -> None:
        """Atomic write only after live outcomes. Ghi nguyên tử sau khi có kết quả thật."""
        if not self.persist or not self._dirty:
            return
        data = {"version": 1, "fights": self.history}
        if not valid_fights(data):
            self.error = "InvalidCounters"
            return
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(mode="w", dir=self.path.parent, encoding="utf-8", delete=False) as stream:
                tmp = Path(stream.name)
                try:
                    json.dump(data, stream, indent=2, sort_keys=True)
                    stream.write("\n")
                    stream.close()
                    os.replace(tmp, self.path)
                finally:
                    tmp.unlink(missing_ok=True)
            self._dirty = False
            self.error = None
        except OSError as exc:
            self.error = type(exc).__name__

    def summary(self) -> Dict[str, Any]:
        """Report no raw evidence. Chỉ trả bộ đếm của phiên và bài học đã suy ra."""
        return {"wins": self._session["wins"], "losses": self._session["losses"],
                "unresolved": self._session["unresolved"] + int(self._fight is not None),
                "lessons": {name: _lesson(row) for name, row in self.history.items()},
                "error": self.error}

    def interrupt(self) -> None:
        """Forget an incomplete encounter on interruption. Hủy trận chưa rõ kết quả khi gián đoạn."""
        if self._fight:
            self._session["unresolved"] += 1
        self._fight = None
        self._last = None
        self._map = ""
        self._had_loot = False

    def _resolve(self, fight: _Encounter, result: str) -> None:
        """Count each tactic once per encounter. Mỗi chiến thuật chỉ được tính một lần trong một trận."""
        row = self.history.setdefault(fight.name, dict.fromkeys(METRICS, 0))
        row[result] += 1
        for key in fight.attempts:
            row[f"{key}_{result}"] += 1
        self._session[result] += 1
        self._fight = None
        self._dirty = True
        self.save()

    def observe(self, tel: HudTelemetry, frame: Image.Image, labels: Labels, now: float) -> None:
        """Measure current evidence before deciding. Nhận tín hiệu mới trước khi ra quyết định."""
        tel.debug_meta.pop("fight_tactics", None)
        if self._last is not None and (now < self._last or now - self._last > 5):
            self.interrupt()
        # Do not join evidence across a resize. Không ghép kết quả khi kích thước cửa sổ đổi.
        if (tel.captcha_detected or tel.is_loading or tel.detected_state in (GameState.LOADING, GameState.CAPTCHA_HOLD)
                or frame.size != (tel.screen_width, tel.screen_height)
                or (self._fight and self._fight.frame_size != frame.size)
                or (self._map and tel.map_session_id and self._map != tel.map_session_id)):
            self.interrupt()
            return
        fight = self._fight
        if tel.is_dead or tel.detected_state == GameState.DEAD:
            if fight and fight.samples >= 2 and now - fight.last_seen <= 4:
                self._resolve(fight, "losses")
            self.interrupt()
            return
        if tel.is_modal_open or tel.tab_overlay_open or tel.pause_menu_open or tel.checkpoints_modal_open:
            self.interrupt()
            return
        self._map = tel.map_session_id or self._map
        self._last = now
        if tel.hp_pct <= 0:
            return
        boss, hp = _banner(frame, labels, tel)
        body = any(t.label == "enemy_healthbar" and t.confidence >= .7 for t in tel.enemies)
        loot = any(t.label == "magic_ground_label" and t.confidence >= .75 for t in tel.loot_items)
        if fight and (now - fight.last_seen > 6 or (boss and boss != fight.name)):
            self._session["unresolved"] += 1
            self._fight = fight = None
        if boss or body:
            if fight is None:
                self._fight = fight = _Encounter(boss or "pack", now, frame.size, loot_before=self._had_loot)
            if boss or fight.name == "pack":
                fight.last_seen = now
                fight.samples += 1
                # An unreadable bar cancels stale depletion. Thanh bị khuất hủy bằng chứng cạn máu cũ.
                fight.hp = hp
                if hp is not None:
                    fight.highest = max(fight.highest, hp)
                    fight.last_bar = now
            fight.loot_before |= loot
            fight.reward_frames = 0
            fight.gold = False
            if tel.hp_delta <= -12:
                fight.attempts.add("burst")
            if fight.name in self.history:
                tel.debug_meta["fight_tactics"] = _lesson(self.history[fight.name])
        elif fight:
            # A vanished or burrowing boss is not a kill. Cần thưởng mới, thanh máu cạn và hết giao tranh.
            quiet = (tel.detected_state in (GameState.LOOT, GameState.NAVIGATION, GameState.WAIT_TARGET)
                     and not tel.enemies and not tel.debug_meta.get("active_target_visible"))
            if quiet:
                fight.reward_frames = fight.reward_frames + 1 if loot and not fight.loot_before else 0
                fight.gold |= any(re.fullmatch(r"\+\s*\d+\s+gold", text.strip(), re.I)
                                  and .33 * frame.width < x < .67 * frame.width
                                  and .20 * frame.height < y < .65 * frame.height for text, x, y in labels)
                depleted = (fight.hp is not None and fight.hp <= 8 and fight.highest >= 15
                            and now - fight.last_bar <= 4)
                if (tel.hp_delta >= -1 and fight.attacked and fight.samples >= 2 and now - fight.last_seen >= .6
                        and (fight.gold or fight.reward_frames >= 2) and (fight.name == "pack" or depleted)):
                    self._resolve(fight, "wins")
            else:
                fight.reward_frames = 0
                fight.gold = False
        self._had_loot = loot

    def adjust(self, tel: HudTelemetry, action: AgentAction, now: float) -> AgentAction:
        """Record validated proposals without replacing safety decisions. Ghi lựa chọn đã qua kiểm tra an toàn."""
        fight = self._fight
        if (fight and now - fight.last_seen <= 2 and not action.safety_hold and action.state == "COMBAT"
                and not tel.is_dead and not tel.is_loading and not tel.is_modal_open and not tel.captcha_detected):
            if action.action == "hold_attack" and action.button == "left":
                fight.attacked = True
            if action.action in ("aim_and_key", "key_tap"):
                if action.key in _SKILLS:
                    fight.attempts.add(str(action.key))
                    fight.attacked = True
                elif action.key == "space":
                    fight.attempts.add("dodge")
        return action


def fight_briefing(root: Path) -> List[str]:
    """Share only bounded hints from validated counts. Bàn giao mẹo dựa trên bộ đếm hợp lệ."""
    memory = FightMemory(root, persist=False)
    lines: List[str] = []
    names = {"brambleghast": "The Brambleghast", "miller": "The Bloated Miller", "devourer": "The Devourer",
             "beira": "Beira of the Rotten Pack", "rust_king": "The Rust King", "pack": "Nhóm quái thường"}
    for name, title in names.items():
        if name not in memory.history:
            continue
        counts = memory.history[name]
        hints = _lesson(counts)
        tips = []
        if hints.get("evade_burst"):
            tips.append("Khi vừa mất nhiều máu và rõ hướng địch, ưu tiên lăn né sớm.")
        if hints.get("cautious_slam"):
            tips.append("Tránh W khi máu dưới 85% hoặc đang mất máu.")
        if "prefer" in hints:
            key = hints["prefer"].upper()
            tips.append(f"Thử ưu tiên {key} khi đã xác minh phím, đủ mana, đúng tầm và hết hồi chiêu.")
        if tips:
            lines.append(f"{title} ({counts['wins']} thắng, {counts['losses']} thua). " + " ".join(tips))
    return lines
