"""Local PoE 2 driver rotation on Mac. Điều phối từng lượt Skydive và AutoGame trên Mac."""
from __future__ import annotations

try:
    import fcntl
except ImportError:  # Windows host running offline tests / Chạy test trên Windows không có fcntl
    fcntl = None  # type: ignore[assignment]
import json
import math
import os
from datetime import datetime
from pathlib import Path
import signal
import subprocess
import tempfile
import threading
import time
from typing import Any, Optional, Sequence

from .core_loader import GameState, StagePlaybookStore, Tier1VisionPerception, load_macos_profile
from .macos_input import NativeQuartzBackend
from .macos_runner import MacOSGameAgentRunner
from .poe2_handoff import sky_process_running
from .poe2_journal import Journal
from .poe2_memory import briefing
from .poe2_observer import Observer, grab_poe2
from .poe2_progress import DASHBOARD, publish_local
from .poe2_session import Campaign

PROFILE = "poe2_click_to_move"
HYBRID = DASHBOARD.parent / "hybrid"
# Gameplay-only conditions eligible for another driver. Chỉ đổi lượt vì sự cố trong game.
LOST = "P0 SafetyGate PAUSE_REVIEW (wait_timeout=12): localization_UNKNOWN"
RETRY = {LOST, "well_timeout_prepare", "well_timeout_portal", "well_timeout_town", "well_timeout_refill",
         "well_timeout_return", "no safe route around death site"}


class Review(RuntimeError):
    """Human input, ambiguous ownership or verification. Dừng khi cần kiểm tra."""


def decision(data: dict[str, Any], idle: float, elapsed: float, limit: float) -> str:
    """Never turn a manual pause into a restart. Không khởi động lại khi người chơi tiếp quản."""
    reason = data.get("pause_reason")
    if reason in RETRY:
        return "switch"
    if reason or data.get("control_status") != "AI_CONTROLLING":
        return "stop"
    if data.get("well", {}).get("phase") not in (None, "idle") or data.get("equipment", {}).get("phase") not in (None, "idle"):
        return "continue"
    if elapsed >= limit or idle >= 65:
        return "switch"
    if elapsed >= 90 and (data.get("journal", {}).get("deaths") or 0) >= 3:
        return "switch"
    return "continue"


def instruction(seconds: float, notes: Sequence[str], camp: bool) -> str:
    """Only fixed gameplay hints can enter the UI. Chỉ dùng gợi ý cố định từ sổ tay."""
    joined = " ".join(notes).lower()
    hints = ""
    if "rune" in joined:
        hints += (" Ưu tiên Secrets in the Dark tại The Red Vale, bỏ qua Mud Burrow và Grelwood."
                  " Đọc lại nhiệm vụ sau hồi sinh. Nếu còn Rune of Power, tìm Obelisk of Rust ở nhánh chưa đi,"
                  " hạ quái canh rồi nhặt rune. Tránh bấm lại cổng trại khi còn bình.")
    if "bloom" in joined or "rune" in joined:
        hints += " Né ngang đạn Bloom Serpent, thử đường khác sau khi chết."
    if "rust king" in joined:
        # Do not repeat a losing route indefinitely. Đổi hướng nếu thua boss liên tiếp.
        hints += " Nếu thua Rust King liên tiếp, dọn nhóm nhỏ ở nhánh khác, đầy bình mới thử lại."
    if camp or "well" in joined:
        hints += " Hết bình tìm chỗ an toàn về Well rồi quay lại đúng cổng."
    return (f"Chỉ điều khiển Path of Exile 2 trong {max(1, int(seconds//60))} phút. Tiếp tục chơi, "
            "hồi sinh checkpoint nếu chết, làm nhiệm vụ theo Tab, đánh boss và nhặt đồ."
            + hints + " Q di chuyển, R đánh vùng, W E khi an toàn, giữ chuột trái vào thân quái. "
            "Space né đòn, dùng 1 dưới 65% máu. Không dùng app khác, đăng nhập, chat, mua bán, tiêu ngọc "
            "hay đổi đồ. Dừng khi cần xác minh. Hết lượt dừng điều khiển.")


