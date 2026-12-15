"""
Core Data Models & State Enums for NextAI Windows Hybrid AI Game Agent.
Mô hình dữ liệu lõi & tập trạng thái cho AI Game Agent Lai 2 Tầng trên Windows.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple


class ControlMode(str, Enum):
    """Execution control ownership / Chế độ quyền điều khiển (giống Groktimus Actions panel)."""

    AI_CONTROLLING = "AI_CONTROLLING"
    HUMAN_CONTROL = "HUMAN_CONTROL"
    DRY_RUN_REPLAY = "DRY_RUN_REPLAY"
    PAUSED = "PAUSED"
    STOPPED = "STOPPED"


class GameState(str, Enum):
    """High-level finite state machine / Máy trạng thái cấp cao của game."""

    UNKNOWN = "UNKNOWN"
    COMBAT = "COMBAT"
    NAVIGATION = "NAVIGATION"
    LOOT = "LOOT"
    BLACKSMITH = "BLACKSMITH"
    INVENTORY = "INVENTORY"
    LOADING = "LOADING"
    DEAD = "DEAD"
    CAPTCHA_HOLD = "CAPTCHA_HOLD"
    WAIT_TARGET = "WAIT_TARGET"
    PAUSE_REVIEW = "PAUSE_REVIEW"
    WEB_FEED = "WEB_FEED"
    WEB_ARTICLE = "WEB_ARTICLE"


@dataclass(frozen=True)
class ROIBox:
    """Normalized [0..1] Region-Of-Interest box / Khung vùng quan tâm chuẩn hóa [0..1]."""

    x1: float
    y1: float
    x2: float
    y2: float

    def to_pixels(self, width: int, height: int) -> Tuple[int, int, int, int]:
        """Convert normalized ROI to clamped integer pixels / Chuyển đổi sang tọa độ pixel an toàn."""
        px1 = max(0, min(width - 1, int(round(self.x1 * width))))
        py1 = max(0, min(height - 1, int(round(self.y1 * height))))
        px2 = max(px1 + 1, min(width, int(round(self.x2 * width))))
        py2 = max(py1 + 1, min(height, int(round(self.y2 * height))))
        return px1, py1, px2, py2


@dataclass
class DetectedTarget:
    """Detected in-game entity (enemy healthbar, loot label, UI button).
    Thực thể phát hiện trong game (thanh máu địch, nhãn vật phẩm, nút giao diện).
    """

    kind: str  # "enemy" | "boss" | "loot" | "ui_button"
    x: int
    y: int
    width: int = 24
    height: int = 12
    confidence: float = 0.8
    label: str = ""
    distance_to_center: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class HudTelemetry:
    """Structured real-time HUD & playfield measurements extracted by Tier-1 CV.
    Thông số HUD & chiến trường trích xuất thời gian thực bởi Tầng 1 Thị giác máy tính.
    """

    frame_index: int
    screen_width: int
    screen_height: int
    hp_pct: float
    resource_pct: float
    ready_skills: List[str] = field(default_factory=list)
    enemies: List[DetectedTarget] = field(default_factory=list)
    loot_items: List[DetectedTarget] = field(default_factory=list)
    minimap_heading: Optional[Tuple[float, float]] = None
    motion_delta: float = 0.0
    mean_luma: float = 0.0
    is_stuck: bool = False
    is_loading: bool = False
    is_modal_open: bool = False
    detected_state: GameState = GameState.NAVIGATION
    captcha_detected: bool = False
    ocr_text: str = ""
    perception_ms: float = 0.0
    life_flask_pct: float = 100.0
    is_dead: bool = False
    hp_delta: float = 0.0
    incoming_threat: Optional[Tuple[int, int, float]] = None
    # P0–P3 Evidence-Gated Localization, Target Disambiguation & Verified Corridor Telemetry (TASK-055)
    # Thông số định vị tương đối, ứng viên mục tiêu riêng biệt, tên khu/nhiệm vụ OCR & điểm đi đã xác minh an toàn
    zone_name: str = ""
    zone_confidence: float = 0.0
    quest_step: str = ""
    quest_confidence: float = 0.0
    map_session_id: str = ""
    player_minimap_xy: Optional[Tuple[float, float]] = None
    player_grid_xy: Optional[Tuple[float, float]] = None
    localization_status: str = "OK"  # OK | UNKNOWN | LOST_MINIMAP | RELOCALIZE | AMBIGUOUS
    map_candidates: List[Dict[str, Any]] = field(default_factory=list)
    selected_target_id: Optional[str] = None
    target_status: str = "LOCKED"  # LOCKED | WAIT_TARGET | NO_TARGET | NONE | REACHED
    verified_move_xy: Optional[Tuple[int, int]] = None
    verified_move_jitter_px: float = 6.0
    tab_overlay_open: bool = False
    checkpoints_modal_open: bool = False
    pause_menu_open: bool = False
    debug_meta: Dict[str, Any] = field(default_factory=dict)
    # P0/P1/P2 OCR freshness, monotonic frame-age & zero-copy shared RGB buffer (TASK-056)
    ocr_read_id: Optional[int] = None
    ocr_age_ms: Optional[float] = None
    ocr_status: str = "DISABLED"  # ENABLED | DISABLED | UNAVAILABLE
    frame_captured_monotonic_s: Optional[float] = None
    frame_age_ms: Optional[float] = None
    _shared_rgb_arr: Optional[Any] = field(default=None, repr=False, compare=False)

    def to_api_dict(self) -> Dict[str, Any]:
        """Serialize compact payload for Backend `/api/v1/agent/decide` / Chuẩn hóa JSON gửi Backend."""
        return {
            "frame_index": self.frame_index,
            "hp_pct": round(self.hp_pct, 1),
            "resource_pct": round(self.resource_pct, 1),
            "ready_skills": list(self.ready_skills),
            "enemies": [e.to_dict() for e in self.enemies[:6]],
            "loot_items": [l.to_dict() for l in self.loot_items[:4]],
            "minimap_heading": list(self.minimap_heading) if self.minimap_heading else None,
            "motion_delta": round(self.motion_delta, 2),
            "is_stuck": self.is_stuck,
            "detected_state": self.detected_state.value,
            "captcha_detected": self.captcha_detected,
            "ocr_text": self.ocr_text[:400],
            "life_flask_pct": round(self.life_flask_pct, 1),
            "is_dead": self.is_dead,
            "hp_delta": round(self.hp_delta, 1),
            "incoming_threat": list(self.incoming_threat) if self.incoming_threat else None,
            "zone_name": self.zone_name,
            "zone_confidence": round(self.zone_confidence, 2),
            "quest_step": self.quest_step,
            "map_session_id": self.map_session_id,
            "player_minimap_xy": list(self.player_minimap_xy) if self.player_minimap_xy else None,
            "player_grid_xy": list(self.player_grid_xy) if self.player_grid_xy else None,
            "localization_status": self.localization_status,
            "map_candidates": list(self.map_candidates[:8]),
            "selected_target_id": self.selected_target_id,
            "target_status": self.target_status,
            "verified_move_xy": list(self.verified_move_xy) if self.verified_move_xy else None,
            "tab_overlay_open": self.tab_overlay_open,
            "checkpoints_modal_open": self.checkpoints_modal_open,
            "pause_menu_open": self.pause_menu_open,
            "ocr_read_id": self.ocr_read_id,
            "ocr_age_ms": round(self.ocr_age_ms, 1) if self.ocr_age_ms is not None else None,
            "ocr_status": self.ocr_status,
            "frame_age_ms": round(self.frame_age_ms, 1) if self.frame_age_ms is not None else None,
        }


@dataclass
class AgentAction:
    """Executable mouse/keyboard decision emitted by Tier-1 Reflex or Tier-2 Vision-LLM.
    Lệnh điều khiển chuột/phím phát ra từ Tầng 1 Phản xạ hoặc Tầng 2 Vision-LLM.
    """

    action: str  # move_click | hold_move | hold_attack | key_tap | aim_and_key | scroll | key_combo | wait | pause_human
    state: str = "NAVIGATION"
    x: Optional[int] = None
    y: Optional[int] = None
    key: Optional[str] = None
    button: Optional[str] = None  # "left" | "right" | None
    hold_ms: int = 80
    scroll_delta: int = 0
    combo_keys: List[str] = field(default_factory=list)
    reason: str = ""
    confidence: float = 0.85
    decision_source: str = "tier1_reflex"  # tier1_reflex | backend_tactical | cloud_vlm | safety_guard | autoclick
    safety_hold: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ActionTelemetrySnapshot:
    """Live snapshot rendered in the Groktimus-style Actions UI & sent to Cloud Control Plane.
    Bản ghi trạng thái trực tiếp hiển thị trên bảng Actions UI và đồng bộ về Backend.
    """

    timestamp: float
    control_mode: ControlMode
    game_state: GameState
    hp_pct: float
    resource_pct: float
    enemies_count: int
    loot_count: int
    minimap_heading: Optional[Tuple[float, float]]
    mouse_x: int
    mouse_y: int
    mouse_trail: List[Tuple[int, int]]
    left_down: bool
    right_down: bool
    active_keys: List[str]
    last_action: Optional[AgentAction]
    fps: float
    perception_ms: float
    actions_executed: int
    screen_width: int = 1280
    screen_height: int = 720


@dataclass
class GameProfile:
    """Declarative Game Automation Profile loaded from JSON.
    Hồ sơ cấu hình tự động hóa game nạp từ tệp JSON.
    """

    profile_id: str
    name: str
    genre: str
    target_process_names: List[str]
    window_title_keywords: List[str]
    viewport_crop: ROIBox
    hp_orb_roi: ROIBox
    resource_orb_roi: ROIBox
    resource_color: str  # "green" | "blue" | "yellow" | "purple"
    boss_bar_roi: ROIBox
    playfield_roi: ROIBox
    minimap_roi: ROIBox
    skill_slots: Dict[str, ROIBox]
    hotkeys: Dict[str, str]
    thresholds: Dict[str, float]
    autoclick_points: List[Dict[str, Any]] = field(default_factory=list)
    goal: str = "Farm enemies, stay healthy, pick up valuable loot, and follow minimap route."
