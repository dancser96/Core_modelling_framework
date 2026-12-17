"""`python -m core_modelling init <folder> --config <name>`: a new use case's folder.

It copies the guided stage notebooks (`notebooks/NN_*.ipynb`) and the config template
(`conf/base/TEMPLATE.yml`) out of the clone the package sits in, names the config in the
notebooks' setup cells and in the template's `use_case`, and never overwrites a file. The two
dev-only notebooks (`00_synthetic_data`, `00_modelling_helper`) are not copied.
"""

import json
import re
from pathlib import Path

import core_modelling
from core_modelling.artifacts import local_path
from core_modelling.config.schema import USE_CASE_PATTERN

NOTEBOOK_PATTERN = "[0-9][0-9]_*.ipynb"
DEV_ONLY = {"00_synthetic_data.ipynb", "00_modelling_helper.ipynb"}
# The setup cells' config lines: `CONFIG = <path>  # comment` (02 to 06) and, in the Target
# Factory notebook, `CONFIGS = [<path>, <path>]`; the whole line is replaced.
CONFIG_LINE = re.compile(r"^CONFIG = .*$")
CONFIGS_LINE = re.compile(r"^CONFIGS = \[.*\]$")
USE_CASE_LINE = r"^use_case: <use_case>"


def _clone_root() -> Path:
    """The clone: the folder holding the package's `src/`, `notebooks/` and `conf/`."""
    return Path(core_modelling.__file__).resolve().parents[2]


def _name_config_line(line: str, config_path: Path) -> str:
    """One source line of a code cell (its newline kept) with the config's absolute path set;
    any other line unchanged. The path is written with forward slashes, a valid Python string
    on any system."""
    text = line.removesuffix("\n")
    newline = "\n" if line.endswith("\n") else ""
    path = f"Path({json.dumps(config_path.as_posix())})"
    comment = "# this use case's config; edit when the folder moves"
    if CONFIG_LINE.match(text):
        text = f"CONFIG = {path}  {comment}"
    elif CONFIGS_LINE.match(text):
        text = f"CONFIGS = [{path}]  {comment}"
    return text + newline


def _named_notebook(source: Path, config_path: Path) -> str:
    """The notebook's text with `CONFIG` / `CONFIGS` set in its code cells, in the originals'
    format (indent 1, a final newline). A notebook that names no config is unchanged; one that
    uses `CONFIG` without a line to set is refused, as it would run on the clone's example. A
    cell source stored as one string (nbformat allows it) is read as its lines and stays one
    string."""
    notebook = json.loads(source.read_text(encoding="utf-8"))
    uses_config, replaced = False, 0
    for cell in notebook["cells"]:
        if cell["cell_type"] != "code":
            continue
        as_text = isinstance(cell["source"], str)
        lines = cell["source"].splitlines(keepends=True) if as_text else cell["source"]
        named = [_name_config_line(line, config_path) for line in lines]
        uses_config = uses_config or any("CONFIG" in line for line in lines)
        replaced += sum(new != old for new, old in zip(named, lines, strict=True))
        cell["source"] = "".join(named) if as_text else named
    if uses_config and not replaced:
        raise ValueError(
            f"init: {source.name} uses CONFIG but has no line `CONFIG = ...` or "
            "`CONFIGS = [...]` to set"
        )
    return json.dumps(notebook, indent=1, ensure_ascii=False) + "\n"


def _named_template(source: Path, config: str) -> str:
    """The config template's text with `use_case` set to the config's name."""
    text, count = re.subn(
        USE_CASE_LINE,
        f"use_case: {config}",
        source.read_text(encoding="utf-8"),
        count=1,
        flags=re.M,
    )
    if count != 1:
        raise ValueError(f"init: {source.name} has no `use_case: <use_case>` line to set")
    return text


def _missing_in(clone: Path) -> list[str]:
    """What init copies from the clone and the clone lacks."""
    missing = [] if (clone / "notebooks").is_dir() else ["the notebooks/ folder"]
    return missing + (
        [] if (clone / "conf/base/TEMPLATE.yml").is_file() else ["conf/base/TEMPLATE.yml"]
    )


def init_use_case(folder: str, config: str) -> list[str]:
    """Copy the guided notebooks and the config template into `folder`, naming the config
    `config` (a use-case name; the file is `<folder>/<config>.yml`), and return the paths
    written. Every text is built before anything is written, so a refusal leaves no half-made
    folder. A file that exists is left alone; this function prints it as skipped, and the command
    prints the paths written."""
    if not re.fullmatch(USE_CASE_PATTERN, config):
        raise ValueError(f"init: the config name {config!r} must match {USE_CASE_PATTERN}")
    clone = _clone_root()
    if missing := _missing_in(clone):
        raise FileNotFoundError(
            f"init: {' and '.join(missing)} missing beside the package at {clone}: init "
            "copies them out of the clone, not from an installed copy"
        )
    try:
        target_dir = local_path(folder)  # a URI is refused: the folder is on the disk (T2)
    except ValueError as error:
        raise ValueError(f"init: {error}") from error
    config_path = (target_dir / f"{config}.yml").resolve()
    notebooks = sorted(
        path for path in (clone / "notebooks").glob(NOTEBOOK_PATTERN) if path.name not in DEV_ONLY
    )
    if not notebooks:
        raise FileNotFoundError(
            f"init: no notebook matches {NOTEBOOK_PATTERN} in {clone / 'notebooks'}, so the new "
            "folder would hold a config and no notebook; nothing was written"
        )
    files = [(target_dir / path.name, _named_notebook(path, config_path)) for path in notebooks]
    files.append((config_path, _named_template(clone / "conf/base/TEMPLATE.yml", config)))
    target_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for target, text in files:
        if target.exists():
            print(f"skipped, exists: {target}")
            continue
        target.write_text(text, encoding="utf-8")
        written.append(str(target))
    return written