class Sky:
    """Use the installed ChatGPT interface. Điều khiển đúng bảng Skydive đã mở cho phiên này."""

    def __init__(self, helper: Path, stop: threading.Event, *, f9_only: bool = False):
        """Keep a single process ID per turn. Mỗi lượt gắn với một tiến trình."""
        self.helper, self.stop = helper, stop
        self.f9_only = f9_only
        self.pid = 0
        self.game = 0
        self.anchor: list[int] = []

    def call(self, op: str, text: str = "") -> dict[str, Any]:
        """Never pass the prompt as process arguments. Không đưa nhiệm vụ vào danh sách tiến trình."""
        args = [str(self.helper), op]
        if op == "restore":
            args.extend(map(str, [self.game, *self.anchor[:2]]))
        elif op not in ("open", "status"):
            if not self.pid:
                raise Review("no_sky_owner")
            args.append(str(self.pid))
        if self.f9_only:
            args.append("--f9-only")
        result = subprocess.run(args, input=text, capture_output=True, text=True, check=True, timeout=24)
        data = json.loads(result.stdout)
        if not isinstance(data, dict) or "state" not in data or type(data.get("pid")) is not int:
            raise Review("invalid_ui_response")
        if self.pid and data["pid"] not in (0, self.pid):
            raise Review("sky_pid_changed")
        if self.game and data.get("game") != self.game and op not in ("stop", "quit"):
            raise Review("game_pid_changed")
        return data

    def stop_key(self, backend: NativeQuartzBackend) -> str:
        """Always prioritize F9 in either mode. Luôn ưu tiên phím dừng F9 ở cả hai chế độ."""
        if backend.is_keycode_pressed(101):
            return "operator_f9"
        if not self.f9_only and backend.is_keycode_pressed(100):
            return "operator_f8"
        return ""

    def restore(self) -> None:
        """Restore the calibrated game after Sky zooms. Trả lại kích thước đã đo nếu game được phóng to."""
        state = self.call("status")
        if self.stop.is_set() or state["state"] != "closed" or sky_process_running() or not state["rect"]:
            raise Review("game_not_exclusive")
        if state["rect"] != self.anchor and self.call("restore")["state"] != "restored":
            raise Review("resize_failed")

    def start(self, seconds: float, camp: bool) -> bool:
        """Confirm an empty draft and two running readings. Xác minh hai lần sau khi gửi."""
        notes = briefing(StagePlaybookStore(), PROFILE)
        prompt = instruction(seconds, notes, camp)
        if self.stop.is_set() or sky_process_running():
            raise Review("input_busy")
        result = self.call("open")
        # The panel can still be opening. Chỉ chờ cửa sổ vừa mở, không chạm vào bản nháp.
        opening = result["pid"]
        for _ in range(4):
            if (result["state"] != "unknown" or opening <= 0 or not self.anchor
                    or result.get("rect") != self.anchor):
                break
            if self.stop.wait(.5):
                raise Review("operator_stop")
            result = self.call("status")
            if result["pid"] != opening or result.get("rect") != self.anchor:
                raise Review("sky_open_changed")
        if result["state"] in ("unavailable", "closed") and not sky_process_running():
            return False
        if result["state"] != "empty" or result["pid"] <= 0:
            raise Review("sky_not_empty")
        self.pid = result["pid"]
        for op in ("submit", "retry"):
            if self.stop.is_set():
                raise Review("operator_stop")
            sent = self.call(op, prompt)
            if sent["state"] not in ("submitted", "retried"):
                raise Review("draft_not_confirmed")
            if self.stop.wait(3):
                raise Review("operator_stop")
            state = self.call("status")["state"]
            if state == "draft_present" and op == "submit":
                # Swift rechecks every character before retrying. So khớp toàn bộ bản nháp trước khi gửi lại.
                continue
            if state == "running" and not self.stop.wait(.8) and self.call("status")["state"] == "running":
                return True
            if state in ("closed", "empty"):
                self.release()
                return False
            raise Review("sky_start_unconfirmed")
        return False

    def release(self) -> None:
        """Require actual process exit. Chỉ trả quyền sau khi tiến trình đã thoát."""
        if not self.pid:
            return
        result = self.call("status")
        if result["state"] in ("draft_present", "ownership_changed"):
            raise Review("draft_needs_review")
        if result["state"] != "closed":
            self.call("stop")
            for _ in range(8):
                time.sleep(.4)
                if not sky_process_running():
                    break
            if sky_process_running():
                self.call("quit")
                time.sleep(1.4)
        if sky_process_running():
            raise Review("sky_did_not_release")
        self.pid = 0


