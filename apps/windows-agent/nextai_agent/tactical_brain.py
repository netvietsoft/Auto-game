"""
Hybrid 2-Tier Tactical Brain (Tier-1 Fast Reflex Policy + Tier-2 Backend Vision Gateway Client).
Bộ não Chiến thuật Lai 2 Tầng (Phản xạ nhanh Tầng 1 + Cổng Vision-LLM Tầng 2 trên Backend).

Combines:
- Sub-15ms Tier-1 Reflex FSM for urgent survival (Q potion, Space evade), combat targeting
  (L basic generator / R core spender / 1-4 skills), minimap heading, loot pickup & anti-stuck.
- Rate-limited / Event-driven Tier-2 Cloud VLM calls to Backend `POST /api/v1/agent/decide`
  for complex modals (Blacksmith/Inventory), stuck recovery, or tactical transitions.
- Strict CAPTCHA/verification hard safety stop (`pause_human`) & MissionGuard limits.
"""

from __future__ import annotations

import base64
import io
import json
import math
import time
from dataclasses import replace
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.error import URLError
from urllib.request import Request, urlopen

from PIL import Image

from .knowledge_distiller import StagePlaybookStore
from .models import AgentAction, GameProfile, GameState, HudTelemetry
from .navigation_engine import FinalActionSafetyGate, project_heading_to_playfield
from .perception import Tier1VisionPerception
from .student_policy import DistilledStudentPolicy


class MissionGuard:
    """Enforces session duration and consecutive error caps (mirrors Android MissionEngine.kt).
    Kiểm soát giới hạn thời lượng phiên chạy và số lỗi liên tiếp tối đa để tránh chạy vô hạn.
    """

    def __init__(self, max_duration_minutes: float = 240.0, max_consecutive_errors: int = 20):
        self.max_duration_s = max(10.0, float(max_duration_minutes) * 60.0)
        self.max_consecutive_errors = max(1, int(max_consecutive_errors))
        self.started_at = time.monotonic()
        self.consecutive_errors = 0
        self.total_errors = 0
        self.actions_completed = 0
        self.halted_reason: Optional[str] = None

    def record_success(self) -> None:
        self.consecutive_errors = 0
        self.actions_completed += 1

    def record_error(self, reason: str) -> None:
        self.consecutive_errors += 1
        self.total_errors += 1
        if self.consecutive_errors >= self.max_consecutive_errors:
            self.halted_reason = f"Max consecutive errors reached ({self.consecutive_errors}): {reason}"

    def can_continue(self) -> bool:
        if self.halted_reason:
            return False
        if (time.monotonic() - self.started_at) >= self.max_duration_s:
            self.halted_reason = "Max mission duration reached"
            return False
        return True


