from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy.orm import Session

from app import models
from app.config import SEED_FILE
from app.prereq_tree import delete_prereq_tree, save_prereq_tree
from app.schemas import PrereqTreeIn, PrereqTreeNodeIn


def load_seed(db: Session, path: Path | None = None) -> dict:
    seed_path = path or SEED_FILE
    if not seed_path.exists():
        return {"status": "no_seed_file"}

    with open(seed_path, encoding="utf-8") as f:
        data = json.load(f)

    program = (
        db.query(models.Program).filter(models.Program.code == data["program"]["code"]).first()
    )
    if program:
        db.query(models.ProgramCourse).filter(
            models.ProgramCourse.program_id == program.id
        ).delete()
        db.query(models.MajorCourse).filter(
            models.MajorCourse.major_id.in_(
                db.query(models.Major.id).filter(models.Major.program_id == program.id)
            )
        ).delete(synchronize_session=False)
        db.query(models.Major).filter(models.Major.program_id == program.id).delete()
        db.query(models.MinorCourse).filter(
            models.MinorCourse.minor_id.in_(
                db.query(models.Minor.id).filter(models.Minor.program_id == program.id)
            )
        ).delete(synchronize_session=False)
        db.query(models.Minor).filter(models.Minor.program_id == program.id).delete()
    else:
        p = data["program"]
        program = models.Program(
            code=p["code"],
            name=p["name"],
            credits_3yr=p.get("credits_3yr", 244),
            credits_4yr=p.get("credits_4yr", 340),
            semesters_3yr=p.get("semesters_3yr", 6),
            semesters_4yr=p.get("semesters_4yr", 8),
            eps_url=p.get("eps_url"),
        )
        db.add(program)
        db.flush()

    code_to_id: dict[str, int] = {}
    for c in data.get("courses", []):
        course = db.query(models.Course).filter(models.Course.code == c["code"]).first()
        if not course:
            course = models.Course(
                code=c["code"],
                title=c["title"],
                credit_points=c.get("credit_points", 12),
                course_guide_url=c.get("course_guide_url"),
            )
            db.add(course)
            db.flush()
        else:
            course.title = c["title"]
            course.credit_points = c.get("credit_points", 12)
            course.course_guide_url = c.get("course_guide_url")
        code_to_id[c["code"]] = course.id

    for code in data.get("core_courses", []):
        db.add(
            models.ProgramCourse(
                program_id=program.id,
                course_id=code_to_id[code],
                role="core",
            )
        )

    for major in data.get("majors", []):
        m = models.Major(
            program_id=program.id,
            name=major["name"],
            kind=major.get("kind", "disciplinary"),
        )
        db.add(m)
        db.flush()
        mandatory = set(major.get("mandatory_courses", []))
        for code in major.get("courses", []):
            db.add(
                models.MajorCourse(
                    major_id=m.id,
                    course_id=code_to_id[code],
                    is_mandatory=code in mandatory,
                )
            )

    for minor in data.get("minors", []):
        m = models.Minor(
            program_id=program.id,
            name=minor["name"],
            kind=minor.get("kind", "disciplinary"),
        )
        db.add(m)
        db.flush()
        mandatory = set(minor.get("mandatory_courses", []))
        for code in minor.get("courses", []):
            db.add(
                models.MinorCourse(
                    minor_id=m.id,
                    course_id=code_to_id[code],
                    is_mandatory=code in mandatory,
                )
            )

    for off in data.get("offerings", []):
        cid = code_to_id[off["course_code"]]
        existing = (
            db.query(models.Offering)
            .filter(
                models.Offering.course_id == cid,
                models.Offering.year == off["year"],
                models.Offering.semester == off["semester"],
            )
            .first()
        )
        if not existing:
            db.add(
                models.Offering(
                    course_id=cid,
                    year=off["year"],
                    semester=off["semester"],
                )
            )

    for prereq in data.get("prerequisites", []):
        target_id = code_to_id[prereq["target"]]
        delete_prereq_tree(db, target_id)
        root_data = prereq["root"]

        def to_node(d: dict) -> PrereqTreeNodeIn:
            children = [to_node(ch) for ch in d.get("children", [])]
            course_id = code_to_id.get(d["course"]) if d.get("course") else None
            return PrereqTreeNodeIn(
                node_type=d["node_type"],
                course_id=course_id,
                children=children,
            )

        save_prereq_tree(
            db,
            target_id,
            to_node(root_data),
        )

    db.commit()
    return {"status": "seeded", "program_code": program.code}