def verify_scene(sky: Sky, *, wait_for_hud: bool = False) -> None:
    """Only transfer a lost route with a fresh game HUD or confirmed checkpoint.
    Chỉ chuyển khi mất hướng nếu xác minh được game hoặc nút hồi sinh trên hai ảnh mới.
    """
    vision = Tier1VisionPerception(load_macos_profile(PROFILE))
    previous = None
    # Only the lost-route handoff may wait for a fading HUD. Chỉ chờ HUD khi chuyển lượt vì mất định vị.
    deadline = time.monotonic() + 6
    field = (GameState.LOOT, GameState.COMBAT, GameState.WAIT_TARGET, GameState.NAVIGATION)
    for i in range(12):
        if sky.stop.is_set():
            raise Review("operator_stop")
        status = sky.call("status")
        if sky.stop.is_set() or status["state"] != "closed" or status["rect"] != sky.anchor:
            raise Review("game_not_exclusive")
        if len(sky.anchor) != 4 or sky.anchor[2:] != [960, 568]:
            raise Review("unverified_bounds")
        x, y, width, height = sky.anchor
        image = grab_poe2((x, y, width, height))
        tel = vision.analyze(image, frame_index=i)
        if (tel.is_loading or tel.captcha_detected or tel.tab_overlay_open or tel.pause_menu_open
                or tel.checkpoints_modal_open or tel.is_modal_open):
            raise Review("scene_obscured")
        if tel.is_dead and tel.detected_state == GameState.DEAD and tel.debug_meta.get("checkpoint_xy"):
            scene = ("checkpoint", tel.debug_meta["checkpoint_xy"])
        elif not tel.is_dead and tel.detected_state in field and tel.hp_pct > 0 and tel.ready_skills:
            scene = ("field", None)
        elif (wait_for_hud and previous is None and not tel.is_dead and tel.detected_state in field
              and (tel.hp_pct == 0 or not tel.ready_skills) and i < 10 and time.monotonic() + .4 < deadline):
            if sky.stop.wait(.4):
                raise Review("operator_stop")
            continue
        else:
            raise Review("unverified_scene")
        # An interrupted pair is never reused. Không ghép hai ảnh bị gián đoạn.
        if previous is not None:
            if previous != scene:
                raise Review("scene_changed")
            if sky.stop.is_set():
                raise Review("operator_stop")
            return
        previous = scene
        if sky.stop.wait(.2):
            raise Review("operator_stop")
    raise Review("unverified_scene")


