
import argparse
import csv
import statistics
import time
from pathlib import Path

import sys

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_DIR = Path(__file__).resolve().parents[1]
STARTER_DIR = PROJECT_DIR / "starter"
DATA_DIR = PROJECT_DIR / "data"

STARTER_PATH = str(STARTER_DIR.resolve())
print("DEBUG STARTER PATH:", STARTER_PATH)
print("DEBUG EXISTS:", Path(STARTER_PATH, "loaders.py").exists())

sys.path.insert(0, STARTER_PATH)

import loaders
import student_core


INSTANCES = [
    "feasible",
    "restricted_rooms",
    "extra_lecturer",
    "unsat",
]

STRATEGIES = ["naive", "heuristic"]


def run_benchmark(instance_name, strategy, repeats):
    instance_dir = DATA_DIR / f"instance_{instance_name}"
    instance = loaders.load_instance(instance_dir)

        # Warm-up run: exclude this run from measurements.
    student_core.solve_csp(
        instance,
        strategy=strategy,
    )

    runtimes = []
    node_counts = []
    valid_results = []

    for _ in range(repeats):
        start = time.perf_counter()
        solution = student_core.solve_csp(
            instance,
            strategy=strategy,
        )
        elapsed_ms = (time.perf_counter() - start) * 1000

        stats = student_core.LAST_STATS.copy()
        runtimes.append(
            stats.get("runtime_ms", elapsed_ms)
        )
        node_counts.append(stats.get("nodes", 0))

        if instance_name == "unsat":
            valid = (
                solution is None
                and verify_unsat_witness(instance)
            )

        elif solution is None:
            valid = False

        else:
            is_valid, _ = loaders.validate_assignment(
                instance, solution
            )
            valid = is_valid

        valid_results.append(valid)

    return {
        "instance": instance_name,
        "strategy": strategy,
        "mean_runtime_ms": statistics.mean(runtimes),
        "std_runtime_ms": (
            statistics.stdev(runtimes)
            if len(runtimes) > 1 else 0.0
        ),
        "mean_nodes": statistics.mean(node_counts),
        "correct": all(valid_results),
        "validity": (
            "N/A (no assignment)"
            if instance_name == "unsat"
            else "PASS" if all(valid_results) else "FAIL"
        ),
    }

def verify_unsat_witness(instance):
    """Verify the structural contradiction in the UNSAT fixture."""

    courses = {
        course["course_id"]: course
        for course in instance["courses"]
    }

    course_1 = courses.get("U01")
    course_2 = courses.get("U02")
    lecturer = instance["lecturers"].get("L09")

    if course_1 is None or course_2 is None or lecturer is None:
        return False

    # Both courses must belong to the same cohort.
    same_cohort = (
        course_1["cohort"] == course_2["cohort"]
    )

    # Both courses must exclusively require lecturer L09.
    only_lecturer_1 = (
        course_1["eligible_lecturers"] == ["L09"]
    )
    only_lecturer_2 = (
        course_2["eligible_lecturers"] == ["L09"]
    )

    # L09 must have exactly one available timeslot.
    available_slots = lecturer["available_slots"]
    only_one_slot = len(available_slots) == 1

    # Both relevant conflict constraints must be active.
    hard_constraints = set(
        instance["constraints"]["hard_constraints"]
    )

    conflict_rules_active = (
        "no_lecturer_double_booking" in hard_constraints
        and "no_cohort_double_booking" in hard_constraints
    )

    return (
        same_cohort
        and only_lecturer_1
        and only_lecturer_2
        and only_one_slot
        and conflict_rules_active
    )


def add_comparison_metrics(results):
    """Add speedup and node reduction for each instance."""

    for result in results:
        result["speedup_naive_over_heuristic"] = None
        result["node_reduction_percent"] = None

    for instance_name in INSTANCES:
        naive = next(
            r for r in results
            if r["instance"] == instance_name
            and r["strategy"] == "naive"
        )

        heuristic = next(
            r for r in results
            if r["instance"] == instance_name
            and r["strategy"] == "heuristic"
        )

        naive_runtime = naive["mean_runtime_ms"]
        heuristic_runtime = heuristic["mean_runtime_ms"]
        naive_nodes = naive["mean_nodes"]
        heuristic_nodes = heuristic["mean_nodes"]

        if heuristic_runtime > 0:
            speedup = naive_runtime / heuristic_runtime
        else:
            speedup = None

        if naive_nodes > 0:
            node_reduction = (
                (naive_nodes - heuristic_nodes)
                / naive_nodes
                * 100
            )
        else:
            node_reduction = None

        naive["speedup_naive_over_heuristic"] = speedup
        naive["node_reduction_percent"] = node_reduction

        heuristic["speedup_naive_over_heuristic"] = speedup
        heuristic["node_reduction_percent"] = node_reduction
        
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repeats", type=int, default=30)
    args = parser.parse_args()

    if args.repeats < 1:
        parser.error("--repeats must be at least 1")

    results = []

    print("\nPROJECT 07 BENCHMARK")
    print("-" * 90)

    for instance_name in INSTANCES:
        for strategy in STRATEGIES:
            result = run_benchmark(
                instance_name,
                strategy,
                args.repeats,
            )
            results.append(result)

            print(
                    f"{result['instance']:<22}"
                    f"{result['strategy']:<12}"
                    f"{result['mean_runtime_ms']:>10.3f} ms"
                    f"{result['std_runtime_ms']:>10.3f} ms"
                    f"{result['mean_nodes']:>10.1f}"
                    f"{result['validity']:>18}"
                    f"{'PASS' if result['correct'] else 'FAIL':>12}"
                )
    add_comparison_metrics(results)
    output_path = PROJECT_DIR / "benchmark_results.csv"

    with output_path.open(
        "w", newline="", encoding="utf-8-sig"
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "instance",
                "strategy",
                "mean_runtime_ms",
                "std_runtime_ms",
                "mean_nodes",
                "speedup_naive_over_heuristic",
                "node_reduction_percent",
                "validity",
                "correct",
            ],
        )
        writer.writeheader()
        writer.writerows(results)

    print("\nCSV saved to:", output_path)


if __name__ == "__main__":
    main()
