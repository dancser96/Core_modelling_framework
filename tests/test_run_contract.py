"""The run folder's contract (Spark, through the session's `evaluated_card` and
`evaluated_regression`): `open_run_folder` accepts the run folder Training and Evaluation wrote,
refuses a copy with one thing damaged, naming the damage, and refuses a folder holding another
run's bundle; no file `register` copies into a version names a run.

Until 1.0 no run folder is stored in the repo: 0.x promises no older format, so this version only
has to read what it writes. From 1.0 a frozen folder per format version joins these tests
(`docs/roadmap.md`, backlog).
"""

import json
import re
import shutil
from collections.abc import Callable
from functools import partial
from pathlib import Path

import pandas as pd
import pytest

from core_modelling.artifacts import StageResult
from core_modelling.evaluation.records.drift_reference import DRIFT_REFERENCE_FILE
from core_modelling.run_artifacts import (
    ANALYSIS_REPORTS,
    open_run_folder,
    read_analysis_copy,
    read_run_ledger,
)


def _run_folder(evaluated: StageResult) -> Path:
    """The evaluated run's folder (`06_models/rNNN/`)."""
    return Path(evaluated.paths["folder"]).parent


def _copied_by_register(folder: Path) -> list[Path]:
    """The files of a run folder `register` copies into a version, as lifecycle.md → "The
    contract of M2.4" lists them and as far as they are written today: the bundle, Training's
    resolved config, the card's record, page and one-page form, the drift reference, the model
    results report, and EDA's and Feature Checks' reports as the run copied them."""
    evaluation = folder / "evaluation"
    return [
        *sorted((folder / "bundle").iterdir()),
        folder / "training" / "resolved_config.yml",
        *[folder / "analysis" / name for name in ANALYSIS_REPORTS.values()],
        evaluation / "model_card.json",
        evaluation / "model_card.html",
        evaluation / "model_card_page.html",
        evaluation / DRIFT_REFERENCE_FILE,
        *sorted((evaluation / "tables").glob("drift_*.parquet")),
        evaluation / "report.html",
    ]


def test_no_file_register_copies_names_a_run(
    evaluated_card: StageResult, evaluated_regression: StageResult
) -> None:
    """Run numbers are counted per workspace, and a version is read by many: the bytes of no
    file `register` copies, of either evaluated run, hold the number of any run of the
    workspace."""
    for evaluated in (evaluated_card, evaluated_regression):
        folder = _run_folder(evaluated)
        runs = [path.name for path in folder.parent.iterdir() if re.fullmatch(r"r\d+", path.name)]
        files = _copied_by_register(folder)
        names = [path.relative_to(folder).as_posix() for path in files]
        assert folder.name in runs and all(path.is_file() for path in files), names
        assert {"bundle/bundle.json", "bundle/manifest.json"} <= set(names)  # the globs found files
        assert any(name.startswith("evaluation/tables/drift_") for name in names)
        for path in files:
            data = path.read_bytes()
            assert not [run for run in runs if run.encode() in data], path


def test_a_run_folder_holding_another_runs_bundle_is_refused(
    evaluated_card: StageResult, evaluated_regression: StageResult, tmp_path: Path
) -> None:
    """The bundle names no run, so a run folder's pieces are tied by hashes: a copy of one run's
    folder holding another run's bundle, every file of it whole, is refused. The bundle copied
    in is the regression config's, so the resolved-input check refuses it; a bundle of another
    run of the same config is the case "a training.json of another model" of
    `test_a_damaged_run_folder_is_refused_naming_what_is_wrong` (the model hash check)."""
    folder, other = _run_folder(evaluated_card), _run_folder(evaluated_regression)
    copy = tmp_path / folder.name
    shutil.copytree(folder, copy)
    shutil.rmtree(copy / "bundle")
    shutil.copytree(other / "bundle", copy / "bundle")
    with pytest.raises(ValueError, match="pieces of different runs; one folder, one run"):
        open_run_folder(str(copy))


def test_the_written_run_meets_the_run_contract(evaluated_card: StageResult) -> None:
    """`open_run_folder` accepts the written folder: one run across its pieces (the local
    records name it, the manifest does not), the per-run ledger and the `analysis/` copy read
    back."""
    folder = _run_folder(evaluated_card)
    read = open_run_folder(str(folder))
    assert read.run["run_id"] == read.training["run_id"] == folder.name
    assert "run_id" not in read.manifest
    assert read.training["final_features"] == read.bundle.features
    assert len(read_run_ledger(str(folder)))
    assert set(read_analysis_copy(str(folder))["ledger"]["feature"]) >= set(read.bundle.features)


MISSING = object()  # `_change_json`'s value for a key to delete


def _change_json(file: str, path: tuple[str, ...], value: object, folder: Path) -> None:
    """Set the key at `path` of the run folder's json `file` to `value`, or delete it when
    `value` is `MISSING`."""
    target = folder / file
    data = json.loads(target.read_text())
    holder = data
    for key in path[:-1]:
        holder = holder[key]
    if value is MISSING:
        del holder[path[-1]]
    else:
        holder[path[-1]] = value
    target.write_text(json.dumps(data))


def _remove(file: str, folder: Path) -> None:
    """Delete `file` from the run folder."""
    (folder / file).unlink()


