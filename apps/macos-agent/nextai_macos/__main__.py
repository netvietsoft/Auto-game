"""
CLI Entrypoint for NextAI macOS Hybrid AI Game & Desktop Agent (`python3 -m nextai_macos`).
Điểm vào dòng lệnh cho AI Agent Lai 2 Tầng trên macOS.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Optional, Sequence

from .core_loader import list_macos_profiles, load_macos_profile
from .macos_permissions import check_macos_permissions, open_privacy_settings
from .macos_runner import MacOSGameAgentRunner


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Parse CLI arguments and run macOS Live, Dry-Run Replay, Auto-Click, or Permission Check."""
    parser = argparse.ArgumentParser(
        prog="nextai_macos",
        description="NextAI AutoPlay — macOS Hybrid 2-Tier AI Game & Desktop Agent (Quartz CGEvent + Retina Vision)",
    )
    parser.add_argument(
        "--mode",
        choices=("live", "replay", "autoclick", "list-profiles", "check-permissions"),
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
    parser.add_argument("--no-backend", action="store_true", help="Run 100% offline Tier-1 CV without Backend API")
    parser.add_argument("--backend-mode", choices=("auto", "offline_tactical"), default="auto")
    parser.add_argument("--provider", default=None, help="Optional preferred VLM provider (gemini|openai|xai)")
    parser.add_argument("--ui", action="store_true", help="Open live Cyber Neon Actions telemetry window")
    parser.add_argument("--start-active", action="store_true", help="Start live mode in AI_CONTROLLING (default: HUMAN_CONTROL)")
    parser.add_argument("--allow-any-window", action="store_true", help="Bypass app/title filter in FocusGuard")
    parser.add_argument("--open-settings", action="store_true", help="Open macOS Privacy & Security settings if missing permissions")
    parser.add_argument("--report-out", default=None, help="Save JSON execution report to path")
    parser.add_argument("--preview-png-out", default=None, help="Save rendered Actions Telemetry proof PNG")

    args = parser.parse_args(argv)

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

    profile_id = "macos_classic_autoclick" if (args.mode == "autoclick" and args.profile == "macos_web_news_reader") else args.profile
    profile = load_macos_profile(profile_id)

    runner = MacOSGameAgentRunner(
        profile=profile,
        mode=args.mode,
        backend_url=args.backend_url,
        enable_backend=not args.no_backend,
        backend_mode=args.backend_mode,
        provider=args.provider,
        show_ui=bool(args.ui),
        target_fps=args.fps if args.mode != "replay" else 10.0,
        allow_any_window=bool(args.allow_any_window),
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
