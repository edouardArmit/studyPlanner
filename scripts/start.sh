#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
API_DIR="$ROOT/services/planner-api"
VENV="$API_DIR/.venv"

if [ ! -d "$VENV" ]; then
  python3 -m venv "$VENV"
  "$VENV/bin/pip" install -q -r "$API_DIR/requirements.txt"
fi

# Copy PDF template if available
TEMPLATE_SRC="$HOME/Downloads/2BP16OPN9_StudyPlanTemplate.pdf"
if [ -f "$TEMPLATE_SRC" ] && [ ! -f "$ROOT/templates/study_plan_template.pdf" ]; then
  mkdir -p "$ROOT/templates"
  cp "$TEMPLATE_SRC" "$ROOT/templates/study_plan_template.pdf"
  echo "Copied study plan PDF template."
fi

export PYTHONPATH="$API_DIR"
export STUDYPLAN_DATABASE_URL="sqlite:///$ROOT/data/studyplanner.db"

# Stop any previous instance on the same port (stale code causes "Not Found" errors)
if lsof -ti:8787 >/dev/null 2>&1; then
  echo "Stopping previous server on port 8787…"
  lsof -ti:8787 | xargs kill 2>/dev/null || true
  sleep 1
fi

echo "Starting Study Plan Generator at http://127.0.0.1:8787"
"$VENV/bin/python" -m uvicorn app.main:app --host 127.0.0.1 --port 8787 --app-dir "$API_DIR" &
PID=$!
sleep 2

if command -v open >/dev/null 2>&1; then
  open "http://127.0.0.1:8787"
elif command -v xdg-open >/dev/null 2>&1; then
  xdg-open "http://127.0.0.1:8787"
fi

wait $PID
