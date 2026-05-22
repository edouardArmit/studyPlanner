from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app import models
from app.config import settings
from app.database import get_db
from app.prereq_tree import delete_prereq_tree, get_prereq_root, save_prereq_tree
from app.schemas import (
    CourseIn,
    CourseOut,
    ImportExportBundle,
    MajorIn,
    MajorOut,
    MinorIn,
    MinorOut,
    OfferingIn,
    OfferingOut,
    PrereqTreeIn,
    ProgramCourseOut,
    ProgramOut,
)

router = APIRouter(prefix="/api/admin", tags=["admin"])


def _check_admin(x_admin_password: Optional[str] = Header(default=None)):
    if x_admin_password != settings.admin_password:
        raise HTTPException(status_code=403, detail="Admin password required")


@router.get("/programs", response_model=list[ProgramOut])
def list_programs(db: Session = Depends(get_db)):
    return db.query(models.Program).all()


@router.get("/programs/{program_id}/structure")
def program_structure(program_id: int, db: Session = Depends(get_db)):
    pcs = (
        db.query(models.ProgramCourse)
        .filter(models.ProgramCourse.program_id == program_id)
        .all()
    )
    return {
        "program_courses": [
            ProgramCourseOut(
                id=pc.id,
                course_id=pc.course_id,
                role=pc.role,
                course=CourseOut.model_validate(pc.course),
            )
            for pc in pcs
        ]
    }


@router.post("/programs/{program_id}/core/{course_id}")
def add_core(
    program_id: int,
    course_id: int,
    db: Session = Depends(get_db),
    _: None = Depends(_check_admin),
):
    existing = (
        db.query(models.ProgramCourse)
        .filter(
            models.ProgramCourse.program_id == program_id,
            models.ProgramCourse.course_id == course_id,
        )
        .first()
    )
    if existing:
        existing.role = "core"
    else:
        db.add(models.ProgramCourse(program_id=program_id, course_id=course_id, role="core"))
    db.commit()
    return {"ok": True}


@router.delete("/programs/{program_id}/core/{course_id}")
def remove_core(
    program_id: int,
    course_id: int,
    db: Session = Depends(get_db),
    _: None = Depends(_check_admin),
):
    db.query(models.ProgramCourse).filter(
        models.ProgramCourse.program_id == program_id,
        models.ProgramCourse.course_id == course_id,
    ).delete()
    db.commit()
    return {"ok": True}


@router.get("/courses", response_model=list[CourseOut])
def list_courses(db: Session = Depends(get_db)):
    return db.query(models.Course).order_by(models.Course.code).all()


@router.post("/courses", response_model=CourseOut)
def create_course(
    payload: CourseIn,
    db: Session = Depends(get_db),
    _: None = Depends(_check_admin),
):
    if db.query(models.Course).filter(models.Course.code == payload.code).first():
        raise HTTPException(400, "Course code already exists")
    c = models.Course(**payload.model_dump())
    db.add(c)
    db.commit()
    db.refresh(c)
    return c


@router.put("/courses/{course_id}", response_model=CourseOut)
def update_course(
    course_id: int,
    payload: CourseIn,
    db: Session = Depends(get_db),
    _: None = Depends(_check_admin),
):
    c = db.get(models.Course, course_id)
    if not c:
        raise HTTPException(404, "Course not found")
    for k, v in payload.model_dump().items():
        setattr(c, k, v)
    db.commit()
    db.refresh(c)
    return c


@router.delete("/courses/{course_id}")
def delete_course(
    course_id: int,
    db: Session = Depends(get_db),
    _: None = Depends(_check_admin),
):
    c = db.get(models.Course, course_id)
    if not c:
        raise HTTPException(404, "Course not found")
    db.delete(c)
    db.commit()
    return {"ok": True}


@router.get("/programs/{program_id}/majors", response_model=list[MajorOut])
def list_majors(program_id: int, db: Session = Depends(get_db)):
    majors = db.query(models.Major).filter(models.Major.program_id == program_id).all()
    result = []
    for m in majors:
        ids = [mc.course_id for mc in m.courses]
        result.append(
            MajorOut(id=m.id, program_id=m.program_id, name=m.name, kind=m.kind, course_ids=ids)
        )
    return result


