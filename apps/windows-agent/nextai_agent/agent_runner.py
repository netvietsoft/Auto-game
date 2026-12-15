"""
Unified Hybrid AI Game Agent Orchestrator (Live PC Game, Dry-Run Video Replay, and Classic Auto-Click).
Bộ điều phối hợp nhất AI Game Agent (Chơi game PC trực tiếp, Chạy thử Dry-Run trên Video MP4, và Auto-Click cổ điển).
"""

from __future__ import annotations

import json
import time
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional

from PIL import Image

from .capture import FrameFolderCapture, LiveWindowCapture, VideoReplayCapture
from .humanizer import SessionPacingMonitor
from .knowledge_distiller import StagePlaybookStore
from .models import ActionTelemetrySnapshot, AgentAction, ControlMode, GameProfile, GameState
from .perception import Tier1VisionPerception
from .recorder import DemonstrationRecorder
from .student_policy import DistilledStudentPolicy
from .tactical_brain import HybridTacticalBrain, MissionGuard
from .telemetry_ui import ActionsTelemetryWindow, render_actions_snapshot_png
from .win32_input import FocusGuard, HumanTakeoverMonitor, Win32InputController


class WindowsGameAgentRunner:
    """Executes the Observe -> Perceive -> Decide -> Actuate -> Telemetry loop safely.
    Thực thi vòng lặp Quan sát -> Nhận thức -> Ra quyết định -> Điều khiển chuột/phím -> Giám sát.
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
        target_fps: float = 10.0,
        allow_any_window: bool = False,
        max_duration_minutes: float = 240.0,
        student_model_path: Optional[Path] = None,
        record_demos_path: Optional[Path] = None,
    ):
        self.profile = profile
        self.mode = mode.lower()
        self.dry_run = self.mode == "replay"
        self.target_fps = max(0.2, float(target_fps))

        self.focus_guard = FocusGuard(
            process_names=profile.target_process_names,
            title_keywords=profile.window_title_keywords,
            allow_any_window=allow_any_window or self.dry_run,
            require_both=bool(profile.target_process_names and profile.window_title_keywords),
        )
        self.takeover = HumanTakeoverMonitor(
            toggle_hotkey=profile.hotkeys.get("kill_switch", "f8"),
            emergency_hotkey=profile.hotkeys.get("emergency_stop", "f9"),
            mouse_override_px=float(profile.thresholds.get("mouse_override_px", 55.0)),
        )
        self.controller = Win32InputController(dry_run=self.dry_run, takeover_monitor=self.takeover)
        self.perception = Tier1VisionPerception(profile)
        self.playbook_store = StagePlaybookStore()
        self.student_policy: Optional[DistilledStudentPolicy] = (
            DistilledStudentPolicy.load(Path(student_model_path)) if student_model_path else None
        )
        self.recorder: Optional[DemonstrationRecorder] = (
            DemonstrationRecorder(Path(record_demos_path), profile_id=profile.profile_id, teacher_source=f"win_{self.mode}")
            if record_demos_path
            else None
        )
        self.pacing = SessionPacingMonitor()
        self.brain = HybridTacticalBrain(
            profile=profile,
            backend_url=backend_url,
            enable_backend_vlm=enable_backend,
            backend_mode=backend_mode,
            provider=provider,
            student_policy=self.student_policy,
            playbook_store=self.playbook_store,
        )
        self.mission_guard = MissionGuard(max_duration_minutes=max_duration_minutes)

        self.control_mode = ControlMode.DRY_RUN_REPLAY if self.dry_run else ControlMode.HUMAN_CONTROL
        self._stop_requested = False
        self.ui: Optional[ActionsTelemetryWindow] = None
        if show_ui:
            self.ui = ActionsTelemetryWindow(
                title=f"NextAI Actions — {profile.profile_id}",
                on_toggle_control=self.toggle_control_mode,
                on_emergency_stop=self.request_stop,
            )

    def toggle_control_mode(self) -> None:
        """Toggle between AI_CONTROLLING and HUMAN_CONTROL safely (F8 / UI button).
        Chuyển đổi an toàn giữa AI điều khiển và Con người điều khiển (nhả toàn bộ phím/chuột).
        """
        if self.dry_run:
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
        """Immediate Emergency Stop (F9 / UI button) / Dừng khẩn cấp ngay lập tức."""
        self._stop_requested = True
        self.controller.release_all()
        self.control_mode = ControlMode.STOPPED

    def execute_action(self, action: AgentAction) -> None:
        """Translate a high-level AgentAction into humanized mouse/keyboard commands.
        Chuyển đổi lệnh AgentAction thành thao tác chuột cong Bézier và phím Scancode thực tế.
        """
        if action.safety_hold or action.action == "pause_human":
            self.controller.release_all()
            self.control_mode = ControlMode.HUMAN_CONTROL
            return

        if action.action == "wait":
            if not self.dry_run:
                time.sleep(min(0.5, action.hold_ms / 1000.0))
            return

        if action.action == "key_tap" and action.key:
            self.controller.key_press(action.key, hold_ms=action.hold_ms)
            return

        if action.action == "key_combo" and action.combo_keys:
            if action.state == GameState.COMBAT.value and action.x is not None and action.y is not None:
                self.controller.move_smooth(action.x, action.y, jitter_px=5.0)
            self.controller.key_combo(action.combo_keys, hold_ms=action.hold_ms)
            return

        if action.action == "scroll" and action.scroll_delta != 0:
            if action.x is not None and action.y is not None:
                self.controller.move_smooth(action.x, action.y, jitter_px=12.0)
            self.controller.scroll_wheel(action.scroll_delta)
            return

        if action.action == "aim_and_key" and action.x is not None and action.y is not None and action.key:
            self.controller.move_smooth(action.x, action.y, jitter_px=4.0)
            self.controller.key_press(action.key, hold_ms=action.hold_ms)
            return

        if action.action in ("move_click", "hold_move", "hold_attack") and action.x is not None and action.y is not None:
            btn = action.button or "left"
            self.controller.click_at(action.x, action.y, button=btn, hold_ms=action.hold_ms, jitter_px=4.5)
            if action.key:
                self.controller.key_press(action.key, hold_ms=60)

    def run_replay(
        self,
        video_path: Optional[Path] = None,
        frames_dir: Optional[Path] = None,
        fps: float = 2.0,
        start_sec: float = 0.0,
        duration_sec: Optional[float] = None,
        max_frames: int = 60,
        report_out: Optional[Path] = None,
        preview_png_out: Optional[Path] = None,
    ) -> Dict[str, Any]:
        """Run deterministic Dry-Run replay on a real gameplay MP4 video or extracted frame folder.
        Chạy kiểm thử Dry-Run trực tiếp trên video MP4 hoặc thư mục khung hình gameplay thật.
        """
        t0 = time.monotonic()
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
                action = self.brain.decide(tel, frame=img, now_s=idx / max(0.5, fps))
                self.execute_action(action)
                if self.recorder is not None:
                    self.recorder.record(tel, action)
                self.mission_guard.record_success()
                if action.state == GameState.PAUSE_REVIEW.value:
                    self.request_stop()

                state_counts[tel.detected_state.value] += 1
                action_counts[action.action] += 1
                source_counts[action.decision_source] += 1

                c_state = self.controller.get_telemetry_state()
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

                # Save the richest combat/action frame as our visual Actions Telemetry proof!
                if best_preview is None or (tel.detected_state == GameState.COMBAT and len(tel.enemies) > 0 and len(snap.mouse_trail) >= 6):
                    best_preview = (img.copy(), snap)

                if self.ui is not None:
                    self.ui.update_snapshot(snap)

                if idx % 10 == 0 and self.brain.enable_backend_vlm:
                    self.brain.publish_telemetry({
                        "agent_id": f"replay-{self.profile.profile_id}",
                        "profile_id": self.profile.profile_id,
                        "control_mode": snap.control_mode.value,
                        "game_state": snap.game_state.value,
                        "hp_pct": snap.hp_pct,
                        "resource_pct": snap.resource_pct,
                        "last_action": action.action,
                        "mouse_xy": [snap.mouse_x, snap.mouse_y],
                        "active_keys": [action.key] if action.key else [],
                        "fps": snap.fps,
                    })

                timeline_records.append({
                    "frame": idx,
                    "label": frame_label,
                    "state": tel.detected_state.value,
                    "hp_pct": tel.hp_pct,
                    "resource_pct": tel.resource_pct,
                    "enemies": len(tel.enemies),
                    "loot": len(tel.loot_items),
                    "ready_skills": tel.ready_skills,
                    "minimap_heading": tel.minimap_heading,
                    "action": action.to_dict(),
                    "perception_ms": tel.perception_ms,
                })
        finally:
            self.controller.release_all()
            if self.ui is not None:
                self.ui.close()

        preview_saved: Optional[str] = None
        if preview_png_out is not None and best_preview is not None:
            saved_p = render_actions_snapshot_png(best_preview[1], preview_png_out, game_frame=best_preview[0])
            preview_saved = str(saved_p)

        report: Dict[str, Any] = {
            "ok": frames_processed > 0 and self.controller.os_events_sent == 0,
            "goal_confirmed": False,  # P2/P4: Offline replay alone NEVER proves live stage/quest completion!
            "mode": "DRY_RUN_REPLAY",
            "entrypoint": "nextai_agent.agent_runner.run_replay",
            "profile_id": self.profile.profile_id,
            "viewport_crop": [
                self.profile.viewport_crop.x1, self.profile.viewport_crop.y1,
                self.profile.viewport_crop.x2, self.profile.viewport_crop.y2,
            ],
            "minimap_roi": [
                self.profile.minimap_roi.x1, self.profile.minimap_roi.y1,
                self.profile.minimap_roi.x2, self.profile.minimap_roi.y2,
            ],
            "source": source_label,
            "frames_processed": frames_processed,
            "duration_s": round(time.monotonic() - t0, 2),
            "avg_perception_ms": round(sum(perception_times) / max(1, len(perception_times)), 2),
            "os_events_sent": self.controller.os_events_sent,
            "safety_gate_blocked": self.brain.safety_gate.blocked_proposals,
            "paused_review": self.brain.safety_gate.is_paused_review,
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
    ) -> Dict[str, Any]:
        """Run real-time PC automation loop with FocusGuard, F8/F9 Kill-Switch & Human Takeover.
        Chạy vòng lặp tự động hóa PC trực tiếp với FocusGuard, phím tắt F8/F9 và tự nhường quyền người dùng.
        """
        capture = LiveWindowCapture(crop_roi=self.profile.viewport_crop)
        self.control_mode = ControlMode.AI_CONTROLLING if start_active else ControlMode.HUMAN_CONTROL
        frame_interval = 1.0 / self.target_fps
        cycles = 0
        t0 = time.monotonic()
        action_log: List[Dict[str, Any]] = []
        best_preview: Optional[tuple[Image.Image, ActionTelemetrySnapshot]] = None
        synced_once = False
        unfocused_cycles = 0
        last_fg_title = ""

        if start_active:
            # Ensure target game/browser window has foreground focus (instead of Tkinter Actions overlay)
            self.focus_guard.activate_target_window()
            time.sleep(0.25)

        try:
            while not self._stop_requested and self.mission_guard.can_continue():
                if max_cycles is not None and cycles >= max_cycles:
                    break
                tick_start = time.monotonic()
                cycles += 1

                # 1. Poll F8/F9 hotkeys & manual human mouse override FIRST
                hk = self.takeover.poll_events(dry_run=self.dry_run)
                if hk["emergency_triggered"]:
                    self.request_stop()
                    break
                if hk["toggle_triggered"]:
                    self.toggle_control_mode()
                if hk["human_moved_mouse"] and self.control_mode == ControlMode.AI_CONTROLLING:
                    self.controller.release_all()
                    self.takeover.reset_ai_cursor()
                    self.control_mode = ControlMode.HUMAN_CONTROL

                # 2. Check FocusGuard — only act when target window is foreground
                focused, win_info = self.focus_guard.is_target_foreground()
                last_fg_title = str(win_info.get("title") or "")
                if not focused and self.control_mode == ControlMode.AI_CONTROLLING:
                    unfocused_cycles += 1
                rect = win_info["rect"]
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
                        captured_img = capture.grab(rect)
                        tel = self.perception.analyze(captured_img, frame_index=cycles)
                        hp_pct, res_pct = tel.hp_pct, tel.resource_pct
                        enemies_n, loot_n = len(tel.enemies), len(tel.loot_items)
                        heading, gstate, p_ms = tel.minimap_heading, tel.detected_state, tel.perception_ms

                        last_action = self.brain.decide(tel, frame=captured_img)
                        if last_action.state == GameState.PAUSE_REVIEW.value or last_action.safety_hold:
                            self.control_mode = ControlMode.PAUSED
                            self.request_stop()
                        else:
                            self.execute_action(last_action)
                        if self.recorder is not None:
                            self.recorder.record(tel, last_action)
                        self.mission_guard.record_success()
                        pause_s = self.pacing.note_action(is_urgent_combat=(gstate == GameState.COMBAT))
                        if pause_s is not None and not self.dry_run:
                            time.sleep(min(pause_s, 1.5))
                        action_log.append({
                            "cycle": cycles,
                            "window_title": str(win_info.get("title") or "")[:90],
                            "state": gstate.value,
                            "detected_cards": loot_n,
                            "motion_delta": tel.motion_delta,
                            "action": last_action.to_dict(),
                            "os_events_total": self.controller.os_events_sent,
                        })
                    except Exception as exc:
                        self.mission_guard.record_error(str(exc))

                # 3. Build telemetry snapshot & update live Groktimus-style Actions UI
                c_state = self.controller.get_telemetry_state()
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

        preview_saved: Optional[str] = None
        if preview_png_out is not None and best_preview is not None:
            saved_p = render_actions_snapshot_png(best_preview[1], preview_png_out, game_frame=best_preview[0])
            preview_saved = str(saved_p)

        report: Dict[str, Any] = {
            "ok": True,
            "mode": self.mode.upper(),
            "profile_id": self.profile.profile_id,
            "cycles": cycles,
            "actions_executed": self.mission_guard.actions_completed,
            "os_events_sent": self.controller.os_events_sent,
            "unfocused_cycles": unfocused_cycles,
            "last_foreground_title": last_fg_title,
            "final_control_mode": self.control_mode.value,
            "errors": self.mission_guard.total_errors,
            "halted_reason": self.mission_guard.halted_reason,
            "student_hits": self.brain.student_hits,
            "dagger_escalations": self.brain.dagger_escalations,
            "recorder_summary": self.recorder.summary() if self.recorder else None,
            "pacing_status": self.pacing.get_status(),
            "duration_s": round(time.monotonic() - t0, 2),
            "preview_png": preview_saved,
            "action_log": action_log,
        }
        if report_out is not None:
            rp = Path(report_out)
            rp.parent.mkdir(parents=True, exist_ok=True)
            rp.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return report
