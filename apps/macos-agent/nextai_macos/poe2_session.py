"""PoE 2 Mac observation and decision loop. Phối hợp quan sát, an toàn và học sau trận."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional

from PIL import Image

from .core_loader import AgentAction, GameState, HudTelemetry, HybridTacticalBrain, StagePlaybookStore
from .poe2_fights import FightMemory
from .poe2_loadout import Loadout, panel_open
from .poe2_ocr import HudReader
from .poe2_recovery import Recovery
from .poe2_route import RouteMemory


@dataclass(frozen=True)
class CampaignOptions:
    """Scope all new behavior to the click profile. Chỉ áp dụng cho hồ sơ đi bằng chuột."""
    enabled: bool = True
    priority: Optional[str] = None
    equip: bool = False
    upgrade: Optional[str] = None
    sync: Optional[bool] = None
    reopen: bool = False


class Campaign:
    """Session state, independent from Quartz. Cùng một luồng quyết định khi chơi và phát lại."""

    def __init__(self, store: StagePlaybookStore, config: CampaignOptions, persist: bool,
                 cache: Optional[Path] = None):
        """Keep local geometry outside the repository. Không đưa tọa độ bản đồ vào Git."""
        self.reader = HudReader()
        root = cache or Path.home() / "Library" / "Application Support" / "AutoGame" / "poe2_click_to_move"
        self.route = RouteMemory(root, persist, config.priority)
        self.fights = FightMemory(store.playbooks_dir / "episodes", persist)
        self.loadout = Loadout(config.equip, config.upgrade)
        self.recovery = Recovery(os.environ.get("AUTOGAME_POE2_CHARACTER", ""))
        self._next_read = 0.
        self._in_combat = False
        self._next_save: Optional[float] = None
        self._deaths = 0
        self._revive_after = 0.
        self._alive = 0
        self._map_error = False
        self._persist = persist
        self._ticks = 0
        self._last_tick: Optional[float] = None
        self.active_seconds = 0.
        self.inputs = 0
        self.last_input: Optional[float] = None

    def interrupt(self) -> None:
        """Invalidate stale decisions without regranting consumables. Không cấp lại ngân sách khi gián đoạn."""
        self.fights.interrupt()
        self.route.reset()
        self.loadout.reset()
        self.recovery.reset()
        self._next_read = 0.
        self._last_tick = None
        self._in_combat = False

    def _save_map(self) -> None:
        """Failed storage must be visible. Báo lỗi ghi bộ nhớ bản đồ."""
        try:
            self.route.save()
        except (OSError, ValueError):
            self._map_error = True

    def finish(self) -> Dict[str, Any]:
        """Close local OCR and save resolved outcomes only. Chỉ lưu trận có kết quả."""
        self.reader.close()
        self.fights.save()
        if self._ticks:
            self._save_map()
        return dict(map=self.route.summary(), fights=self.fights.summary(), equipment=self.loadout.summary(),
                    recovery=self.recovery.summary(), ocr=self.reader.status, reads=self.reader.reads,
                    ocr_failures=self.reader.failures, map_error=self._map_error, inputs=self.inputs,
                    observed_seconds=round(self.active_seconds, 2), frames=self._ticks)

    def confirmed(self, action: AgentAction, now: float) -> None:
        """Count only dispatched input, never wall-clock idle. Tách lệnh thực hiện khỏi thời gian chờ."""
        if action.action not in ("wait", "pause_human") and not action.safety_hold:
            self.inputs += 1
            self.last_input = now

    def decide(self, brain: HybridTacticalBrain, tel: HudTelemetry, frame: Image.Image, now: float) -> AgentAction:
        """Check takeover in the runner before dispatch. Kiểm tra lại tiêu điểm trước khi phát lệnh."""
        self._ticks += 1
        if self._last_tick is not None and 0 < now - self._last_tick < 5:
            self.active_seconds += now - self._last_tick
        self._last_tick = now
        if self._next_save is None:
            self._next_save = now + 60
        if self._persist and now >= self._next_save:
            self._save_map()
            self._next_save = now + 60

        # Prefer reflexes during incoming damage. Không chờ OCR khi vừa bị đánh.
        urgent = (tel.hp_delta < -2 or tel.debug_meta.get("bramble_flash") is not None
                  or bool(tel.enemies and 0 < tel.hp_pct < 65))
        # Look for short-lived rewards as combat ends. Bắt chữ thưởng khi vừa hết giao tranh.
        fighting = bool(tel.enemies or tel.detected_state == GameState.COMBAT)
        if self._in_combat and not fighting:
            self._next_read = now
        self._in_combat = fighting
        tel.debug_meta["mac_campaign"] = True
        sampled = now >= self._next_read and (not urgent or self.recovery.pending or tel.is_modal_open)
        labels = []
        if sampled:
            labels = self.reader.read(frame)
            self._next_read = now + (.55 if self.loadout.active or self.recovery.pending or self.route.pending
                                     else 4. if tel.enemies else 1.65)
        if brain._contains_captcha_keywords(tel.ocr_text):
            tel.captcha_detected = True
        recovery = self.recovery.decide(tel, frame, labels, now, sampled)
        if recovery is not None:
            if self.recovery.pending:
                self._next_read = min(self._next_read, now + .55)
            self.loadout.reset()
            self.fights.interrupt()
            self.route.reset()
            return recovery
        gear = self.loadout.decide(tel, frame, labels, now)
        if gear is not None:
            if self.loadout.active:
                self._next_read = min(self._next_read, now + .55)
            self.fights.interrupt()
            self.route.reset()
            tel.is_modal_open = True
            return gear
        # Never infer a playfield behind manually opened skill menus.
        # Không đánh quái hay tìm đường bên dưới bảng kỹ năng hoặc túi đồ.
        if panel_open(frame):
            tel.is_modal_open = True
        self.fights.observe(tel, frame, labels, now)
        self.route.observe(tel, frame, labels, now)
        if tel.is_loading or tel.is_modal_open or tel.pause_menu_open or tel.tab_overlay_open or tel.checkpoints_modal_open:
            return AgentAction("wait", state=tel.detected_state.value, reason="overlay or loading")
        if tel.is_dead or tel.detected_state == GameState.DEAD:
            self._alive = 0
            if not tel.is_dead or not tel.debug_meta.get("checkpoint_xy") or now < self._revive_after:
                return AgentAction("wait", reason="verify checkpoint")
            if self._deaths >= 3:
                return AgentAction("pause_human", reason="checkpoint unresponsive", safety_hold=True)
            self._deaths += 1
            self._revive_after = now + 5
        elif tel.hp_pct <= 0:
            return AgentAction("wait", reason="missing life globe")
        else:
            self._alive += 1
            if self._alive >= 3:
                self._deaths = 0
            if (tel.detected_state in (GameState.NAVIGATION, GameState.LOOT, GameState.WAIT_TARGET)
                    and not tel.enemies and tel.hp_delta > -1.2):
                if tel.hp_pct < 65:
                    # Recovery is not a failed navigation attempt. Chờ hồi máu không phải đi sai đường.
                    wait = AgentAction("wait", reason="await safe recovery")
                    if brain.safety_gate.is_paused_review:
                        return brain.safety_gate.validate(wait, tel, frame=frame, is_poe2=True)
                    if not tel.debug_meta.get("bramble_flash") and not brain.life_flask_ready(tel, now):
                        return wait
                    # Permit survival actions only. Không để nhánh cũ tự bấm cửa lúc máu thấp.
                    emergency = brain.decide(tel, frame=frame, now_s=now)
                    if emergency.safety_hold or emergency.action == "pause_human" or emergency.key in ("1", "space"):
                        return emergency
                    return wait
                route = self.route.decide(tel, frame, labels, now)
                if route is not None:
                    return route
        action = brain.decide(tel, frame=frame, now_s=now)
        return self.fights.adjust(tel, action, now)
