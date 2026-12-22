#!/usr/bin/env bash
set -euo pipefail

# One-command launcher for the EyeROV Equipment Tracker demo.
# Usage:
#   ./run_demo.sh           # Runs locally with Python virtual environment
#   ./run_demo.sh --docker  # Builds and runs inside Docker

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PORT="${PORT:-8000}"
URL="http://localhost:${PORT}"

if [[ "${1:-}" == "--docker" ]]; then
  echo "Starting EyeROV Equipment Tracker with Docker..."
  cd "$APP_DIR"
  if docker compose version >/dev/null 2>&1; then
    docker compose up --build
  else
    docker build -t eyerov-equipment-tracker .
    docker run --rm -p "${PORT}:8000" -v "$APP_DIR/data:/app/data" eyerov-equipment-tracker
  fi
  exit 0
fi

cd "$APP_DIR"

if ! command -v python3 >/dev/null 2>&1; then
  echo "Error: python3 is not installed. Please install Python 3.10+ or run ./run_demo.sh --docker"
  exit 1
fi

if [[ ! -d ".venv" ]]; then
  echo "Creating Python virtual environment (.venv)..."
  python3 -m venv .venv
fi

# shellcheck disable=SC1091
source ".venv/bin/activate"

echo "Installing dependencies..."
pip install --quiet --upgrade pip
pip install --quiet -r requirements.txt

echo ""
echo "====================================================="
echo "  EyeROV Equipment Tracker is starting!"
echo "  App URL:   ${URL}"
echo "  API Docs:  ${URL}/docs"
echo "  Login:     operator / eyerov123   (or admin / admin123)"
echo ""
echo "  TIP FOR VIDEO DEMO:"
echo "  Open ${URL} in TWO browser windows side by side."
echo "  Change any item's status in one tab -> watch the"
echo "  other tab update instantly via WebSockets!"
echo "====================================================="
echo ""

# Best-effort open browser on macOS/Linux desktop (ignored in headless environments)
if command -v open >/dev/null 2>&1; then
  (sleep 1.5 && open "$URL") >/dev/null 2>&1 &
elif command -v xdg-open >/dev/null 2>&1 && [[ -n "${DISPLAY:-}" ]]; then
  (sleep 1.5 && xdg-open "$URL") >/dev/null 2>&1 &
fi

exec uvicorn backend.main:app --host 0.0.0.0 --port "$PORT" --reload
