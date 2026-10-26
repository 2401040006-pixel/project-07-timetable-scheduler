
"""Graded AI core for Project 07 (University Timetable Scheduler)."""

from __future__ import annotations

import sys
from pathlib import Path
from time import perf_counter
from typing import Dict, Optional, Tuple, List

STARTER_DIR = Path(__file__).resolve().parent
if str(STARTER_DIR) not in sys.path:
    sys.path.insert(0, str(STARTER_DIR))

from loaders import candidate_domain

Choice = Tuple[str, str, str]

LAST_STATS = {
    "nodes": 0,
    "runtime_ms": 0.0,
    "strategy": "naive",
}


def solve_csp(
    instance: dict,
    strategy: str = "naive",
) -> Optional[Dict[str, Choice]]:
    """Solve the timetable CSP using naive backtracking or MRV + Forward Checking."""

    started = perf_counter()
    nodes = 0

    strategy = strategy.lower()
    if strategy not in ("naive", "heuristic", "mrv"):
        raise ValueError("Unknown strategy. Use 'naive' or 'heuristic'.")

    courses = {
        course["course_id"]: course
        for course in instance["courses"]
    }

    domains: Dict[str, List[Choice]] = {
        course_id: list(candidate_domain(course, instance))
        for course_id, course in courses.items()
    }

    assignment: Dict[str, Choice] = {}

    # Handle empty initial domains.
    if any(not domain for domain in domains.values()):
        LAST_STATS.update({
            "nodes": 0,
            "runtime_ms": (perf_counter() - started) * 1000,
            "strategy": strategy,
        })
        return None

    # Read additional lecturer daily teaching limits.
    daily_limits = {}
    for rule in instance["constraints"].get("extra_constraints", []):
        if rule.get("type") == "lecturer_daily_limit":
            lecturer_id = rule["lecturer_id"]
            max_per_day = int(rule.get("max_per_day", 1))
            daily_limits[lecturer_id] = min(
                daily_limits.get(lecturer_id, max_per_day),
                max_per_day,
            )

    slot_info = instance["slot_info"]

    def is_consistent(course_id: str, choice: Choice) -> bool:
        lecturer_id, room_id, slot_id = choice
        course = courses[course_id]
        cohort = course["cohort"]

        for assigned_id, assigned_choice in assignment.items():
            assigned_lecturer, assigned_room, assigned_slot = assigned_choice

            if assigned_slot != slot_id:
                continue

            # Room conflict.
            if assigned_room == room_id:
                return False

            # Lecturer conflict.
            if assigned_lecturer == lecturer_id:
                return False

            # Cohort conflict.
            if courses[assigned_id]["cohort"] == cohort:
                return False

        # Lecturer daily teaching limit.
        if lecturer_id in daily_limits:
            candidate_day = slot_info[slot_id]["day"]
            daily_count = sum(
                1
                for assigned_lecturer, _, assigned_slot in assignment.values()
                if assigned_lecturer == lecturer_id
                and slot_info[assigned_slot]["day"] == candidate_day
            )
            if daily_count >= daily_limits[lecturer_id]:
                return False

        return True

    def select_unassigned_variable(current_domains) -> str:
        unassigned = [
            course_id
            for course_id in courses
            if course_id not in assignment
        ]

        if strategy in ("heuristic", "mrv"):
            # Minimum Remaining Values (MRV).
            return min(
                unassigned,
                key=lambda course_id: sum(
                    1
                    for choice in current_domains[course_id]
                    if is_consistent(course_id, choice)
                ),
            )

        # Naive: preserve original course order.
        return unassigned[0]

    def backtrack(current_domains) -> bool:
        nonlocal nodes

        if len(assignment) == len(courses):
            return True

        course_id = select_unassigned_variable(current_domains)

        for choice in current_domains[course_id]:
            nodes += 1

            if not is_consistent(course_id, choice):
                continue

            assignment[course_id] = choice

            if strategy in ("heuristic", "mrv"):
                # Forward Checking:
                # Remove choices that conflict with the new assignment.
                next_domains = {
                    cid: list(domain)
                    for cid, domain in current_domains.items()
                }
                next_domains[course_id] = [choice]
                failed = False

                for other_id in courses:
                    if other_id in assignment:
                        continue

                    filtered = [
                        other_choice
                        for other_choice in next_domains[other_id]
                        if is_consistent(other_id, other_choice)
                    ]

                    if not filtered:
                        failed = True
                        break

                    next_domains[other_id] = filtered

                if not failed and backtrack(next_domains):
                    return True

            else:
                # Naive backtracking without Forward Checking.
                if backtrack(current_domains):
                    return True

            del assignment[course_id]

        return False

    result = assignment.copy() if backtrack(domains) else None

    LAST_STATS.update({
        "nodes": nodes,
        "runtime_ms": (perf_counter() - started) * 1000,
        "strategy": strategy,
    })

    return result


def soft_constraint_score(
    instance: dict,
    assignment: Dict[str, Choice],
) -> float:
    """Optional soft-constraint scoring; no soft constraints implemented."""
    return 0.0
