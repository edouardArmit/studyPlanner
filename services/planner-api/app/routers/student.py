from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core_layout import load_core_layout, template_course_codes
from app.database import get_db
from app.csv_export import export_plan_csv
from app.pdf_export import discover_pdf_fields, export_plan_pdf
from app.schemas import (
    MajorOut,
    MinorOut,
    PlanRequestIn,
    PlanSolveOut,
    PdfExportIn,
    ProgramOut,
)
from app.solver import solve_plans
from app import models
from app.seed import load_seed

router = APIRouter(prefix="/api/student", tags=["student"])


@router.get("/programs", response_model=list[ProgramOut])
def list_programs(db: Session = Depends(get_db)):
    return db.query(models.Program).all()


@router.post("/ensure-seed")
def ensure_seed(db: Session = Depends(get_db)):
    """Load BP162 sample data if the database is empty or incomplete."""
    program = db.query(models.Program).first()
    if program:
        core_count = (
            db.query(models.ProgramCourse)
            .filter_by(program_id=program.id, role="core")
            .count()
        )
        major_count = db.query(models.Major).filter_by(program_id=program.id).count()
        if core_count > 0 and major_count > 0:
            return {"status": "already_loaded", "program_code": program.code}
    return load_seed(db)


@router.get("/programs/{program_id}/majors", response_model=list[MajorOut])
def list_majors(program_id: int, db: Session = Depends(get_db)):
    majors = db.query(models.Major).filter(models.Major.program_id == program_id).all()
    return [
        MajorOut(
            id=m.id,
            program_id=m.program_id,
            name=m.name,
            kind=m.kind,
            course_ids=[mc.course_id for mc in m.courses],
        )
        for m in majors
    ]


@router.get("/programs/{program_id}/minors", response_model=list[MinorOut])
def list_minors(program_id: int, db: Session = Depends(get_db)):
    minors = db.query(models.Minor).filter(models.Minor.program_id == program_id).all()
    return [
        MinorOut(
            id=m.id,
            program_id=m.program_id,
            name=m.name,
            kind=m.kind,
            course_ids=[mc.course_id for mc in m.courses],
        )
        for m in minors
    ]


@router.get("/core-layout")
def get_core_layout(db: Session = Depends(get_db)):
    from app.schemas import CourseOut

    rows = load_core_layout()
    codes = template_course_codes(rows)
    db_courses = {
        c.code: c
        for c in db.query(models.Course).filter(models.Course.code.in_(codes)).all()
    } if codes else {}

    template_courses = []
    for code in codes:
        if code in db_courses:
            template_courses.append(CourseOut.model_validate(db_courses[code]))
        else:
            template_courses.append(
                CourseOut(id=0, code=code, title=code, credit_points=12, course_guide_url=None)
            )

    total_core_cp = sum(12 for row in rows for code in row.slots if code)
    return {
        "duration_years": 3,
        "semester_count": len(rows),
        "total_core_credit_points": total_core_cp,
        "semesters": [r.model_dump() for r in rows],
        "template_courses": [c.model_dump() for c in template_courses],
    }


@router.get("/majors/{major_id}/courses")
def major_courses(major_id: int, db: Session = Depends(get_db)):
    from app.schemas import CourseOut

    major = db.get(models.Major, major_id)
    if not major:
        return []
    return [CourseOut.model_validate(mc.course) for mc in major.courses]


@router.get("/minors/{minor_id}/courses")
def minor_courses(minor_id: int, db: Session = Depends(get_db)):
    from app.schemas import CourseOut

    minor = db.get(models.Minor, minor_id)
    if not minor:
        return []
    return [CourseOut.model_validate(mc.course) for mc in minor.courses]


@router.get("/programs/{program_id}/courses")
def list_program_courses(program_id: int, db: Session = Depends(get_db)):
    from app.schemas import CourseOut

    course_ids: set[int] = set()
    for pc in (
        db.query(models.ProgramCourse)
        .filter(models.ProgramCourse.program_id == program_id)
        .all()
    ):
        course_ids.add(pc.course_id)
    for m in db.query(models.Major).filter(models.Major.program_id == program_id).all():
        for mc in m.courses:
            course_ids.add(mc.course_id)
    courses = db.query(models.Course).filter(models.Course.id.in_(course_ids)).all()
    return [CourseOut.model_validate(c) for c in courses]


@router.post("/solve", response_model=PlanSolveOut)
def solve(req: PlanRequestIn, db: Session = Depends(get_db)):
    if not db.get(models.Program, req.program_id):
        return PlanSolveOut(plans=[], diagnostics=["Program not found. Reload seed data from Admin."])
    return solve_plans(db, req)


@router.post("/export-pdf")
def export_pdf(payload: PdfExportIn, db: Session = Depends(get_db)):
    mappings = db.query(models.PdfFieldMapping).all()
    try:
        pdf_bytes = export_plan_pdf(payload, mappings)
    except Exception as exc:
        from fastapi import HTTPException

        raise HTTPException(status_code=500, detail=f"PDF export failed: {exc}") from exc
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=study_plan.pdf"},
    )


@router.post("/export-csv")
def export_csv(payload: PdfExportIn):
    csv_bytes = export_plan_csv(payload)
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=study_plan.csv"},
    )


@router.get("/pdf-fields")
def pdf_fields():
    from app.config import settings

    return {"fields": discover_pdf_fields(settings.template_path)}
