from __future__ import annotations

import io
from pathlib import Path

from pypdf import PdfReader, PdfWriter

from app.config import ROOT, settings
from app.schemas import GeneratedPlanOut, PdfExportIn

MAPPING_FILE = ROOT / "data" / "pdf_mapping.json"


def _load_mapping_file() -> tuple[dict[str, str], list[dict]]:
    if not MAPPING_FILE.exists():
        return {}, []
    import json

    data = json.loads(MAPPING_FILE.read_text(encoding="utf-8"))
    return data.get("meta", {}), data.get("courses", [])


def _default_field_mapping(semester_count: int = 8, slots: int = 4) -> dict[str, tuple[str, int, int]]:
    """Map common AcroForm patterns: sem{N}_course{M} or course_{N}_{M}."""
    mapping: dict[str, tuple[str, int, int]] = {}
    for sem in range(semester_count):
        for slot in range(slots):
            for pattern in (
                f"sem{sem + 1}_course{slot + 1}",
                f"Sem{sem + 1}_Course{slot + 1}",
                f"course_{sem + 1}_{slot + 1}",
                f"S{sem + 1}C{slot + 1}",
            ):
                mapping[pattern] = ("course", sem, slot)
    for key in ("student_name", "StudentName", "student_id", "StudentID", "major", "Major"):
        mapping[key] = ("meta", 0, 0)
    return mapping


def discover_pdf_fields(template_path: Path) -> list[str]:
    if not template_path.exists():
        return []
    reader = PdfReader(str(template_path))
    fields = reader.get_fields()
    if not fields:
        return []
    return sorted(fields.keys())


def build_semester_field_values(plan: GeneratedPlanOut) -> dict[str, str]:
    values: dict[str, str] = {}
    _, course_maps = _load_mapping_file()
    if course_maps:
        for entry in course_maps:
            sem_idx = entry["semester_index"]
            slot_idx = entry["slot_index"]
            sem = next((s for s in plan.semesters if s.semester_index == sem_idx), None)
            if sem and slot_idx < len(sem.courses):
                c = sem.courses[slot_idx]
                values[entry["field"]] = f"{c.code} - {c.title}"
        return values
    for sem in plan.semesters:
        for slot_idx, course in enumerate(sem.courses[:4]):
            sem_num = sem.semester_index + 1
            slot_num = slot_idx + 1
            text = f"{course.code} - {course.title}"
            for name in (
                f"sem{sem_num}_course{slot_num}",
                f"Sem{sem_num}_Course{slot_num}",
                f"course_{sem_num}_{slot_num}",
                f"S{sem_num}C{slot_num}",
            ):
                values[name] = text
    return values


def export_plan_pdf(payload: PdfExportIn, custom_mappings: list | None = None) -> bytes:
    template = settings.template_path
    if not template.exists():
        return _generate_fallback_pdf(payload)

    reader = PdfReader(str(template))
    writer = PdfWriter()
    writer.append(reader)

    field_values = build_semester_field_values(payload.plan)
    meta_aliases, _ = _load_mapping_file()
    meta = {
        "student_name": payload.student_name,
        "student_id": payload.student_id,
        "major_label": payload.major_label,
    }
    for field_name, meta_key in meta_aliases.items():
        if meta.get(meta_key):
            field_values[field_name] = meta[meta_key]
    meta.update(
        {
            "StudentName": payload.student_name,
            "StudentID": payload.student_id,
            "Major": payload.major_label,
        }
    )
    field_values.update({k: v for k, v in meta.items() if v and k in discover_pdf_fields(template)})

    available = set(discover_pdf_fields(template))
    filtered = {k: v for k, v in field_values.items() if k in available}

    if custom_mappings:
        for m in custom_mappings:
            if m.semester_index is not None and m.slot_index is not None:
                sem = payload.plan.semesters[m.semester_index]
                if m.slot_index < len(sem.courses):
                    c = sem.courses[m.slot_index]
                    filtered[m.field_name] = f"{c.code} - {c.title}"
            elif m.meta_key and m.meta_key in meta:
                filtered[m.field_name] = meta[m.meta_key]

    if filtered:
        for page in writer.pages:
            writer.update_page_form_field_values(page, filtered, auto_regenerate=False)

    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def _generate_fallback_pdf(payload: PdfExportIn) -> bytes:
    """Minimal PDF when no AcroForm template is present."""
    lines = [
        f"Study Plan - {payload.major_label}",
        f"Student: {payload.student_name} ({payload.student_id})",
        "",
    ]
    for sem in payload.plan.semesters:
        lines.append(f"{sem.year} Semester {sem.semester}")
        for c in sem.courses:
            lines.append(f"  - {c.code}: {c.title} ({c.credit_points} CP)")
        lines.append("")

    content = "\n".join(lines)
    escaped = content.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 10 Tf 50 750 Td ({escaped[:500]}) Tj ET"
    pdf = f"""%PDF-1.4
1 0 obj<< /Type /Catalog /Pages 2 0 R >>endobj
2 0 obj<< /Type /Pages /Kids [3 0 R] /Count 1 >>endobj
3 0 obj<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>endobj
4 0 obj<< /Length {len(stream)} >>stream
{stream}
endstream endobj
5 0 obj<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>endobj
xref
0 6
trailer<< /Size 6 /Root 1 0 R >>
startxref
0
%%EOF
"""
    return pdf.encode("latin-1", errors="replace")
