from __future__ import annotations

from typing import Optional

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Program(Base):
    __tablename__ = "programs"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(256))
    credits_3yr: Mapped[int] = mapped_column(Integer, default=244)
    credits_4yr: Mapped[int] = mapped_column(Integer, default=340)
    semesters_3yr: Mapped[int] = mapped_column(Integer, default=6)
    semesters_4yr: Mapped[int] = mapped_column(Integer, default=8)
    eps_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)

    program_courses: Mapped[list[ProgramCourse]] = relationship(back_populates="program")
    majors: Mapped[list[Major]] = relationship(back_populates="program")
    minors: Mapped[list[Minor]] = relationship(back_populates="program")


class Course(Base):
    __tablename__ = "courses"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(512))
    credit_points: Mapped[int] = mapped_column(Integer, default=12)
    course_guide_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)

    offerings: Mapped[list[Offering]] = relationship(back_populates="course")
    prereq_rules: Mapped[list[PrerequisiteRule]] = relationship(
        back_populates="target_course",
        foreign_keys="PrerequisiteRule.target_course_id",
    )


class ProgramCourse(Base):
    __tablename__ = "program_courses"
    __table_args__ = (UniqueConstraint("program_id", "course_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    program_id: Mapped[int] = mapped_column(ForeignKey("programs.id"))
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"))
    role: Mapped[str] = mapped_column(String(32), default="core")

    program: Mapped[Program] = relationship(back_populates="program_courses")
    course: Mapped[Course] = relationship()


class Major(Base):
    __tablename__ = "majors"

    id: Mapped[int] = mapped_column(primary_key=True)
    program_id: Mapped[int] = mapped_column(ForeignKey("programs.id"))
    name: Mapped[str] = mapped_column(String(256))
    kind: Mapped[str] = mapped_column(String(32), default="disciplinary")

    program: Mapped[Program] = relationship(back_populates="majors")
    courses: Mapped[list[MajorCourse]] = relationship(back_populates="major")


class MajorCourse(Base):
    __tablename__ = "major_courses"
    __table_args__ = (UniqueConstraint("major_id", "course_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    major_id: Mapped[int] = mapped_column(ForeignKey("majors.id"))
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"))
    is_mandatory: Mapped[bool] = mapped_column(Boolean, default=False)

    major: Mapped[Major] = relationship(back_populates="courses")
    course: Mapped[Course] = relationship()


class Minor(Base):
    __tablename__ = "minors"

    id: Mapped[int] = mapped_column(primary_key=True)
    program_id: Mapped[int] = mapped_column(ForeignKey("programs.id"))
    name: Mapped[str] = mapped_column(String(256))
    kind: Mapped[str] = mapped_column(String(32), default="disciplinary")

    program: Mapped[Program] = relationship(back_populates="minors")
    courses: Mapped[list[MinorCourse]] = relationship(back_populates="minor")


class MinorCourse(Base):
    __tablename__ = "minor_courses"
    __table_args__ = (UniqueConstraint("minor_id", "course_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    minor_id: Mapped[int] = mapped_column(ForeignKey("minors.id"))
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"))
    is_mandatory: Mapped[bool] = mapped_column(Boolean, default=False)

    minor: Mapped[Minor] = relationship(back_populates="courses")
    course: Mapped[Course] = relationship()


class PrerequisiteRule(Base):
    __tablename__ = "prerequisite_rules"

    id: Mapped[int] = mapped_column(primary_key=True)
    target_course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"))
    parent_id: Mapped[Optional[int]] = mapped_column(ForeignKey("prerequisite_rules.id"), nullable=True)
    node_type: Mapped[str] = mapped_column(String(16))
    course_id: Mapped[Optional[int]] = mapped_column(ForeignKey("courses.id"), nullable=True)

    target_course: Mapped[Course] = relationship(
        back_populates="prereq_rules",
        foreign_keys=[target_course_id],
    )
    parent: Mapped[Optional["PrerequisiteRule"]] = relationship(remote_side=[id])
    referenced_course: Mapped[Optional[Course]] = relationship(foreign_keys=[course_id])


class Offering(Base):
    __tablename__ = "offerings"
    __table_args__ = (UniqueConstraint("course_id", "year", "semester"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"))
    year: Mapped[int] = mapped_column(Integer)
    semester: Mapped[int] = mapped_column(Integer)

    course: Mapped[Course] = relationship(back_populates="offerings")


class PdfFieldMapping(Base):
    __tablename__ = "pdf_field_mappings"

    id: Mapped[int] = mapped_column(primary_key=True)
    field_name: Mapped[str] = mapped_column(String(128), unique=True)
    semester_index: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    slot_index: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    meta_key: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)


class AppMeta(Base):
    __tablename__ = "app_meta"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(Text)