def _write_text(file: str, text: str, folder: Path) -> None:
    """Overwrite the run folder's `file` with `text` (a truncated or non-object json)."""
    (folder / file).write_text(text)


def _drop_last_final_feature(folder: Path) -> None:
    """Drop the last of `training.json`'s final features: still columns of every table, no
    longer the bundle's."""
    target = folder / "training" / "training.json"
    data = json.loads(target.read_text())
    data["final_features"] = data["final_features"][:-1]
    target.write_text(json.dumps(data))


def _drop_column(file: str, column: str, folder: Path) -> None:
    """Rewrite the run folder's parquet `file` without `column`."""
    table = pd.read_parquet(folder / file)
    table.drop(columns=column).to_parquet(folder / file)


DAMAGES = {
    "no run.json": (
        partial(_remove, "run.json"),
        FileNotFoundError,
        "the run crashed before it was written",
    ),
    "run.json of another version": (
        partial(_change_json, "run.json", ("run_schema_version",), 99),
        ValueError,
        "run_schema_version 99; this version reads",
    ),
    "a truncated run.json": (
        partial(_write_text, "run.json", '{"run_id": "r0'),
        ValueError,
        "run.json is not valid JSON",
    ),
    "a run.json holding a list": (
        partial(_write_text, "run.json", "[]"),
        ValueError,
        "run.json holds a list",
    ),
    "a truncated training.json": (
        partial(_write_text, "training/training.json", '{"sche'),
        ValueError,
        r"training.json is not valid JSON .*train the run again",
    ),
    "no training resolved config": (
        partial(_remove, "training/resolved_config.yml"),
        FileNotFoundError,
        "resolved_config.yml is missing",
    ),
    "run.json without a key": (
        partial(_change_json, "run.json", ("config_hash",), MISSING),
        ValueError,
        r"lacks the keys \['config_hash'\]",
    ),
    "run.json without a nested key": (
        partial(_change_json, "run.json", ("training_settings", "training"), MISSING),
        ValueError,
        "training_settings/training/objective",
    ),
    "training.json without a key": (
        partial(_change_json, "training/training.json", ("best", "family"), MISSING),
        ValueError,
        r"lacks the keys \['best/family'\]",
    ),
    "a search record without its trials": (
        partial(_change_json, "training/training.json", ("search",), [{"family": "lgbm"}]),
        ValueError,
        "search/trials",
    ),
    "final features other than the bundle's": (
        _drop_last_final_feature,
        ValueError,
        "final_features are not the bundle's",
    ),
    "another run's run.json of the same config": (
        partial(_change_json, "run.json", ("run_id",), "r999"),
        ValueError,
        "run.json is of the run r999, training.json of r",
    ),
    "a run.json of other resolved inputs": (
        partial(_change_json, "run.json", ("resolved_input_hash",), "0" * 64),
        ValueError,
        "pieces of different runs",
    ),
    "a training.json of another model": (
        partial(_change_json, "training/training.json", ("summary", "model_hash"), "0" * 12),
        ValueError,
        "the bundle belongs to another run",
    ),
    "a training.json without the model it records": (
        partial(_change_json, "training/training.json", ("summary", "model_hash"), MISSING),
        ValueError,
        r"lacks the keys \['summary/model_hash'\]",
    ),
    "a missing training table": (
        partial(_remove, "training/tables/selection.parquet"),
        FileNotFoundError,
        "selection.parquet is missing",
    ),
    "a training table without a column": (
        partial(_drop_column, "training/tables/selection.parquet", "rule"),
        ValueError,
        r"lacks the columns \['rule'\]",
    ),
    "no per-run ledger": (
        partial(_remove, "_ledger_run.json"),
        FileNotFoundError,
        "no per-run ledger",
    ),
    "a per-run ledger of another version": (
        partial(_change_json, "_ledger_run.json", ("ledger_run_schema_version",), 1),
        ValueError,
        "ledger_run_schema_version 1",
    ),
    "a truncated per-run ledger sidecar": (
        partial(_write_text, "_ledger_run.json", '{"ledger'),
        ValueError,
        r"_ledger_run.json is not valid JSON .*train the run again",
    ),
    "an analysis stamp holding a list": (
        partial(_write_text, "analysis/_analysis.json", "[1]"),
        ValueError,
        r"_analysis.json holds a list, not a JSON object: train the run again",
    ),
    "an analysis copy of another version": (
        partial(_change_json, "analysis/_analysis.json", ("analysis_copy_schema_version",), 0),
        ValueError,
        "analysis_copy_schema_version 0",
    ),
}


@pytest.mark.parametrize("name", DAMAGES)
def test_a_damaged_run_folder_is_refused_naming_what_is_wrong(
    name: str, evaluated_card: StageResult, tmp_path: Path
) -> None:
    """On a copy of the written run folder with one thing damaged (a file deleted, a version
    changed, a key or a column dropped), `open_run_folder` refuses and the message names the
    damage; the undamaged copy opens."""
    folder = _run_folder(evaluated_card)
    copy = tmp_path / folder.name
    shutil.copytree(folder, copy)
    assert open_run_folder(str(copy)).run["run_id"] == folder.name
    damage: Callable[[Path], None]
    damage, error, message = DAMAGES[name]
    damage(copy)
    with pytest.raises(error, match=message):
        open_run_folder(str(copy))
