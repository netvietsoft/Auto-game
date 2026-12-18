"""PoE 2 Mac observation and decision loop. Phối hợp quan sát, an toàn và học sau trận."""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

from PIL import Image

from .core_loader import AgentAction, GameState, HudTelemetry, HybridTacticalBrain, StagePlaybookStore
from .poe2_accounting import InventorySurvey, Ledger
from .poe2_fights import FightMemory
from .poe2_journal import Journal, TOWN
from .poe2_progress import DASHBOARD, publish_local
from .poe2_well import TownWell, verified_town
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
    auto_well: bool = True
    inventory_scan: bool = True
    dashboard: bool = True
    dashboard_dir: Optional[Path] = None


class Campaign:
    """Session state, independent from Quartz. Cùng một luồng quyết định khi chơi và phát lại."""

    def __init__(self, store: StagePlaybookStore, config: CampaignOptions, persist: bool,
                 cache: Optional[Path] = None):
        """Keep local geometry outside the repository. Không đưa tọa độ bản đồ vào Git."""
        self.reader = HudReader()
        root = cache or Path.home() / "Library" / "Application Support" / "AutoGame" / "poe2_click_to_move"
        self.route = RouteMemory(root, persist, config.priority)
        self.fights = FightMemory(store.playbooks_dir / "episodes", persist, cache=root)
        self.config = config
        self.well = TownWell()
        self.ledger = Ledger()
        self.survey = InventorySurvey()
        self.started = datetime.now()
        self.dashboard_error: Optional[str] = None
        self.control_status = "starting"
        self.pause_reason: Optional[str] = None
        self._dashboard: Optional[Path] = None
        self._next_refresh = 0.
        self.journal: Optional[Journal] = None
        # Replays never read live client logs or write a live dashboard.
        # Không đọc nhật ký cá nhân hoặc ghi bảng thống kê khi phát lại.
        if persist and cache is None:
            self.journal = Journal(self.started, character=os.environ.get("AUTOGAME_POE2_CHARACTER", ""))
            self.journal.poll(0)
            if config.dashboard:
                self._dashboard = config.dashboard_dir or DASHBOARD
        self._loading = False
        self.hud_deaths = 0
        self._already_dead = False
        self.combat_frames = 0
        self.control_seconds = 0.
        self._last_input_tick: Optional[float] = None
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
        self.expirations = 0
        self.inputs = 0
        self.last_input: Optional[float] = None

    def interrupt(self) -> None:
        """Invalidate stale decisions without regranting consumables. Không cấp lại ngân sách khi gián đoạn."""
        if self.journal:
            self.journal.suspend_steering()
        self.fights.interrupt()
        self.route.reset()
        self.well.reset()
        self.ledger.interrupt()
        self.survey.reset()
        self.loadout.reset()
        self._last_input_tick = None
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

    def stats(self) -> Dict[str, Any]:
        """Return sanitized cumulative metrics only. Chỉ xuất số liệu và mã đã kiểm tra."""
        return dict(control_status=self.control_status, pause_reason=self.pause_reason, map=self.route.summary(), fights=self.fights.summary(), equipment=self.loadout.summary(),
                    recovery=self.recovery.summary(), ocr=self.reader.status, reads=self.reader.reads,
                    ocr_failures=self.reader.failures, map_error=self._map_error, inputs=self.inputs,
                    well=self.well.summary(), ledger=self.ledger.summary(), bag_surveys=self.survey.completed,
                    bag_issue=self.survey.issue, combat_frames=self.combat_frames, hud_deaths=self.hud_deaths,
                    journal=self.journal.summary() if self.journal else {}, dashboard_error=self.dashboard_error,
                    period=self.started.strftime("%d/%m/%Y %H:%M:%S"), control_seconds=round(self.control_seconds, 2),
                    expired_frames=self.expirations, observed_seconds=round(self.active_seconds, 2), frames=self._ticks)

    def refresh(self, now: float, final: bool = False) -> None:
        """Update after dispatch, outside the input deadline. Ghi sau khi phát lệnh để tránh trễ."""
        if self.journal:
            self.journal.poll(now, force=final)
        if self._dashboard and (final or now >= self._next_refresh):
            self._next_refresh = now + 5
            try:
                report = self.stats()
                publish_local(self._dashboard, report, live=not final)
                # Preserve each populated run, including partial counters. Giữ bản cuối mỗi phiên có quan sát.
                if final and self._ticks:
                    archive = self._dashboard / "sessions" / self.started.strftime("%Y%m%d-%H%M%S-%f")
                    publish_local(archive, report)
            except (OSError, ValueError) as exc:
                self.dashboard_error = type(exc).__name__

    def finish(self) -> Dict[str, Any]:
        """Close local readers and publish final metrics. Đóng bộ đọc và ghi báo cáo cuối."""
        self.reader.close()
        self.ledger.reader.close()
        self.fights.save()
        if self._ticks:
            self._save_map()
        self.refresh(self._last_tick or 0., final=True)
        return self.stats()

    def expired(self, action: AgentAction) -> None:
        """Drop stale targets without orphaning a bag or extending deadlines.
        Xóa đích quá hạn, giữ thời hạn kiểm tra và quyền đóng túi do máy tự mở.
        """
        self.expirations += 1
        self._next_read = 0.
        if self.well.pending is action:
            self.well.pending = self.well.candidate = None
            return
        if self.survey.pending is action:
            self.survey.expired()
            return
        if action.decision_source == "poe2_route":
            self.route.reset()
            return
        self.interrupt()

    def confirmed(self, action: AgentAction, now: float, simulated: bool = False) -> None:
        """No real combat evidence from replay. Chỉ học lệnh đã gửi trong game thật."""
        if action.action in ("wait", "pause_human") or action.safety_hold:
            return
        self.well.confirmed(action, now)
        self.survey.confirmed(action, now)
        if simulated:
            return
        self.route.confirmed(action, now)
        self.fights.confirmed(action, now)
        self.inputs += 1
        self.last_input = now
        self._last_input_tick = now

    def decide(self, brain: HybridTacticalBrain, tel: HudTelemetry, frame: Image.Image, now: float) -> AgentAction:
        """Check takeover in the runner before dispatch. Kiểm tra lại tiêu điểm trước khi phát lệnh."""
        self._ticks += 1
        # A latched pause blocks every UI and navigation path. Dừng tất cả luồng khi đã yêu cầu kiểm tra.
        if brain.safety_gate.is_paused_review or self.route.gate.is_paused_review:
            self.interrupt()
            return AgentAction("pause_human", safety_hold=True, reason="safety review required")
        if self._last_tick is not None and 0 < now - self._last_tick < 5:
            self.active_seconds += now - self._last_tick
            # Exclude idle waits and manual takeover. Không cộng chờ lâu hay thời gian nhường phím.
            if self._last_input_tick is not None and not tel.pause_menu_open and not tel.captcha_detected:
                self.control_seconds += max(0., min(now, self._last_input_tick + 12)
                                            - max(self._last_tick, self._last_input_tick))
        loading = tel.is_loading or tel.detected_state == GameState.LOADING
        if self.journal:
            if loading and not self._loading:
                self.journal.suspend_steering()
            self.journal.poll(now)
            if (self.journal.zone and tel.zone_confidence < .8 and not loading
                    and self.journal.status == "ready"):
                tel.zone_name = self.journal.zone
                tel.zone_confidence = .95
        self._loading = loading
        # A town portal can resemble an enemy. Xác minh trại trước khi đếm mẫu giao tranh.
        zone = tel.zone_name if tel.zone_confidence >= .9 and not loading else ""
        if not (loading or tel.ready_skills or tel.enemies) and (
                zone == TOWN or self.well.phase == "survey" or verified_town(frame, [])):
            zone = TOWN
            tel.debug_meta["town_confirmed"] = True
            if tel.detected_state == GameState.COMBAT:
                tel.detected_state = GameState.WAIT_TARGET
        self.combat_frames += int(tel.detected_state == GameState.COMBAT)
        if tel.is_dead and not self._already_dead:
            self.hud_deaths += 1
            self._already_dead = True
        elif not tel.is_loading and tel.hp_pct > 8 and not tel.is_dead:
            self._already_dead = False
        self._last_tick = now
        if self._next_save is None:
            self._next_save = now + 60
        if self._persist and now >= self._next_save:
            self._save_map()
            self.fights.save()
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
            compact = ((self.well.active or self.survey.active or zone == TOWN)
                       and not (self.recovery.pending or self.loadout.active or tel.enemies))
            labels = self.reader.read(frame, compact=compact)
            self._next_read = now + (.55 if self.well.active or self.survey.active or self.loadout.active
                                     or self.recovery.pending or self.route.pending
                                     else 4. if tel.enemies else 1.65)
        if brain._contains_captcha_keywords(tel.ocr_text):
            tel.captcha_detected = True
        recovery = self.recovery.decide(tel, frame, labels, now, sampled)
        if recovery is not None:
            if self.recovery.pending and self.journal:
                self.journal.suspend_steering()
            if self.recovery.pending:
                self._next_read = min(self._next_read, now + .55)
            self.loadout.reset()
            self.survey.reset()
            self.ledger.interrupt()
            self.well.reset()
            self.fights.interrupt()
            self.route.reset()
            return recovery
        self.ledger.observe(tel, frame, labels, sampled, now, self.survey.phase == "xp")
        if self.ledger.receipt_pending:
            self._next_read = min(self._next_read, now + .5)
        # A bag animation may look like an incoming hit. Wait without input for a clean frame.
        # Hiệu ứng đóng mở túi có thể giống đòn đánh. Chỉ đứng chờ, không bỏ qua nguy hiểm thật.
        if (self.survey.phase in ("bag", "closing") and tel.incoming_threat
                and 0 <= now - self.survey.since < 1.25 and tel.hp_pct >= 65 and tel.hp_delta >= -1
                and not (tel.is_dead or loading or tel.enemies or tel.ready_skills or tel.captcha_detected
                         or tel.pause_menu_open or tel.tab_overlay_open or tel.checkpoints_modal_open
                         or tel.debug_meta.get("fire_warning") or tel.debug_meta.get("bramble_flash") is not None)):
            self._next_read = min(self._next_read, now + .35)
            return AgentAction("wait", decision_source="poe2_survey", reason="verify panel transition")
        # Only one UI flow may own this frame. Mỗi khung chỉ có một luồng điều khiển.
        if self.config.auto_well and not self.loadout.active and (self.well.active or not self.survey.active):
            refill = self.well.decide(tel, frame, labels, now, sampled, zone=zone,
                                      survey=self.config.inventory_scan and now >= self.survey.cooldown)
            if refill is not None:
                self._next_read = min(self._next_read, now + .55)
                self.fights.interrupt()
                self.route.reset()
                if refill.safety_hold:
                    self.survey.reset()
                    return refill
                if self.well.phase != "survey":
                    return refill
                # The well has already confirmed camp and refill. Giếng đã xác minh trại và hồi đầy.
                zone = TOWN
                if not sampled and not self.survey.active:
                    return refill
        if self.config.inventory_scan and not self.loadout.active and (
                not self.well.active or self.well.phase == "survey"):
            completed = self.survey.completed
            if self.survey.active and sampled:
                self.loadout.decide(tel, frame, labels, now, read_only=True)
            # After opening the panel the town markers are obscured. Giữ bằng chứng trại khi bảng che mốc.
            if not zone and self.survey.active and not loading:
                zone = TOWN
            inspection = self.survey.decide(tel, frame, labels, now, sampled, zone)
            if self.well.phase == "survey":
                if self.survey.completed > completed:
                    return self.well.resume(now, success=True)
                if inspection is not None and inspection.safety_hold:
                    return self.well.resume(now, success=False)
                if inspection is None or (not self.survey.active and now < self.survey.cooldown):
                    return self.well.resume(now, success=False)
            if inspection is not None:
                self._next_read = min(self._next_read, now + .55)
                self.fights.interrupt()
                self.route.reset()
                return inspection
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
        # Never carry a mob name across a missing frame. Kiểm tra lại đúng tên khi theo dõi chiêu né.
        fight_labels = labels
        if (tel.enemies and not (sampled or loading or tel.is_dead or tel.is_modal_open or tel.pause_menu_open
                                or tel.tab_overlay_open or tel.checkpoints_modal_open)):
            fight_labels = self.reader.target(frame)
        self.fights.observe(tel, frame, fight_labels, now)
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
        elif zone == TOWN:
            return AgentAction("wait", reason="no verified town action")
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
