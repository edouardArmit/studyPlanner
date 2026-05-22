from __future__ import annotations

from collections import defaultdict
from typing import Dict, List, Optional, Set, Tuple

from ortools.sat.python import cp_model
from sqlalchemy.orm import Session

from app import models
from app.prereq_tree import get_prereq_root, prereq_semester_constraint
from app.schemas import (
    CourseOut,
    GeneratedPlanOut,
    PlanRequestIn,
    PlanSolveOut,
    PrereqNodeOut,
    SemesterSlot,
)


def _semester_labels(start_year: int, start_semester: int, count: int) -> List[Tuple[int, int, int]]:
    labels: List[Tuple[int, int, int]] = []
    year, sem = start_year, start_semester
    for idx in range(count):
        labels.append((idx, year, sem))
        if sem == 1:
            sem = 2
        else:
            sem = 1
            year += 1
    return labels


def _collect_required_courses(db: Session, req: PlanRequestIn) -> Tuple[List[int], List[str]]:
    diagnostics: List[str] = []
    program = db.get(models.Program, req.program_id)
    if not program:
        return [], ["Program not found."]

    required: Set[int] = set()
    for pc in (
        db.query(models.ProgramCourse)
        .filter(
            models.ProgramCourse.program_id == req.program_id,
            models.ProgramCourse.role == "core",
        )
        .all()
    ):
        if pc.course_id not in req.completed_course_ids:
            required.add(pc.course_id)

    if req.combination_type == "major":
        if not req.major_id:
            return [], ["Major is required for major combination path."]
        for mc in (
            db.query(models.MajorCourse)
            .filter(models.MajorCourse.major_id == req.major_id)
            .all()
        ):
            if mc.course_id not in req.completed_course_ids:
                required.add(mc.course_id)
    else:
        if not req.minor_id_1 or not req.minor_id_2:
            return [], ["Two minors are required for minor_pair combination path."]
        for minor_id in (req.minor_id_1, req.minor_id_2):
            for mnc in (
                db.query(models.MinorCourse).filter(models.MinorCourse.minor_id == minor_id).all()
            ):
                if mnc.course_id not in req.completed_course_ids:
                    required.add(mnc.course_id)

    return sorted(required), diagnostics


def _allowed_semesters(
    db: Session,
    course_id: int,
    labels: List[Tuple[int, int, int]],
) -> List[int]:
    offerings = db.query(models.Offering).filter(models.Offering.course_id == course_id).all()
    if not offerings:
        return [idx for idx, _, _ in labels]
    offering_set = {(o.year, o.semester) for o in offerings}
    allowed = [idx for idx, year, sem in labels if (year, sem) in offering_set]
    return allowed if allowed else [idx for idx, _, _ in labels]


def _prereq_deps(db: Session, cid: int) -> List[int]:
    root = get_prereq_root(db, cid)
    if not root:
        return []
    return _collect_prereq_leaves(root)


def _min_semester_after_prereq(
    node: Optional[PrereqNodeOut],
    semester_of: Dict[int, int],
    completed: Set[int],
    required_ids: List[int],
) -> int:
    if not node:
        return 0
    if node.node_type == "COURSE":
        cid = node.course_id
        if not cid or cid in completed:
            return 0
        if cid not in required_ids:
            return 0
        return semester_of.get(cid, -1) + 1 if cid in semester_of else 0

    if node.node_type == "AND":
        reqs = [
            _min_semester_after_prereq(ch, semester_of, completed, required_ids)
            for ch in node.children
        ]
        return max(reqs) if reqs else 0

    if node.node_type == "OR":
        earliest = []
        for ch in node.children:
            if ch.node_type == "COURSE" and ch.course_id:
                cid = ch.course_id
                if cid in completed:
                    return 0
                if cid in semester_of:
                    earliest.append(semester_of[cid] + 1)
        return min(earliest) if earliest else 999

    return 0


def _collect_prereq_leaves(node: PrereqNodeOut) -> List[int]:
    if node.node_type == "COURSE" and node.course_id:
        return [node.course_id]
    ids: List[int] = []
    for child in node.children:
        ids.extend(_collect_prereq_leaves(child))
    return ids


