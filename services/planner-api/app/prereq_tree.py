from __future__ import annotations

from sqlalchemy.orm import Session

from app import models
from app.schemas import PrereqNodeOut, PrereqTreeNodeIn


def delete_prereq_tree(db: Session, target_course_id: int) -> None:
    nodes = (
        db.query(models.PrerequisiteRule)
        .filter(models.PrerequisiteRule.target_course_id == target_course_id)
        .all()
    )
    for node in nodes:
        db.delete(node)
    db.flush()


def save_prereq_tree(
    db: Session, target_course_id: int, root: PrereqTreeNodeIn, parent_id: int | None = None
) -> int:
    node = models.PrerequisiteRule(
        target_course_id=target_course_id,
        parent_id=parent_id,
        node_type=root.node_type,
        course_id=root.course_id if root.node_type == "COURSE" else None,
    )
    db.add(node)
    db.flush()
    for child in root.children:
        save_prereq_tree(db, target_course_id, child, node.id)
    return node.id


def build_prereq_out(db: Session, node: models.PrerequisiteRule) -> PrereqNodeOut:
    children = (
        db.query(models.PrerequisiteRule)
        .filter(models.PrerequisiteRule.parent_id == node.id)
        .order_by(models.PrerequisiteRule.id)
        .all()
    )
    code = None
    if node.course_id:
        course = db.get(models.Course, node.course_id)
        code = course.code if course else None
    return PrereqNodeOut(
        id=node.id,
        node_type=node.node_type,
        course_id=node.course_id,
        course_code=code,
        children=[build_prereq_out(db, c) for c in children],
    )


def get_prereq_root(db: Session, target_course_id: int) -> PrereqNodeOut | None:
    root = (
        db.query(models.PrerequisiteRule)
        .filter(
            models.PrerequisiteRule.target_course_id == target_course_id,
            models.PrerequisiteRule.parent_id.is_(None),
        )
        .first()
    )
    if not root:
        return None
    return build_prereq_out(db, root)


def prereq_satisfied_before(
    node: PrereqNodeOut,
    semester_of: dict[int, int],
    completed: set[int],
) -> bool:
    if node.node_type == "COURSE":
        cid = node.course_id
        if cid is None:
            return True
        if cid in completed:
            return True
        return cid in semester_of

    if node.node_type == "AND":
        return all(
            prereq_satisfied_before(child, semester_of, completed) for child in node.children
        )
    if node.node_type == "OR":
        return any(
            prereq_satisfied_before(child, semester_of, completed) for child in node.children
        )
    return True


def prereq_semester_constraint(
    node: PrereqNodeOut,
    target_sem: int,
    semester_of: dict[int, int],
    completed: set[int],
) -> bool:
    """All required prereq courses must be in strictly earlier semesters."""
    if node.node_type == "COURSE":
        cid = node.course_id
        if cid is None:
            return True
        if cid in completed:
            return True
        if cid not in semester_of:
            return False
        return semester_of[cid] < target_sem

    if node.node_type == "AND":
        return all(
            prereq_semester_constraint(child, target_sem, semester_of, completed)
            for child in node.children
        )
    if node.node_type == "OR":
        satisfied = [
            prereq_semester_constraint(child, target_sem, semester_of, completed)
            for child in node.children
        ]
        return any(satisfied)

    return True
