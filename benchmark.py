
import argparse
import csv
import statistics
import time
from pathlib import Path

import sys

PROJECT_DIR = Path(__file__).resolve().parent
STARTER_DIR = PROJECT_DIR / "starter"
DATA_DIR = PROJECT_DIR / "data"

sys.path.insert(0, str(STARTER_DIR))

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

        if solution is None:
            valid = instance_name == "unsat"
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
        "mean_nodes": statistics.mean(node_counts),
        "correct": all(valid_results),
        "validity": (
            "N/A (no assignment)"
            if instance_name == "unsat"
            else "PASS" if all(valid_results) else "FAIL"
        ),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repeats", type=int, default=5)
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
                f"{result['mean_runtime_ms']:>12.3f} ms"
                f"{result['mean_nodes']:>12.1f}"
                f"{result['validity']:>18}"
                f"{'PASS' if result['correct'] else 'FAIL':>12}"
            )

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
                "mean_nodes",
                "validity",
                "correct",
            ],
        )
        writer.writeheader()
        writer.writerows(results)

    print("\nCSV saved to:", output_path)


if __name__ == "__main__":
    main()
