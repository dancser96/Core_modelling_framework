"""`init`: the guided notebooks and the config template land in a new folder with the config's
name set, an existing file is left alone, and an installed copy without the clone is refused."""

import json
from pathlib import Path

import pytest
import yaml

from core_modelling import use_case_init
from core_modelling.__main__ import main
from core_modelling.use_case_init import init_use_case

STAGE_NOTEBOOKS = [
    "00_audit_log.ipynb",
    "00_environment_check.ipynb",
    "01_target_factory.ipynb",
    "02_eda.ipynb",
    "03_feature_checks.ipynb",
    "04_training.ipynb",
    "05_evaluation.ipynb",
    "06_register.ipynb",
    "07_inference.ipynb",
]
# These need no use-case config, so have no CONFIG line.
CONFIG_FREE = {"00_environment_check.ipynb", "07_inference.ipynb"}


def _code_lines(path: Path) -> list[str]:
    """Every line of every code cell of a notebook."""
    cells = json.loads(path.read_text(encoding="utf-8"))["cells"]
    return [line.rstrip("\n") for c in cells if c["cell_type"] == "code" for line in c["source"]]


def test_init_writes_the_notebooks_and_the_config_with_the_name_set(tmp_path: Path) -> None:
    """The stage and reference notebooks (none under `review/`) and `<config>.yml` land; each
    notebook holds the config's absolute path and the template's `use_case` carries the name."""
    written = init_use_case(str(tmp_path / "uc"), "my_case")
    names = sorted(Path(path).name for path in written)
    assert names == sorted([*STAGE_NOTEBOOKS, "my_case.yml"])
    for name in set(STAGE_NOTEBOOKS) - CONFIG_FREE:
        lines = [line for line in _code_lines(tmp_path / "uc" / name) if line.startswith("CONFIG")]
        expected = (tmp_path / "uc/my_case.yml").resolve().as_posix()
        assert len(lines) == 1 and f'Path("{expected}")' in lines[0]
        assert "conf/local" not in lines[0] and "cwd" not in lines[0]
    assert yaml.safe_load((tmp_path / "uc/my_case.yml").read_text())["use_case"] == "my_case"


def test_init_keeps_the_notebooks_format_and_changes_only_the_config_line(tmp_path: Path) -> None:
    """A copied notebook differs from its original in the config lines alone: same cells, same
    indent, a final newline."""
    init_use_case(str(tmp_path), "my_case")
    original = use_case_init._clone_root() / "notebooks/02_eda.ipynb"
    copy = tmp_path / "02_eda.ipynb"
    assert copy.read_text().endswith("\n}\n") and copy.read_text().startswith('{\n "cells"')
    before, after = _code_lines(original), _code_lines(copy)
    changed = [line for line, new in zip(before, after, strict=True) if line != new]
    assert len(before) == len(after) and len(changed) == 1 and changed[0].startswith("CONFIG = ")


