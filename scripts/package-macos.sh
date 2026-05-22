#!/usr/bin/env bash
# Package a portable macOS app folder (no Tauri/Rust required).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DIST="$ROOT/dist/StudyPlanGenerator-macOS"
API_DIR="$ROOT/services/planner-api"

rm -rf "$DIST"
mkdir -p "$DIST/app/ui" "$DIST/app/planner-api" "$DIST/data" "$DIST/templates"

cp -R "$ROOT/apps/desktop/dist/"* "$DIST/app/ui/"
cp -R "$API_DIR/app" "$DIST/app/planner-api/"
cp "$API_DIR/requirements.txt" "$DIST/app/planner-api/"
python3 -m venv "$DIST/venv"
"$DIST/venv/bin/pip" install -q -r "$API_DIR/requirements.txt"

if [ -f "$ROOT/templates/study_plan_template.pdf" ]; then
  cp "$ROOT/templates/study_plan_template.pdf" "$DIST/templates/"
fi

cat > "$DIST/StudyPlanGenerator.command" << 'LAUNCHER'
#!/usr/bin/env bash
DIR="$(cd "$(dirname "$0")" && pwd)"
export PYTHONPATH="$DIR/app/planner-api"
export STUDYPLAN_DATABASE_URL="sqlite:///$DIR/data/studyplanner.db"
export STUDYPLAN_TEMPLATE_PATH="$DIR/templates/study_plan_template.pdf"
cd "$DIR"
"$DIR/venv/bin/python" -m uvicorn app.main:app --host 127.0.0.1 --port 8787 --app-dir "$DIR/app/planner-api" &
sleep 2
open "http://127.0.0.1:8787"
wait
LAUNCHER
chmod +x "$DIST/StudyPlanGenerator.command"

echo "Packaged to $DIST"
echo "Run: open $DIST/StudyPlanGenerator.command"
