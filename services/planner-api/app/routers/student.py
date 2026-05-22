from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.database import get_db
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

router = APIRouter(prefix="/api/student", tags=["student"])


@router.get("/programs", response_model=list[ProgramOut])
def list_programs(db: Session = Depends(get_db)):
    return db.query(models.Program).all()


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
    return solve_plans(db, req)


@router.post("/export-pdf")
def export_pdf(payload: PdfExportIn, db: Session = Depends(get_db)):
    mappings = db.query(models.PdfFieldMapping).all()
    pdf_bytes = export_plan_pdf(payload, mappings)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=study_plan.pdf"},
    )


@router.get("/pdf-fields")
def pdf_fields():
    from app.config import settings

    return {"fields": discover_pdf_fields(settings.template_path)}
