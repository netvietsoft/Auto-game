"""
Shared Core Engine Bridge & macOS Profile Resolver.
Cầu nối chia sẻ Động cơ Thị giác / Bộ não Chiến thuật / Giao diện Actions và nạp Hồ sơ macOS.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Dict, List

MACOS_AGENT_ROOT = Path(__file__).resolve().parent.parent
MACOS_PROFILES_DIR = MACOS_AGENT_ROOT / "profiles"
WINDOWS_AGENT_ROOT = MACOS_AGENT_ROOT.parent / "windows-agent"

if WINDOWS_AGENT_ROOT.is_dir() and str(WINDOWS_AGENT_ROOT) not in sys.path:
    sys.path.insert(0, str(WINDOWS_AGENT_ROOT))

from nextai_agent.capture import FrameFolderCapture, VideoReplayCapture, apply_viewport_crop
from nextai_agent.humanizer import MouseHumanizer, SessionPacingMonitor
from nextai_agent.knowledge_distiller import DistilledLesson, SafetyCriticGate, StagePlaybookStore
from nextai_agent.models import (
    ActionTelemetrySnapshot,
    AgentAction,
    ControlMode,
    DetectedTarget,
    GameProfile,
    GameState,
    HudTelemetry,
    ROIBox,
)
from nextai_agent.perception import Tier1VisionPerception
from nextai_agent.profiles import list_available_profiles as _list_shared_profiles
from nextai_agent.profiles import load_game_profile as _load_shared_profile
from nextai_agent.recorder import DemonstrationRecorder
from nextai_agent.student_policy import DistilledStudentPolicy, train_student_from_jsonl
from nextai_agent.tactical_brain import HybridTacticalBrain, MissionGuard
from nextai_agent.telemetry_ui import ActionsTelemetryWindow, render_actions_snapshot_png


def load_macos_profile(profile_id_or_path: str) -> GameProfile:
    """Resolve profile from `apps/macos-agent/profiles/` first, then explicit path or shared profiles.
    Ưu tiên nạp hồ sơ từ `apps/macos-agent/profiles/`, sau đó đến đường dẫn trực tiếp hoặc hồ sơ dùng chung.
    """
    cand = Path(profile_id_or_path)
    if cand.is_file():
        return _load_shared_profile(str(cand))

    mac_cand = MACOS_PROFILES_DIR / f"{profile_id_or_path}.json"
    if mac_cand.is_file():
        return _load_shared_profile(str(mac_cand))

    return _load_shared_profile(profile_id_or_path)


def list_macos_profiles() -> List[Dict[str, str]]:
    """List all macOS-native profiles (plus shared replay/utility profiles).
    Liệt kê toàn bộ hồ sơ dành riêng cho macOS cùng các hồ sơ dùng chung.
    """
    seen: set[str] = set()
    items: List[Dict[str, str]] = []

    if MACOS_PROFILES_DIR.is_dir():
        for p in sorted(MACOS_PROFILES_DIR.glob("*.json")):
            try:
                raw = json.loads(p.read_text(encoding="utf-8-sig"))
                pid = str(raw.get("profile_id") or p.stem)
                seen.add(pid)
                items.append({
                    "profile_id": pid,
                    "name": str(raw.get("name") or p.stem),
                    "genre": str(raw.get("genre") or "UNKNOWN"),
                    "platform": "macos",
                    "path": str(p),
                })
            except Exception:
                continue

    for shared in _list_shared_profiles():
        if shared["profile_id"] not in seen:
            items.append({**shared, "platform": "shared"})

    return items


__all__ = [
    "MACOS_AGENT_ROOT",
    "MACOS_PROFILES_DIR",
    "ActionTelemetrySnapshot",
    "ActionsTelemetryWindow",
    "AgentAction",
    "ControlMode",
    "DemonstrationRecorder",
    "DetectedTarget",
    "DistilledLesson",
    "DistilledStudentPolicy",
    "FrameFolderCapture",
    "GameProfile",
    "GameState",
    "HudTelemetry",
    "HybridTacticalBrain",
    "MissionGuard",
    "MouseHumanizer",
    "ROIBox",
    "SafetyCriticGate",
    "SessionPacingMonitor",
    "StagePlaybookStore",
    "Tier1VisionPerception",
    "VideoReplayCapture",
    "apply_viewport_crop",
    "list_macos_profiles",
    "load_macos_profile",
    "render_actions_snapshot_png",
    "train_student_from_jsonl",
]