def _greedy_plan(
    db: Session,
    required_ids: List[int],
    labels: List[Tuple[int, int, int]],
    courses: Dict[int, models.Course],
    completed: Set[int],
    max_credits: int,
    order_bias: int = 0,
) -> Optional[Dict[int, int]]:
    semester_of: Dict[int, int] = {}
    loads = [0] * len(labels)

    order = list(required_ids)
    order.sort(key=lambda c: (len(_prereq_deps(db, c)), courses[c].code))
    if order_bias:
        order = order[order_bias:] + order[:order_bias]

    for cid in order:
        allowed = _allowed_semesters(db, cid, labels)
        root = get_prereq_root(db, cid)
        min_sem = _min_semester_after_prereq(root, semester_of, completed, required_ids)

        placed = False
        for s_idx in allowed:
            if s_idx < min_sem:
                continue
            load = loads[s_idx] + courses[cid].credit_points
            if load <= max_credits:
                semester_of[cid] = s_idx
                loads[s_idx] = load
                placed = True
                break
        if not placed:
            for s_idx in allowed:
                if s_idx >= min_sem:
                    semester_of[cid] = s_idx
                    loads[s_idx] += courses[cid].credit_points
                    placed = True
                    break
        if not placed:
            return None

    for cid in required_ids:
        root = get_prereq_root(db, cid)
        if root and cid in semester_of:
            if not prereq_semester_constraint(root, semester_of[cid], semester_of, completed):
                return None
    return semester_of


def _solve_one_cp(
    db: Session,
    required_ids: List[int],
    labels: List[Tuple[int, int, int]],
    courses: Dict[int, models.Course],
    completed: Set[int],
    max_credits: int,
    exclude: List[Dict[int, int]],
) -> Optional[Dict[int, int]]:
    model = cp_model.CpModel()
    assign: Dict[Tuple[int, int], cp_model.IntVar] = {}
    for cid in required_ids:
        allowed = set(_allowed_semesters(db, cid, labels))
        for s_idx, _, _ in labels:
            if s_idx in allowed:
                assign[(cid, s_idx)] = model.NewBoolVar(f"c{cid}_s{s_idx}")
        model.Add(sum(assign[(cid, s)] for s, _, _ in labels if (cid, s) in assign) == 1)

    for s_idx, _, _ in labels:
        terms = [
            courses[cid].credit_points * assign[(cid, s_idx)]
            for cid in required_ids
            if (cid, s_idx) in assign
        ]
        if terms:
            model.Add(sum(terms) <= max_credits)

    for cid in required_ids:
        for dep in _prereq_deps(db, cid):
            if dep in completed or dep not in required_ids:
                continue
            for s_idx, _, _ in labels:
                if (cid, s_idx) not in assign:
                    continue
                for earlier in range(s_idx):
                    if (dep, earlier) in assign:
                        model.Add(assign[(dep, earlier)] >= assign[(cid, s_idx)])

    for prev in exclude:
        match_bools = []
        for cid in required_ids:
            target_s = prev.get(cid)
            if target_s is not None and (cid, target_s) in assign:
                match_bools.append(assign[(cid, target_s)])
        if match_bools:
            model.Add(sum(match_bools) <= len(match_bools) - 1)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 2.0
    if solver.Solve(model) not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return None

    semester_of = {}
    for cid in required_ids:
        for s_idx, _, _ in labels:
            if (cid, s_idx) in assign and solver.Value(assign[(cid, s_idx)]) == 1:
                semester_of[cid] = s_idx
                break
    return semester_of


def _rank_plan(semesters: List[SemesterSlot], max_credits: int) -> Tuple[float, List[str]]:
    loads = [sum(c.credit_points for c in s.courses) for s in semesters]
    avg = sum(loads) / max(len(loads), 1)
    variance = sum((l - avg) ** 2 for l in loads) / max(len(loads), 1)
    score = 100.0 - variance
    rationale = [f"Average load {avg:.0f} CP per semester."]
    overloaded = [i + 1 for i, l in enumerate(loads) if l > max_credits]
    if overloaded:
        score -= 10 * len(overloaded)
        rationale.append(f"Heavy semesters: {', '.join(map(str, overloaded))}.")
    else:
        rationale.append("All semesters within credit cap.")
    if variance < 20:
        rationale.append("Well-balanced credit distribution.")
        score += 5
    return score, rationale


def _build_plan_output(
    semester_of: Dict[int, int],
    labels: List[Tuple[int, int, int]],
    courses: Dict[int, models.Course],
) -> GeneratedPlanOut:
    by_sem: Dict[int, List[CourseOut]] = defaultdict(list)
    for cid, s_idx in semester_of.items():
        c = courses[cid]
        by_sem[s_idx].append(
            CourseOut(
                id=c.id,
                code=c.code,
                title=c.title,
                credit_points=c.credit_points,
                course_guide_url=c.course_guide_url,
            )
        )
    semesters: List[SemesterSlot] = []
    total_credits = 0
    for s_idx, year, sem in labels:
        slot_courses = sorted(by_sem.get(s_idx, []), key=lambda x: x.code)
        total_credits += sum(c.credit_points for c in slot_courses)
        semesters.append(
            SemesterSlot(
                semester_index=s_idx,
                year=year,
                semester=sem,
                courses=slot_courses,
            )
        )
    score, rationale = _rank_plan(semesters, 48)
    return GeneratedPlanOut(
        rank=0,
        score=score,
        rationale=rationale,
        semesters=semesters,
        total_credits=total_credits,
    )


