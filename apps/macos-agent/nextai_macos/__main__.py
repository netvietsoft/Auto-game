"""
CLI Entrypoint for NextAI macOS Hybrid AI Game & Desktop Agent (`python3 -m nextai_macos`).
Điểm vào dòng lệnh cho AI Agent Lai 2 Tầng trên macOS.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Optional, Sequence

from .core_loader import list_macos_profiles, load_macos_profile, train_student_from_jsonl
from .macos_permissions import check_macos_permissions, open_privacy_settings
from .macos_runner import MacOSGameAgentRunner
from .poe2_session import CampaignOptions
from .poe2_route import DESTINATIONS


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Parse CLI arguments and run macOS Live, Dry-Run Replay, Auto-Click, or Permission Check."""
    parser = argparse.ArgumentParser(
        prog="nextai_macos",
        description="NextAI AutoPlay — macOS Hybrid 2-Tier AI Game & Desktop Agent (Quartz CGEvent + Retina Vision)",
    )
    parser.add_argument(
        "--mode",
        choices=("live", "replay", "autoclick", "list-profiles", "check-permissions", "train-student"),
        default="check-permissions",
    )
    parser.add_argument("--profile", default="macos_web_news_reader", help="Profile ID or path to JSON profile")
    parser.add_argument("--video", default=None, help="Path to MP4 gameplay video for Dry-Run replay")
    parser.add_argument("--frames-dir", default=None, help="Path to folder of JPG/PNG frames for Dry-Run replay")
    parser.add_argument("--fps", type=float, default=2.0, help="Replay decode FPS or live loop FPS")
    parser.add_argument("--start-sec", type=float, default=0.0, help="Start timestamp in seconds for MP4 replay")
    parser.add_argument("--duration-sec", type=float, default=None, help="Clip duration in seconds for MP4 replay")
    parser.add_argument("--max-frames", type=int, default=None, help="Max frames/cycles (replay default: 40)")
    parser.add_argument("--backend-url", default="http://127.0.0.1:6000/api/v1", help="NextAI Backend Vision Gateway URL")
    parser.add_argument("--no-backend", action="store_true", help="Use local Tier-1 vision without the backend API")
    parser.add_argument("--backend-mode", choices=("auto", "offline_tactical"), default="auto")
    parser.add_argument("--provider", default=None, help="Optional preferred VLM provider (gemini|openai|xai)")
    parser.add_argument("--student-model", default=None, help="Path to trained DistilledStudentPolicy JSON model")
    parser.add_argument("--record-demos", default=None, help="Path to JSONL output file to record demos")
    parser.add_argument("--demos", nargs="+", default=None, help="Input JSONL file(s) for --mode train-student")
    parser.add_argument("--model-out", default=None, help="Output path for trained Student model JSON")
    parser.add_argument("--epochs", type=int, default=220, help="Training epochs for --mode train-student")
    parser.add_argument("--ui", action="store_true", help="Open live Cyber Neon Actions telemetry window")
    parser.add_argument("--start-active", action="store_true", help="Start live mode in AI_CONTROLLING (default: HUMAN_CONTROL)")
    parser.add_argument("--allow-any-window", action="store_true", help="Bypass app/title filter in FocusGuard")
    parser.add_argument("--open-settings", action="store_true", help="Open macOS Privacy & Security settings if missing permissions")
    parser.add_argument("--report-out", default=None, help="Save JSON execution report to path")
    parser.add_argument("--preview-png-out", default=None, help="Save rendered Actions Telemetry proof PNG")

    # Session features are exclusive to the observed HUD. Chỉ bật với đúng hồ sơ PoE 2 trên Mac.
    parser.add_argument("--quest-destination", choices=DESTINATIONS, help="Prioritize an active travel quest")
    parser.add_argument("--auto-equip", action="store_true", help="Fill verified empty defensive slots")
    parser.add_argument("--upgrade-skill", choices=("Earthquake", "Rolling Slam"),
                        help="Allow one level-2 skill gem attempt for this skill")
    parser.add_argument("--sync-experience", action=argparse.BooleanOptionalAction, default=None,
                        help="Sync checked counters after live play, overriding this checkout's preference")
    parser.add_argument("--reopen-game", action="store_true", help="Reopen the native client once after a confirmed exit")
    parser.add_argument("--no-auto-well", action="store_true", help="Disable automatic portal and Well recovery")
    parser.add_argument("--no-inventory-scan", action="store_true", help="Do not open the bag to audit loot in town")
    report = parser.add_mutually_exclusive_group()
    report.add_argument("--dashboard-dir", type=Path, help="Local folder for live index.html and summary.json")
    report.add_argument("--no-dashboard", action="store_true", help="Disable periodic live dashboard writes")
    parser.add_argument("--no-campaign", action="store_true", help="Use the previous Mac decision loop")
    parser.add_argument("--max-minutes", type=float, default=240.0, help="Live session limit, up to 24 hours")
    args = parser.parse_args(argv)
    if not 0 < args.max_minutes <= 1440:
        parser.error("--max-minutes must be greater than zero and at most 1440")

    if args.mode == "check-permissions":
        perms = check_macos_permissions()
        if args.open_settings and perms["is_macos"]:
            if not perms["accessibility_trusted"]:
                open_privacy_settings("accessibility")
            if not perms["screen_recording_granted"]:
                open_privacy_settings("screen_recording")
        print(json.dumps(perms, indent=2, ensure_ascii=False))
        return 0 if perms["ready_for_live"] or not perms["is_macos"] else 2

    if args.mode == "list-profiles":
        print(json.dumps(list_macos_profiles(), indent=2, ensure_ascii=False))
        return 0

    if args.mode == "train-student":
        if not args.demos or not args.model_out:
            parser.error("--mode train-student requires --demos <file.jsonl...> and --model-out <model.json>")
        metrics = train_student_from_jsonl(
            jsonl_paths=[Path(p) for p in args.demos],
            out_model_path=Path(args.model_out),
            profile_id=args.profile,
            epochs=args.epochs,
        )
        print(json.dumps(metrics, indent=2, ensure_ascii=False))
        return 0

    profile_id = "macos_classic_autoclick" if (args.mode == "autoclick" and args.profile == "macos_web_news_reader") else args.profile
    profile = load_macos_profile(profile_id)

    if (args.quest_destination or args.auto_equip or args.upgrade_skill or args.sync_experience) and (
        profile.profile_id != "poe2_click_to_move" or args.no_campaign or args.mode == "autoclick"
    ):
        parser.error("Campaign flags require poe2_click_to_move in replay or live mode")
    if (args.dashboard_dir or args.no_dashboard or args.no_auto_well or args.no_inventory_scan) and (
        args.no_campaign or profile.profile_id != "poe2_click_to_move" or args.mode == "autoclick"
        or (args.dashboard_dir and args.mode != "live")
    ):
        parser.error("Use a PoE 2 click campaign and a live session for dashboard output")
    if args.reopen_game and (args.mode != "live" or args.no_campaign or profile.profile_id != "poe2_click_to_move"):
        parser.error("--reopen-game requires the live PoE 2 click campaign")
    if args.mode == "replay" and args.sync_experience:
        parser.error("Replay cannot publish data")
    if profile.profile_id == "poe2_click_to_move" and args.allow_any_window and args.mode == "live":
        parser.error("PoE 2 live control requires window verification")
    runner = MacOSGameAgentRunner(
        profile=profile,
        max_duration_minutes=args.max_minutes,
        campaign_options=CampaignOptions(not args.no_campaign, args.quest_destination, args.auto_equip,
                                         args.upgrade_skill, args.sync_experience, args.reopen_game,
                                         auto_well=not args.no_auto_well, inventory_scan=not args.no_inventory_scan,
                                         dashboard=not args.no_dashboard, dashboard_dir=args.dashboard_dir),
        mode=args.mode,
        backend_url=args.backend_url,
        enable_backend=not args.no_backend,
        backend_mode=args.backend_mode,
        provider=args.provider,
        show_ui=bool(args.ui),
        target_fps=args.fps if args.mode != "replay" else 10.0,
        allow_any_window=bool(args.allow_any_window),
        student_model_path=Path(args.student_model) if args.student_model else None,
        record_demos_path=Path(args.record_demos) if args.record_demos else None,
    )

    if args.mode == "replay":
        res = runner.run_replay(
            video_path=Path(args.video) if args.video else None,
            frames_dir=Path(args.frames_dir) if args.frames_dir else None,
            fps=args.fps,
            start_sec=args.start_sec,
            duration_sec=args.duration_sec,
            max_frames=args.max_frames if args.max_frames is not None else 40,
            report_out=Path(args.report_out) if args.report_out else None,
            preview_png_out=Path(args.preview_png_out) if args.preview_png_out else None,
        )
    else:
        res = runner.run_live(
            start_active=bool(args.start_active),
            max_cycles=args.max_frames,
            report_out=Path(args.report_out) if args.report_out else None,
            preview_png_out=Path(args.preview_png_out) if args.preview_png_out else None,
        )

    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
