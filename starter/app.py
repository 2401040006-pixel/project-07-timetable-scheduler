

"""Streamlit app for Project 07 — University Timetable Scheduler."""


from pathlib import Path


import pandas as pd
import streamlit as st


import loaders
import student_core






DATA_DIR = Path(__file__).resolve().parent.parent / "data"


INSTANCE_NAMES = [
    "feasible",
    "restricted_rooms",
    "extra_lecturer",
    "unsat",
]


st.set_page_config(
    page_title="University Timetable Scheduler",
    page_icon="📅",
    layout="wide",
)


st.title("📅 University Timetable Scheduler")
st.write(
    "Generate a university timetable using Constraint Satisfaction "
    "Problem (CSP) search algorithms."
)







with st.sidebar:
    st.header("⚙️ Scheduler settings")


    instance_name = st.selectbox(
        "Choose a problem instance",
        INSTANCE_NAMES,
        index=0,
    )


    strategy_label = st.selectbox(
        "Choose an algorithm",
        [
            "Naive Backtracking",
            "Heuristic (MRV + Forward Checking)",
        ],
    )


    strategy = (
        "naive"
        if strategy_label == "Naive Backtracking"
        else "heuristic"
    )


    st.caption(
        "The unsat instance is designed to have no legal timetable."
    )


    generate = st.button(
        "Generate timetable",
        type="primary",
        use_container_width=True,
    )







instance_dir = DATA_DIR / f"instance_{instance_name}"


try:
    instance = loaders.load_instance(instance_dir)
except loaders.SchemaError as exc:
    st.error(f"Could not load the problem instance: {exc}")
    st.stop()
except Exception as exc:
    st.error(f"Unexpected error while loading data: {exc}")
    st.stop()




st.subheader(f"Problem instance: {instance_name}")


description = instance["constraints"].get("description", "")
if description:
    st.caption(description)






col1, col2, col3, col4 = st.columns(4)


col1.metric("Courses", len(instance["courses"]))
col2.metric("Lecturers", len(instance["lecturers"]))
col3.metric("Rooms", len(instance["rooms"]))
col4.metric("Timeslots", len(instance["all_slots"]))







with st.expander("📚 Course information"):
    course_rows = []


    for course in instance["courses"]:
        course_rows.append({
            "Course ID": course["course_id"],
            "Course name": course["course_name"],
            "Cohort": course["cohort"],
            "Required room type": course["required_room_type"],
            "Minimum capacity": course["min_capacity"],
            "Eligible lecturers": ", ".join(
                course["eligible_lecturers"]
            ),
        })


    st.dataframe(
        pd.DataFrame(course_rows),
        use_container_width=True,
        hide_index=True,
    )




with st.expander("👨‍🏫 Lecturer information"):
    lecturer_rows = []


    for lecturer_id, lecturer in instance["lecturers"].items():
        lecturer_rows.append({
            "Lecturer ID": lecturer_id,
            "Name": lecturer["name"],
            "Available timeslots": len(
                lecturer["available_slots"]
            ),
        })


    st.dataframe(
        pd.DataFrame(lecturer_rows),
        use_container_width=True,
        hide_index=True,
    )




with st.expander("🏫 Room information"):
    room_rows = []


    for room_id, room in instance["rooms"].items():
        room_rows.append({
            "Room ID": room_id,
            "Room type": room["room_type"],
            "Capacity": room["capacity"],
            "Available timeslots": len(
                room["available_slots"]
            ),
        })


    st.dataframe(
        pd.DataFrame(room_rows),
        use_container_width=True,
        hide_index=True,
    )




with st.expander("📋 Hard and extra constraints"):
    st.json(instance["constraints"])







if generate:
    try:
        with st.spinner("Searching for a timetable..."):
            solution = student_core.solve_csp(
                instance,
                strategy=strategy,
            )


        stats = student_core.LAST_STATS.copy()


        st.session_state["timetable_result"] = {
            "instance_name": instance_name,
            "strategy": strategy,
            "solution": solution,
            "stats": stats,
        }


    except Exception as exc:
        st.error(f"An error occurred while solving the CSP: {exc}")







