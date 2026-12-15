"""
Demonstration Trajectory Recorder & Dataset Extractor (Teacher / Human -> JSONL Dataset).
Bộ Ghi nhận Quỹ đạo Mẫu (từ Người chơi thật, Video Replay hoặc Cloud VLM Teacher -> JSONL)
phục vụ chưng cất hành vi (Behavior Cloning / DAgger) và phản tư bài học theo ải (TASK-048).
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .models import AgentAction, GameState, HudTelemetry

# Canonical 9 tactical action classes for distilled local Student Policy
# 9 lớp hành động chiến thuật chuẩn hóa cho mô hình Student suy luận cục bộ <1ms
STUDENT_ACTION_CLASSES: Tuple[str, ...] = (
    "wait",
    "combat_spender_r",
    "combat_generator_l",
    "combat_skill",
    "loot_pickup",
    "nav_minimap",
    "nav_patrol",
    "anti_stuck",
    "modal_recover",
)

FEATURE_NAMES: Tuple[str, ...] = (
    "hp_norm",
    "resource_norm",
    "has_enemy",
    "enemy_count_norm",
    "enemy_dx",
    "enemy_dy",
    "has_loot",
    "loot_dx",
    "loot_dy",
    "ready_skills_norm",
    "minimap_vx",
    "minimap_vy",
    "is_stuck",
    "is_loading",
    "is_modal_open",
    "motion_delta_norm",
)


def extract_state_features(telemetry: HudTelemetry) -> List[float]:
    """Convert HudTelemetry into a fixed 16-D normalized float vector (zero train/serve skew).
    Chuyển HudTelemetry thành vector đặc trưng 16 chiều chuẩn hóa [-1..1] / [0..1] đồng nhất giữa train và runtime.
    """
    w = max(1.0, float(telemetry.screen_width))
    h = max(1.0, float(telemetry.screen_height))
    cx, cy = w * 0.5, h * 0.5

    hp_norm = max(0.0, min(1.0, float(telemetry.hp_pct) / 100.0))
    res_norm = max(0.0, min(1.0, float(telemetry.resource_pct) / 100.0))

    has_enemy = 1.0 if telemetry.enemies else 0.0
    enemy_count_norm = min(1.0, len(telemetry.enemies) / 6.0)
    if telemetry.enemies:
        e0 = telemetry.enemies[0]
        enemy_dx = max(-1.0, min(1.0, (float(e0.x) - cx) / cx))
        enemy_dy = max(-1.0, min(1.0, (float(e0.y) - cy) / cy))
    else:
        enemy_dx, enemy_dy = 0.0, 0.0

    has_loot = 1.0 if telemetry.loot_items else 0.0
    if telemetry.loot_items:
        l0 = telemetry.loot_items[0]
        loot_dx = max(-1.0, min(1.0, (float(l0.x) - cx) / cx))
        loot_dy = max(-1.0, min(1.0, (float(l0.y) - cy) / cy))
    else:
        loot_dx, loot_dy = 0.0, 0.0

    ready_skills_norm = min(1.0, len(telemetry.ready_skills) / 4.0)
    if telemetry.minimap_heading is not None:
        mvx = max(-1.0, min(1.0, float(telemetry.minimap_heading[0])))
        mvy = max(-1.0, min(1.0, float(telemetry.minimap_heading[1])))
    else:
        mvx, mvy = 0.0, 0.0

    is_stuck = 1.0 if telemetry.is_stuck else 0.0
    is_loading = 1.0 if telemetry.is_loading else 0.0
    is_modal = 1.0 if telemetry.is_modal_open else 0.0
    motion_norm = max(0.0, min(1.0, float(telemetry.motion_delta) / 80.0))

    return [
        round(hp_norm, 4),
        round(res_norm, 4),
        has_enemy,
        round(enemy_count_norm, 4),
        round(enemy_dx, 4),
        round(enemy_dy, 4),
        has_loot,
        round(loot_dx, 4),
        round(loot_dy, 4),
        round(ready_skills_norm, 4),
        round(mvx, 4),
        round(mvy, 4),
        is_stuck,
        is_loading,
        is_modal,
        round(motion_norm, 4),
    ]


def classify_action_label(action: AgentAction, telemetry: Optional[HudTelemetry] = None) -> Optional[str]:
    """Map an AgentAction into one of the 9 canonical Student classes (or None for safety/non-distillable actions).
    Ánh xạ hành động sang 1 trong 9 lớp chuẩn của Student (bỏ qua lệnh dừng an toàn CAPTCHA/sinh tồn cứng).
    """
    if action.safety_hold or action.action == "pause_human":
        return None
    if action.action == "wait":
        return "wait"
    if action.state in (GameState.BLACKSMITH.value, GameState.INVENTORY.value) or action.key == "esc":
        return "modal_recover"
    if action.action == "aim_and_key":
        return "combat_skill"
    if action.action == "hold_attack":
        return "combat_spender_r" if action.button == "right" else "combat_generator_l"
    if action.state == GameState.LOOT.value and action.action == "move_click":
        return "loot_pickup"
    if "stuck" in (action.reason or "").lower():
        return "anti_stuck"
    if action.action == "hold_move":
        if (telemetry is not None and telemetry.minimap_heading is not None) or "minimap" in (action.reason or "").lower():
            return "nav_minimap"
        return "nav_patrol"
    if action.action == "move_click" and action.state == GameState.NAVIGATION.value:
        return "anti_stuck"
    return None


class DemonstrationRecorder:
    """Appends filtered (state_features, action_class, metadata) demonstration records to JSONL.
    Ghi nhận chuỗi dữ liệu huấn luyện (vector trạng thái 16 chiều -> nhãn hành động) ra tệp JSONL bền vững.
    """

    def __init__(self, out_jsonl: Path, profile_id: str, teacher_source: str = "teacher_replay"):
        self.out_jsonl = Path(out_jsonl)
        self.profile_id = profile_id
        self.teacher_source = teacher_source
        self.out_jsonl.parent.mkdir(parents=True, exist_ok=True)
        self.records_written = 0
        self.records_skipped = 0
        self._class_counts: Dict[str, int] = {}

    def record(
        self,
        telemetry: HudTelemetry,
        action: AgentAction,
        reward: float = 1.0,
    ) -> bool:
        """Record one clean (HudTelemetry -> AgentAction) sample if quality & compliance checks pass.
        Ghi nhận một mẫu đạt chuẩn an toàn và chất lượng vào tập JSONL.
        """
        label = classify_action_label(action, telemetry)
        if label is None or action.confidence < 0.65:
            self.records_skipped += 1
            return False

        entry = {
            "ts": round(time.time(), 3),
            "profile_id": self.profile_id,
            "teacher_source": self.teacher_source,
            "decision_source": action.decision_source,
            "state": telemetry.detected_state.value,
            "hp_pct": round(float(telemetry.hp_pct), 1),
            "resource_pct": round(float(telemetry.resource_pct), 1),
            "is_stuck": bool(telemetry.is_stuck),
            "features": extract_state_features(telemetry),
            "action_class": label,
            "confidence": round(float(action.confidence), 3),
            "reward": round(float(reward), 3),
        }
        with self.out_jsonl.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
        self.records_written += 1
        self._class_counts[label] = self._class_counts.get(label, 0) + 1
        return True

    def summary(self) -> Dict[str, Any]:
        return {
            "jsonl_path": str(self.out_jsonl),
            "profile_id": self.profile_id,
            "records_written": self.records_written,
            "records_skipped": self.records_skipped,
            "class_distribution": dict(self._class_counts),
        }


def load_demonstrations(jsonl_paths: Sequence[Path]) -> List[Dict[str, Any]]:
    """Load and merge one or more recorded demonstration JSONL files.
    Đọc và gộp dữ liệu mẫu từ một hoặc nhiều tệp JSONL đã ghi nhận.
    """
    rows: List[Dict[str, Any]] = []
    for p in jsonl_paths:
        fp = Path(p)
        if not fp.is_file():
            continue
        with fp.open("r", encoding="utf-8") as fh:
            for line in fh:
                s = line.strip()
                if not s:
                    continue
                try:
                    obj = json.loads(s)
                    if isinstance(obj.get("features"), list) and len(obj["features"]) == len(FEATURE_NAMES):
                        if obj.get("action_class") in STUDENT_ACTION_CLASSES:
                            rows.append(obj)
                except ValueError:
                    continue
    return rows
