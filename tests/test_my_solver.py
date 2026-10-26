
from pathlib import Path
import importlib.util
import sys


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
STARTER_DIR = PROJECT_ROOT / "starter"


def load_module(module_name, file_path):
    spec = importlib.util.spec_from_file_location(
        module_name, file_path
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


loaders = load_module(
    "project07_test_loaders",
    STARTER_DIR / "loaders.py",
)

student_core = load_module(
    "project07_test_student_core",
    STARTER_DIR / "student_core.py",
)


def test_satisfiable_instances_have_valid_solutions():
    for name in ("feasible", "restricted_rooms", "extra_lecturer"):
        instance = loaders.load_instance(DATA_DIR / f"instance_{name}")

        for strategy in ("naive", "heuristic"):
            solution = student_core.solve_csp(
                instance,
                strategy=strategy,
            )

            assert solution is not None, (
                f"{name} should have a solution using {strategy}"
            )

            is_valid, violations = loaders.validate_assignment(
                instance, solution
            )

            assert is_valid, f"{name}, {strategy}: {violations}"
            assert len(solution) == len(instance["courses"])


def test_unsat_instance_has_no_solution():
    instance = loaders.load_instance(DATA_DIR / "instance_unsat")

    for strategy in ("naive", "heuristic"):
        solution = student_core.solve_csp(
            instance,
            strategy=strategy,
        )

        assert solution is None, (
            f"UNSAT instance unexpectedly got a solution using {strategy}"
        )
