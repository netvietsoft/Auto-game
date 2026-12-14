"""
Game Automation Profile Loader & Validator.
Trình nạp và kiểm tra hợp lệ Hồ sơ Tự động hóa Game (GameProfile JSON).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from .models import GameProfile, ROIBox

PROFILES_DIR = Path(__file__).resolve().parent.parent / "profiles"


def _parse_roi(raw: Any, default: ROIBox) -> ROIBox:
    """Parse [x1, y1, x2, y2] list into ROIBox / Chuyển mảng 4 số chuẩn hóa thành ROIBox."""
    if isinstance(raw, (list, tuple)) and len(raw) == 4:
        return ROIBox(float(raw[0]), float(raw[1]), float(raw[2]), float(raw[3]))
    return default


def load_game_profile(profile_id_or_path: str) -> GameProfile:
    """Load a GameProfile by ID from `profiles/` or an explicit JSON file path.
    Nạp Hồ sơ Game theo mã profile trong thư mục `profiles/` hoặc đường dẫn JSON chỉ định.
    """
    cand = Path(profile_id_or_path)
    if not cand.is_file():
        cand = PROFILES_DIR / f"{profile_id_or_path}.json"
    if not cand.is_file():
        raise FileNotFoundError(f"Game profile not found: {profile_id_or_path} (searched {PROFILES_DIR})")

    raw: Dict[str, Any] = json.loads(cand.read_text(encoding="utf-8-sig"))
    rois = raw.get("rois") or {}
    raw_skills = raw.get("skill_slots") or {}
    skill_slots = {
        str(k): _parse_roi(v, ROIBox(0.4, 0.89, 0.43, 0.94))
        for k, v in raw_skills.items()
    }

    return GameProfile(
        profile_id=str(raw["profile_id"]),
        name=str(raw.get("name") or raw["profile_id"]),
        genre=str(raw.get("genre") or "PC_ARPG"),
        target_process_names=[str(p) for p in raw.get("target_process_names") or []],
        window_title_keywords=[str(k) for k in raw.get("window_title_keywords") or []],
        viewport_crop=_parse_roi(rois.get("viewport_crop"), ROIBox(0.0, 0.0, 1.0, 1.0)),
        hp_orb_roi=_parse_roi(rois.get("hp_orb"), ROIBox(0.268, 0.840, 0.340, 0.968)),
        resource_orb_roi=_parse_roi(rois.get("resource_orb"), ROIBox(0.660, 0.840, 0.735, 0.968)),
        resource_color=str(raw.get("resource_color") or "green").lower(),
        boss_bar_roi=_parse_roi(rois.get("boss_bar"), ROIBox(0.380, 0.015, 0.620, 0.068)),
        playfield_roi=_parse_roi(rois.get("playfield"), ROIBox(0.140, 0.080, 0.820, 0.800)),
        minimap_roi=_parse_roi(rois.get("minimap"), ROIBox(0.805, 0.045, 0.985, 0.245)),
        skill_slots=skill_slots,
        hotkeys={str(k): str(v).lower() for k, v in (raw.get("hotkeys") or {}).items()},
        thresholds={str(k): float(v) for k, v in (raw.get("thresholds") or {}).items()},
        autoclick_points=list(raw.get("autoclick_points") or []),
        goal=str(raw.get("goal") or "Farm enemies, stay healthy, pick up loot, and follow minimap route."),
    )


def list_available_profiles() -> List[Dict[str, str]]:
    """Return metadata for all JSON profiles in `profiles/` / Liệt kê mọi hồ sơ game sẵn có."""
    items: List[Dict[str, str]] = []
    if not PROFILES_DIR.is_dir():
        return items
    for p in sorted(PROFILES_DIR.glob("*.json")):
        try:
            raw = json.loads(p.read_text(encoding="utf-8-sig"))
            items.append({
                "profile_id": str(raw.get("profile_id") or p.stem),
                "name": str(raw.get("name") or p.stem),
                "genre": str(raw.get("genre") or "UNKNOWN"),
                "path": str(p),
            })
        except Exception:
            continue
    return items
