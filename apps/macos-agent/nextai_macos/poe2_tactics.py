"""Local post-action observations. Đo thay đổi sau lệnh thực thi và chỉ lưu trên máy."""

from __future__ import annotations

import json
import math
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from .core_loader import AgentAction

# Short, bounded windows in seconds. Khoảng đo ngắn, tính từ lúc thực thi.
_WINDOWS = {"w": (1.4, 2.8), "r": (3.9, 5.4), "e_strike": (.45, 1.8), "strike": (.3, 1.4),
            "roll_back": (.8, 1.65), "roll_side": (.8, 1.65)}
_KEEP = 12
History = Dict[str, Dict[str, List[int]]]


@dataclass
class _Sample:
    """Only one isolated action at a time. Chỉ đo một thao tác tách biệt tại một thời điểm."""
    enemy: str
    move: str
    at: float
    baseline: float
    last: float
    observed: int = 0
    last_age: float = 0.


def _valid(data: Any, names: Set[str]) -> bool:
    """The cache can contain only bounded numbers. Chỉ cho phép mã cố định và số có giới hạn."""
    if not isinstance(data, dict) or set(data) != {"version", "history"}:
        return False
    if type(data["version"]) is not int or data["version"] != 1 or not isinstance(data["history"], dict):
        return False
    return all(name in names and isinstance(row, dict) and all(
        move in _WINDOWS and isinstance(values, list) and 0 < len(values) <= _KEEP
        and all(type(v) is int and 0 <= v <= 100 for v in values)
        for move, values in row.items()) for name, row in data["history"].items())


