"""Code rules that ruff can't check: every function, private ones included, has a docstring;
the framework never reads a trap's name; notebooks are committed without outputs; a run folder
is read without Training's code or FLAML; every parquet path Spark sees goes through
`spark_path`."""

import ast
import json
import subprocess
import sys
from pathlib import Path

CODE_DIRS = [Path("src/core_modelling"), Path("synthetic/src/synthetic"), Path("tests")]


def test_every_function_has_a_docstring() -> None:
    """Ruff's docstring rules skip private functions; CLAUDE.md §1 rule 10 covers them too."""
    root = Path(__file__).resolve().parents[1]
    missing = [
        f"{path.relative_to(root)}:{node.lineno} {node.name}"
        for code_dir in CODE_DIRS
        for path in sorted((root / code_dir).rglob("*.py"))
        for node in ast.walk(ast.parse(path.read_text()))
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and not ast.get_docstring(node)
    ]
    assert not missing, "functions without a docstring:\n" + "\n".join(missing)


def test_framework_code_never_reads_trap_names() -> None:
    """The synthetic mart's planted columns carry `_trap_<kind>` names so people and tests can tell
    them apart; the framework must find them from their statistics alone, since real data has no
    such names."""
    root = Path(__file__).resolve().parents[1]
    offenders = [
        str(path.relative_to(root))
        for path in sorted((root / "src/core_modelling").rglob("*.py"))
        if "_trap_" in path.read_text()
    ]
    assert not offenders, "framework code mentions trap names:\n" + "\n".join(offenders)


def test_notebooks_are_committed_without_outputs() -> None:
    """A notebook's outputs can hold data, a machine's name or a home path, so only
    `00_synthetic_data`, which shows synthetic data alone, keeps them (D-064,
    `notebooks/README.md`)."""
    root = Path(__file__).resolve().parents[1]
    with_outputs = [
        path.name
        for path in sorted(
            [*(root / "notebooks").glob("*.ipynb"), *(root / "notebooks/review").glob("*.ipynb")]
        )
        if path.name != "00_synthetic_data.ipynb"
        and any(cell.get("outputs") for cell in json.loads(path.read_text())["cells"])
    ]
    assert not with_outputs, f"clear the outputs of {with_outputs} before committing"


def _imported_modules(path: Path) -> list[str]:
    """Every module a source file imports by name, `from x import y` as `x.y` and `x`."""
    names = []
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            names += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            names += [node.module, *(f"{node.module}.{alias.name}" for alias in node.names)]
    return names


def _offenders(paths: list[Path], package: str, allowed: set[str]) -> list[str]:
    """The files among `paths` that import from `package`, with what they import, beyond the
    `allowed` names."""
    root = Path(__file__).resolve().parents[1]
    found = []
    for path in paths:
        bad = [
            name
            for name in _imported_modules(path)
            if (name == package or name.startswith(f"{package}.")) and name not in allowed
        ]
        found += [f"{path.relative_to(root)}: {name}" for name in bad]
    return found


def test_a_run_folder_is_read_without_training_code() -> None:
    """Evaluation, reporting and the run folder's readers never import Training, and `run` only
    its stage function, so register, Inference and Monitoring can read a run folder alone;
    neither Evaluation nor Training imports EDA."""
    package = Path(__file__).resolve().parents[1] / "src/core_modelling"
    readers = [
        *sorted((package / "evaluation").rglob("*.py")),
        *sorted((package / "reporting").rglob("*.py")),
        package / "runs.py",
        package / "run_artifacts.py",
    ]
    training = {"core_modelling.training", "core_modelling.training.run_training"}
    offenders = _offenders(readers, "core_modelling.training", set())
    offenders += _offenders([package / "run.py"], "core_modelling.training", training)
    modellers = sorted((package / "evaluation").rglob("*.py"))
    modellers += sorted((package / "training").rglob("*.py"))
    offenders += _offenders(modellers, "core_modelling.eda", set())
    assert not offenders, "imports across the run folder's boundary:\n" + "\n".join(offenders)


def _is_spark_path(node: ast.expr | None, names: set[str]) -> bool:
    """Whether `node` is a `spark_path(...)` call or a name in `names`."""
    if isinstance(node, ast.Name):
        return node.id in names
    return isinstance(node, ast.Call) and getattr(node.func, "id", None) == "spark_path"


def _unwrapped_parquet_calls(function: ast.FunctionDef) -> list[int]:
    """The lines of `function`'s `.parquet(` calls whose path is neither a `spark_path(...)`
    call nor a name the function assigns from one."""
    nodes = list(ast.walk(function))
    assigned = [node for node in nodes if isinstance(node, ast.Assign)]
    wrapped = {target.id for node in assigned if _is_spark_path(node.value, set())
               for target in node.targets if isinstance(target, ast.Name)}  # fmt: skip
    calls = [node for node in nodes if isinstance(node, ast.Call)]
    parquet = [call for call in calls if getattr(call.func, "attr", None) == "parquet"]
    return [call.lineno for call in parquet
            if not _is_spark_path(call.args[0] if call.args else None, wrapped)]  # fmt: skip


def test_every_parquet_path_goes_through_spark_path() -> None:
    """Every `.parquet(` call in the framework (Spark's; pandas' are `read_parquet` and
    `to_parquet`) takes its path through `spark_path`, as the call itself or a name assigned
    from one in the same function: inside the bank a path without a scheme is the user's HDFS
    home (D-144 (b))."""
    root = Path(__file__).resolve().parents[1]
    offenders = {
        f"{path.relative_to(root)}:{line}"
        for path in sorted((root / "src/core_modelling").rglob("*.py"))
        for function in ast.walk(ast.parse(path.read_text()))
        if isinstance(function, ast.FunctionDef)
        for line in _unwrapped_parquet_calls(function)
    }
    assert not offenders, "a parquet path without spark_path:\n" + "\n".join(sorted(offenders))


def test_importing_evaluation_leaves_flaml_unimported() -> None:
    """Evaluation's import chain holds no FLAML, checked in a fresh interpreter (the package's
    compat shim runs first, as in any import of it)."""
    check = "import sys, core_modelling.evaluation; assert 'flaml' not in sys.modules"
    result = subprocess.run(  # noqa: S603  (this interpreter, a fixed command)
        [sys.executable, "-c", check], capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stderr