class Rotation:
    """One clock across both drivers. Cùng một hạn kết thúc cho cả hai bộ chơi."""

    def __init__(self, sky: Sky, start: datetime, seconds: float, turn: float):
        """Retain aggregates only. Chỉ lưu số liệu đã lọc."""
        self.sky, self.stop = sky, sky.stop
        self.start = start
        self.end = time.monotonic() + seconds
        self.turn = turn
        self.journal = Journal(start, character=os.environ.get("AUTOGAME_POE2_CHARACTER", ""))
        self.turns: list[dict[str, Any]] = []
        self.deadline = 0.
        self.current: dict[str, Any] = {}
        self.issue = ""
        self.stop_reason = ""
        self.directory = HYBRID / start.strftime("%Y%m%d-%H%M%S")

    def halt(self, reason: str) -> None:
        """Preserve the first stop event. Giữ nguyên nguồn dừng đầu tiên, kể cả khi đang lưu bài học."""
        if not self.stop_reason:
            self.stop_reason = reason
        self.stop.set()

    def publish(self, final: bool = False) -> None:
        """Keep cross-controller time and journal separate. Tách thời gian quan sát và sự kiện từ log."""
        now = time.monotonic()
        if not final and now < self.deadline:
            return
        self.deadline = now + 5.
        self.journal.poll(now, force=final)
        rows = self.turns + ([self.current] if self.current else [])
        state = "Đã dừng" if final else self.current.get("owner", "Đang bàn giao")
        auto = [row for row in rows if row["owner"] == "AutoGame"]
        loot = {}
        for row in auto:
            ledger = row.get("ledger", {})
            for name in ("gold", "xp"):
                if ledger.get(name, {}).get("latest") is not None:
                    loot[name] = {"latest": ledger[name]["latest"]}
            if ledger.get("verified_gem_cells"):
                loot["verified_gem_cells"] = ledger["verified_gem_cells"]
        credited = {}
        for name in ("gold", "skill", "spirit", "support"):
            values = [r.get("ledger", {}).get("credited", {}).get(name) for r in auto]
            # Show the best single-turn minimum. Không cộng trùng thông báo qua ranh giới lượt.
            credited[name] = max((n for n in values if n is not None), default=None)
        loot.update(credited=credited, loot_frames=sum(r.get("ledger", {}).get("loot_frames", 0) for r in auto))
        data = dict(period=f"{self.start:%d/%m/%Y %H:%M} · {state}", journal=self.journal.summary(),
                    observed_seconds=round(sum(row["observed"] for row in rows), 2),
                    control_seconds=round(sum(row.get("control", 0.) for row in rows), 2),
                    combat_frames=sum(row.get("combat", 0) for row in rows),
                    inputs=sum(row.get("inputs", 0) for row in rows),
                    expired_frames=sum(row.get("expired", 0) for row in rows),
                    hud_deaths=sum(row.get("hud_deaths", 0) for row in rows),
                    turns=rows, issue=self.issue, ledger=loot, seconds_left=max(0, round(self.end-now)),
                    map={"quest_step": rows[-1].get("quest_step") if rows else None},
                    stop_reason=self.stop_reason or ("time_limit" if final and now >= self.end-10 else ""))
        publish_local(self.directory, data, live=not final)
        publish_local(HYBRID, data, live=not final)

    def auto(self) -> bool:
        """Switch on measured gameplay stalls only. Đổi lượt khi không có tiến triển đã đo."""
        self.sky.restore()
        started = time.monotonic()
        runner = MacOSGameAgentRunner(load_macos_profile(PROFILE), mode="live", enable_backend=False,
                                      target_fps=6., max_duration_minutes=max(.1, (self.end-started)/60))
        if self.sky.f9_only:
            # This monitor belongs to one runner. Chỉ thay đổi bộ nhận phím của lượt này.
            runner.takeover.toggle_keycode = None
            runner.takeover.emergency_keycode = 101
        outcome = "stop"

        def check(game: Campaign, focused: bool) -> bool:
            """Never navigate behind another app. Dừng nếu cửa sổ game mất tiêu điểm."""
            nonlocal outcome
            now = time.monotonic()
            if self.stop.is_set() or now >= self.end or not focused:
                outcome = "end" if now >= self.end else "stop"
                return True
            if game.survey.active or game.recovery.pending:
                if game.control_status != "AI_CONTROLLING":
                    outcome = "stop"
                    return True
                return False
            stats = game.stats()
            self.current = auto_row(stats)
            self.publish()
            outcome = decision(stats, now-(game.last_input or started), now-started, self.turn)
            return outcome != "continue"

        report = runner.run_live(start_active=True, handoff=check)
        self.current = {}
        if report.get("campaign"):
            self.turns.append(auto_row(report["campaign"], (report.get("sync") or {}).get("status")))
        self.deadline = 0.
        self.publish()
        if self.stop.is_set() or time.monotonic() >= self.end or outcome == "end":
            return False
        if outcome != "switch" or report.get("errors") or report.get("safety_pause") not in RETRY | {None}:
            if report.get("safety_pause") == "emergency_stop":
                self.halt("operator_f9")
                return False
            if report.get("safety_pause") == "operator_mouse_takeover":
                self.halt("operator_mouse_takeover")
                return False
            raise Review("auto_review")
        if report.get("safety_pause") == LOST:
            verify_scene(self.sky, wait_for_hud=True)
        return True

    def watch(self, seconds: float) -> float:
        """Observe Sky without sending game inputs. Không gửi lệnh game khi Skydive đang chơi."""
        observer = Observer()
        start = last = time.monotonic()
        # Full-size windows can hide the death panel. Nhật ký bổ sung những lần HUD bỏ sót.
        self.journal.poll(start, force=True)
        baseline = self.journal.summary()
        deaths = baseline.get("deaths") or 0
        camps = baseline.get("town_loads") or 0
        try:
            while not self.stop.is_set() and time.monotonic() < min(self.end, start+seconds):
                status = self.sky.call("status")
                if status["state"] in ("closed", "empty"):
                    break
                if status["state"] != "running":
                    raise Review("sky_" + status["state"])
                if observer.sample(tuple(status["rect"])):
                    last = time.monotonic()
                stats = observer.summary()
                self.current = sky_row(stats)
                self.publish()
                if stats["issue"] == "verification_required":
                    raise Review("verification_required")
                events = self.journal.summary()
                losses = (events.get("deaths") or 0) - deaths
                visits = (events.get("town_loads") or 0) - camps
                if time.monotonic()-last > 55 or max(losses, stats["deaths"]) >= 3 or visits >= 4:
                    break
                self.stop.wait(.95)
        finally:
            try:
                self.sky.release()
            finally:
                stats = observer.finish()
                self.turns.append(sky_row(stats))
                self.current = {}
                self.deadline = 0.
                self.publish()
        return float(stats["active_seconds"])

    def run(self) -> None:
        """Use AutoGame alone if Sky is unavailable. Tiếp tục AutoGame nếu Skydive không khởi động."""
        while not self.stop.is_set() and self.end-time.monotonic() > 10:
            if not self.auto() or self.stop.is_set() or self.end-time.monotonic() < 75:
                break
            seconds = min(self.turn, self.end-time.monotonic()-10)
            if self.sky.start(seconds, self.turns[-1].get("well_issue", "") != ""):
                duration = self.watch(seconds)
                if duration < 10 and not self.stop.is_set():
                    # Return promptly to the verified game. Không quy đổi thời gian chờ thành thời gian chơi.
                    self.stop.wait(2)
            else:
                self.stop.wait(3)


