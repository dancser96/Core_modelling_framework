"""`python -m core_modelling init <folder> --config <name> [--entity <name>]`: a new use case's
folder.

It copies the guided notebooks (`notebooks/NN_*.ipynb`: the stage notebooks and the `00_` ones a
use case reads beside them, the audit log's and the environment check) and the short config template
(`conf/base/TEMPLATE.yml`) out of the clone the package sits in, and never overwrites a file; the
reference that explains every field, `conf/base/TEMPLATE_reference.yml`, stays in the clone. In
the notebooks' code cells it sets the config's path and the use cases to score (this one); in the
template it sets `use_case` and, when given, the `entity` line. The run
to register and the period to score stay set by hand: neither exists yet. The notebooks under
`notebooks/review/` (for reading the code and the synthetic data) are not copied.
"""

import json
import re
from pathlib import Path

import core_modelling
from core_modelling.artifacts import local_path
from core_modelling.config.schema import USE_CASE_PATTERN

NOTEBOOK_PATTERN = "[0-9][0-9]_*.ipynb"
# The setup cells' lines init sets, each replaced whole: `CONFIG = <path>  # comment` (02 to
# 06) and, in the Target Factory notebook, `CONFIGS = [<path>, <path>]`; `USE_CASES = [<name>]`
# (07).
CONFIG_LINE = re.compile(r"^CONFIG = .*$")
CONFIGS_LINE = re.compile(r"^CONFIGS = \[.*\]$")
USE_CASES_LINE = re.compile(r"^USE_CASES = .*$")
USE_CASE_LINE = r"^use_case: <use_case>"
ENTITY_LINE = r"^entity: <entity>"

# A name a notebook uses, mapped to the line patterns that set it and what each line becomes.
LineSettings = dict[str, list[tuple[re.Pattern[str], str]]]


def _clone_root() -> Path:
    """The clone: the folder holding the package's `src/`, `notebooks/` and `conf/`."""
    return Path(core_modelling.__file__).resolve().parents[2]


def _line_settings(config_path: Path, config: str) -> LineSettings:
    """The setup lines init sets: the config's absolute path (forward slashes, a valid Python
    string on any system) and the use cases to score."""
    path = f"Path({json.dumps(config_path.as_posix())})"
    comment = "# this use case's config; edit when the folder moves"
    return {
        "CONFIG": [
            (CONFIG_LINE, f"CONFIG = {path}  {comment}"),
            (CONFIGS_LINE, f"CONFIGS = [{path}]  {comment}"),
        ],
        "USE_CASES": [
            (USE_CASES_LINE, f"USE_CASES = [{json.dumps(config)}]  # a call may name several")
        ],
    }


def _set_line(line: str, settings: LineSettings) -> tuple[str, str | None]:
    """One source line of a code cell (its newline kept) as init writes it, and the name it
    sets (None: the line is unchanged)."""
    text = line.removesuffix("\n")
    newline = "\n" if line.endswith("\n") else ""
    for name, patterns in settings.items():
        for pattern, new_text in patterns:
            if pattern.match(text):
                return new_text + newline, name
    return line, None


def _named_notebook(source: Path, settings: LineSettings) -> str:
    """The notebook's text with the lines of `settings` set in its code cells, in the
    originals' format (indent 1, a final newline). A notebook that uses a name of `settings`
    without a line to set it is refused, as it would run on the clone's example. A cell source
    stored as one string (nbformat allows it) is read as its lines and stays one string."""
    notebook = json.loads(source.read_text(encoding="utf-8"))
    used, set_names = set(), set()
    for cell in notebook["cells"]:
        if cell["cell_type"] != "code":
            continue
        as_text = isinstance(cell["source"], str)
        lines = cell["source"].splitlines(keepends=True) if as_text else cell["source"]
        named = [_set_line(line, settings) for line in lines]
        used |= {name for name in settings for line in lines if name in line}
        set_names |= {name for _, name in named if name is not None}
        new_lines = [new for new, _ in named]
        cell["source"] = "".join(new_lines) if as_text else new_lines
    if missing := sorted(used - set_names):
        raise ValueError(
            f"init: {source.name} uses {' and '.join(missing)} but has no line to set: "
            f"{', '.join(pattern.pattern for name in missing for pattern, _ in settings[name])}"
        )
    return json.dumps(notebook, indent=1, ensure_ascii=False) + "\n"


def _set_template_line(text: str, pattern: str, new_text: str, source: Path) -> str:
    """`text` with the one line matching `pattern` begun with `new_text`; refused when there is
    no such line."""
    text, count = re.subn(pattern, lambda _: new_text, text, count=1, flags=re.M)
    if count != 1:
        raise ValueError(f"init: {source.name} has no line {pattern!r} to set")
    return text


def _named_template(source: Path, config: str, entity: str | None) -> str:
    """The config template's text with `use_case` set to the config's name and, when given,
    its `entity` line set to `entity`."""
    text = _set_template_line(
        source.read_text(encoding="utf-8"), USE_CASE_LINE, f"use_case: {config}", source
    )
    if entity is None:
        return text
    return _set_template_line(text, ENTITY_LINE, f"entity: {entity}", source)


def _missing_in(clone: Path) -> list[str]:
    """What init copies from the clone and the clone lacks."""
    missing = [] if (clone / "notebooks").is_dir() else ["the notebooks/ folder"]
    return missing + (
        [] if (clone / "conf/base/TEMPLATE.yml").is_file() else ["conf/base/TEMPLATE.yml"]
    )


def init_use_case(folder: str, config: str, entity: str | None = None) -> list[str]:
    """Copy the guided notebooks and the config template into `folder`, naming the config
    `config` (a use-case name; the file is `<folder>/<config>.yml`) and, when given, the entity
    `entity`, and return the paths written. Every text is built before anything is written, so
    a refusal leaves no half-made folder. A file that exists is left alone; this function prints
    it as skipped, and the command prints the paths written."""
    if not re.fullmatch(USE_CASE_PATTERN, config):
        raise ValueError(f"init: the config name {config!r} must match {USE_CASE_PATTERN}")
    # The entity lands in the config as a plain name, by the environment file's name rule.
    if entity is not None and not re.fullmatch(USE_CASE_PATTERN, entity):
        raise ValueError(f"init: the entity {entity!r} must match {USE_CASE_PATTERN}")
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
    notebooks = sorted((clone / "notebooks").glob(NOTEBOOK_PATTERN))  # not `review/` below it
    if not notebooks:
        raise FileNotFoundError(
            f"init: no notebook matches {NOTEBOOK_PATTERN} in {clone / 'notebooks'}, so the new "
            "folder would hold a config and no notebook; nothing was written"
        )
    settings = _line_settings(config_path, config)
    files = [(target_dir / path.name, _named_notebook(path, settings)) for path in notebooks]
    template = _named_template(clone / "conf/base/TEMPLATE.yml", config, entity)
    files.append((config_path, template))
    target_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for target, text in files:
        if target.exists():
            # its CONFIG is another one's when this is a second config in the folder (D-006)
            keeps = " (it still names the config it was written for)"
            print(f"skipped, exists: {target}{keeps if target.suffix == '.ipynb' else ''}")
            continue
        target.write_text(text, encoding="utf-8")
        written.append(str(target))
    return written
