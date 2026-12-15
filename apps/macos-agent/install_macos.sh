#!/usr/bin/env bash
# NextAI AutoPlay Agent — macOS Installer (Apple Silicon M1-M4 & Intel x86_64)
# Trình cài đặt tự động môi trường chạy NextAI AI Game Agent trên macOS
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "=== NextAI AutoPlay Agent — macOS Setup ==="
if [[ "$(uname -s)" != "Darwin" ]]; then
  echo "[WARN] Current host is $(uname -s), not macOS. Continuing virtual environment setup for Dry-Run/CI."
fi

PYTHON_BIN="${PYTHON_BIN:-python3}"
if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  echo "[ERROR] python3 not found. Install via Homebrew: brew install python python-tk ffmpeg"
  exit 1
fi

echo "[1/4] Python: $($PYTHON_BIN --version) ($(uname -m))"

if [[ ! -d ".venv" ]]; then
  echo "[2/4] Creating isolated virtual environment (.venv)..."
  "$PYTHON_BIN" -m venv .venv
fi

# shellcheck disable=SC1091
source .venv/bin/activate
echo "[3/4] Installing lightweight CV dependencies (Pillow, NumPy)..."
python -m pip install --upgrade pip >/dev/null
python -m pip install -r requirements.txt

echo "[4/4] Checking macOS TCC Privacy Permissions (Accessibility + Screen Recording)..."
python -B -m nextai_macos --mode check-permissions || true

echo ""
echo "Setup complete! Next steps on macOS:"
echo "  1) Grant Accessibility & Screen Recording to Terminal (or built .app):"
echo "     ./run_agent.sh --mode check-permissions --open-settings"
echo "  2) Test Live News Reader on Safari / Chrome / Arc:"
echo "     ./run_agent.sh --mode live --profile macos_web_news_reader --fps 0.65 --ui --no-backend"
echo "  3) Test Live ARPG Gaming:"
echo "     ./run_agent.sh --mode live --profile macos_arpg_farm --ui"
