from __future__ import annotations

import csv
import io

from app.schemas import PdfExportIn


def export_plan_csv(payload: PdfExportIn) -> bytes:
    """Semester grid CSV matching the student semester view."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "Student Name",
            "Student ID",
            "Major/Path",
            "Year",
            "Semester",
            "Slot",
            "Course Code",
            "Course Title",
            "Credit Points",
        ]
    )
    for sem in payload.plan.semesters:
        if not sem.courses:
            writer.writerow(
                [
                    payload.student_name,
                    payload.student_id,
                    payload.major_label,
                    sem.year,
                    sem.semester,
                    "",
                    "",
                    "",
                    "",
                ]
            )
            continue
        for slot, course in enumerate(sem.courses, start=1):
            writer.writerow(
                [
                    payload.student_name,
                    payload.student_id,
                    payload.major_label,
                    sem.year,
                    sem.semester,
                    slot,
                    course.code,
                    course.title,
                    course.credit_points,
                ]
            )
    writer.writerow([])
    writer.writerow(["Total credit points", payload.plan.total_credits])
    return buf.getvalue().encode("utf-8-sig")
