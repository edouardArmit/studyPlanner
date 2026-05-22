from __future__ import annotations

import csv
from pathlib import Path
from typing import Optional

from pydantic import BaseModel

from app.config import ROOT

DEFAULT_CORE_CSV = ROOT / "data" / "seed" / "bp162_core_layout.csv"


class CoreSemesterRow(BaseModel):
    study_year: int
    semester: int
    label: str
    """Four course slots per row; duplicates preserved (double credit). Empty string if blank."""
    slots: list[str]


def load_core_layout(path: Path | None = None) -> list[CoreSemesterRow]:
    csv_path = path or DEFAULT_CORE_CSV
    if not csv_path.exists():
        return []

    rows: list[CoreSemesterRow] = []
    with open(csv_path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for line in reader:
            study_year = int(line["study_year"].strip())
            semester = int(line["semester"].strip())
            slots = [
                (line.get("course1") or "").strip(),
                (line.get("course2") or "").strip(),
                (line.get("course3") or "").strip(),
                (line.get("course4") or "").strip(),
            ]
            rows.append(
                CoreSemesterRow(
                    study_year=study_year,
                    semester=semester,
                    label=f"Year {study_year}, Semester {semester}",
                    slots=slots,
                )
            )
    rows.sort(key=lambda r: (r.study_year, r.semester))
    return rows


def template_course_codes(rows: list[CoreSemesterRow]) -> list[str]:
    codes: list[str] = []
    seen: set[str] = set()
    for row in rows:
        for code in row.slots:
            if code and code not in seen:
                seen.add(code)
                codes.append(code)
    return codes
