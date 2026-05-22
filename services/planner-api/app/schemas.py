from __future__ import annotations

from typing import Any, List, Literal, Optional

from pydantic import BaseModel, Field


class CourseOut(BaseModel):
    id: int
    code: str
    title: str
    credit_points: int
    course_guide_url: Optional[str] = None

    model_config = {"from_attributes": True}


class CourseIn(BaseModel):
    code: str
    title: str
    credit_points: int = 12
    course_guide_url: Optional[str] = None


class ProgramOut(BaseModel):
    id: int
    code: str
    name: str
    credits_3yr: int
    credits_4yr: int
    semesters_3yr: int
    semesters_4yr: int
    eps_url: Optional[str] = None

    model_config = {"from_attributes": True}


class ProgramCourseOut(BaseModel):
    id: int
    course_id: int
    role: str
    course: CourseOut

    model_config = {"from_attributes": True}


class MajorOut(BaseModel):
    id: int
    program_id: int
    name: str
    kind: str
    course_ids: List[int] = []

    model_config = {"from_attributes": True}


class MinorOut(BaseModel):
    id: int
    program_id: int
    name: str
    kind: str
    course_ids: List[int] = []

    model_config = {"from_attributes": True}


class MajorIn(BaseModel):
    name: str
    kind: str = "disciplinary"
    course_ids: List[int] = []
    mandatory_course_ids: List[int] = []


class MinorIn(BaseModel):
    name: str
    kind: str = "disciplinary"
    course_ids: List[int] = []
    mandatory_course_ids: List[int] = []


class OfferingOut(BaseModel):
    id: int
    course_id: int
    year: int
    semester: int
    course: Optional[CourseOut] = None

    model_config = {"from_attributes": True}


class OfferingIn(BaseModel):
    course_id: int
    year: int
    semester: int


class PrereqNodeOut(BaseModel):
    id: int
    node_type: str
    course_id: Optional[int] = None
    course_code: Optional[str] = None
    children: List[PrereqNodeOut] = []


class PrereqTreeIn(BaseModel):
    target_course_id: int
    root: PrereqTreeNodeIn


class PrereqTreeNodeIn(BaseModel):
    node_type: Literal["AND", "OR", "COURSE"]
    course_id: Optional[int] = None
    children: List[PrereqTreeNodeIn] = []


class PlanRequestIn(BaseModel):
    program_id: int
    duration_years: Literal[3, 4] = 3
    combination_type: Literal["major", "minor_pair"] = "major"
    major_id: Optional[int] = None
    minor_id_1: Optional[int] = None
    minor_id_2: Optional[int] = None
    start_year: int = 2025
    start_semester: Literal[1, 2] = 1
    completed_course_ids: List[int] = Field(default_factory=list)
    max_credits_per_semester: int = 48
    max_plans: int = 8


class SemesterSlot(BaseModel):
    semester_index: int
    year: int
    semester: int
    courses: List[CourseOut]


class GeneratedPlanOut(BaseModel):
    rank: int
    score: float
    rationale: List[str]
    semesters: List[SemesterSlot]
    total_credits: int


class PlanSolveOut(BaseModel):
    plans: List[GeneratedPlanOut]
    diagnostics: List[str] = []


class PdfExportIn(BaseModel):
    student_name: str = ""
    student_id: str = ""
    major_label: str = ""
    plan: GeneratedPlanOut


class ImportExportBundle(BaseModel):
    programs: List[dict[str, Any]]
    courses: List[dict[str, Any]]
    program_courses: List[dict[str, Any]]
    majors: List[dict[str, Any]]
    minors: List[dict[str, Any]]
    major_courses: List[dict[str, Any]]
    minor_courses: List[dict[str, Any]]
    offerings: List[dict[str, Any]]
    prerequisite_rules: List[dict[str, Any]]
