"""Professional Streamlit dashboard for Project 07 — University Timetable Scheduler.

This UI preserves the existing solver API:
    student_core.solve_csp(instance, strategy="naive" | "heuristic")
and loader API:
    loaders.load_instance(path)
    loaders.validate_assignment(instance, solution)
"""

from pathlib import Path
import html
import colorsys

import pandas as pd
import streamlit as st

import loaders
import student_core


# ---------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------
DATA_DIR = Path(__file__).resolve().parent.parent / "data"

st.set_page_config(
    page_title="University Scheduling Management System",
    page_icon="📅",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Neutral, professional dashboard styling.
st.markdown(
    """
    <style>
    .stApp { background: #f5f7fb; }
    [data-testid="stSidebar"] { background: #ffffff; border-right: 1px solid #e7ebf2; }
    .block-container { padding-top: 1.6rem; padding-bottom: 2.5rem; max-width: 1500px; }
    .hero {
        padding: 1.35rem 1.55rem; border-radius: 16px;
        background: linear-gradient(115deg, #142b4a 0%, #234d73 100%);
        color: white; margin-bottom: 1.2rem;
    }
    .hero-kicker { color: #b9d2e8; font-size: .76rem; letter-spacing: .13em;
        text-transform: uppercase; font-weight: 700; }
    .hero-title { font-size: 1.8rem; font-weight: 750; margin: .25rem 0; }
    .hero-sub { color: #d9e6f2; font-size: .92rem; }
    .section-label { color: #526176; font-size: .78rem; font-weight: 750;
        letter-spacing: .09em; text-transform: uppercase; margin: .3rem 0 .65rem; }
    .metric-card {
        background: white; border: 1px solid #e7ebf2; border-radius: 13px;
        padding: 1rem 1.05rem; min-height: 105px;
    }
    .metric-label { color: #66758a; font-size: .78rem; font-weight: 650; }
    .metric-value { color: #172b45; font-size: 1.75rem; font-weight: 750; margin-top: .22rem; }
    .metric-note { color: #8995a5; font-size: .73rem; margin-top: .1rem; }
    .schedule-card {
        border-radius: 10px; padding: 9px 10px; margin: 5px 0;
        min-height: 82px; color: #203047; font-size: .78rem;
    }
    .schedule-card.lecturer-card {
        background-color: #DBEAFE !important;
        border-left: 4px solid #2563EB !important;
    }
    .schedule-card.room-card {
        background-color: #FCE7F3 !important;
        border-left: 4px solid #DB2777 !important;
    }
    .schedule-card.cohort-card {
        background-color: #DCFCE7 !important;
        border-left: 4px solid #16A34A !important;
    }
    .schedule-id { font-weight: 800; font-size: .82rem; }
    .schedule-name { font-weight: 650; margin: 2px 0 5px; }
    .schedule-meta { color: #526176; font-size: .7rem; line-height: 1.45; }
    .empty-slot {
        min-height: 82px; margin: 5px 0; padding: 10px;
        border: 1px dashed #dce3ec; border-radius: 10px;
        color: #a0aaba; font-size: .72rem; background: #fafbfd;
    }
    .small-muted { color: #78869a; font-size: .78rem; }
    div[data-testid="stMetric"] {
        background: white; border: 1px solid #e7ebf2; border-radius: 12px;
        padding: 12px 14px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------
def discover_instances():
    """Discover data/instance_* folders instead of hard-coding their names."""
    if not DATA_DIR.exists():
        return []
    return sorted(
        folder.name.replace("instance_", "", 1)
        for folder in DATA_DIR.iterdir()
        if folder.is_dir()
        and folder.name.startswith("instance_")
        and (folder / "courses.csv").exists()
    )


def safe_text(value):
    return html.escape(str(value))


def make_color(key, color_by):
    color_palette = {
        "Cohort": ("#DCFCE7", "#16A34A"),
        "Room": ("#FCE7F3", "#DB2777"),
        "Lecturer": ("#DBEAFE", "#2563EB"),
    }

    tint, accent = color_palette[color_by]
    return tint, accent

def assignment_dataframe(instance, solution):
    courses = {c["course_id"]: c for c in instance["courses"]}
    rows = []
    for course_id, choice in solution.items():
        lecturer_id, room_id, slot_id = choice
        course = courses[course_id]
        slot = instance["slot_info"][slot_id]
        rows.append(
            {
                "Course ID": course_id,
                "Course": course["course_name"],
                "Cohort": course["cohort"],
                "Day": slot["day"],
                "Period": int(slot["period"]),
                "Time": f'{slot["start_time"]}–{slot["end_time"]}',
                "Lecturer": lecturer_id,
                "Room": room_id,
                "Timeslot": slot_id,
            }
        )
    frame = pd.DataFrame(rows)
    if not frame.empty:
        day_order = {"Mon": 0, "Tue": 1, "Wed": 2, "Thu": 3,
                     "Fri": 4, "Sat": 5, "Sun": 6}
        frame["_day_order"] = frame["Day"].map(day_order).fillna(99)
        frame = frame.sort_values(
            ["_day_order", "Period", "Course ID"]
        ).drop(columns="_day_order")
    return frame


def detailed_constraint_checks(instance, solution):
    """Return transparent per-rule checks for the supplied assignment."""
    courses = {c["course_id"]: c for c in instance["courses"]}
    lecturers = instance["lecturers"]
    rooms = instance["rooms"]
    slot_info = instance["slot_info"]
    checks = []

    def add(name, ok, detail):
        checks.append({"Constraint": name, "Status": "PASS" if ok else "FAIL",
                       "Details": detail})

    eligible_ok = all(
        choice[0] in courses[cid]["eligible_lecturers"]
        for cid, choice in solution.items()
    )
    add("Lecturer eligibility", eligible_ok,
        "Every assigned lecturer belongs to the course eligibility list.")

    lecturer_available = all(
        choice[2] in lecturers[choice[0]]["available_slots"]
        for choice in solution.values()
    )
    add("Lecturer availability", lecturer_available,
        "Every lecturer is available in the assigned timeslot.")

    room_match = all(
        rooms[choice[1]]["room_type"] == courses[cid]["required_room_type"]
        and int(rooms[choice[1]]["capacity"]) >= int(courses[cid]["min_capacity"])
        for cid, choice in solution.items()
    )
    add("Room type and capacity", room_match,
        "Assigned rooms satisfy the required type and minimum capacity.")

    room_available = all(
        choice[2] in rooms[choice[1]]["available_slots"]
        for choice in solution.values()
    )
    add("Room availability", room_available,
        "Every assigned room is available in the selected timeslot.")

    def no_duplicate(index):
        seen = set()
        for choice in solution.values():
            key = (choice[index], choice[2])
            if key in seen:
                return False
            seen.add(key)
        return True

    add("No room double-booking", no_duplicate(1),
        "A room is not assigned to two courses in the same slot.")
    add("No lecturer double-booking", no_duplicate(0),
        "A lecturer is not assigned to two courses in the same slot.")

    cohort_slots = set()
    cohort_ok = True
    for cid, choice in solution.items():
        key = (courses[cid]["cohort"], choice[2])
        if key in cohort_slots:
            cohort_ok = False
            break
        cohort_slots.add(key)
    add("No cohort double-booking", cohort_ok,
        "A cohort does not have two courses in the same timeslot.")

    extra_rules = instance.get("constraints", {}).get("extra_constraints", [])
    for rule in extra_rules:
        if rule.get("type") == "lecturer_daily_limit":
            lecturer_id = rule["lecturer_id"]
            limit = int(rule.get("max_per_day", 1))
            counts = {}
            for choice in solution.values():
                assigned_lecturer, _, slot_id = choice
                if assigned_lecturer == lecturer_id:
                    day = slot_info[slot_id]["day"]
                    counts[day] = counts.get(day, 0) + 1
            ok = all(count <= limit for count in counts.values())
            add(
                f"Daily limit — {lecturer_id}",
                ok,
                f"Maximum {limit} course(s) per day; observed: {counts or 'none'}.",
            )
    return checks


def unsat_diagnostic(instance):
    """Explain the known structural bottleneck when it is present in actual data."""
    courses = instance["courses"]
    lecturers = instance["lecturers"]
    for lecturer_id, lecturer in lecturers.items():
        only_slot = lecturer.get("available_slots", [])
        if len(only_slot) != 1:
            continue
        slot_id = next(iter(only_slot))
        forced = [
            course for course in courses
            if course.get("eligible_lecturers") == [lecturer_id]
        ]
        for i, first in enumerate(forced):
            for second in forced[i + 1:]:
                if first["cohort"] == second["cohort"]:
                    return {
                        "lecturer": lecturer_id,
                        "slot": slot_id,
                        "course_a": first["course_id"],
                        "course_b": second["course_id"],
                        "cohort": first["cohort"],
                    }
    return None


def metric_card(label, value, note=""):
    st.markdown(
        f"""
        <div class="metric-card">
          <div class="metric-label">{safe_text(label)}</div>
          <div class="metric-value">{safe_text(value)}</div>
          <div class="metric-note">{safe_text(note)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------
# Sidebar and data loading
# ---------------------------------------------------------------------
with st.sidebar:
    st.markdown("## ⚙️ Scheduler")
    st.caption("UNIVERSITY SCHEDULING MANAGEMENT")
    instance_names = discover_instances()
    if not instance_names:
        st.error(f"No instance folders found in: {DATA_DIR}")
        st.stop()

    default_index = instance_names.index("feasible") if "feasible" in instance_names else 0
    instance_name = st.selectbox(
        "Problem instance",
        instance_names,
        index=default_index,
        format_func=lambda x: x.replace("_", " ").title(),
    )
    strategy_label = st.radio(
        "Solver strategy",
        ["Naive Backtracking", "Heuristic (MRV + Forward Checking)"],
    )
    strategy = "naive" if strategy_label.startswith("Naive") else "heuristic"
    st.markdown("---")
    st.markdown("**Solver controls**")
    generate = st.button("▶  Generate timetable", type="primary",
                         use_container_width=True)
    st.caption("The solver uses the selected instance and strategy.")
    st.markdown("---")
    st.caption("Project 07 · Constraint Satisfaction Problem")


instance_dir = DATA_DIR / f"instance_{instance_name}"
try:
    instance = loaders.load_instance(instance_dir)
except loaders.SchemaError as exc:
    st.error(f"Could not load the problem instance: {exc}")
    st.stop()
except Exception as exc:
    st.error(f"Unexpected error while loading data: {exc}")
    st.stop()


# ---------------------------------------------------------------------
# Header and overview
# ---------------------------------------------------------------------
st.markdown(
    f"""
    <div class="hero">
      <div class="hero-kicker">Academic operations · AI scheduling</div>
      <div class="hero-title">University Scheduling Management System</div>
      <div class="hero-sub">Constraint-based timetable planning, solver performance,
      and hard-constraint verification.</div>
    </div>
    """,
    unsafe_allow_html=True,
)

description = instance.get("constraints", {}).get("description", "")
st.markdown(f"### {instance_name.replace('_', ' ').title()}")
if description:
    st.caption(description)

overview = st.columns(4)
with overview[0]:
    metric_card("COURSES", len(instance["courses"]), "Scheduling variables")
with overview[1]:
    metric_card("LECTURERS", len(instance["lecturers"]), "Available instructors")
with overview[2]:
    metric_card("ROOMS", len(instance["rooms"]), "Physical resources")
with overview[3]:
    metric_card("TIMESLOTS", len(instance["all_slots"]), "Weekly time options")

with st.expander("Explore input data", expanded=False):
    tab_courses, tab_lecturers, tab_rooms, tab_constraints = st.tabs(
        ["Courses", "Lecturers", "Rooms", "Constraints"]
    )
    with tab_courses:
        st.dataframe(pd.DataFrame([
            {
                "Course ID": c["course_id"],
                "Course": c["course_name"],
                "Cohort": c["cohort"],
                "Room type": c["required_room_type"],
                "Min capacity": c["min_capacity"],
                "Eligible lecturers": ", ".join(c["eligible_lecturers"]),
            } for c in instance["courses"]
        ]), use_container_width=True, hide_index=True)
    with tab_lecturers:
        st.dataframe(pd.DataFrame([
            {"Lecturer ID": lid, "Name": item["name"],
             "Available slots": len(item["available_slots"])}
            for lid, item in instance["lecturers"].items()
        ]), use_container_width=True, hide_index=True)
    with tab_rooms:
        st.dataframe(pd.DataFrame([
            {"Room ID": rid, "Type": item["room_type"],
             "Capacity": item["capacity"],
             "Available slots": len(item["available_slots"])}
            for rid, item in instance["rooms"].items()
        ]), use_container_width=True, hide_index=True)
    with tab_constraints:
        st.json(instance["constraints"])


# ---------------------------------------------------------------------
# Run solver. The cache key includes BOTH selected instance and strategy.
# ---------------------------------------------------------------------
current_key = (instance_name, strategy)
if generate:
    try:
        with st.spinner("Searching the CSP state space..."):
            solved = student_core.solve_csp(instance, strategy=strategy)
        stats = student_core.LAST_STATS.copy()
        st.session_state["timetable_result"] = {
            "key": current_key,
            "solution": solved,
            "stats": stats,
        }
        st.session_state.pop("solve_error", None)
    except Exception as exc:
        st.session_state["solve_error"] = str(exc)
        st.session_state.pop("timetable_result", None)

if st.session_state.get("solve_error"):
    st.error(f"Solver error: {st.session_state['solve_error']}")

result = st.session_state.get("timetable_result")
if result is None or result.get("key") != current_key:
    st.info("Select an instance and solver strategy, then click **Generate timetable**.")
    st.stop()

solution = result["solution"]
stats = result["stats"]

st.markdown("---")
st.markdown("### Solver results")

if solution is None:
    result_cols = st.columns(3)
    with result_cols[0]:
        metric_card("RUNTIME", f"{stats.get('runtime_ms', 0.0):.3f} ms",
                    "Solver execution time")
    with result_cols[1]:
        metric_card("NODES EXPLORED", stats.get("nodes", 0),
                    "Candidate assignments attempted")
    with result_cols[2]:
        metric_card("RESULT", "UNSAT", "No complete assignment found")

    st.error("No legal timetable was found for this instance.")
    diagnostic = unsat_diagnostic(instance)
    if diagnostic:
        st.markdown("#### Verified structural conflict")
        st.warning(
            f"Courses **{diagnostic['course_a']}** and **{diagnostic['course_b']}** "
            f"are both restricted to lecturer **{diagnostic['lecturer']}**. "
            f"That lecturer is available only at **{diagnostic['slot']}**, and both "
            f"courses belong to cohort **{diagnostic['cohort']}**. "
            "They therefore cannot be scheduled without violating lecturer and cohort "
            "no-double-booking constraints."
        )
    else:
        st.info(
            "The finite-domain solver exhausted its search without finding a complete "
            "assignment. No specific conflict core was identified by this dashboard."
        )
    st.caption(
        "UNSAT means no complete assignment was found after the solver's search. "
        "The diagnostic above is shown only when the corresponding bottleneck is "
        "verified directly from the loaded instance data."
    )
    st.stop()


# Validate with the project's authoritative validator.
try:
    is_valid, violations = loaders.validate_assignment(instance, solution)
except Exception as exc:
    st.error(f"Could not validate the solver output: {exc}")
    st.stop()

assignment_df = assignment_dataframe(instance, solution)
checks = detailed_constraint_checks(instance, solution)

result_cols = st.columns(4)
with result_cols[0]:
    metric_card("RUNTIME", f"{stats.get('runtime_ms', 0.0):.3f} ms",
                "Solver execution time")
with result_cols[1]:
    metric_card("NODES EXPLORED", stats.get("nodes", 0),
                "Candidate assignments attempted")
with result_cols[2]:
    metric_card("SCHEDULED", f"{len(solution)} / {len(instance['courses'])}",
                "Courses assigned")
with result_cols[3]:
    metric_card("VALIDATION", "PASS" if is_valid else "FAIL",
                "Authoritative loader validation")

if is_valid:
    st.success("A complete timetable satisfying the validator's hard constraints was found.")
else:
    st.error("The solver returned an assignment that failed validation.")
    for violation in violations:
        st.write(f"- {violation}")

# ---------------------------------------------------------------------
# Timetable, monitors, and exports
# ---------------------------------------------------------------------
st.markdown("---")
tab_calendar, tab_assignments, tab_monitor, tab_export = st.tabs(
    ["🗓️ Weekly timetable", "📋 Assignments", "✓ Constraint monitor", "⇩ Export"]
)

with tab_calendar:
    st.markdown("#### Weekly calendar")
    color_by = st.selectbox(
        "Color courses by",
        ["Lecturer", "Room", "Cohort"]
    )
    courses_by_id = {c["course_id"]: c for c in instance["courses"]}
    slot_info = instance["slot_info"]
    days = list(dict.fromkeys(info["day"] for info in slot_info.values()))
    periods = sorted({int(info["period"]) for info in slot_info.values()})

    # Build a lookup; cohort/lecturer/room conflicts are separately monitored.
    by_day_period = {}
    for cid, choice in solution.items():
        lecturer_id, room_id, slot_id = choice
        slot = slot_info[slot_id]
        course = courses_by_id[cid]
        if color_by == "Lecturer":
            color_key = lecturer_id
        elif color_by == "Room":
            color_key = room_id
        else:
            color_key = course["cohort"]
        by_day_period.setdefault((slot["day"], int(slot["period"])), []).append(
            (cid, course, lecturer_id, room_id, slot, color_key)
        )

    header = st.columns([0.75] + [1] * len(days))
    header[0].markdown("**Period**")
    for idx, day in enumerate(days, start=1):
        header[idx].markdown(f"**{safe_text(day)}**")

    for period in periods:
        cells = st.columns([0.75] + [1] * len(days))
        cells[0].markdown(f"**P{period}**")
        for idx, day in enumerate(days, start=1):
            entries = by_day_period.get((day, period), [])
            if not entries:
                cells[idx].markdown('<div class="empty-slot">No class</div>',
                                    unsafe_allow_html=True)
                continue
            for cid, course, lecturer_id, room_id, slot, color_key in entries:
                tint, accent = make_color(color_key, color_by)
                card = f"""
                <div class="schedule-card {color_by.lower()}-card">
                  <div class="schedule-id">{safe_text(cid)}</div>
                  <div class="schedule-name">{safe_text(course['course_name'])}</div>
                  <div class="schedule-meta">
                    {safe_text(slot['start_time'])}–{safe_text(slot['end_time'])}<br>
                    Room: {safe_text(room_id)} · Lecturer: {safe_text(lecturer_id)}<br>
                    Cohort: {safe_text(course['cohort'])}
                  </div>
                </div>
                """
                cells[idx].markdown(card, unsafe_allow_html=True)

    st.caption(
        "Each card is colored by the selected attribute. The timetable displays "
        "all assigned courses; constraint checks are shown in the monitor tab."
    )

with tab_assignments:
    st.markdown("#### Course assignments")
    st.dataframe(assignment_df, use_container_width=True, hide_index=True)

with tab_monitor:
    st.markdown("#### Hard-constraint verification")
    passed = sum(item["Status"] == "PASS" for item in checks)
    st.progress(passed / len(checks) if checks else 0)
    st.caption(f"{passed} of {len(checks)} displayed checks passed.")
    st.dataframe(pd.DataFrame(checks), use_container_width=True, hide_index=True)
    if not is_valid:
        st.markdown("**Validator-reported violations**")
        for violation in violations:
            st.write(f"- {violation}")
    st.caption(
        "The detailed rows are recomputed from the returned assignment. "
        "The loader's validate_assignment result remains the authoritative overall check."
    )

with tab_export:
    st.markdown("#### Download schedule")
    csv_data = assignment_df.to_csv(index=False).encode("utf-8-sig")
    st.download_button(
        "Download timetable as CSV",
        data=csv_data,
        file_name=f"timetable_{instance_name}_{strategy}.csv",
        mime="text/csv",
        type="primary",
    )
    st.caption("CSV contains one row per assigned course, including day, period, room and lecturer.")

st.markdown("---")
st.markdown(
    '<div class="small-muted">Project 07 · CSP timetable scheduler · '
    'Naive Backtracking / MRV + Forward Checking</div>',
    unsafe_allow_html=True,
)