def auto_row(stats: dict[str, Any], sync: Optional[str] = None) -> dict[str, Any]:
    """Allowlist AutoGame measures. Chỉ giữ chỉ số cần thiết của lượt AutoGame."""
    return dict(owner="AutoGame", ledger=stats.get("ledger", {}), observed=stats.get("observed_seconds", 0), control=stats.get("control_seconds", 0),
                inputs=stats.get("inputs", 0), expired=stats.get("expired_frames", 0), combat=stats.get("combat_frames", 0),
                hud_deaths=stats.get("hud_deaths", 0), well_issue=stats.get("well", {}).get("issue", ""), sync=sync,
                quest_step=stats.get("map", {}).get("quest_step"))


def sky_row(stats: dict[str, Any]) -> dict[str, Any]:
    """Allowlist Skydive measures. Chỉ lưu thống kê có chuyển động đã kiểm tra."""
    return dict(owner="Skydive", observed=stats["active_seconds"], samples=stats["samples"],
                combat=stats["states"].get("COMBAT", 0), hud_deaths=stats["deaths"], sync=stats["sync"],
                quest_step=stats.get("quest_step"))


def launch(minutes: float = 720, turn_minutes: float = 25, *, helper: Optional[Path] = None,
           start: Optional[datetime] = None, prior: Sequence[dict[str, Any]] = (),
           owned: Optional[tuple[int, int, list[int]]] = None, sky_first: bool = False,
           f9_only: bool = False) -> None:
    """Acquire an exclusive local lock. Chỉ chạy một bộ điều phối cho hồ sơ này."""
    if not (0 < minutes <= 720 and 1 <= turn_minutes <= 720 and math.isfinite(minutes+turn_minutes)):
        raise ValueError("duration")
    HYBRID.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (HYBRID / "control.lock").open("a") as lock, tempfile.TemporaryDirectory() as cache:
        if fcntl is not None:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        else:
            import msvcrt
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        if helper is None:
            helper = Path(cache) / "bridge"
            subprocess.run(["/usr/bin/swiftc", "-module-cache-path", cache, str(Path(__file__).with_name("poe2_sky.swift")),
                            "-o", str(helper)], timeout=180, check=True)
        stop = threading.Event()
        sky = Sky(helper, stop, f9_only=f9_only)
        initial = sky.call("status")
        # Refuse to compete with independent live workers. Không tranh quyền với một lượt độc lập.
        probe = subprocess.run(["/usr/bin/pgrep", "-f", r"^[^ ]*[Pp]ython[0-9.]* .*[-]m nextai_macos( .*--mode live|[.]poe2_handoff_worker)"],
                               capture_output=True, timeout=3)
        if probe.returncode != 1 or probe.stderr:
            raise Review("auto_worker_present")
        if owned:
            sky.pid, sky.game, sky.anchor = owned
            if initial["pid"] != sky.pid or initial["game"] != sky.game or initial["state"] not in ("running", "empty"):
                raise Review("owner_changed")
        else:
            if initial["state"] != "closed" or initial["rect"][2:] != [960, 568]:
                raise Review("start_in_game")
            sky.anchor, sky.game = initial["rect"], initial["game"]
        run = Rotation(sky, start or datetime.now(), 60*minutes, 60*turn_minutes)
        run.turns.extend(prior)
        backend = NativeQuartzBackend()

        def listen() -> None:
            """Catch F8/F9 while observing as well. Nhận lệnh dừng kể cả trong lượt Skydive."""
            while not stop.wait(.05):
                reason = sky.stop_key(backend)
                if reason:
                    run.halt(reason)

        signal.signal(signal.SIGTERM, lambda *_: run.halt("system_sigterm"))
        signal.signal(signal.SIGINT, lambda *_: run.halt("system_sigint"))
        threading.Thread(target=listen, daemon=True).start()
        try:
            if owned:
                sky.release()
            if sky_first:
                verify_scene(sky)
                seconds = min(run.turn, run.end-time.monotonic())
                if seconds > 60 and sky.start(seconds, False):
                    run.watch(seconds)
            run.run()
        except Review as exc:
            run.issue = str(exc)
            raise
        except Exception as exc:
            run.issue = type(exc).__name__
            raise
        finally:
            stop.set()
            try:
                if sky.pid:
                    sky.release()
            finally:
                run.publish(final=True)