@router.post("/programs/{program_id}/majors", response_model=MajorOut)
def create_major(
    program_id: int,
    payload: MajorIn,
    db: Session = Depends(get_db),
    _: None = Depends(_check_admin),
):
    m = models.Major(program_id=program_id, name=payload.name, kind=payload.kind)
    db.add(m)
    db.flush()
    mandatory = set(payload.mandatory_course_ids)
    for cid in payload.course_ids:
        db.add(
            models.MajorCourse(
                major_id=m.id, course_id=cid, is_mandatory=cid in mandatory
            )
        )
    db.commit()
    return MajorOut(
        id=m.id,
        program_id=m.program_id,
        name=m.name,
        kind=m.kind,
        course_ids=payload.course_ids,
    )


@router.put("/majors/{major_id}", response_model=MajorOut)
def update_major(
    major_id: int,
    payload: MajorIn,
    db: Session = Depends(get_db),
    _: None = Depends(_check_admin),
):
    m = db.get(models.Major, major_id)
    if not m:
        raise HTTPException(404, "Major not found")
    m.name = payload.name
    m.kind = payload.kind
    db.query(models.MajorCourse).filter(models.MajorCourse.major_id == major_id).delete()
    mandatory = set(payload.mandatory_course_ids)
    for cid in payload.course_ids:
        db.add(
            models.MajorCourse(
                major_id=major_id, course_id=cid, is_mandatory=cid in mandatory
            )
        )
    db.commit()
    return MajorOut(
        id=m.id,
        program_id=m.program_id,
        name=m.name,
        kind=m.kind,
        course_ids=payload.course_ids,
    )


@router.delete("/majors/{major_id}")
def delete_major(
    major_id: int,
    db: Session = Depends(get_db),
    _: None = Depends(_check_admin),
):
    db.query(models.MajorCourse).filter(models.MajorCourse.major_id == major_id).delete()
    db.query(models.Major).filter(models.Major.id == major_id).delete()
    db.commit()
    return {"ok": True}


@router.get("/programs/{program_id}/minors", response_model=list[MinorOut])
def list_minors(program_id: int, db: Session = Depends(get_db)):
    minors = db.query(models.Minor).filter(models.Minor.program_id == program_id).all()
    result = []
    for m in minors:
        ids = [mc.course_id for mc in m.courses]
        result.append(
            MinorOut(id=m.id, program_id=m.program_id, name=m.name, kind=m.kind, course_ids=ids)
        )
    return result


@router.post("/programs/{program_id}/minors", response_model=MinorOut)
def create_minor(
    program_id: int,
    payload: MinorIn,
    db: Session = Depends(get_db),
    _: None = Depends(_check_admin),
):
    m = models.Minor(program_id=program_id, name=payload.name, kind=payload.kind)
    db.add(m)
    db.flush()
    mandatory = set(payload.mandatory_course_ids)
    for cid in payload.course_ids:
        db.add(
            models.MinorCourse(
                minor_id=m.id, course_id=cid, is_mandatory=cid in mandatory
            )
        )
    db.commit()
    return MinorOut(
        id=m.id,
        program_id=m.program_id,
        name=m.name,
        kind=m.kind,
        course_ids=payload.course_ids,
    )


@router.put("/minors/{minor_id}", response_model=MinorOut)
def update_minor(
    minor_id: int,
    payload: MinorIn,
    db: Session = Depends(get_db),
    _: None = Depends(_check_admin),
):
    m = db.get(models.Minor, minor_id)
    if not m:
        raise HTTPException(404, "Minor not found")
    m.name = payload.name
    m.kind = payload.kind
    db.query(models.MinorCourse).filter(models.MinorCourse.minor_id == minor_id).delete()
    mandatory = set(payload.mandatory_course_ids)
    for cid in payload.course_ids:
        db.add(
            models.MinorCourse(
                minor_id=minor_id, course_id=cid, is_mandatory=cid in mandatory
            )
        )
    db.commit()
    return MinorOut(
        id=m.id,
        program_id=m.program_id,
        name=m.name,
        kind=m.kind,
        course_ids=payload.course_ids,
    )


@router.delete("/minors/{minor_id}")
def delete_minor(
    minor_id: int,
    db: Session = Depends(get_db),
    _: None = Depends(_check_admin),
):
    db.query(models.MinorCourse).filter(models.MinorCourse.minor_id == minor_id).delete()
    db.query(models.Minor).filter(models.Minor.id == minor_id).delete()
    db.commit()
    return {"ok": True}


@router.get("/courses/{course_id}/prerequisites")
def get_prerequisites(course_id: int, db: Session = Depends(get_db)):
    root = get_prereq_root(db, course_id)
    return {"target_course_id": course_id, "root": root}


