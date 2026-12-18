"""Share PoE 2 lessons across controllers without sending inputs.
Dùng chung sổ tay PoE 2 giữa các bộ điều khiển, không phát lệnh vào game.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, Iterable, List

import numpy as np
from PIL import Image

from .core_loader import StagePlaybookStore, load_macos_profile
from .poe2_fights import fight_briefing
from .poe2_sync import ExperienceSync


def briefing(store: StagePlaybookStore, profile_id: str) -> List[str]:
    """Build a compact brief with no model/network. Tóm tắt ngoại tuyến, không gọi mô hình."""
    book = store.session_playbook(profile_id)
    # Keep this handoff short and independent of unrelated campaign acts.
    # Chỉ truyền bài học của hồ sơ và mẹo dùng chung cần thiết cho phiên hiện tại.
    if profile_id == "poe2_click_to_move":
        common = {"poe2_bp_01_dual_flask_hotkeys", "poe2_bp_06_checkpoint_before_boss"}
        for key in ("verified_rules", "stage_tactics", "errors_to_avoid"):
            book[key] = [item for item in book[key] if profile_id in item.get("profile_ids", [])
                         or item.get("lesson_id") in common
                         or str(item.get("lesson_id", "")).startswith("poe2_episode_")]
    lines: List[str] = []
    stages = ["session_start", "combat", "navigation", "dead", "loot", "quest", "cave"]
    if profile_id == "poe2_click_to_move":
        # Include zone-only lessons once at startup. Keep combat requests short.
        # Đọc cả bài riêng của từng vùng trước phiên. Khi đánh vẫn giới hạn số bài mỗi lần.
        for key in ("verified_rules", "stage_tactics", "errors_to_avoid"):
            for item in book[key]:
                for tag in item.get("stage_tags", []):
                    if isinstance(tag, str) and tag not in stages:
                        stages.append(tag)
    # The shared handoff runs once. Do not drop older lessons when a zone has more than four.
    # Đọc đủ bài đã lọc lúc bàn giao, giữ nguyên giới hạn truy vấn trong vòng chiến đấu.
    rules, errors = 4, 6
    if profile_id == "poe2_click_to_move":
        rules = len(book["stage_tactics"]) + len(book["verified_rules"])
        errors = len(book["errors_to_avoid"])
    for stage in stages:
        ctx = store.retrieve_stage_context(profile_id, stage, max_rules=rules, max_errors=errors, snapshot=book)
        for text in ctx["errors_to_avoid"] + ctx["best_practices"]:
            if text not in lines:
                lines.append(text)
    if profile_id == "poe2_click_to_move":
        lines.extend(fight_briefing(store.playbooks_dir / "episodes"))
    return lines


# Mean channel intensity per two columns, measured on a dimmed 960 × 568 replay.
# Mẫu độ sáng theo cặp cột trên cảnh hồi sinh bị tối khi thu nhỏ cửa sổ rộng.
_DEATH_TEXT = (27, 34, 45, 56, 34, 28, 21, 38, 36, 29, 28, 30, 37, 21, 40, 28, 22, 22, 40, 17, 15, 14, 25,
               49, 21, 20, 30, 45, 17, 20, 31, 32, 37, 32, 23, 23, 32, 41, 35, 33, 32, 28, 52, 48, 43, 39,
               39, 30, 38, 71, 46, 42, 38, 47, 53, 30, 56, 29, 39, 58, 37, 31, 40, 57, 40, 44, 50, 56)
_CHECKPOINT_TEXT = (7, 12, 24, 15, 17, 20, 36, 28, 32, 29, 31, 27, 31, 32, 30, 35, 23, 37, 33, 23, 39,
                    31, 28, 28, 31, 36, 26, 30, 37, 27, 30, 34, 22, 33, 28, 28, 35, 36, 35, 33, 33,
                    30, 30, 42, 29, 34, 35, 32, 27, 33, 37, 32, 29, 38, 25, 41, 27, 24, 20, 29)


def passive_death(row: Dict[str, Any], frame: Image.Image) -> bool:
    """Review a masked observer sample only. Chỉ đối chiếu mẫu đã che chat, không cấp quyền bấm."""
    if (row.get("state") not in {"NAVIGATION", "COMBAT", "WAIT_TARGET", "LOOT", "DEAD"}
            or row.get("hp_pct") != 0 or row.get("is_loading") or row.get("is_modal_open")
            or frame.size != (960, 568) or frame.mode != "RGB"):
        return False
    # Require both text patterns and colors. Cần khớp đồng thời chữ và màu của hai vùng.
    banner = np.asarray(frame.crop((412, 390, 548, 407)), dtype=np.int16)
    button = np.asarray(frame.crop((428, 423, 548, 438)), dtype=np.int16)
    r, g, b = banner.transpose(2, 0, 1)
    if ((r > 55) & (r - g > 22) & (r - b > 25)).mean() < .05:
        return False
    r2, g2, b2 = button.transpose(2, 0, 1)
    if ((g2 > 52) & (r2 > g2) & (g2 - b2 > 6)).mean() < .04:
        return False
    title = r.mean(0).reshape(-1, 2).mean(1)
    label = g2.mean(0).reshape(-1, 2).mean(1)
    return bool(title.std() > 6 and label.std() > 3 and np.corrcoef(title, _DEATH_TEXT)[0, 1] >= .70
                and np.corrcoef(label, _CHECKPOINT_TEXT)[0, 1] >= .82)


def read_observations(lines: Iterable[str]) -> List[Dict[str, Any]]:
    """Import structured signals, never raw text as a rule. Chỉ nhận tín hiệu, không học lệnh từ chữ trên màn hình."""
    observations = []
    for line in lines:
        if not line.strip():
            continue
        row = json.loads(line)
        if not isinstance(row, dict) or "state" not in row:
            raise ValueError("Expected one observation with state per line")
        hp = float(row.get("hp_pct", 100))
        if not 0 <= hp <= 100:
            raise ValueError("Invalid hp_pct")
        observations.append({
            "state": str(row["state"]).upper(),
            **({"hp_pct": hp} if "hp_pct" in row else {}),
            **{name: row.get(name) is True for name in ("is_dead", "is_loading", "is_modal_open", "is_stuck")},
        })
    return observations


def main() -> None:
    """Print before play or import after play. In trước phiên hoặc ghi dữ liệu sau phiên."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", default="poe2_click_to_move")
    parser.add_argument("--record", type=Path, help="One completed session of HUD observations (JSONL)")
    parser.add_argument("--sync-only", action="store_true", help="Retry verified PoE 2 experience sync")
    args = parser.parse_args()
    if args.sync_only:
        if args.record or args.profile != "poe2_click_to_move":
            parser.error("--sync-only requires the click profile and no recording")
        sync_result = ExperienceSync().publish()
        print(json.dumps(sync_result))
        if sync_result["status"] == "blocked":
            raise SystemExit(1)
        return
    profile = load_macos_profile(args.profile)
    if profile.genre != "POE2_ARPG":
        parser.error("Expected a PoE 2 profile")
    store = StagePlaybookStore()
    if args.record:
        with args.record.open(encoding="utf-8") as stream:
            rows = read_observations(stream)
        if not rows:
            parser.error("Empty session")
        result = store.distill_episode_reflection(profile.profile_id, rows, persist=True)
        sync = ExperienceSync()
        synced = sync.publish() if profile.profile_id == "poe2_click_to_move" and sync.enabled() else None
        print(json.dumps({"observations": len(rows), "reflections": result, "sync": synced}, ensure_ascii=False))
    else:
        print("\n".join(briefing(store, profile.profile_id)))


if __name__ == "__main__":
    main()