class HybridTacticalBrain:
    """Coordinates Tier-1 Reflex decisions with Tier-2 Backend Vision Gateway (`POST /api/v1/agent/decide`).
    Điều phối quyết định giữa Phản xạ Tầng 1 và Cổng Vision Tầng 2 (`POST /api/v1/agent/decide`).
    """

    def __init__(
        self,
        profile: GameProfile,
        backend_url: Optional[str] = "http://127.0.0.1:6000/api/v1",
        enable_backend_vlm: bool = True,
        backend_mode: str = "auto",  # "auto" | "offline_tactical"
        provider: Optional[str] = None,
        timeout_s: float = 4.0,
        student_policy: Optional[DistilledStudentPolicy] = None,
        student_min_confidence: float = 0.78,
        playbook_store: Optional[StagePlaybookStore] = None,
        diagnostic_dir: Optional[Path] = None,
        max_wait_frames: int = 12,
    ):
        self.profile = profile
        self.backend_url = backend_url.rstrip("/") if backend_url else None
        self.enable_backend_vlm = bool(enable_backend_vlm and self.backend_url)
        self.backend_mode = backend_mode
        self.provider = provider
        self.timeout_s = float(timeout_s)
        self.student_policy = student_policy
        self.student_min_confidence = float(student_min_confidence)
        self.playbook_store = playbook_store or StagePlaybookStore()
        # P0 Unified Final Safety Gate validating EVERY proposal from FSM, Student & Backend (TASK-055)
        # Cổng kiểm duyệt cuối chung cho mọi đề xuất từ FSM, Student và Backend
        self.safety_gate = FinalActionSafetyGate(
            strict_evidence_mode=True,
            consistency_frames_required=2,
            max_wait_frames=max_wait_frames,
            jitter_px=6.0,
            diagnostic_dir=diagnostic_dir,
        )

        # No cooldown before the first reflex. Phản xạ đầu tiên chưa có thời gian hồi.
        self._last_potion_ts = -math.inf
        self._last_mana_flask_ts = -math.inf
        self._last_evade_ts = -math.inf
        self._last_skill_ts = 0.0
        self._last_kite_ts = 0.0
        self._last_vlm_ts = 0.0
        self._last_state: Optional[GameState] = None
        self._recent_actions: List[Dict[str, Any]] = []
        self._autoclick_idx = 0
        self._skill_cursor = 0
        self._web_phase = "FEED_SCROLL"  # FEED_SCROLL | FEED_PICK | ARTICLE_WAIT | READ_ARTICLE | BACK_WAIT
        self._web_scrolls_in_article = 0
        self._web_articles_read = 0
        self._web_clicked_spots: List[tuple[int, int]] = []
        self.backend_calls = 0
        self.backend_successes = 0
        self.student_hits = 0
        self.dagger_escalations = 0

        # Load a snapshot before any decision. Nạp một lần trước khi quyết định, kể cả ngoại tuyến.
        self._session_book: Optional[Dict[str, Any]] = None
        self._mac_attack_slots: Optional[set[str]] = None
        self._guard_hp = 0.0
        self._warrior_next: Dict[str, float] = {}
        self._warrior_busy_until = 0.0
        self.load_session_lessons()

    def load_session_lessons(self, *, mac_live: bool = False) -> None:
        """Read verified, bounded constraints only. Chỉ dùng ràng buộc đã kiểm chứng và có giới hạn."""
        if self.profile.genre != "POE2_ARPG":
            return
        self._session_book = self.playbook_store.session_playbook(self.profile.profile_id)
        self._guard_hp = 0.0
        self._mac_attack_slots = None
        self._warrior_next.clear()
        self._warrior_busy_until = 0.0
        for rule in self._session_book["verified_rules"]:
            guard = rule.get("combat_guard", {})
            threshold = guard.get("life_flask_below_pct")
            if mac_live and isinstance(threshold, (float, int)) and 0 < threshold <= 65:
                self._guard_hp = max(self._guard_hp, threshold)
        if mac_live:
            for lesson in self._session_book["errors_to_avoid"]:
                if "mac_attack_slots" in lesson:
                    self._mac_attack_slots = set(lesson["mac_attack_slots"]).intersection(self.profile.skill_slots)

    def stage_context(self, state: GameState) -> Dict[str, List[str]]:
        """Use the same offline and online notes. Dùng chung bài học ngoại tuyến và trực tuyến."""
        return self.playbook_store.retrieve_stage_context(
            self.profile.profile_id, state.value, snapshot=self._session_book
        )

    def _life_flask_empty(self, telemetry: HudTelemetry) -> bool:
        """Use one charge threshold for both controllers. Dùng chung ngưỡng cạn bình máu."""
        return self.profile.genre == "POE2_ARPG" and telemetry.life_flask_pct < 12.0

    def life_flask_ready(self, telemetry: HudTelemetry, now: float) -> bool:
        """Check charges and cooldown without spending a use. Xem lượng bình và hồi chiêu, không phát lệnh."""
        return (not self._life_flask_empty(telemetry)
                and now - self._last_potion_ts >= self.profile.thresholds.get("potion_cooldown_s", 2.5))

    def decide(
        self,
        telemetry: HudTelemetry,
        frame: Optional[Image.Image] = None,
        now_s: Optional[float] = None,
    ) -> AgentAction:
        """Select the optimal mouse/keyboard action for the current frame.
        Chọn hành động chuột/phím tối ưu cho khung hình hiện tại.
        """
        now = time.monotonic() if now_s is None else float(now_s)
        w, h = telemetry.screen_width, telemetry.screen_height
        cx, cy = w // 2, h // 2

        # 0. Strict Compliance Safety Hold — NEVER bypass CAPTCHA or verification
        # Cổng an toàn tuyệt đối — dừng nhường con người ngay khi phát hiện CAPTCHA / xác minh
        if telemetry.captcha_detected or self._contains_captcha_keywords(telemetry.ocr_text):
            return self._remember(
                AgentAction(
                    action="pause_human",
                    state=GameState.CAPTCHA_HOLD.value,
                    reason="CAPTCHA / human verification detected — yielding immediately to Human Control",
                    confidence=1.0,
                    decision_source="safety_guard",
                    safety_hold=True,
                )
            )

        # Web News Reader Mode (Desktop Browser Vision + Bezier Click + Smooth Scroll + Alt+Left Back)
        # Chế độ AI Đọc Báo Tự Động (Thị giác thuần ảnh + Chuột Bézier + Cuộn trang mượt + Quay lại Alt+Left)
        if self.profile.genre == "WEB_NEWS_READER":
            return self._remember(self._web_news_reader_decision(telemetry))

        # Classic Auto-Click Compatibility Mode / Chế độ Auto-Click tương thích ngược
        if self.profile.genre == "UTILITY_AUTOCLICK" and self.profile.autoclick_points:
            pt = self.profile.autoclick_points[self._autoclick_idx % len(self.profile.autoclick_points)]
            self._autoclick_idx += 1
            ax = max(0, min(w - 1, int(round(float(pt.get("x_norm", 0.5)) * w))))
            ay = max(0, min(h - 1, int(round(float(pt.get("y_norm", 0.5)) * h))))
            return self._remember(
                AgentAction(
                    action="move_click",
                    state="AUTOCLICK",
                    x=ax,
                    y=ay,
                    button=str(pt.get("button", "left")),
                    hold_ms=int(pt.get("hold_ms", 45)),
                    reason=f"Classic Auto-Click target '{pt.get('label', 'point')}' at ({ax},{ay})",
                    confidence=1.0,
                    decision_source="autoclick",
                )
            )

        # Loading and pauses supersede any stale action. Màn tải và tạm dừng chặn lệnh cũ.
        if self.profile.genre == "POE2_ARPG":
            if telemetry.is_loading or telemetry.detected_state == GameState.LOADING or telemetry.pause_menu_open or telemetry.checkpoints_modal_open or telemetry.is_modal_open:
                return self._finalize(AgentAction(action="wait", state=telemetry.detected_state.value,
                                                  reason="PoE2 transition or pause"), telemetry, frame)
            if self._mac_attack_slots is not None:
                telemetry = replace(telemetry, ready_skills=[
                    key for key in telemetry.ready_skills if key in self._mac_attack_slots
                ])

        # 0b. Death Screen Recovery (Path of Exile 2 'YOU HAVE DIED' -> Click 'RESURRECT AT CHECKPOINT')
        # Tự động hồi sinh tại Checkpoint khi nhân vật tử vong trong Path of Exile 2
        if telemetry.is_dead or telemetry.detected_state == GameState.DEAD:
            rx, ry = int(w * 0.515), int(h * 0.745)
            if telemetry.debug_meta.get("checkpoint_xy"):
                rx, ry = telemetry.debug_meta["checkpoint_xy"]
            return self._remember(
                AgentAction(
                    action="move_click",
                    state=GameState.DEAD.value,
                    x=rx,
                    y=ry,
                    button="left",
                    hold_ms=95,
                    reason=f"PoE2 Death screen detected — clicking RESURRECT AT CHECKPOINT at ({rx},{ry})",
                    confidence=0.98,
                    decision_source="tier1_reflex",
                )
            )

        # 1. Tier-1 Urgent Survival Reflexes (NEVER wait on network latency when HP is critical!)
        # Phản xạ sinh tồn Tầng 1 (không bao giờ chờ mạng khi máu nguy hiểm!)
        th = self.profile.thresholds
        hp_evade = th.get("hp_evade_pct", 35.0)
        hp_potion = max(self._guard_hp, th.get("hp_potion_pct", 55.0))
        # Match the campaign's travel threshold. Hồi phục trước khi tiếp tục tìm đường.
        if telemetry.debug_meta.get("mac_campaign") and not telemetry.enemies and telemetry.hp_pct < 65:
            hp_potion = max(hp_potion, 65.)
        if (self._mac_attack_slots is not None and telemetry.debug_meta.get("fire_warning")
                and telemetry.hp_delta <= -4 and not telemetry.tab_overlay_open):
            hp_potion = max(hp_potion, 82.0)
        evade_cd = th.get("evade_cooldown_s", 3.5)
        is_wasd = self.profile.hotkeys.get("movement_mode", "click") == "wasd"
        flask_empty = self._life_flask_empty(telemetry)
        # When Life Flask '1' is empty in PoE 2, lower evade threshold so the character finishes mobs to refill charges
        effective_hp_evade = min(hp_evade, 24.0) if (flask_empty and telemetry.enemies and self._mac_attack_slots is None) else hp_evade

        if not telemetry.is_loading and not telemetry.is_modal_open:
            critical = telemetry.hp_pct <= effective_hp_evade
            evade_ready = now - self._last_evade_ts >= evade_cd
            # A bare Space follows the previous cursor, often still pointing at the attacker.
            # Space đơn lẻ có thể lăn thẳng vào quái vì con trỏ vẫn ở chỗ vừa đánh.
            pending_roll = None
            if (critical and telemetry.debug_meta.get("mac_campaign") and not is_wasd
                    and self.profile.profile_id == "poe2_click_to_move"):
                if telemetry.tab_overlay_open or (telemetry.frame_age_ms or 0) > 450 or telemetry.hp_pct <= 0:
                    return self._finalize(AgentAction("wait", state=GameState.COMBAT.value,
                                                      reason="Verify current threat before rolling"), telemetry, frame)
                if evade_ready:
                    pending_roll = self._warrior_combat(telemetry, now, critical_roll=True)
                    if pending_roll.action == "aim_and_key":
                        return self._finalize(pending_roll, telemetry, frame)
            elif critical and evade_ready:
                self._last_evade_ts = now
                evade_key = self.profile.hotkeys.get("evade", "space")
                if is_wasd and telemetry.enemies:
                    # PoE 2 tactical rule: Dodge Roll physically AWAY/perpendicular from enemy/boss AoE!
                    e0 = telemetry.enemies[0]
                    away_keys = self._vector_to_wasd(cx - e0.x, cy - e0.y)
                    combo = (away_keys[:2] + [evade_key]) if away_keys else [evade_key]
                    return self._remember(
                        AgentAction(
                            action="key_combo",
                            state=GameState.COMBAT.value,
                            x=e0.x,
                            y=e0.y,
                            combo_keys=combo,
                            hold_ms=95,
                            reason=f"PoE2 Reflex: Critical HP ({telemetry.hp_pct:.1f}%) — Dodge Roll {'+'.join(combo)} out of AoE",
                            confidence=0.97,
                            decision_source="tier1_reflex",
                        )
                    )
                return self._remember(
                    AgentAction(
                        action="key_tap",
                        state=GameState.COMBAT.value,
                        x=cx,
                        y=cy,
                        key=evade_key,
                        hold_ms=70,
                        reason=f"Tier-1 Reflex: Critical HP ({telemetry.hp_pct:.1f}%) — Evade",
                        confidence=0.97,
                        decision_source="tier1_reflex",
                    )
                )
            if telemetry.hp_pct <= hp_potion and self.life_flask_ready(telemetry, now):
                self._last_potion_ts = now
                pot_key = self.profile.hotkeys.get("potion", "q")
                return self._remember(
                    AgentAction(
                        action="key_tap",
                        state=GameState.COMBAT.value,
                        x=cx,
                        y=cy,
                        key=pot_key,
                        hold_ms=60,
                        reason=f"Tier-1 Reflex: Low HP ({telemetry.hp_pct:.1f}%) — Life Flask/Potion ({pot_key.upper()})",
                        confidence=0.96,
                        decision_source="tier1_reflex",
                    )
                )
            # No clear bearing: allow a life flask, otherwise hold. Thiếu hướng né thì hồi máu nếu còn bình.
            if pending_roll is not None:
                return self._finalize(pending_roll, telemetry, frame)
            # PoE 2 Dual-Flask Sustain: Mana Flask ('2') when blue Mana globe runs low
            mana_key = self.profile.hotkeys.get("mana_flask")
            mana_thresh = th.get("mana_flask_pct", 25.0)
            mana_cd = th.get("mana_flask_cooldown_s", 2.8)
            # Hovering a skill in town can obscure the orb. Tooltip che cầu mana khi xem chiêu.
            mana_needed = self._mac_attack_slots is None or telemetry.detected_state == GameState.COMBAT
            if mana_key and mana_needed and telemetry.resource_pct <= mana_thresh and (now - self._last_mana_flask_ts) >= mana_cd:
                self._last_mana_flask_ts = now
                return self._remember(
                    AgentAction(
                        action="key_tap",
                        state=GameState.COMBAT.value,
                        x=cx,
                        y=cy,
                        key=mana_key,
                        hold_ms=60,
                        reason=f"PoE2 Reflex: Low Mana ({telemetry.resource_pct:.1f}%) — Mana Flask ({mana_key})",
                        confidence=0.95,
                        decision_source="tier1_reflex",
                    )
                )

        if self._mac_attack_slots is not None and (
            telemetry.enemies or telemetry.detected_state == GameState.COMBAT or telemetry.hp_delta <= -1.2
        ):
            if telemetry.tab_overlay_open:
                return self._finalize(AgentAction(action="wait", state=GameState.COMBAT.value,
                                                  reason="Map obscures targets"), telemetry, frame)
            return self._finalize(self._warrior_combat(telemetry, now), telemetry, frame)

        # 1b. Real-Time Under-Attack Reflex for Small Ground-Hugging Monsters / Hidden-Bar Attackers (TASK-054)
        # Phản xạ tức thì khi bị mất máu liên tục mà chưa thấy thanh máu quái (quái nhỏ sát mặt đất / đòn đánh bất ngờ):
        # Xả ngay kỹ năng AoE (như Rolling Slam Q) hoặc Mace Strike thẳng về hướng lực đánh tới (`incoming_threat`)!
        if (
            self.profile.genre == "POE2_ARPG"
            and not telemetry.is_loading
            and not telemetry.is_modal_open
            and not telemetry.enemies
            and telemetry.hp_delta <= -1.2
        ):
            if telemetry.incoming_threat is not None:
                ax, ay, energy = telemetry.incoming_threat
            else:
                ax, ay, energy = int(w * 0.56), int(h * 0.50), 0.0
            if telemetry.ready_skills and (now - self._last_skill_ts) >= 1.0:
                self._last_skill_ts = now
                chosen = telemetry.ready_skills[self._skill_cursor % len(telemetry.ready_skills)]
                self._skill_cursor += 1
                return self._remember(
                    AgentAction(
                        action="aim_and_key",
                        state=GameState.COMBAT.value,
                        x=ax,
                        y=ay,
                        key=chosen,
                        hold_ms=60,
                        reason=f"Hyper-Reflex AoE '{chosen}' toward incoming threat ({ax},{ay}) [hp_delta={telemetry.hp_delta:+.1f}%, E={energy}]",
                        confidence=0.95,
                        decision_source="tier1_reflex",
                    )
                )
            return self._remember(
                AgentAction(
                    action="hold_attack",
                    state=GameState.COMBAT.value,
                    x=ax,
                    y=ay,
                    button="left",
                    hold_ms=110,
                    reason=f"Hyper-Reflex counter-cleave toward incoming threat ({ax},{ay}) [hp_delta={telemetry.hp_delta:+.1f}%]",
                    confidence=0.93,
                    decision_source="tier1_reflex",
                )
            )

        # 2. Distilled Local Student Policy (<0.5ms CPU) with DAgger uncertainty escalation
        # Mô hình Student đã chưng cất (<0.5ms trên CPU); mọi đề xuất ĐỀU đi qua cổng kiểm duyệt P0 trước khi trả về
        student_uncertain = False
        if (
            self.student_policy is not None
            and self.student_policy.is_trained
            and not telemetry.is_loading
        ):
            pred_cls, pred_conf, _ = self.student_policy.predict(telemetry)
            if pred_conf >= self.student_min_confidence:
                grounded = self.student_policy.ground_action(
                    pred_cls, pred_conf, telemetry, self.profile, skill_cursor=self._skill_cursor
                )
                if grounded is not None:
                    if pred_cls == "combat_skill":
                        self._skill_cursor += 1
                    self.student_hits += 1
                    self._last_state = telemetry.detected_state
                    return self._finalize(grounded, telemetry, frame)
            student_uncertain = True
            self.dagger_escalations += 1

        # 3. Tier-2 Tactical Backend VLM Consultation (DAgger escalation, modal/stuck, state shift, or interval)
        # Hỏi Bộ não Chiến thuật Tầng 2 khi Student phân vân, đổi trạng thái, mở bảng thành, bị kẹt, hoặc đủ chu kỳ
        vlm_interval = th.get("vlm_interval_s", 2.0)
        state_changed = self._last_state is not None and telemetry.detected_state != self._last_state
        should_query_tier2 = (
            self.enable_backend_vlm
            and not telemetry.is_loading
            and (
                student_uncertain
                or telemetry.is_modal_open
                or telemetry.is_stuck
                or state_changed
                or (now - self._last_vlm_ts) >= vlm_interval
            )
        )
        self._last_state = telemetry.detected_state

        if should_query_tier2:
            self._last_vlm_ts = now
            remote_action = self._query_backend_decide(telemetry, frame)
            if remote_action is not None:
                return self._finalize(remote_action, telemetry, frame)

        # 4. Tier-1 Fast Reflex Policy FSM (offline / between VLM ticks) — routed through P0 FinalActionSafetyGate!
        # Máy trạng thái phản xạ nhanh Tầng 1 — mọi đề xuất đều qua cổng kiểm duyệt cuối P0
        return self._finalize(self._tier1_fsm_decision(telemetry, now), telemetry, frame)

    def _finalize(
        self,
        action: AgentAction,
        telemetry: HudTelemetry,
        frame: Optional[Image.Image] = None,
    ) -> AgentAction:
        """Pass ANY proposed action (FSM / Student / Backend) through the unified P0 Safety Gate before returning.
        Đưa mọi đề xuất hành động qua cổng kiểm duyệt cuối P0 trước khi trả về thực thi.
        """
        # Reject shield/unknown slot proposals too. Không cho Student hoặc VLM chọn khiên làm đòn đánh.
        if self._mac_attack_slots is not None and action.state == GameState.COMBAT.value:
            if (action.action == "hold_attack" and action.button == "right") or (
                action.action in ("aim_and_key", "key_tap", "hold_attack")
                and action.key in self.profile.skill_slots and action.key not in telemetry.ready_skills
            ):
                action = AgentAction(action="wait", state=action.state, reason="Unverified attack binding")
        validated = self.safety_gate.validate(
            action,
            telemetry,
            frame=frame,
            point_checker=Tier1VisionPerception.is_playfield_point_walkable,
            is_poe2=(self.profile.genre == "POE2_ARPG"),
        )
        return self._remember(validated)

    def _web_news_reader_decision(self, telemetry: HudTelemetry) -> AgentAction:
        """Vision-guided human-paced news reading FSM (browse feed -> click article -> scroll read -> Alt+Left back).
        Máy trạng thái đọc báo tự nhiên theo thị giác (lướt trang chủ -> chọn bài -> cuộn đọc -> Alt+Left quay lại).
        """
        w, h = telemetry.screen_width, telemetry.screen_height
        read_x = int(w * 0.42)
        read_y = int(h * 0.50)

        if telemetry.is_loading:
            return AgentAction(
                action="wait",
                state=GameState.LOADING.value,
                x=read_x,
                y=read_y,
                hold_ms=450,
                reason="Page loading — waiting for news layout to render",
                confidence=0.92,
                decision_source="tier1_reflex",
            )

        if self._web_phase == "FEED_SCROLL":
            self._web_phase = "FEED_PICK"
            clicks = -3 if self._web_articles_read == 0 else -5
            return AgentAction(
                action="scroll",
                state=GameState.WEB_FEED.value,
                x=read_x,
                y=read_y,
                scroll_delta=clicks,
                hold_ms=140,
                reason=f"Browsing news feed: smooth scroll ({clicks}) to surface next headlines",
                confidence=0.90,
                decision_source="tier1_reflex",
            )

        if self._web_phase == "FEED_PICK":
            # Choose a visually detected article card not recently clicked
            chosen = None
            for card in telemetry.loot_items:
                if all(math.hypot(card.x - px, card.y - py) >= 95.0 for (px, py) in self._web_clicked_spots[-4:]):
                    chosen = card
                    break
            if chosen is None and telemetry.loot_items:
                chosen = telemetry.loot_items[self._web_articles_read % len(telemetry.loot_items)]

            if chosen is not None:
                self._web_clicked_spots.append((chosen.x, chosen.y))
                self._web_phase = "ARTICLE_WAIT"
                self._web_scrolls_in_article = 0
                return AgentAction(
                    action="move_click",
                    state=GameState.WEB_FEED.value,
                    x=chosen.x,
                    y=chosen.y,
                    button="left",
                    hold_ms=75,
                    reason=f"Opening visually detected article #{self._web_articles_read + 1} at ({chosen.x},{chosen.y})",
                    confidence=chosen.confidence,
                    decision_source="tier1_reflex",
                )

            # No visible article card yet -> scroll further down feed
            return AgentAction(
                action="scroll",
                state=GameState.WEB_FEED.value,
                x=read_x,
                y=read_y,
                scroll_delta=-4,
                hold_ms=140,
                reason="Scanning lower news feed for visible article thumbnails",
                confidence=0.82,
                decision_source="tier1_reflex",
            )

        if self._web_phase == "ARTICLE_WAIT":
            self._web_phase = "READ_ARTICLE"
            return AgentAction(
                action="wait",
                state=GameState.WEB_ARTICLE.value,
                x=read_x,
                y=read_y,
                hold_ms=450,
                reason="Waiting briefly for opened news article to finish rendering",
                confidence=0.90,
                decision_source="tier1_reflex",
            )

        if self._web_phase == "READ_ARTICLE":
            max_scrolls = int(self.profile.thresholds.get("article_scroll_steps", 4.0))
            reached_bottom = self._web_scrolls_in_article >= 1 and telemetry.motion_delta < 1.1
            if reached_bottom or self._web_scrolls_in_article >= max_scrolls:
                self._web_articles_read += 1
                self._web_phase = "BACK_WAIT"
                back_raw = self.profile.hotkeys.get("back_combo", "alt+left")
                back_keys = [k.strip().lower() for k in back_raw.split("+") if k.strip()] or ["alt", "left"]
                back_label = "+".join(k.capitalize() for k in back_keys)
                return AgentAction(
                    action="key_combo",
                    state=GameState.WEB_ARTICLE.value,
                    x=read_x,
                    y=read_y,
                    combo_keys=back_keys,
                    hold_ms=70,
                    reason=f"Finished article #{self._web_articles_read} — pressing {back_label} back to news homepage",
                    confidence=0.94,
                    decision_source="tier1_reflex",
                )

            self._web_scrolls_in_article += 1
            return AgentAction(
                action="scroll",
                state=GameState.WEB_ARTICLE.value,
                x=read_x,
                y=read_y,
                scroll_delta=-4,
                hold_ms=160,
                reason=f"Reading article #{self._web_articles_read + 1}: smooth scroll {self._web_scrolls_in_article}/{max_scrolls}",
                confidence=0.92,
                decision_source="tier1_reflex",
            )

        # BACK_WAIT -> pause 1 cycle so homepage settles before scrolling to next article
        self._web_phase = "FEED_SCROLL"
        return AgentAction(
            action="wait",
            state=GameState.WEB_FEED.value,
            x=read_x,
            y=read_y,
            hold_ms=450,
            reason="Back on news feed — preparing to browse next article",
            confidence=0.88,
            decision_source="tier1_reflex",
        )

    def _warrior_combat(self, tel: HudTelemetry, now: float, *, critical_roll: bool = False) -> AgentAction:
        """Only aim at measured bodies or a recent incoming hit. Chỉ nhắm quái thấy rõ hoặc hướng vừa trúng đòn."""
        state = GameState.COMBAT.value
        w, h = tel.screen_width, tel.screen_height
        # Use bounded policy flags only. Chỉ dùng cờ đã giới hạn, không thực thi nội dung OCR.
        tactics = tel.debug_meta.get("fight_tactics") or {}
        # Roll across the purple volley even during a slam. Cắt ngang đường đạn tím, tránh bấm liên tiếp.
        flash = tel.debug_meta.get("bramble_flash")
        if flash and now - self._last_evade_ts > 1.04:
            dx, dy = flash[0] - w / 2, flash[1] - h * .47
            side = 1 if dx >= 0 else -1
            angle = math.atan2(dy, dx) + side * 1.85
            self._last_evade_ts = now
            self._warrior_busy_until = now + .53
            return AgentAction(action="aim_and_key", state=state, key="space", hold_ms=55,
                               x=round(w * (.5 + .14 * math.cos(angle))),
                               y=round(h * (.47 + .185 * math.sin(angle))),
                               reason="Roll across Brambleghast volley", confidence=.82)
        bodies = [t for t in tel.enemies if t.label in ("enemy_healthbar", "brambleghast_body") and t.confidence >= 0.70
                  and w * .15 <= t.x <= w * .82 and h * .14 <= t.y <= h * .81]
        if bodies:
            closest = min(bodies, key=lambda t: math.hypot(t.x - w / 2, t.y - h * .48))
            x, y = closest.x, closest.y
        elif tel.hp_delta <= -1.2 and tel.incoming_threat is not None:
            x, y, _ = tel.incoming_threat
            if not (w * .28 <= x <= w * .72 and h * .25 <= y <= h * .73):
                return AgentAction(action="wait", state=state, reason="Threat outside reliable range")
        else:
            return AgentAction(action="wait", state=state, reason="Reacquire body, ignore top bar")
        # Require an observed threat and damage. Chỉ né sớm khi thấy hướng địch và đang mất máu.
        fire = bool(tel.debug_meta.get("fire_warning"))
        # Repeated burst losses justify an earlier escape on another measured hit.
        # Sau nhiều trận thua vì đòn nặng, né sớm khi lại trúng đòn và xác định được hướng.
        burst = tactics.get("evade_burst") is True and tel.hp_delta <= -12
        if critical_roll or (((fire and tel.hp_delta <= -4) or burst) and now - self._last_evade_ts >= 1.35):
            dx, dy = w / 2 - x, h * .48 - y
            distance = math.hypot(dx, dy)
            if distance >= 5:
                # Try a diagonal retreat after measured losses on straight rolls.
                # Chỉ thử lăn chéo khi lăn lùi nhiều lần vẫn mất máu và đường né không có mục tiêu.
                lateral = bool(tactics.get("lateral") is True and not critical_roll and burst and bodies
                               and not fire and (tel.frame_age_ms or 0) <= 450)
                if lateral:
                    side = 1 if dx >= 0 else -1
                    lx, ly = .6 * dx - side * .8 * dy, .6 * dy + side * .8 * dx
                    dest = (w * .5 + .15 * w * lx / distance, h * .48 + .17 * h * ly / distance)
                    lateral = all(math.hypot(t.x - dest[0], t.y - dest[1]) > .1 * w for t in bodies)
                    if lateral:
                        dx, dy = lx, ly
                self._last_evade_ts = now
                self._warrior_busy_until = now + .48
                reason = "Evade repeated burst" if burst else "Roll away from fire and observed attacker"
                if lateral:
                    reason = "Lateral escape after repeated burst"
                return AgentAction(action="aim_and_key", state=state, key="space", hold_ms=55,
                                   x=round(w * .5 + .15 * w * dx / distance),
                                   y=round(h * .48 + .17 * h * dy / distance),
                                   reason="Critical HP: roll away from attacker" if critical_roll else reason,
                                   decision_source="poe2_lateral" if lateral else "tier1_reflex",
                                   confidence=.83)
        if critical_roll:
            return AgentAction(action="wait", state=state, reason="No clear escape direction")
        if now < self._warrior_busy_until:
            return AgentAction(action="wait", state=state, hold_ms=90, reason="Finish current attack")
        # Slam advances the player. Avoid charging at an inferred position.
        # W lao về phía trước, chỉ dùng khi thấy địch và còn đủ máu.
        cx, cy = w / 2, h * .47
        distance = math.hypot(x - cx, y - cy)
        near = distance < w * .14
        pack = [t for t in bodies if math.hypot(t.x - cx, t.y - cy) < w * .11]
        if not bodies:
            # Motion alone is imprecise. Đỡ đòn sát chân bằng R khi chỉ biết hướng mất máu.
            ratio = min(.26, .028 * w / max(distance, 1))
            x, y = round(cx + ratio * (x - cx)), round(cy + ratio * (y - cy))
            priorities = ["r"]
        elif near:
            priorities = ["r"] if len(pack) >= 3 else ["r", "e", "w"]
        else:
            priorities = ["w", "r"] if distance <= w * .16 else ["w"]
        # Keep timing, mana, distance and verified bindings authoritative.
        # Không mở thêm kỹ năng ngoài giới hạn về hồi chiêu, mana, cự ly và phím đã xác thực.
        preferred = tactics.get("prefer")
        if preferred in priorities and len(pack) < 2:
            priorities = [preferred] + [key for key in priorities if key != preferred]
        # Keep the fallback available when no other skill is legal.
        # Vẫn cho dùng chiêu cũ khi không có lựa chọn phù hợp khác.
        defer = tactics.get("defer")
        if defer in priorities and len(pack) < 2 and defer != preferred:
            priorities = [key for key in priorities if key != defer] + [defer]
        if tactics.get("cautious_slam") is True and (tel.hp_pct < 85 or tel.hp_delta < -1):
            priorities = [key for key in priorities if key != "w"]
        # Recorded timings for the Oak Greathammer. Nhịp chậm hơn khi đổi chùy hai tay.
        slow = bool(tel.debug_meta.get("slow_mace"))
        for key in priorities:
            if key not in tel.ready_skills or now < self._warrior_next.get(key, 0):
                continue
            if key in ("w", "e") and (fire or (tel.hp_pct < 75 and tel.hp_delta <= -4)):
                continue
            if key == "e" and distance > w * .133:
                continue
            if key == "w" and (distance > w * .24 or tel.hp_pct < (76 if slow else 60)):
                continue
            if tel.resource_pct < (20 if key == "r" else 34):
                continue
            delay, cooldown = {"r": (.89, 4.0), "e": (1.0, 6.0), "w": (1.69, 2.0)}[key]
            if slow:
                delay = {"r": 1.15, "e": 1.35, "w": 1.96}[key]
            self._warrior_busy_until = now + delay
            self._warrior_next[key] = now + cooldown
            if key in ("r", "e") and len(pack) > 1:
                # Aim inside the close pack. Nhắm vùng giữa các quái sát bên.
                x = round(sum(t.x for t in pack) / len(pack))
                y = round(sum(t.y for t in pack) / len(pack))
            reason = "Warrior area skill at observed threat" if bodies else "Earthquake near player after hit"
            return AgentAction(action="aim_and_key", state=state, x=x, y=y, key=key,
                               hold_ms=65, reason=reason, confidence=.87 if bodies else .72)
        if not bodies or fire or distance > w * .214:
            return AgentAction(action="wait", state=state, reason="No safe strike target")
        if slow:
            self._warrior_busy_until = now + .95
        return AgentAction(action="hold_attack", state=state, x=x, y=y, button="left",
                           hold_ms=230, reason="Mace Strike at current enemy body", confidence=.85)

    def _tier1_fsm_decision(self, telemetry: HudTelemetry, now: float) -> AgentAction:
        w, h = telemetry.screen_width, telemetry.screen_height
        cx, cy = w // 2, h // 2
        is_poe2 = self.profile.genre == "POE2_ARPG"
        th = self.profile.thresholds

        if telemetry.is_loading:
            return AgentAction(
                action="wait",
                state=GameState.LOADING.value,
                x=cx,
                y=cy,
                hold_ms=400,
                reason="Loading screen detected — waiting cleanly",
                confidence=0.94,
                decision_source="tier1_reflex",
            )

        if telemetry.detected_state == GameState.BLACKSMITH:
            # Click ALL JUNK button observed at (~19%, 47%) in Blacksmith salvage panel
            bx, by = int(w * 0.19), int(h * 0.47)
            return AgentAction(
                action="move_click",
                state=GameState.BLACKSMITH.value,
                x=bx,
                y=by,
                button="left",
                hold_ms=85,
                reason=f"Blacksmith modal open — clicking ALL JUNK salvage at ({bx},{by})",
                confidence=0.84,
                decision_source="tier1_reflex",
            )

        if telemetry.detected_state == GameState.INVENTORY:
            return AgentAction(
                action="key_tap",
                state=GameState.INVENTORY.value,
                x=cx,
                y=cy,
                key="esc",
                hold_ms=60,
                reason="Inventory panel open — closing modal to resume farm loop",
                confidence=0.80,
                decision_source="tier1_reflex",
            )

        # Active Combat: PoE 2 WASD Ranged Kiting + dynamic enemy tracking + cooldown skill cast + R/L rotation
        is_wasd = self.profile.hotkeys.get("movement_mode", "click") == "wasd"
        if telemetry.enemies:
            target = telemetry.enemies[0]
            kite_norm = th.get("kite_distance_norm", 0.0)
            if (
                is_wasd
                and kite_norm > 0.0
                and target.distance_to_center > 0.0
                and target.distance_to_center < (kite_norm * w)
                and (now - self._last_kite_ts) >= 1.1
            ):
                self._last_kite_ts = now
                away = self._vector_to_wasd(cx - target.x, cy - target.y)
                if away:
                    return AgentAction(
                        action="key_combo",
                        state=GameState.COMBAT.value,
                        x=target.x,
                        y=target.y,
                        combo_keys=away,
                        hold_ms=190,
                        reason=f"PoE2 WASD Kiting: backpedaling {'+'.join(away)} while aiming at {target.label} ({target.x},{target.y})",
                        confidence=0.91,
                        decision_source="tier1_reflex",
                    )

            skill_cd = th.get("skill_cooldown_s", 1.8)
            if target.kind == "boss":
                skill_cd = max(0.8, skill_cd * 0.75)
            if telemetry.ready_skills and (now - self._last_skill_ts) >= skill_cd:
                self._last_skill_ts = now
                chosen = telemetry.ready_skills[self._skill_cursor % len(telemetry.ready_skills)]
                self._skill_cursor += 1
                return AgentAction(
                    action="aim_and_key",
                    state=GameState.COMBAT.value,
                    x=target.x,
                    y=target.y,
                    key=chosen,
                    hold_ms=75,
                    reason=f"Aiming at {target.label} ({target.x},{target.y}) + casting ready skill '{chosen}'",
                    confidence=0.91,
                    decision_source="tier1_reflex",
                )

            min_spender = th.get("resource_spender_min_pct", 30.0)
            if telemetry.resource_pct >= min_spender:
                return AgentAction(
                    action="hold_attack",
                    state=GameState.COMBAT.value,
                    x=target.x,
                    y=target.y,
                    button="right",
                    hold_ms=260,
                    reason=f"Core attack (R) on {target.label} ({target.x},{target.y}) [Resource={telemetry.resource_pct:.0f}%]",
                    confidence=0.92,
                    decision_source="tier1_reflex",
                )
            return AgentAction(
                action="hold_attack",
                state=GameState.COMBAT.value,
                x=target.x,
                y=target.y,
                button="left",
                hold_ms=240,
                reason=f"Generator attack (L) on {target.label} ({target.x},{target.y}) [Low Resource={telemetry.resource_pct:.0f}%]",
                confidence=0.90,
                decision_source="tier1_reflex",
            )

        # Loot pickup when arena is clear
        if telemetry.loot_items:
            item = telemetry.loot_items[0]
            return AgentAction(
                action="move_click",
                state=GameState.LOOT.value,
                x=item.x,
                y=item.y,
                button="left",
                hold_ms=80,
                reason=f"Picking up {item.label} at ({item.x},{item.y})",
                confidence=0.86,
                decision_source="tier1_reflex",
            )

        # Anti-stuck recovery
        # Với PoE 2 (TASK-055 P0/P3): KHÔNG xoay góc mù frame_index*1.1 — chuyển sang đợi/định vị lại!
        if telemetry.is_stuck:
            if is_poe2:
                return AgentAction(
                    action="wait",
                    state=GameState.NAVIGATION.value,
                    hold_ms=160,
                    reason="PoE2 Safe Navigation: stalled without verified alternate path — holding for relocalization/replan",
                    confidence=0.95,
                    decision_source="safety_guard",
                )
            ang = (telemetry.frame_index * 1.1) % (2.0 * math.pi)
            ux = max(40, min(w - 40, int(cx + math.cos(ang) * w * 0.24)))
            uy = max(40, min(h - 40, int(cy + math.sin(ang) * h * 0.24)))
            return AgentAction(
                action="move_click",
                state=GameState.NAVIGATION.value,
                x=ux,
                y=uy,
                key=self.profile.hotkeys.get("evade", "space"),
                button="left",
                hold_ms=130,
                reason=f"Anti-stuck maneuver toward ({ux},{uy})",
                confidence=0.83,
                decision_source="tier1_reflex",
            )

        # Minimap heading vector navigation (WASD 8-direction in PoE 2, or verified click-to-move point!)
        # Dùng đúng điểm verified_move_xy đã kiểm hành lang + vùng jitter (hoặc phép chiếu bảo toàn tỉ lệ từ (0.50W, 0.47H))
        if telemetry.minimap_heading is not None:
            vx, vy = telemetry.minimap_heading
            if is_poe2 and telemetry.verified_move_xy is not None:
                nx, ny = telemetry.verified_move_xy
            elif is_poe2:
                nx, ny = project_heading_to_playfield(vx, vy, w, h, step_fraction_min_dim=0.28)
            else:
                nx = max(40, min(w - 40, int(round(cx + vx * w * 0.28))))
                ny = max(40, min(h - 40, int(round(cy + vy * h * 0.28))))
            if is_wasd:
                wasd_keys = self._vector_to_wasd(vx, vy)
                if wasd_keys:
                    return AgentAction(
                        action="key_combo",
                        state=GameState.NAVIGATION.value,
                        x=nx,
                        y=ny,
                        combo_keys=wasd_keys,
                        hold_ms=260,
                        reason=f"PoE2 WASD Navigation along minimap ({vx:+.2f},{vy:+.2f}) -> {'+'.join(wasd_keys)}",
                        confidence=0.88,
                        decision_source="tier1_reflex",
                    )
            return AgentAction(
                action="hold_move",
                state=GameState.NAVIGATION.value,
                x=nx,
                y=ny,
                button="left",
                hold_ms=300,
                reason=f"Navigating along verified minimap vector ({vx:+.2f},{vy:+.2f}) -> ({nx},{ny})",
                confidence=0.87,
                decision_source="tier1_reflex",
            )

        # No verified heading: for PoE 2 NEVER emit blind frame_index*0.35 patrol drift! Hold & wait for evidence (P0).
        if is_poe2:
            return AgentAction(
                action="wait",
                state=GameState.WAIT_TARGET.value if telemetry.target_status in ("WAIT_TARGET", "NO_TARGET") else GameState.NAVIGATION.value,
                hold_ms=160,
                reason=f"PoE2 Safe Navigation: no verified corridor/target (loc={telemetry.localization_status}, target={telemetry.target_status}) — holding",
                confidence=0.96,
                decision_source="safety_guard",
            )

        # Gentle open-field patrol sweep (non-PoE2 fallback)
        ang = (telemetry.frame_index * 0.35) % (2.0 * math.pi)
        px = max(50, min(w - 50, int(cx + math.cos(ang) * w * 0.20)))
        py = max(50, min(h - 50, int(cy + math.sin(ang) * h * 0.16)))
        return AgentAction(
            action="hold_move",
            state=GameState.NAVIGATION.value,
            x=px,
            y=py,
            button="left",
            hold_ms=260,
            reason=f"Dynamic sweep patrol toward ({px},{py})",
            confidence=0.74,
            decision_source="tier1_reflex",
        )

    def _query_backend_decide(
        self, telemetry: HudTelemetry, frame: Optional[Image.Image]
    ) -> Optional[AgentAction]:
        """POST compact JPEG + HudTelemetry to Backend `/api/v1/agent/decide`.
        Gửi khung hình nén JPEG + HudTelemetry tới Backend `/api/v1/agent/decide`.
        """
        if not self.backend_url:
            return None
        self.backend_calls += 1

        frame_b64: Optional[str] = None
        if frame is not None and self.backend_mode != "offline_tactical":
            small = frame.resize((640, 360), Image.Resampling.BILINEAR)
            buf = io.BytesIO()
            small.save(buf, format="JPEG", quality=68)
            frame_b64 = base64.b64encode(buf.getvalue()).decode("ascii")

        stage_ctx = self.stage_context(telemetry.detected_state)
        body: Dict[str, Any] = {
            "game_profile": self.profile.profile_id,
            "screen_width": telemetry.screen_width,
            "screen_height": telemetry.screen_height,
            "hud_state": telemetry.to_api_dict(),
            "stage_playbook": stage_ctx,
            "recent_actions": self._recent_actions[-5:],
            "goal": self.profile.goal,
            "mode": self.backend_mode,
        }
        if frame_b64:
            body["frame_base64"] = frame_b64
        if self.provider:
            body["provider"] = self.provider

        req = Request(
            f"{self.backend_url}/agent/decide",
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(req, timeout=self.timeout_s) as resp:
                parsed = json.loads(resp.read().decode("utf-8"))
            if not parsed.get("success") or not isinstance(parsed.get("data"), dict):
                return None
            d = parsed["data"]
            self.backend_successes += 1
            return AgentAction(
                action=str(d.get("action") or "wait"),
                state=str(d.get("state") or telemetry.detected_state.value),
                x=int(d["x"]) if d.get("x") is not None else None,
                y=int(d["y"]) if d.get("y") is not None else None,
                key=str(d["key"]).lower() if d.get("key") else None,
                button=str(d["button"]).lower() if d.get("button") in ("left", "right") else None,
                hold_ms=int(d.get("hold_ms") or 100),
                reason=str(d.get("reason") or "Backend tactical decision"),
                confidence=float(d.get("confidence") or 0.85),
                decision_source=str(d.get("decision_source") or "backend_tactical"),
                safety_hold=bool(d.get("safety_hold", False)),
            )
        except (URLError, TimeoutError, ValueError, OSError):
            return None

    def publish_telemetry(self, snapshot_payload: Dict[str, Any]) -> bool:
        """Send non-blocking live telemetry event to Backend `/api/v1/agent/telemetry`.
        Đẩy dữ liệu telemetry trực tiếp về Backend `/api/v1/agent/telemetry`.
        """
        if not self.backend_url:
            return False
        req = Request(
            f"{self.backend_url}/agent/telemetry",
            data=json.dumps(snapshot_payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(req, timeout=1.5) as resp:
                return resp.status in (200, 201)
        except Exception:
            return False

    def _remember(self, action: AgentAction) -> AgentAction:
        self._recent_actions.append({
            "action": action.action,
            "state": action.state,
            "x": action.x,
            "y": action.y,
            "key": action.key,
            "button": action.button,
            "source": action.decision_source,
        })
        if len(self._recent_actions) > 20:
            self._recent_actions.pop(0)
        return action

    @staticmethod
    def _vector_to_wasd(dx: float, dy: float, deadzone: float = 0.22) -> List[str]:
        """Convert a 2D screen direction vector (dx, dy) into 8-directional WASD keys for PoE 2.
        Chuyển vector hướng 2D (dx, dy) thành tổ hợp phím WASD 8 hướng chuẩn cho Path of Exile 2.
        """
        mag = math.hypot(dx, dy)
        if mag < 1e-4:
            return []
        nx, ny = dx / mag, dy / mag
        keys: List[str] = []
        if ny < -deadzone:
            keys.append("w")
        elif ny > deadzone:
            keys.append("s")
        if nx < -deadzone:
            keys.append("a")
        elif nx > deadzone:
            keys.append("d")
        return keys

    @staticmethod
    def _contains_captcha_keywords(text: str) -> bool:
        if not text:
            return False
        low = text.lower()
        return any(k in low for k in ("captcha", "verify you are human", "are you a robot", "xác minh con người"))
