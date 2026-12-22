"""The two config templates stay in step: the short `TEMPLATE.yml` a use case copies and
`TEMPLATE_reference.yml`, which explains every field. The short one loads once filled, holds no
key the reference lacks, fills every optional field with the schema's default and stays short.
The reference against the schema, its load included, is `test_config_schema.py`'s."""

import re
from pathlib import Path

import pytest
import yaml
from conftest import PLACEHOLDERS, level_problem, section_model
from pydantic import BaseModel, TypeAdapter

from core_modelling.config import UseCaseConfig, load_config
from core_modelling.config.levels import LEVEL_DEFAULTS

ROOT = Path(__file__).resolve().parents[1]
SHORT = ROOT / "conf/base/TEMPLATE.yml"
REFERENCE = ROOT / "conf/base/TEMPLATE_reference.yml"
MAX_LINES = 100
MAX_LINE_WIDTH = 100
MAX_COMMENT_LINES = 4  # comment-only lines below the header: the eligibility note, the pointer


def _key_paths(node: dict, prefix: str = "") -> set[str]:
    """Every dotted key path of a parsed YAML mapping, descending into mappings only."""
    paths = set()
    for key, value in node.items():
        paths.add(prefix + key)
        if isinstance(value, dict):
            paths |= _key_paths(value, f"{prefix}{key}.")
    return paths


def _drift(model: type[BaseModel], node: dict, text: str, prefix: str = "") -> list[str]:
    """The short template's values under `model` that differ from the schema: a key of no
    field, a level path not null or without both levels' values in its comment, or an optional
    field's value other than its default. Required fields are left to the load (a placeholder,
    or a plain value marked required)."""
    problems = []
    for name, value in node.items():
        path = prefix + name
        if name not in model.model_fields:
            problems.append(f"{path}: no such field in the schema")
            continue
        field = model.model_fields[name]
        section = section_model(field)
        if path in LEVEL_DEFAULTS:
            problems += [problem for problem in [level_problem(path, value, text)] if problem]
        elif section is not None and isinstance(value, dict):
            problems += _drift(section, value, text, f"{path}.")
        elif not field.is_required():
            default = field.get_default(call_default_factory=True)
            default = TypeAdapter(field.annotation).dump_python(default, mode="json")
            if value != default:
                problems.append(f"{path}: the template fills {value!r}, the default is {default!r}")
    return problems


def test_short_template_loads_once_filled(tmp_path: Path) -> None:
    """The short template is a valid config once its placeholders are filled."""
    text = SHORT.read_text(encoding="utf-8")
    for placeholder, value in PLACEHOLDERS.items():
        text = text.replace(placeholder, value)
    left = re.findall(r"<[a-z_]+>", text)
    assert not left, f"placeholders missing from PLACEHOLDERS: {left}"
    path = tmp_path / "filled.yml"
    path.write_text(text, encoding="utf-8")
    assert load_config(path).use_case == "cc_acquisition"


def test_short_template_holds_no_key_the_reference_lacks() -> None:
    """Every key path of the short template is in the reference, where it is explained."""
    short = _key_paths(yaml.safe_load(SHORT.read_text(encoding="utf-8")))
    reference = _key_paths(yaml.safe_load(REFERENCE.read_text(encoding="utf-8")))
    assert sorted(short - reference) == []


def test_short_template_fills_the_schema_defaults() -> None:
    """A value the short template fills is the schema's default, so deleting its line changes
    nothing, and a default changed in one place only fails here."""
    text = SHORT.read_text(encoding="utf-8")
    assert _drift(UseCaseConfig, yaml.safe_load(text), text) == []


def test_drift_names_a_key_of_no_field() -> None:
    """A key the schema lacks is reported by its path, not raised as a bare KeyError."""
    text = "training: {fold_repetz: 1}\n"
    assert _drift(UseCaseConfig, yaml.safe_load(text), text) == [
        "training.fold_repetz: no such field in the schema"
    ]


def test_short_template_stays_short() -> None:
    """At most `MAX_LINES` lines, and comments inline: below the header, at most
    `MAX_COMMENT_LINES` lines hold a comment alone."""
    lines = SHORT.read_text(encoding="utf-8").splitlines()
    header = next(i for i, line in enumerate(lines) if not line.startswith("#"))
    alone = [line for line in lines[header:] if line.lstrip().startswith("#")]
    assert len(lines) <= MAX_LINES
    assert len(alone) <= MAX_COMMENT_LINES, alone


@pytest.mark.parametrize("template", [SHORT, REFERENCE], ids=lambda path: path.name)
def test_template_lines_fit_the_width(template: Path) -> None:
    """No line is wider than `MAX_LINE_WIDTH` characters, so a template reads unwrapped."""
    lines = template.read_text(encoding="utf-8").splitlines()
    wide = [n for n, line in enumerate(lines, 1) if len(line) > MAX_LINE_WIDTH]
    assert wide == [], f"{template.name}: lines over {MAX_LINE_WIDTH} characters: {wide}"