def test_init_leaves_an_existing_config_and_notebook_alone(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A second `init` writes nothing, prints what it skipped and keeps the edited files."""
    init_use_case(str(tmp_path), "my_case")
    (tmp_path / "my_case.yml").write_text("edited: true\n")
    (tmp_path / "02_eda.ipynb").write_text("edited")
    capsys.readouterr()
    assert init_use_case(str(tmp_path), "my_case") == []
    assert (tmp_path / "my_case.yml").read_text() == "edited: true\n"
    assert (tmp_path / "02_eda.ipynb").read_text() == "edited"
    assert capsys.readouterr().out.count("skipped, exists") == len(STAGE_NOTEBOOKS) + 1


def test_init_of_a_second_config_says_the_notebooks_keep_the_first(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A second config in one folder is written; each skipped notebook's line says that it still
    names the config it was written for."""
    init_use_case(str(tmp_path), "my_case")
    capsys.readouterr()
    written = init_use_case(str(tmp_path), "other_case")
    assert [Path(path).name for path in written] == ["other_case.yml"]
    skipped = capsys.readouterr().out.splitlines()
    assert len(skipped) == len(STAGE_NOTEBOOKS)
    assert all("still names the config it was written for" in line for line in skipped)


def test_init_is_refused_without_a_notebooks_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An installed copy has no `notebooks/` beside the package: refused, nothing written."""
    monkeypatch.setattr(use_case_init, "_clone_root", lambda: tmp_path / "installed")
    with pytest.raises(
        FileNotFoundError, match="the notebooks/ folder and conf/base/TEMPLATE.yml missing"
    ):
        init_use_case(str(tmp_path / "uc"), "my_case")
    assert not (tmp_path / "uc").exists()


@pytest.mark.parametrize("name", ['bad"name', "_case", "-case", "a b"])
def test_init_refuses_a_name_the_config_loader_would_refuse(tmp_path: Path, name: str) -> None:
    """The name must match the schema's use-case pattern (`_case` included), not a looser one."""
    with pytest.raises(ValueError, match="must match"):
        init_use_case(str(tmp_path), name)


def test_init_refuses_a_uri(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A URI is refused: as a `Path` it would become a local folder named `hdfs:`."""
    monkeypatch.chdir(tmp_path)  # where a wrong local folder would land
    with pytest.raises(ValueError, match="init: hdfs:.*takes a path, not a URI"):
        init_use_case("hdfs://namenode/uc", "my_case")
    assert not any(tmp_path.iterdir())


def test_init_refuses_a_notebook_with_a_config_line_it_cannot_set(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A notebook that uses CONFIGS across several lines would run on the clone's example: it
    is refused before anything is written, even though another notebook is fine."""
    clone = tmp_path / "clone"
    (clone / "notebooks").mkdir(parents=True)
    (clone / "conf/base").mkdir(parents=True)
    (clone / "conf/base/TEMPLATE.yml").write_text("use_case: <use_case>\n")
    cell = {"cell_type": "code", "source": ["CONFIGS = [\n", "    Path('a.yml'),\n", "]\n"]}
    for name, source in (("01_a.ipynb", ["x = 1\n"]), ("02_b.ipynb", cell["source"])):
        notebook = {"cells": [{"cell_type": "code", "source": source}]}
        (clone / "notebooks" / name).write_text(json.dumps(notebook))
    monkeypatch.setattr(use_case_init, "_clone_root", lambda: clone)
    with pytest.raises(ValueError, match="02_b.ipynb uses CONFIG but has no line"):
        init_use_case(str(tmp_path / "uc"), "my_case")
    assert not (tmp_path / "uc").exists()


def test_init_sets_the_config_in_a_cell_stored_as_one_string(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A code cell whose source is one string (nbformat allows it) gets its `CONFIG` line set
    and stays one string, not a list of characters."""
    clone = tmp_path / "clone"
    (clone / "notebooks").mkdir(parents=True)
    (clone / "conf/base").mkdir(parents=True)
    (clone / "conf/base/TEMPLATE.yml").write_text("use_case: <use_case>\n")
    cell = {"cell_type": "code", "source": "x = 1\nCONFIG = Path('a.yml')  # example\nprint(x)"}
    (clone / "notebooks/02_b.ipynb").write_text(json.dumps({"cells": [cell]}))
    monkeypatch.setattr(use_case_init, "_clone_root", lambda: clone)
    init_use_case(str(tmp_path / "uc"), "my_case")
    source = json.loads((tmp_path / "uc/02_b.ipynb").read_text())["cells"][0]["source"]
    expected = (tmp_path / "uc/my_case.yml").resolve().as_posix()
    assert isinstance(source, str) and source.startswith("x = 1\nCONFIG = Path(")
    assert f'Path("{expected}")' in source and source.endswith("\nprint(x)")


def _fake_clone(tmp_path: Path, source: list[str], template: str) -> Path:
    """A clone holding one notebook `02_b.ipynb` with one code cell of `source`, and the
    template text `template`."""
    clone = tmp_path / "clone"
    (clone / "notebooks").mkdir(parents=True)
    (clone / "conf/base").mkdir(parents=True)
    (clone / "conf/base/TEMPLATE.yml").write_text(template)
    notebook = {"cells": [{"cell_type": "code", "source": source}]}
    (clone / "notebooks/02_b.ipynb").write_text(json.dumps(notebook))
    return clone


def test_init_sets_the_entity_and_the_use_cases_to_score(tmp_path: Path) -> None:
    """With an entity, the template's `entity` line names it; the inference copy scores this use
    case."""
    init_use_case(str(tmp_path), "my_case", "entity_b")
    use_cases = [
        line for line in _code_lines(tmp_path / "07_inference.ipynb") if "USE_CASES =" in line
    ]
    assert len(use_cases) == 1 and use_cases[0].startswith('USE_CASES = ["my_case"]')
    assert yaml.safe_load((tmp_path / "my_case.yml").read_text())["entity"] == "entity_b"


def test_init_without_an_entity_sets_the_use_cases_but_leaves_the_entity(tmp_path: Path) -> None:
    """Without an entity the template's placeholder stays as shipped; the inference copy still
    scores this use case."""
    init_use_case(str(tmp_path), "my_case")
    original = _code_lines(use_case_init._clone_root() / "notebooks/07_inference.ipynb")
    copy = _code_lines(tmp_path / "07_inference.ipynb")
    changed = [new for old, new in zip(original, copy, strict=True) if old != new]
    assert len(changed) == 1 and changed[0].startswith('USE_CASES = ["my_case"]')
    assert yaml.safe_load((tmp_path / "my_case.yml").read_text())["entity"] == "<entity>"


@pytest.mark.parametrize("entity", ["", "  ", 'a"b', "a: b", "a #b", "a\nb"])
def test_init_refuses_an_entity_it_cannot_write(tmp_path: Path, entity: str) -> None:
    """An entity that is no plain name (empty, or one a YAML value would read otherwise) is
    refused before anything is written."""
    with pytest.raises(ValueError, match="the entity .* must match"):
        init_use_case(str(tmp_path / "uc"), "my_case", entity)
    assert not (tmp_path / "uc").exists()


def test_init_refuses_a_notebook_without_the_use_cases_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A notebook using `USE_CASES` with no line to set would run on the clone's example:
    refused, nothing written."""
    clone = _fake_clone(tmp_path, ["run(USE_CASES)\n"], "use_case: <use_case>\n")
    monkeypatch.setattr(use_case_init, "_clone_root", lambda: clone)
    with pytest.raises(ValueError, match="02_b.ipynb uses USE_CASES but has no line"):
        init_use_case(str(tmp_path / "uc"), "my_case")
    assert not (tmp_path / "uc").exists()


def test_init_refuses_an_entity_when_the_template_has_no_placeholder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An entity with no `entity: <entity>` line in the template to set is refused, nothing
    written."""
    clone = _fake_clone(tmp_path, ["x = 1\n"], "use_case: <use_case>\nentity: a\n")
    monkeypatch.setattr(use_case_init, "_clone_root", lambda: clone)
    with pytest.raises(ValueError, match="has no line '\\^entity: <entity>' to set"):
        init_use_case(str(tmp_path / "uc"), "my_case", "entity_b")
    assert not (tmp_path / "uc").exists()


def test_init_command_prints_what_it_wrote(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`init <folder> --config <name>` on the command line prints one line per file written."""
    main(["init", str(tmp_path / "uc"), "--config", "my_case"])
    out = capsys.readouterr().out
    assert out.count("wrote ") == len(STAGE_NOTEBOOKS) + 1 and "my_case.yml" in out
