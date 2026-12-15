#!/usr/bin/env bash
# NextAI AutoPlay Agent — macOS Unified Launcher
# Trình khởi chạy nhanh AI Agent trên macOS (Live Quartz / Dry-Run Replay / Auto-Click / Check Permissions)
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

if [[ -x "$SCRIPT_DIR/.venv/bin/python" ]]; then
  PY_BIN="$SCRIPT_DIR/.venv/bin/python"
else
  PY_BIN="${PYTHON_BIN:-python3}"
fi

export PYTHONPATH="$SCRIPT_DIR:${PYTHONPATH:-}"
exec "$PY_BIN" -B -m nextai_macos "$@"
