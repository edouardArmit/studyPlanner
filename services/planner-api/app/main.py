from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import ROOT, settings
from app.database import init_db
from app.routers import admin, student
from app.seed import load_seed

STATIC_DIR = ROOT / "apps" / "desktop" / "dist"

app = FastAPI(title="Study Plan Generator", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(admin.router)
app.include_router(student.router)


@app.on_event("startup")
def startup():
    Path(ROOT / "data").mkdir(parents=True, exist_ok=True)
    Path(ROOT / "templates").mkdir(parents=True, exist_ok=True)
    init_db()
    from app.database import SessionLocal

    from app import models as m

    db = SessionLocal()
    try:
        program = db.query(m.Program).first()
        needs_seed = program is None
        if program:
            core_count = db.query(m.ProgramCourse).filter_by(program_id=program.id, role="core").count()
            major_count = db.query(m.Major).filter_by(program_id=program.id).count()
            needs_seed = core_count == 0 or major_count == 0
        if needs_seed:
            load_seed(db)
    finally:
        db.close()


@app.get("/api/health")
def health():
    return {"status": "ok", "program": "BP162P23"}


if STATIC_DIR.exists():
    app.mount("/", StaticFiles(directory=str(STATIC_DIR), html=True), name="static")


def run():
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=False,
    )


if __name__ == "__main__":
    run()