result = st.session_state.get("timetable_result")


if result is not None:
    # Avoid showing a previous result under different settings.
    if result["instance_name"] != instance_name:
        st.info("Click **Generate timetable** to solve this instance.")
        st.stop()


    solution = result["solution"]
    stats = result["stats"]


    st.divider()
    st.header("📊 Solver results")


    metric1, metric2, metric3 = st.columns(3)


    metric1.metric(
        "Runtime",
        f"{stats.get('runtime_ms', 0.0):.3f} ms",
    )


    metric2.metric(
        "Nodes explored",
        stats.get("nodes", 0),
    )


    metric3.metric(
        "Algorithm",
        result["strategy"].upper(),
    )


    if solution is None:
        st.warning(
            "No legal timetable was found for this instance."
        )


        if instance_name == "unsat":
            st.success(
                "The solver returned no solution for the UNSAT instance."
            )
        else:
            st.error(
                "This instance is expected to be solvable. "
                "Check the solver implementation and constraints."
            )


    else:
        is_valid, violations = loaders.validate_assignment(
            instance,
            solution,
        )


        if is_valid:
            st.success(
                f"Legal timetable found! "
                f"{len(solution)} courses have been scheduled."
            )
        else:
            st.error(
                "The solver returned a timetable that violates "
                "one or more hard constraints."
            )


            for violation in violations:
                st.write(f"- {violation}")


        

        st.subheader("🗓️ Course assignments")


        courses_by_id = {
            course["course_id"]: course
            for course in instance["courses"]
        }


        assignment_rows = []


        for course_id, choice in solution.items():
            lecturer_id, room_id, slot_id = choice
            course = courses_by_id[course_id]
            slot = instance["slot_info"][slot_id]


            assignment_rows.append({
                "Course ID": course_id,
                "Course name": course["course_name"],
                "Cohort": course["cohort"],
                "Day": slot["day"],
                "Period": slot["period"],
                "Start": slot["start_time"],
                "End": slot["end_time"],
                "Lecturer": lecturer_id,
                "Room": room_id,
                "Timeslot ID": slot_id,
            })


        assignment_df = pd.DataFrame(assignment_rows)


        if not assignment_df.empty:
            assignment_df = assignment_df.sort_values(
                by=["Day", "Period", "Course ID"]
            )


        st.dataframe(
            assignment_df,
            use_container_width=True,
            hide_index=True,
        )




        st.subheader("📅 Weekly timetable grid")


        slot_info = instance["slot_info"]


        days = list(dict.fromkeys(
            info["day"] for info in slot_info.values()
        ))


        periods = sorted({
            info["period"] for info in slot_info.values()
        })


        grid = pd.DataFrame(
            "",
            index=[f"Period {period}" for period in periods],
            columns=days,
        )


        for course_id, choice in solution.items():
            lecturer_id, room_id, slot_id = choice
            slot = slot_info[slot_id]
            day = slot["day"]
            period = slot["period"]


            cell_text = (
                f"{course_id} — {courses_by_id[course_id]['course_name']}\n"
                f"Room: {room_id}\n"
                f"Lecturer: {lecturer_id}\n"
                f"{slot['start_time']}–{slot['end_time']}"
            )


            row_label = f"Period {period}"


            if row_label in grid.index and day in grid.columns:
                existing = grid.loc[row_label, day]


                if existing:
                    grid.loc[row_label, day] = (
                        existing + "\n\n---\n\n" + cell_text
                    )
                else:
                    grid.loc[row_label, day] = cell_text


        st.dataframe(
            grid,
            use_container_width=True,
        )
        csv_data = assignment_df.to_csv(index=False).encode("utf-8-sig")


        st.download_button(
            label="Download timetable as CSV",
            data=csv_data,
            file_name=f"timetable_{instance_name}.csv",
            mime="text/csv",
        )


else:
    st.info(
        "Choose an instance and an algorithm in the sidebar, "
        "then click **Generate timetable**."
    )



