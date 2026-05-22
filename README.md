# Study Plan Generator (BP162P23)

Local application for RMIT SCT academics and students to generate ranked semester study plans and export PDF study plans.

## Features

- **Student wizard** — 3/4 year duration, major or two-minor path, credit transfer (completed courses), ranked plan suggestions
- **Semester view** — year × semester grid matching the SCT project brief
- **PDF export** — fills AcroForm template when present, otherwise generates a fallback PDF
- **Admin UI** — courses, core program structure, majors/minors, prerequisites (AND/OR), offerings, JSON import/export
- **Constraint solver** — OR-Tools CP-SAT with prerequisite and offering rules

## Quick start

```bash
chmod +x scripts/start.sh
./scripts/start.sh
```

Opens http://127.0.0.1:8787 in your browser. Default admin password: `admin` (set `STUDYPLAN_ADMIN_PASSWORD` to change).

Place the official fillable PDF at `templates/study_plan_template.pdf` (the start script copies from `~/Downloads/2BP16OPN9_StudyPlanTemplate.pdf` if found).

## Project layout

```
study-plan-generator/
  apps/desktop/dist/     # Web UI (served by API; Tauri wrapper optional)
  services/planner-api/  # FastAPI + SQLite + solver + PDF
  data/seed/bp162.json   # BP162P23 Cyber Security subset seed
  templates/             # AcroForm PDF template
  scripts/               # start.sh, package-macos.sh, package-windows.bat
```

## Packaging (portable local app)

**macOS:**

```bash
chmod +x scripts/package-macos.sh
./scripts/package-macos.sh
open dist/StudyPlanGenerator-macOS/StudyPlanGenerator.command
```

**Windows:** run `scripts\package-windows.bat`, then `StudyPlanGenerator.bat`.

## Optional Tauri desktop shell

If Node.js and Rust are installed:

```bash
cd apps/desktop
npm install
npm run tauri build
```

The API must be running or bundled as a sidecar (see `apps/desktop/src-tauri/tauri.conf.json`).

## Environment variables

| Variable | Default |
|----------|---------|
| `STUDYPLAN_DATABASE_URL` | `sqlite:///<project>/data/studyplanner.db` |
| `STUDYPLAN_TEMPLATE_PATH` | `<project>/templates/study_plan_template.pdf` |
| `STUDYPLAN_ADMIN_PASSWORD` | `admin` |

## API docs

With the server running: http://127.0.0.1:8787/docs
