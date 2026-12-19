"""
Unified macOS Hybrid AI Game & Desktop Agent Orchestrator (Live Quartz, Dry-Run Replay, Auto-Click).
Bộ điều phối hợp nhất AI Agent trên macOS (Chạy trực tiếp Quartz CGEvent, Dry-Run Replay, Auto-Click).
"""

from __future__ import annotations

import json
import time
from collections import Counter, deque
from pathlib import Path
from typing import Any, Callable, Deque, Dict, List, Optional, Union

from PIL import Image

from .core_loader import (
    ActionTelemetrySnapshot,
    ActionsTelemetryWindow,
    AgentAction,
    ControlMode,
    DemonstrationRecorder,
    DistilledStudentPolicy,
    FrameFolderCapture,
    GameProfile,
    GameState,
    HybridTacticalBrain,
    MissionGuard,
    SessionPacingMonitor,
    StagePlaybookStore,
    Tier1VisionPerception,
    VideoReplayCapture,
    render_actions_snapshot_png,
)
from .macos_capture import MacOSWindowCapture
from .macos_input import (
    MacOSFocusGuard,
    MacOSHumanTakeoverMonitor,
    MacOSInputController,
    NativeQuartzBackend,
    QuartzBackendProtocol,
)
from .macos_permissions import check_macos_permissions
from .poe2_session import Campaign, CampaignOptions
from .poe2_recovery import ClientRestart
from .poe2_sync import ExperienceSync


_FRESH_INPUT = {"poe2_route", "poe2_well", "poe2_survey"}
_EXACT_POINT = _FRESH_INPUT | {"poe2_recovery", "poe2_loadout"}