@router.put("/courses/{course_id}/prerequisites")
def set_prerequisites(
    course_id: int,
    payload: PrereqTreeIn,
    db: Session = Depends(get_db),
    _: None = Depends(_check_admin),
):
    delete_prereq_tree(db, course_id)
    save_prereq_tree(db, course_id, payload.root)
    db.commit()
    return {"ok": True}


@router.get("/offerings", response_model=list[OfferingOut])
def list_offerings(db: Session = Depends(get_db)):
    rows = db.query(models.Offering).order_by(
        models.Offering.year, models.Offering.semester
    ).all()
    return [
        OfferingOut(
            id=o.id,
            course_id=o.course_id,
            year=o.year,
            semester=o.semester,
            course=CourseOut.model_validate(o.course),
        )
        for o in rows
    ]


@router.post("/offerings", response_model=OfferingOut)
def create_offering(
    payload: OfferingIn,
    db: Session = Depends(get_db),
    _: None = Depends(_check_admin),
):
    o = models.Offering(**payload.model_dump())
    db.add(o)
    db.commit()
    db.refresh(o)
    return OfferingOut(
        id=o.id,
        course_id=o.course_id,
        year=o.year,
        semester=o.semester,
        course=CourseOut.model_validate(o.course),
    )


@router.delete("/offerings/{offering_id}")
def delete_offering(
    offering_id: int,
    db: Session = Depends(get_db),
    _: None = Depends(_check_admin),
):
    db.query(models.Offering).filter(models.Offering.id == offering_id).delete()
    db.commit()
    return {"ok": True}


@router.get("/export")
def export_data(db: Session = Depends(get_db), _: None = Depends(_check_admin)):
    def row(obj, fields):
        return {f: getattr(obj, f) for f in fields}

    bundle = ImportExportBundle(
        programs=[row(p, ["id", "code", "name", "credits_3yr", "credits_4yr", "semesters_3yr", "semesters_4yr", "eps_url"]) for p in db.query(models.Program).all()],
        courses=[row(c, ["id", "code", "title", "credit_points", "course_guide_url"]) for c in db.query(models.Course).all()],
        program_courses=[row(pc, ["id", "program_id", "course_id", "role"]) for pc in db.query(models.ProgramCourse).all()],
        majors=[row(m, ["id", "program_id", "name", "kind"]) for m in db.query(models.Major).all()],
        minors=[row(m, ["id", "program_id", "name", "kind"]) for m in db.query(models.Minor).all()],
        major_courses=[row(mc, ["id", "major_id", "course_id", "is_mandatory"]) for mc in db.query(models.MajorCourse).all()],
        minor_courses=[row(mc, ["id", "minor_id", "course_id", "is_mandatory"]) for mc in db.query(models.MinorCourse).all()],
        offerings=[row(o, ["id", "course_id", "year", "semester"]) for o in db.query(models.Offering).all()],
        prerequisite_rules=[row(r, ["id", "target_course_id", "parent_id", "node_type", "course_id"]) for r in db.query(models.PrerequisiteRule).all()],
    )
    return bundle


@router.post("/import")
def import_data(
    bundle: ImportExportBundle,
    db: Session = Depends(get_db),
    _: None = Depends(_check_admin),
):
    for table in (
        models.PrerequisiteRule,
        models.Offering,
        models.MinorCourse,
        models.MajorCourse,
        models.Minor,
        models.Major,
        models.ProgramCourse,
        models.Course,
        models.Program,
    ):
        db.query(table).delete()
    db.flush()

    for p in bundle.programs:
        db.add(models.Program(**p))
    for c in bundle.courses:
        db.add(models.Course(**c))
    db.flush()
    for pc in bundle.program_courses:
        db.add(models.ProgramCourse(**pc))
    for m in bundle.majors:
        db.add(models.Major(**m))
    for m in bundle.minors:
        db.add(models.Minor(**m))
    for mc in bundle.major_courses:
        db.add(models.MajorCourse(**mc))
    for mc in bundle.minor_courses:
        db.add(models.MinorCourse(**mc))
    for o in bundle.offerings:
        db.add(models.Offering(**o))
    for r in bundle.prerequisite_rules:
        db.add(models.PrerequisiteRule(**r))
    db.commit()
    return {"ok": True}


@router.post("/seed")
def run_seed(db: Session = Depends(get_db), _: None = Depends(_check_admin)):
    from app.seed import load_seed

    return load_seed(db)