def solve_plans(db: Session, req: PlanRequestIn) -> PlanSolveOut:
    program = db.get(models.Program, req.program_id)
    if not program:
        return PlanSolveOut(plans=[], diagnostics=["Program not found."])

    sem_count = program.semesters_3yr if req.duration_years == 3 else program.semesters_4yr
    labels = _semester_labels(req.start_year, req.start_semester, sem_count)
    required_ids, diagnostics = _collect_required_courses(db, req)
    if not required_ids:
        return PlanSolveOut(plans=[], diagnostics=diagnostics or ["No courses to schedule."])

    courses = {
        c.id: c
        for c in db.query(models.Course).filter(models.Course.id.in_(required_ids)).all()
    }
    completed = set(req.completed_course_ids)
    max_plans = min(req.max_plans, 10)

    all_solutions: List[Dict[int, int]] = []
    seen: Set[Tuple] = set()

    sort_keys = [
        lambda c: (len(_prereq_deps(db, c)), courses[c].code),
        lambda c: (courses[c].credit_points, courses[c].code),
        lambda c: (-courses[c].credit_points, courses[c].code),
        lambda c: (courses[c].code,),
    ]
    for sk in sort_keys:
        order = sorted(required_ids, key=sk)
        semester_of: Dict[int, int] = {}
        loads = [0] * len(labels)
        ok = True
        for cid in order:
            allowed = _allowed_semesters(db, cid, labels)
            root = get_prereq_root(db, cid)
            min_sem = _min_semester_after_prereq(root, semester_of, completed, required_ids)
            placed = False
            for s_idx in allowed:
                if s_idx < min_sem:
                    continue
                if loads[s_idx] + courses[cid].credit_points <= req.max_credits_per_semester:
                    semester_of[cid] = s_idx
                    loads[s_idx] += courses[cid].credit_points
                    placed = True
                    break
            if not placed:
                for s_idx in allowed:
                    if s_idx >= min_sem:
                        semester_of[cid] = s_idx
                        loads[s_idx] += courses[cid].credit_points
                        placed = True
                        break
            if not placed:
                ok = False
                break
        if ok:
            for cid in required_ids:
                root = get_prereq_root(db, cid)
                if root and cid in semester_of:
                    if not prereq_semester_constraint(
                        root, semester_of[cid], semester_of, completed
                    ):
                        ok = False
                        break
        if ok:
            key = tuple(sorted(semester_of.items()))
            if key not in seen:
                seen.add(key)
                all_solutions.append(semester_of)

    for bias in range(min(5, len(required_ids))):
        sol = _greedy_plan(
            db, required_ids, labels, courses, completed, req.max_credits_per_semester, bias
        )
        if sol:
            key = tuple(sorted(sol.items()))
            if key not in seen:
                seen.add(key)
                all_solutions.append(sol)

    # Generate variants by swapping two courses between semesters
    base = list(all_solutions)
    for base_sol in base:
        if len(all_solutions) >= max_plans:
            break
        items = list(base_sol.items())
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                cid_a, sem_a = items[i]
                cid_b, sem_b = items[j]
                if sem_a == sem_b:
                    continue
                trial = dict(base_sol)
                trial[cid_a], trial[cid_b] = sem_b, sem_a
                loads_ok = True
                loads = [0] * len(labels)
                for cid, s_idx in trial.items():
                    loads[s_idx] += courses[cid].credit_points
                    if loads[s_idx] > req.max_credits_per_semester:
                        loads_ok = False
                if not loads_ok:
                    continue
                valid = True
                for cid in required_ids:
                    root = get_prereq_root(db, cid)
                    if root and cid in trial:
                        if not prereq_semester_constraint(
                            root, trial[cid], trial, completed
                        ):
                            valid = False
                            break
                if valid:
                    key = tuple(sorted(trial.items()))
                    if key not in seen:
                        seen.add(key)
                        all_solutions.append(trial)
                if len(all_solutions) >= max_plans:
                    break

    for _ in range(max_plans):
        if len(all_solutions) >= max_plans:
            break
        sol = _solve_one_cp(
            db,
            required_ids,
            labels,
            courses,
            completed,
            req.max_credits_per_semester,
            all_solutions,
        )
        if not sol:
            break
        key = tuple(sorted(sol.items()))
        if key not in seen:
            seen.add(key)
            all_solutions.append(sol)

    plans = [_build_plan_output(s, labels, courses) for s in all_solutions[:max_plans]]
    for p in plans:
        score, rationale = _rank_plan(p.semesters, req.max_credits_per_semester)
        p.score = score
        p.rationale = rationale

    plans.sort(key=lambda p: p.score, reverse=True)
    for i, p in enumerate(plans):
        p.rank = i + 1

    if not plans and not diagnostics:
        diagnostics.append(
            "No feasible plans found. Check offerings, prerequisites, and credit caps."
        )

    return PlanSolveOut(plans=plans, diagnostics=diagnostics)
