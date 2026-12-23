"""Run a use case from a clean folder, as a user does on the first day and on the day after.

The close gate of a major step (`CLAUDE.md` §1 → Task sizes), dev-only and not collected by
pytest: `python tests/clean_folder_run.py [folder]`. The suite starts every stage from fresh
fixtures, so it never meets what this run does:

1. `init` makes the use case's folder; the example config and an environment file with its own
   data root go in; the guided notebooks run in order as "Run All" would, with the CLI's decisions
   (a setting, the sign-off) between them, up to a registered version and a scored batch.
2. The second pass: a second use case joins the saved model input, and `run` takes both configs
   through Target Factory and EDA: the first one's second run, the new one's first.

It reads the `dev` synthetic dataset under `data/01_raw/` and takes about eight minutes.
"""

import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import nbformat
import yaml
from nbclient import NotebookClient

REPO = Path(__file__).resolve().parents[1]
# A notebook's own settings: the environment comes from the variable, the run is the first one.
NOTEBOOK_LINES = {"ENVIRONMENT = ": "ENVIRONMENT = None", 'RUN = "r007"': 'RUN = "r001"'}
FIRST_NOTEBOOKS = [
    "00_environment_check",
    "01_target_factory",
    "00_audit_log",
    "02_eda",
    "03_feature_checks",
]
REASON = "clean-folder run: a workflow check only"


def write_environment(folder: Path) -> Path:
    """Copy the local environment file with the data root under `folder` and the `dev` sources."""
    env = yaml.safe_load((REPO / "conf/local/environment.yml").read_text())
    old_root, new_root = env["roots"]["data"], str(folder / "data")
    env["roots"]["data"] = new_root
    for source in env["sources"].values():
        if "/01_raw/" in source["path"]:
            source["path"] = source["path"].replace("synthetic_canonical", "synthetic_dev")
        else:
            source["path"] = source["path"].replace(old_root, new_root)
    path = folder / "environment.yml"
    path.write_text(yaml.safe_dump(env))
    return path


def run_cli(*args: str) -> None:
    """Run one `python -m core_modelling` command and stop the whole run when it fails."""
    started = time.time()
    subprocess.run([sys.executable, "-m", "core_modelling", *args], check=True, cwd=REPO)
    print(f"### {' '.join(args[:2])}: ok in {time.time() - started:.0f}s", flush=True)


def run_notebook(use_case: Path, name: str) -> None:
    """Execute one of the folder's notebooks top to bottom, in the folder."""
    notebook = nbformat.read(use_case / f"{name}.ipynb", as_version=4)
    for cell in notebook.cells:
        if cell.cell_type == "code":
            lines = cell.source.splitlines()
            for start, new in NOTEBOOK_LINES.items():
                lines = [new if line.startswith(start) else line for line in lines]
            cell.source = "\n".join(lines)
    started = time.time()
    NotebookClient(
        notebook, timeout=3000, resources={"metadata": {"path": str(use_case)}}
    ).execute()
    print(f"### {name}: ok in {time.time() - started:.0f}s", flush=True)


def make_use_case(folder: Path, name: str) -> Path:
    """Make a use case's folder with `init` and put the shipped example config in it."""
    use_case = folder / name
    run_cli("init", "--config", name, str(use_case))
    shutil.copy(REPO / f"conf/base/{name}.yml", use_case / f"{name}.yml")
    return use_case / f"{name}.yml"


def main() -> None:
    """Run both passes; any failing step raises."""
    folder = (
        Path(sys.argv[1])
        if len(sys.argv) > 1
        else Path(tempfile.mkdtemp(prefix="clean_folder_run_"))
    )
    folder.mkdir(parents=True, exist_ok=True)
    if any(folder.iterdir()):
        raise SystemExit(f"{folder} is not empty: name a new or an empty folder")
    os.environ["CORE_MODELLING_ENVIRONMENT"] = str(write_environment(folder))

    config = make_use_case(folder, "cc_acquisition")
    for name in FIRST_NOTEBOOKS:
        run_notebook(config.parent, name)
    run_cli("decide", str(config), "--set", "training.max_iter=10", "--reason", REASON)
    for name in ("04_training", "05_evaluation"):
        run_notebook(config.parent, name)
    run_cli("decide", str(config), "--sign-off", "--run", "r001", "--reason", REASON)
    for name in ("06_register", "07_inference"):
        run_notebook(config.parent, name)

    # Both configs in one call: they share a model input, and a save that leaves one out is refused
    second = make_use_case(folder, "td_acquisition")
    run_cli("run", str(config), str(second), "--stages", "target_factory", "eda")
    print(f"### CLEAN FOLDER RUN DONE in {folder}", flush=True)


if __name__ == "__main__":
    main()
