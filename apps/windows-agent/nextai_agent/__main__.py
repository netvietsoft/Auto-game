"""
CLI Entrypoint for NextAI Windows Hybrid AI Game Agent (`python -m nextai_agent`).
Điểm vào dòng lệnh cho AI Game Agent Lai 2 Tầng trên Windows.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Optional, Sequence

from .agent_runner import WindowsGameAgentRunner
from .profiles import list_available_profiles, load_game_profile
from .student_policy import train_student_from_jsonl


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Parse CLI arguments and start Live, Dry-Run Replay, or Classic Auto-Click mode.
    Phân tích tham số dòng lệnh và khởi chạy chế độ Live, Dry-Run Replay hoặc Auto-Click cổ điển.
    """
    parser = argparse.ArgumentParser(
        prog="nextai_agent",
        description="NextAI AutoPlay — Hybrid 2-Tier Windows AI Game Agent (Vision + Bezier Mouse + Scancode Keyboard)",
    )
    parser.add_argument(
        "--mode",
        choices=("live", "replay", "autoclick", "list-profiles", "train-student"),
        default="replay",
    )
    parser.add_argument("--profile", default="diablo4_arpg_farm", help="Profile ID or path to JSON profile")
    parser.add_argument("--video", default=None, help="Path to MP4 gameplay video for Dry-Run replay")
    parser.add_argument("--frames-dir", default=None, help="Path to folder of JPG/PNG frames for Dry-Run replay")
    parser.add_argument("--fps", type=float, default=2.0, help="Replay decode FPS or live loop FPS")
    parser.add_argument("--start-sec", type=float, default=0.0, help="Start timestamp in seconds for MP4 replay")
    parser.add_argument("--duration-sec", type=float, default=None, help="Clip duration in seconds for MP4 replay")
    parser.add_argument("--max-frames", type=int, default=None, help="Maximum frames/cycles to run (replay default: 40, live default: unlimited)")
    parser.add_argument("--backend-url", default="http://127.0.0.1:6000/api/v1", help="NextAI Backend Vision Gateway URL")
    parser.add_argument("--no-backend", action="store_true", help="Run 100% offline Tier-1 CV without Backend API")
    parser.add_argument("--backend-mode", choices=("auto", "offline_tactical"), default="auto")
    parser.add_argument("--provider", default=None, help="Optional preferred VLM provider (gemini|openai|xai)")
    parser.add_argument("--student-model", default=None, help="Path to trained DistilledStudentPolicy JSON model")
    parser.add_argument("--record-demos", default=None, help="Path to JSONL output file to record Teacher/Human demos")
    parser.add_argument("--demos", nargs="+", default=None, help="Input JSONL file(s) for --mode train-student")
    parser.add_argument("--model-out", default=None, help="Output path for trained Student model JSON")
    parser.add_argument("--epochs", type=int, default=220, help="Training epochs for --mode train-student")
    parser.add_argument("--ui", action="store_true", help="Open live Groktimus-style Cyber Neon Actions panel")
    parser.add_argument("--start-active", action="store_true", help="Start live mode in AI_CONTROLLING (default: HUMAN_CONTROL)")
    parser.add_argument("--allow-any-window", action="store_true", help="Bypass process-name filter in FocusGuard (for testing)")
    parser.add_argument("--report-out", default=None, help="Save JSON execution report to path")
    parser.add_argument("--preview-png-out", default=None, help="Save rendered Game + Actions Telemetry preview PNG")

    args = parser.parse_args(argv)

    if args.mode == "list-profiles":
        print(json.dumps(list_available_profiles(), indent=2, ensure_ascii=False))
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

    profile_id = "classic_autoclick" if (args.mode == "autoclick" and args.profile == "diablo4_arpg_farm") else args.profile
    profile = load_game_profile(profile_id)

    runner = WindowsGameAgentRunner(
        profile=profile,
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