class TacticMemory:
    """Store recent percentage-point changes, not damage claims. Ghi điểm phần trăm máu thay đổi."""
    def __init__(self, cache: Path, persist: bool, names: Set[str]) -> None:
        """Keep this file outside Git. Tệp riêng trong bộ nhớ cục bộ."""
        self.path = cache / "combat_windows.json"
        self.names = names
        self.persist = persist
        self.history: History = {}
        self.error: Optional[str] = None
        self.sample: Optional[_Sample] = None
        self.measured = self.dropped = 0
        self._dirty = False
        self._blocked_until = 0.
        try:
            if self.path.is_symlink():
                raise ValueError("unexpected combat file")
            if self.path.exists():
                if self.path.stat().st_size > 16384:
                    raise ValueError("oversized combat file")
                data = json.loads(self.path.read_text(encoding="utf-8"))
                if not _valid(data, names):
                    raise ValueError("invalid combat history")
                self.history = data["history"]
        except (ValueError, OSError, RecursionError) as exc:
            self.error = type(exc).__name__
            self.persist = False

    def save(self) -> None:
        """Atomically preserve only live data. Chỉ lưu dữ liệu thật bằng thao tác thay tệp nguyên tử."""
        if not self.persist or not self._dirty:
            return
        payload = {"version": 1, "history": self.history}
        try:
            if self.path.is_symlink() or not _valid(payload, self.names):
                raise ValueError("invalid combat data")
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile("w", dir=self.path.parent, encoding="utf-8", delete=False) as out:
                tmp = Path(out.name)
                try:
                    json.dump(payload, out, separators=(",", ":"))
                    out.close()
                    os.replace(tmp, self.path)
                finally:
                    tmp.unlink(missing_ok=True)
            self._dirty = False
            self.error = None
        except (OSError, ValueError) as exc:
            self.error = type(exc).__name__

    def interrupt(self) -> None:
        """Discard partial measurements. Không suy luận khi mất dấu."""
        if self.sample is not None:
            self.dropped += 1
        self.sample = None

    def dispatched(self, enemy: str, action: AgentAction, at: float, player: float, boss: Optional[float]) -> None:
        """Start after a confirmed input. Chỉ mở cửa sổ sau khi lệnh đã gửi."""
        if not self.persist or enemy not in self.names:
            return
        move = ""
        if action.action in ("aim_and_key", "key_tap") and action.key in ("w", "e", "r", "space"):
            move = action.key or ""
        elif action.action == "hold_attack" and action.button == "left":
            move = "strike"
        if move == "space" and action.action == "aim_and_key":
            move = "roll_side" if action.decision_source == "poe2_lateral" else "roll_back"
        pending = self.sample
        # A potion, a second cast or uncertain aim confounds the measurement.
        # Dùng bình, đổi đòn hoặc mất mục tiêu đều làm kết quả không còn tách biệt.
        if (move == "strike" and pending and pending.enemy == enemy and pending.move == "e"
                and 1 <= at - pending.at <= 2.5):
            pending.move = "e_strike"
            pending.at = at
            pending.observed = 0
            pending.last_age = 0.
            return
        self.interrupt()
        if move.startswith("roll_") and 0 < player <= 100:
            self.sample = _Sample(enemy, move, at, player, player)
            return
        blocked = at < self._blocked_until
        # Earthquake has a late explosion. Chặn đo đòn khác khi dư chấn R hoặc đe E còn ảnh hưởng.
        delay = {"r": 5.4, "w": 2.1, "e": 3., "strike": .6}.get(move, 0.)
        self._blocked_until = max(self._blocked_until, at + delay)
        if not blocked and delay and boss is not None and 0 < boss <= 100:
            self.sample = _Sample(enemy, move, at, boss, boss)

    def observe(self, enemy: Optional[str], at: float, player: float, boss: Optional[float]) -> None:
        """Require an uninterrupted, identifiable target. Giữ cùng mục tiêu và kiểm chứng qua nhiều mẫu."""
        s = self.sample
        if not s:
            return
        age = at - s.at
        roll = s.move.startswith("roll_")
        value = player if roll else boss
        start, stop = _WINDOWS.get(s.move, (0., 2.5))
        if (enemy != s.enemy or not s.last_age < age <= stop or age - s.last_age > 1.7
                or value is None or not math.isfinite(value)
                or not 0 < value <= 100 or value > s.last + 2 or value > s.baseline + 2):
            self.interrupt()
            return
        s.observed += 1
        s.last = value
        s.last_age = age
        if s.move == "e" or s.observed < 2 or age < start:
            return
        # A smaller number is better for rolls. Khi lăn né, máu người chơi tụt càng ít càng tốt.
        loss = max(0, round(s.baseline - value))
        history = self.history.setdefault(s.enemy, {}).setdefault(s.move, [])
        history.append(loss)
        del history[:-_KEEP]
        self.measured += 1
        self._dirty = True
        self.sample = None

    def hints(self, enemy: str) -> Dict[str, Any]:
        """Compare recent observations within one foe. Chỉ so các lượt đáng tin trên cùng kẻ địch."""
        row = self.history.get(enemy, {})
        hints: Dict[str, Any] = {}
        back, side = row.get("roll_back", [])[-3:], row.get("roll_side", [])[-3:]
        if sum(v >= 12 for v in back) >= 2 and sum(v >= 12 for v in side) < 2:
            hints.update(lateral=True, evade_burst=True)
        # Require repeated loss of enemy HP and a clear lead. Cần nhiều lần giảm máu boss và chênh lệch rõ.
        scores = []
        for move, key in (("w", "w"), ("r", "r"), ("e_strike", "e")):
            values = row.get(move, [])[-5:]
            if len(values) >= 2:
                scores.append((sum(values) / len(values), key, sum(x >= 3 for x in values)))
        scores.sort(reverse=True)
        if len(scores) >= 2 and scores[0][0] >= scores[1][0] + 2 and scores[0][2] >= 2:
            hints["prefer"] = scores[0][1]
        return hints

    def summary(self) -> Dict[str, Any]:
        """Expose aggregates only. Báo cáo số mẫu và mức giảm máu trung bình."""
        return {"measured": self.measured, "discarded": self.dropped, "error": self.error,
                "by_enemy": {name: {key: {"samples": len(arr), "mean_loss_pct_points": round(sum(arr) / len(arr), 1)}
                                    for key, arr in row.items()} for name, row in self.history.items()}}