class MacOSGameAgentRunner:
    """Executes Observe -> Perceive -> Decide -> Quartz Actuate -> Actions Telemetry on macOS.
    Thực thi vòng lặp Quan sát -> Nhận thức -> Ra quyết định -> Quartz CGEvent -> Bảng giám sát Actions trên macOS.
    """

    def __init__(
        self,
        profile: GameProfile,
        mode: str = "replay",  # "live" | "replay" | "autoclick"
        backend_url: Optional[str] = "http://127.0.0.1:6000/api/v1",
        enable_backend: bool = True,
        backend_mode: str = "auto",
        provider: Optional[str] = None,
        show_ui: bool = False,
        target_fps: float = 8.0,
        allow_any_window: bool = False,
        max_duration_minutes: float = 240.0,
        quartz_backend: Optional[QuartzBackendProtocol] = None,
        window_inspector: Optional[Any] = None,
        student_model_path: Optional[Path] = None,
        record_demos_path: Optional[Path] = None,
        campaign_options: Optional[CampaignOptions] = None,
    ):
        self.profile = profile
        self.mode = mode.lower()
        self.dry_run = self.mode == "replay"
        options = campaign_options or CampaignOptions()
        self.campaign_options = (options if options.enabled and profile.profile_id == "poe2_click_to_move"
                                 and self.mode in ("live", "replay") else None)
        if self.campaign_options and not self.dry_run and allow_any_window:
            raise ValueError("PoE 2 requires a verified game window")
        self.target_fps = max(0.2, float(target_fps))

        self.quartz_backend: QuartzBackendProtocol = quartz_backend or NativeQuartzBackend()
        self.focus_guard = MacOSFocusGuard(
            process_names=(["Path of Exile 2", *profile.target_process_names] if self.campaign_options
                           else profile.target_process_names),
            title_keywords=profile.window_title_keywords,
            allow_any_window=allow_any_window or self.dry_run,
            require_both=(profile.genre == "WEB_NEWS_READER" or bool(self.campaign_options)),
            window_inspector=window_inspector,
            exclusive_game=bool(self.campaign_options and not self.dry_run),
        )
        self.takeover = MacOSHumanTakeoverMonitor(
            backend=self.quartz_backend,
            toggle_hotkey=profile.hotkeys.get("kill_switch", "f8"),
            emergency_hotkey=profile.hotkeys.get("emergency_stop", "f9"),
            mouse_override_px=float(profile.thresholds.get("mouse_override_px", 55.0)),
        )
        self.controller = MacOSInputController(
            dry_run=self.dry_run,
            backend=self.quartz_backend,
            takeover_monitor=self.takeover,
        )
        self.perception = Tier1VisionPerception(profile)
        self.playbook_store = StagePlaybookStore()
        self.student_policy: Optional[DistilledStudentPolicy] = (
            DistilledStudentPolicy.load(Path(student_model_path)) if student_model_path else None
        )
        self.recorder: Optional[DemonstrationRecorder] = (
            DemonstrationRecorder(Path(record_demos_path), profile_id=profile.profile_id, teacher_source=f"mac_{self.mode}")
            if record_demos_path
            else None
        )
        self.pacing = SessionPacingMonitor()
        self.brain = HybridTacticalBrain(
            profile=profile,
            backend_url=backend_url,
            enable_backend_vlm=enable_backend and self.campaign_options is None,
            backend_mode=backend_mode,
            provider=provider,
            student_policy=self.student_policy,
            playbook_store=self.playbook_store,
        )
        self.mission_guard = MissionGuard(max_duration_minutes=max_duration_minutes)

        self.control_mode = ControlMode.DRY_RUN_REPLAY if self.dry_run else ControlMode.HUMAN_CONTROL
        self._stop_requested = False
        self._dispatch_issue = ""
        self._capture_pid: Optional[int] = None
        self.ui: Optional[ActionsTelemetryWindow] = None
        if show_ui:
            self.ui = ActionsTelemetryWindow(
                title=f"NextAI Actions (macOS) — {profile.profile_id}",
                on_toggle_control=self.toggle_control_mode,
                on_emergency_stop=self.request_stop,
            )

    def toggle_control_mode(self) -> None:
        """Toggle between AI_CONTROLLING and HUMAN_CONTROL safely (F8 / UI button)."""
        if self.dry_run or self._stop_requested or self.control_mode == ControlMode.STOPPED:
            return
        if self.control_mode == ControlMode.AI_CONTROLLING:
            self.controller.release_all()
            self.takeover.reset_ai_cursor()
            self.control_mode = ControlMode.HUMAN_CONTROL
        else:
            self.focus_guard.activate_target_window()
            self.takeover.reset_ai_cursor()
            self.controller.sync_cursor_from_os()
            self.control_mode = ControlMode.AI_CONTROLLING

    def request_stop(self) -> None:
        """Immediate Emergency Stop (F9 / UI button)."""
        self._stop_requested = True
        self.controller.release_all()
        self.control_mode = ControlMode.STOPPED

    def _campaign_input_ok(self, rect: tuple[int, int, int, int], frame_time: Optional[float],
                           source: str = "", *, step: bool = False) -> bool:
        """Check input ownership and the original frame clock. Giữ hạn ảnh gốc qua cả đọc chữ và rê chuột."""
        # Full foreground lookup before aiming and before the trigger. Poll HID on each intermediate step.
        # Kiểm tra cửa sổ trước khi nhắm và trước khi bấm. Kiểm tra phím dừng cả khi chuột đang di chuyển.
        self._dispatch_issue = ""
        if not step:
            focused, info = self.focus_guard.is_target_foreground()
            if info.get("skydive"):
                self._dispatch_issue = "skydive_owns_input"
            elif (not focused or info.get("rect") != rect
                  or (self._capture_pid is not None and info.get("pid") != self._capture_pid)):
                self._dispatch_issue = "window_changed"
        events = self.takeover.poll_events(dry_run=False)
        if events["emergency_triggered"] or self._stop_requested or self.control_mode == ControlMode.STOPPED:
            self._dispatch_issue = "emergency_stop"
            self.request_stop()
            return False
        if (self._dispatch_issue or events["human_moved_mouse"] or events["toggle_triggered"]
                or self.control_mode != ControlMode.AI_CONTROLLING or self.brain.safety_gate.is_paused_review):
            if not self._dispatch_issue:
                # Record the observed takeover signal. Ghi rõ tín hiệu nhường quyền đã quan sát.
                self._dispatch_issue = ("operator_mouse_takeover" if events["human_moved_mouse"]
                                        else "control_interrupted")
            self.controller.release_all()
            self.takeover.reset_ai_cursor()
            self.control_mode = ControlMode.HUMAN_CONTROL
            return False
        if not self.mission_guard.can_continue():
            self._dispatch_issue = "mission_limit"
            return False
        limit = .450 if source in _FRESH_INPUT else 2.
        if frame_time is not None and not frame_time <= time.monotonic() <= frame_time + limit:
            self._dispatch_issue = "expired_frame"
            return False
        return True

    def _posted(self, action: AgentAction, before: int, index: int) -> bool:
        """Require the complete event sequence. Chỉ ghi nhận đúng lệnh đã gửi đủ cả nhấn và nhả."""
        sent = self.controller.os_events_sent - before
        events = self.controller.recorded_events[index:]
        if self.dry_run or action.safety_hold or not events or any(e.get("posted") is not True for e in events):
            return False
        kinds = [item.get("kind") for item in events]
        kind = action.action
        pointing = action.x is not None and action.y is not None
        clicks = kind in ("move_click", "hold_move", "hold_attack")
        aimed = clicks or kind in ("hover", "aim_and_key") or (pointing and (
            kind == "scroll" or kind == "key_combo" and action.state == GameState.COMBAT.value))
        if aimed:
            move = events[0]
            steps = move.get("steps")
            if not pointing or kinds[0] != "move_smooth" or not isinstance(steps, int) or steps <= 0:
                return False
            if action.decision_source in _EXACT_POINT and move.get("to") != (action.x, action.y):
                return False
            sent -= steps
            kinds = kinds[1:]
            events = events[1:]
        if kind == "hover":
            return not kinds and sent == 0
        if clicks:
            if kinds[:2] != ["mouse_button", "mouse_button"] or any(
                    event.get("button") != (action.button or "left").lower() or event.get("down") is not down
                    or event.get("pos") != move.get("to") for event, down in zip(events, (True, False))):
                return False
            sent -= 2
            kinds = kinds[2:]
            if not action.key:
                return not kinds and sent == 0
        if clicks or kind in ("key_tap", "aim_and_key"):
            return (kinds == ["key_press"] and sent == 2 and bool(action.key)
                    and events[-1].get("key") == (action.key or "").strip().lower())
        if kind == "key_combo" and action.combo_keys:
            return (kinds == ["key_combo"] and sent == 2*len(action.combo_keys)
                    and events[0].get("keys") == [key.strip().lower() for key in action.combo_keys])
        return (kind == "scroll" and kinds == ["scroll_wheel"] and sent > 0
                and events[0].get("steps") == sent and events[0].get("clicks") == action.scroll_delta)

    def _dispatch_campaign(self, campaign: Campaign, action: AgentAction, rect: tuple[int, int, int, int],
                           captured_at: float) -> AgentAction:
        """Record real dispatch only. Hủy đề xuất chưa gửi, không tính lệnh chờ hoặc bị chặn."""
        self._dispatch_issue = ""
        if self.brain.safety_gate.is_paused_review and not action.safety_hold and action.action != "pause_human":
            action = AgentAction("pause_human", safety_hold=True, reason="paused_review")
        if action.safety_hold or action.action in ("pause_human", "wait"):
            self.execute_action(action)
            if action.safety_hold or action.action == "pause_human":
                campaign.interrupt()
            return action

        def check(step: bool = False) -> bool:
            """Recheck against the same capture. So lại với đúng thời điểm chụp ban đầu."""
            return self._campaign_input_ok(rect, captured_at, action.decision_source, step=step)

        before = self.controller.os_events_sent
        index = len(self.controller.recorded_events)
        self.execute_action(action, guard=check, step_guard=lambda: check(True))
        if not self._dispatch_issue and self._posted(action, before, index):
            # A release may follow the deadline. Never suppress it or extend the deadline for another press.
            # Luôn nhả phím dù đã hết hạn, không gia hạn cho lần bấm mới.
            completed = time.monotonic()
            if self._campaign_input_ok(rect, None, step=action.decision_source not in _FRESH_INPUT):
                campaign.confirmed(action, completed)
                return action
        if self._dispatch_issue == "expired_frame" and all(
                event["kind"] == "move_smooth" for event in self.controller.recorded_events[index:]):
            campaign.expired(action)
            return AgentAction("wait", hold_ms=0, reason="expired_frame")
        campaign.interrupt()
        pause = AgentAction("pause_human", safety_hold=True, reason=self._dispatch_issue or "incomplete_dispatch")
        self.execute_action(pause)
        return pause

    def execute_action(self, action: AgentAction, guard: Optional[Callable[[], bool]] = None,
                       step_guard: Optional[Callable[[], bool]] = None) -> None:
        """Translate guarded actions into Quartz events. Kiểm tra quyền trước mỗi thao tác."""
        if action.safety_hold or action.action == "pause_human":
            self.controller.release_all()
            self.takeover.reset_ai_cursor()
            if self.control_mode != ControlMode.STOPPED:
                self.control_mode = ControlMode.HUMAN_CONTROL
            return

        if action.action == "wait":
            if not self.dry_run:
                time.sleep(min(0.5, action.hold_ms / 1000.0))
            return

        if guard and not guard():
            return
        exact = action.decision_source in _EXACT_POINT
        if action.x is not None and action.y is not None:
            if exact and not (0 <= action.x < self.controller.viewport_size[0]
                              and 0 <= action.y < self.controller.viewport_size[1]):
                return
            if action.action == "hover" and exact:
                self.controller.move_smooth(action.x, action.y, jitter_px=0., step_guard=step_guard)
                return
            if action.action in ("move_click", "hold_move", "hold_attack"):
                if exact and action.key:
                    return
                clicked = self.controller.click_at(action.x, action.y, button=action.button or "left",
                                                   hold_ms=action.hold_ms, jitter_px=0. if exact else 4.5,
                                                   guard=guard, step_guard=step_guard)
                if clicked and action.key and not exact and (guard is None or guard()):
                    self.controller.key_press(action.key, hold_ms=60)
                return
            if action.action in ("aim_and_key", "scroll") or (
                    action.action == "key_combo" and action.state == GameState.COMBAT.value):
                before = self.controller.os_events_sent
                jitter = {"aim_and_key": 4., "key_combo": 5., "scroll": 12.}[action.action]
                path = self.controller.move_smooth(action.x, action.y, jitter_px=0. if exact else jitter,
                                                   step_guard=step_guard)
                if not path or (not self.dry_run and self.controller.os_events_sent - before != len(path)):
                    return
                if guard and not guard():
                    return
        elif action.action == "aim_and_key":
            return

        if action.action in ("key_tap", "aim_and_key") and action.key:
            self.controller.key_press(action.key, hold_ms=action.hold_ms)
        elif action.action == "key_combo" and action.combo_keys:
            self.controller.key_combo(action.combo_keys, hold_ms=action.hold_ms, step_guard=step_guard)
        elif action.action == "scroll" and action.scroll_delta != 0:
            self.controller.scroll_wheel(action.scroll_delta, step_guard=step_guard)

    def run_replay(
        self,
        video_path: Optional[Path] = None,
        frames_dir: Optional[Path] = None,
        fps: float = 2.0,
        start_sec: float = 0.0,
        duration_sec: Optional[float] = None,
        max_frames: int = 40,
        report_out: Optional[Path] = None,
        preview_png_out: Optional[Path] = None,
    ) -> Dict[str, Any]:
        """Run deterministic Dry-Run replay on MP4 video or extracted frame folder (works on macOS & CI)."""
        t0 = time.monotonic()
        if not self.dry_run:
            raise ValueError("Replay requires a dry-run controller")
        source: Union[VideoReplayCapture, FrameFolderCapture]
        if video_path is not None:
            source = VideoReplayCapture(
                video_path=video_path,
                fps=fps,
                start_sec=start_sec,
                duration_sec=duration_sec,
                crop_roi=self.profile.viewport_crop,
            )
            source_label = str(video_path)
        elif frames_dir is not None:
            source = FrameFolderCapture(folder=frames_dir, crop_roi=self.profile.viewport_crop)
            source_label = str(frames_dir)
        else:
            raise ValueError("Either video_path or frames_dir is required for replay mode")

        state_counts: Counter[str] = Counter()
        action_counts: Counter[str] = Counter()
        source_counts: Counter[str] = Counter()
        timeline_records: List[Dict[str, Any]] = []
        best_preview: Optional[tuple[Image.Image, ActionTelemetrySnapshot]] = None
        campaign = Campaign(self.playbook_store, self.campaign_options, False) if self.campaign_options else None
        if campaign:
            self.brain.load_session_lessons(mac_live=True)
        frames_processed = 0
        perception_times: List[float] = []

        try:
            for idx, frame_label, img in source.iter_frames(max_frames=max_frames):
                if self._stop_requested or not self.mission_guard.can_continue():
                    break
                frames_processed += 1
                self.controller.set_viewport(0, 0, img.width, img.height)

                tel = self.perception.analyze(img, frame_index=idx)
                perception_times.append(tel.perception_ms)
                moment = idx / max(0.5, fps)
                action = (campaign.decide(self.brain, tel, img, moment) if campaign
                          else self.brain.decide(tel, frame=img, now_s=moment))
                self.execute_action(action)
                if campaign and action.action not in ("pause_human", "wait") and not action.safety_hold:
                    campaign.confirmed(action, moment, simulated=True)
                if self.recorder is not None:
                    self.recorder.record(tel, action)
                self.mission_guard.record_success()

                state_counts[tel.detected_state.value] += 1
                action_counts[action.action] += 1
                source_counts[action.decision_source] += 1

                c_state: Dict[str, Any] = self.controller.get_telemetry_state()
                snap = ActionTelemetrySnapshot(
                    timestamp=time.time(),
                    control_mode=self.control_mode,
                    game_state=tel.detected_state,
                    hp_pct=tel.hp_pct,
                    resource_pct=tel.resource_pct,
                    enemies_count=len(tel.enemies),
                    loot_count=len(tel.loot_items),
                    minimap_heading=tel.minimap_heading,
                    mouse_x=int(c_state["mouse_x"]),
                    mouse_y=int(c_state["mouse_y"]),
                    mouse_trail=list(c_state["mouse_trail"]),
                    left_down=bool(c_state["left_down"]),
                    right_down=bool(c_state["right_down"]),
                    active_keys=list(c_state["active_keys"]),
                    last_action=action,
                    fps=round(frames_processed / max(0.05, time.monotonic() - t0), 1),
                    perception_ms=tel.perception_ms,
                    actions_executed=self.mission_guard.actions_completed,
                    screen_width=img.width,
                    screen_height=img.height,
                )

                if best_preview is None or (tel.detected_state == GameState.COMBAT and len(tel.enemies) > 0 and len(snap.mouse_trail) >= 6):
                    best_preview = (img.copy(), snap)

                if self.ui is not None:
                    self.ui.update_snapshot(snap)

                timeline_records.append({
                    "frame": idx,
                    "label": frame_label,
                    "state": tel.detected_state.value,
                    "hp_pct": tel.hp_pct,
                    "resource_pct": tel.resource_pct,
                    "enemies": len(tel.enemies),
                    "loot": len(tel.loot_items),
                    "action": action.to_dict(),
                    "perception_ms": tel.perception_ms,
                })
        finally:
            self.controller.release_all()
            replay_campaign = campaign.finish() if campaign else None
            if self.ui is not None:
                self.ui.close()

        preview_saved: Optional[str] = None
        if preview_png_out is not None and best_preview is not None:
            saved_p = render_actions_snapshot_png(best_preview[1], preview_png_out, game_frame=best_preview[0])
            preview_saved = str(saved_p)

        report: Dict[str, Any] = {
            "ok": frames_processed > 0 and self.controller.os_events_sent == 0,
            "platform": "macos",
            "mode": "DRY_RUN_REPLAY",
            "profile_id": self.profile.profile_id,
            "source": source_label,
            "frames_processed": frames_processed,
            "campaign": replay_campaign,
            "duration_s": round(time.monotonic() - t0, 2),
            "avg_perception_ms": round(sum(perception_times) / max(1, len(perception_times)), 2),
            "os_events_sent": self.controller.os_events_sent,
            "backend_calls": self.brain.backend_calls,
            "backend_successes": self.brain.backend_successes,
            "student_hits": self.brain.student_hits,
            "dagger_escalations": self.brain.dagger_escalations,
            "recorder_summary": self.recorder.summary() if self.recorder else None,
            "distilled_reflections": self.playbook_store.distill_episode_reflection(
                self.profile.profile_id, timeline_records, persist=False
            ),
            "states_distribution": dict(state_counts),
            "actions_distribution": dict(action_counts),
            "decision_sources": dict(source_counts),
            "preview_png": preview_saved,
            "sample_records": timeline_records[:25],
        }
        if report_out is not None:
            rp = Path(report_out)
            rp.parent.mkdir(parents=True, exist_ok=True)
            rp.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return report

    def run_live(
        self,
        start_active: bool = False,
        max_cycles: Optional[int] = None,
        report_out: Optional[Path] = None,
        preview_png_out: Optional[Path] = None,
        skip_permission_check: bool = False,
        capture_override: Optional[Any] = None,
        handoff: Optional[Callable[[Campaign, bool], bool]] = None,
    ) -> Dict[str, Any]:
        """Run real-time macOS automation loop with TCC check, FocusGuard, F8/F9 & Human Takeover.
        Chạy vòng lặp tự động hóa trực tiếp trên macOS kèm kiểm tra quyền TCC, FocusGuard và F8/F9.
        """
        if not skip_permission_check:
            perms = check_macos_permissions()
            if not perms["ready_for_live"]:
                return {
                    "ok": False,
                    "platform": "macos",
                    "mode": "LIVE",
                    "error": "MISSING_MACOS_PERMISSIONS_OR_HOST",
                    "permissions": perms,
                }

        # Reload before control, including repeated runs. Đọc lại kinh nghiệm trước mỗi lượt chơi.
        learn = self.mode == "live" and self.profile.genre == "POE2_ARPG"
        self.brain.load_session_lessons(mac_live=learn)
        # Automated tests cannot publish or update the user's route cache. Tách đầu vào giả.
        real = learn and capture_override is None and not skip_permission_check
        campaign = (Campaign(self.playbook_store, self.campaign_options, real)
                    if learn and self.campaign_options else None)
        restart = ClientRestart() if (real and self.campaign_options and self.campaign_options.reopen) else None
        restart_failed = False
        safety_pause: Optional[str] = None
        sync_report = None
        sync = ExperienceSync()
        publish = bool(campaign and real and self.campaign_options and
                       (self.campaign_options.sync if self.campaign_options.sync is not None else sync.enabled()))
        reflections: List[Dict[str, Any]] = []
        memory_error = None
        capture = capture_override or MacOSWindowCapture(crop_roi=self.profile.viewport_crop)
        self.control_mode = ControlMode.AI_CONTROLLING if start_active else ControlMode.HUMAN_CONTROL
        frame_interval = 1.0 / self.target_fps
        cycles = 0
        t0 = time.monotonic()
        action_log: Deque[Dict[str, Any]] = deque(maxlen=1024 if campaign else None)
        # Compact state history for multi-hour aggregation. Tránh giữ toàn bộ lệnh của phiên dài.
        observations: List[tuple[str, float, bool, bool, bool, bool]] = []
        last_capture: Optional[float] = None
        owned = False
        best_preview: Optional[tuple[Image.Image, ActionTelemetrySnapshot]] = None
        synced_once = False
        unfocused_cycles = 0
        last_fg_title = ""

        if start_active and handoff is None:
            self.focus_guard.activate_target_window()
            time.sleep(0.25)

        try:
            while not self._stop_requested and self.mission_guard.can_continue():
                if max_cycles is not None and cycles >= max_cycles:
                    break
                tick_start = time.monotonic()
                cycles += 1

                hk = self.takeover.poll_events(dry_run=self.dry_run)
                if hk["emergency_triggered"]:
                    if campaign:
                        safety_pause = "emergency_stop"
                    self.request_stop()
                    break
                if hk["toggle_triggered"]:
                    self.toggle_control_mode()
                if hk["human_moved_mouse"] and self.control_mode == ControlMode.AI_CONTROLLING:
                    self.controller.release_all()
                    self.takeover.reset_ai_cursor()
                    self.control_mode = ControlMode.HUMAN_CONTROL
                    if campaign:
                        safety_pause = "operator_mouse_takeover"

                focused, win_info = self.focus_guard.is_target_foreground()
                last_fg_title = str(win_info.get("title") or "")
                if campaign and win_info.get("skydive"):
                    self.controller.release_all()
                    self.takeover.reset_ai_cursor()
                    self.control_mode = ControlMode.HUMAN_CONTROL
                    safety_pause = "skydive_owns_input"
                if campaign:
                    campaign.control_status = self.control_mode.value
                    campaign.pause_reason = safety_pause
                    campaign.refresh(tick_start)
                    # Hand off only between frames and finalize through the normal exit.
                    # Chuyển quyền giữa hai khung, luôn kết thúc qua luồng lưu bài học.
                    if handoff is not None and handoff(campaign, focused):
                        break
                if not focused and self.control_mode == ControlMode.AI_CONTROLLING:
                    unfocused_cycles += 1
                if campaign:
                    active = focused and self.control_mode == ControlMode.AI_CONTROLLING
                    if owned and not active:
                        self.controller.release_all()
                        self.takeover.reset_ai_cursor()
                        synced_once = False
                        campaign.interrupt()
                    owned = active
                    if restart:
                        status = restart.poll(tick_start, self.control_mode == ControlMode.AI_CONTROLLING, focused)
                        if status == "rejoin":
                            campaign.recovery.begin_rejoin(tick_start)
                        elif status == "stop":
                            restart_failed = True
                            self.request_stop()
                            break
                rect = win_info["rect"]
                if not isinstance(rect, tuple) or len(rect) != 4 or not all(isinstance(n, int) for n in rect):
                    raise ValueError("Invalid target window bounds")
                self.controller.set_viewport(rect[0], rect[1], rect[2], rect[3])
                if focused and self.control_mode == ControlMode.AI_CONTROLLING and not synced_once:
                    self.controller.sync_cursor_from_os()
                    synced_once = True

                last_action: Optional[AgentAction] = None
                hp_pct, res_pct, enemies_n, loot_n = 100.0, 100.0, 0, 0
                heading = None
                gstate = GameState.UNKNOWN
                p_ms = 0.0
                captured_img: Optional[Image.Image] = None

                if focused and self.control_mode == ControlMode.AI_CONTROLLING:
                    try:
                        owner = win_info.get("pid")
                        self._capture_pid = owner if isinstance(owner, int) else None
                        captured_at = time.monotonic()
                        if handoff is not None and campaign and real:
                            # Capture only the verified game surface. Chỉ chụp đúng cửa sổ đã xác minh.
                            from .poe2_observer import grab_poe2
                            captured_img = grab_poe2(rect)
                        else:
                            captured_img = capture.grab(rect)
                        last_capture = time.monotonic()
                        tel = self.perception.analyze(captured_img, frame_index=cycles, captured_monotonic_s=captured_at)
                        hp_pct, res_pct = tel.hp_pct, tel.resource_pct
                        if campaign:
                            last_action = campaign.decide(self.brain, tel, captured_img, last_capture)
                            if ((tel.captcha_detected or tel.detected_state in (GameState.CAPTCHA_HOLD, GameState.PAUSE_REVIEW))
                                    and not last_action.safety_hold and last_action.action != "pause_human"):
                                last_action = AgentAction("pause_human", safety_hold=True, reason="verification_required")
                            elif ((tel.pause_menu_open or tel.checkpoints_modal_open or tel.tab_overlay_open)
                                  and not last_action.safety_hold and last_action.action not in ("wait", "pause_human")):
                                campaign.interrupt()
                                last_action = AgentAction("wait", reason="overlay", hold_ms=0)
                            elif (last_action.decision_source in _FRESH_INPUT and not 0 <= (tel.frame_age_ms or 0) <= 450
                                  and not last_action.safety_hold and last_action.action not in ("wait", "pause_human")):
                                campaign.expired(last_action)
                                last_action = AgentAction("wait", reason="expired_frame", hold_ms=0)
                            last_action = self._dispatch_campaign(campaign, last_action, rect, captured_at)
                            safety_pause = ((last_action.reason or "safety_hold") if last_action.safety_hold or
                                            last_action.action == "pause_human" else None)
                        else:
                            last_action = self.brain.decide(tel, frame=captured_img)
                            self.execute_action(last_action)
                        # A verified town can remove false combat signals. Ghi trạng thái sau khi xác minh trại.
                        enemies_n, loot_n = len(tel.enemies), len(tel.loot_items)
                        heading, gstate, p_ms = tel.minimap_heading, tel.detected_state, tel.perception_ms
                        if campaign:
                            observations.append((gstate.value, float(hp_pct), bool(tel.is_stuck),
                                                 bool(tel.is_loading), bool(tel.is_dead), bool(tel.is_modal_open)))
                            if len(self.controller.recorded_events) > 1024:
                                self.controller.recorded_events.clear()
                        if self.recorder is not None:
                            self.recorder.record(tel, last_action)
                        if not campaign or (last_action.action not in ("wait", "pause_human") and not last_action.safety_hold):
                            self.mission_guard.record_success()
                        action_log.append({
                            "cycle": cycles,
                            "window_title": "" if campaign else last_fg_title[:90],
                            "state": gstate.value,
                            "motion_delta": tel.motion_delta,
                            "hp_pct": tel.hp_pct,
                            "is_stuck": tel.is_stuck,
                            "is_loading": tel.is_loading,
                            "is_dead": tel.is_dead,
                            "is_modal_open": tel.is_modal_open,
                            "action": last_action.to_dict(),
                            "os_events_total": self.controller.os_events_sent,
                        })
                    except Exception as exc:
                        if campaign:
                            self.controller.release_all()
                            campaign.interrupt()
                            if self.control_mode != ControlMode.STOPPED:
                                self.control_mode = ControlMode.HUMAN_CONTROL
                            safety_pause = "campaign_error"
                        self.mission_guard.record_error(type(exc).__name__ if campaign else str(exc))

                c_state: Dict[str, Any] = self.controller.get_telemetry_state()
                snap = ActionTelemetrySnapshot(
                    timestamp=time.time(),
                    control_mode=self.control_mode,
                    game_state=gstate,
                    hp_pct=hp_pct,
                    resource_pct=res_pct,
                    enemies_count=enemies_n,
                    loot_count=loot_n,
                    minimap_heading=heading,
                    mouse_x=int(c_state["mouse_x"]),
                    mouse_y=int(c_state["mouse_y"]),
                    mouse_trail=list(c_state["mouse_trail"]),
                    left_down=bool(c_state["left_down"]),
                    right_down=bool(c_state["right_down"]),
                    active_keys=list(c_state["active_keys"]),
                    last_action=last_action,
                    fps=round(cycles / max(0.05, time.monotonic() - t0), 1),
                    perception_ms=p_ms,
                    actions_executed=self.mission_guard.actions_completed,
                    screen_width=rect[2],
                    screen_height=rect[3],
                )
                if captured_img is not None and last_action is not None:
                    if best_preview is None or last_action.action in ("move_click", "scroll", "key_combo"):
                        best_preview = (captured_img.copy(), snap)

                if self.ui is not None:
                    self.ui.update_snapshot(snap)

                sleep_s = frame_interval - (time.monotonic() - tick_start)
                if sleep_s > 0:
                    time.sleep(sleep_s)
        finally:
            self.controller.release_all()
            if self.ui is not None:
                self.ui.close()
            # Exclude Git latency from the gameplay clock. Tách thời gian Git khỏi thời gian chơi.
            stopped_at = time.monotonic()
            inactive_tail = stopped_at - (campaign.last_input if campaign and campaign.last_input is not None else t0)
            live_campaign = campaign.finish() if campaign else None
            # Never save a simulation or an idle session. Không ghi phát lại hoặc phiên không có dữ liệu.
            if learn and action_log and (real or self.playbook_store.playbooks_dir != StagePlaybookStore().playbooks_dir):
                try:
                    # Feed all observations, not just the preview ring. Dùng cả lượt khi chưng cất.
                    if campaign:
                        rows = (dict(state=state, hp_pct=hp, is_stuck=stuck, is_loading=loading,
                                     is_dead=dead, is_modal_open=modal)
                                for state, hp, stuck, loading, dead, modal in observations)
                        reflections = self.playbook_store.distill_episode_reflection(
                            self.profile.profile_id, rows, persist=True
                        )
                        if publish:
                            sync_report = sync.publish()
                    else:
                        reflections = self.playbook_store.distill_episode_reflection(
                            self.profile.profile_id, list(action_log), persist=True
                        )
                except (OSError, ValueError, KeyError, TypeError) as exc:
                    memory_error = type(exc).__name__

        preview_saved: Optional[str] = None
        if preview_png_out is not None and best_preview is not None:
            saved_p = render_actions_snapshot_png(best_preview[1], preview_png_out, game_frame=best_preview[0])
            preview_saved = str(saved_p)

        report: Dict[str, Any] = {
            "client_reopened": bool(restart and restart.reopened),
            "restart_failed": restart_failed,
            "safety_pause": safety_pause,
            "ok": (not safety_pause and not restart_failed and memory_error is None and not (sync_report and sync_report["status"] == "blocked")
                   and not (campaign and (self.mission_guard.total_errors or not observations
                            or inactive_tail >= 60 or campaign.recovery.pending or campaign.recovery.reason
                            or campaign.fights.error or campaign.dashboard_error or (live_campaign or {}).get("map_error")))),
            "campaign": live_campaign,
            "sync": sync_report,
            "inactive_tail_s": round(inactive_tail, 2) if campaign else None,
            "last_frame_s": round(last_capture - t0, 2) if last_capture is not None else None,
            "last_input_s": round(campaign.last_input - t0, 2) if campaign and campaign.last_input is not None else None,
            "distilled_reflections": reflections,
            "memory_error": memory_error,
            "platform": "macos",
            "mode": self.mode.upper(),
            "profile_id": self.profile.profile_id,
            "cycles": cycles,
            "actions_executed": self.mission_guard.actions_completed,
            "os_events_sent": self.controller.os_events_sent,
            "unfocused_cycles": unfocused_cycles,
            "last_foreground_title": "" if campaign else last_fg_title,
            "final_control_mode": self.control_mode.value,
            "errors": self.mission_guard.total_errors,
            "halted_reason": self.mission_guard.halted_reason,
            "student_hits": self.brain.student_hits,
            "dagger_escalations": self.brain.dagger_escalations,
            "recorder_summary": self.recorder.summary() if self.recorder else None,
            "pacing_status": self.pacing.get_status(),
            "duration_s": round(stopped_at - t0, 2),
            "preview_png": preview_saved,
            "action_log": list(action_log),
        }
        if report_out is not None:
            rp = Path(report_out)
            rp.parent.mkdir(parents=True, exist_ok=True)
            rp.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return report
