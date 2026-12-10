"""The model card: built from an evaluated run folder of the card config and of the regression
variant (the session fixtures of `conftest.py`, Spark), it holds every section in order under
its schema version, survives a JSON round trip, carries the bundle's final features and every
metric row, and is the same built from Evaluation's result in memory as from the written folder.
The page renders a card read back from JSON, names every section and embeds no script. The
helpers' tests (the considerations, Evaluation's warning records, the refusals, the page of a
small card) need no Spark.
"""

import json
from collections.abc import Callable
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from core_modelling import __version__
from core_modelling.artifacts import StageResult, read_stage
from core_modelling.config import UseCaseConfig
from core_modelling.evaluation.records.card import (
    _check_evaluation,
    _moved_validation,
    _plain,
    _records,
    _require,
    _warning_codes,
    build_card,
)
from core_modelling.evaluation.records.meta import _against_eda_warnings, _cut_warnings
from core_modelling.model.bundle import Bundle, load_bundle
from core_modelling.reporting.card import CARD_SCHEMA_VERSION, CARD_SECTIONS, render_card
from core_modelling.run_artifacts import _check_run_pieces, _read_run_json
from core_modelling.runs import RUN_SCHEMA_VERSION
from core_modelling.stage_warnings import WARNING_KEYS, build_warning
from core_modelling.statistics.score_cells import PARTS


@pytest.fixture(params=["evaluated_card", "evaluated_regression"])
def evaluated(request: pytest.FixtureRequest) -> StageResult:
    """Each config's evaluated run in turn."""
    return request.getfixturevalue(request.param)


def _written_card(evaluated: StageResult) -> tuple[dict, dict, str]:
    """The card built from the written run folder as a later reader rebuilds it, with
    Evaluation's tables read back and the run folder."""
    folder = evaluated.paths["folder"]
    meta, tables = read_stage(folder, "evaluation")
    run_folder = str(Path(folder).parent)
    return build_card(run_folder, tables, meta, evaluated.config), tables, run_folder


def _headings() -> list[str]:
    """Each section's heading as the page writes it."""
    return [name.replace("_", " ").capitalize() for name in CARD_SECTIONS]


def test_card_holds_every_section_and_survives_json(evaluated: StageResult) -> None:
    """The schema version, then the sections in order; sign-off and lifecycle empty, the model
    key None; Training's warnings among the considerations by code; the JSON round trip changes
    nothing."""
    card, _, _ = _written_card(evaluated)
    trained = [item["code"] for item in card["considerations"] if item["stage"] == "training"]
    assert trained == [warning["code"] for warning in evaluated.meta["training_warnings"]]
    assert list(card) == ["schema_version", *CARD_SECTIONS]
    assert card["schema_version"] == CARD_SCHEMA_VERSION
    assert card["sign_off"] == {} and card["lifecycle"] == {}
    assert card["details"]["model_key"] is None
    assert json.loads(json.dumps(card, allow_nan=False)) == card


def test_card_holds_the_final_features_and_the_metric_rows(evaluated: StageResult) -> None:
    """The final list is the bundle's; every metric row of Evaluation's table is a record; the
    card names the framework version writing it; each part's rows per period, pooled and on the
    validation period's test clients sit under their own keys."""
    card, tables, run_folder = _written_card(evaluated)
    final = [row["feature"] for row in card["features"]["final"]]
    assert sorted(final) == sorted(load_bundle(f"{run_folder}/bundle").features)
    assert len(card["performance"]["metrics"]) == len(tables["metrics"])
    assert card["details"]["task"] == evaluated.config.task
    assert card["details"]["framework_versions"]["card"] == __version__
    data = card["data"]
    assert {row["part"] for row in data["rows_pooled"]} == set(PARTS)
    assert {row["part"] for row in data["rows_per_period"]} == set(PARTS)
    assert len(data["rows_validation_test_clients"]) == 1


def test_card_from_memory_is_the_card_from_the_folder(evaluated: StageResult) -> None:
    """Evaluation builds the card from its result before writing; a rebuild from the written
    folder gives the same facts but the time the card was written."""
    written, _, run_folder = _written_card(evaluated)
    in_memory = build_card(run_folder, evaluated.tables, evaluated.meta, evaluated.config)
    for card in (written, in_memory):
        card["details"]["dates"].pop("card_written_at")
    assert in_memory == written


def test_card_refuses_another_model(evaluated: StageResult) -> None:
    """A meta of another model than the bundle's is refused, naming both."""
    folder = evaluated.paths["folder"]
    meta, tables = read_stage(folder, "evaluation")
    with pytest.raises(ValueError, match="the bundle holds"):
        build_card(str(Path(folder).parent), tables, {**meta, "model_hash": "0" * 64},
                   evaluated.config)  # fmt: skip


def test_render_card_names_every_section_without_script(evaluated: StageResult) -> None:
    """The page of a card read back from JSON: every section's heading, no script."""
    card, _, _ = _written_card(evaluated)
    page = render_card(json.loads(json.dumps(card)))
    assert "<script" not in page
    assert all(f">{heading}</h2>" in page for heading in _headings())


def test_plain_gives_json_types() -> None:
    """Numpy values become Python, tuples and arrays lists, missing values None; an infinity and
    an unknown type fail."""
    value = {"a": np.int64(3), "b": np.float64("nan"), "c": (1, pd.NA), "d": np.array([1.5]),
             "e": [{"f": np.bool_(True)}]}  # fmt: skip
    assert _plain(value) == {"a": 3, "b": None, "c": [1, None], "d": [1.5], "e": [{"f": True}]}
    with pytest.raises(ValueError, match="infinite"):
        _plain({"a": float("inf")})
    with pytest.raises(TypeError, match="Timestamp"):
        _plain({"a": pd.Timestamp("2025-01-31")})


def test_a_training_record_enters_the_card_with_the_declared_keys_only() -> None:
    """A key Training adds stays out of the card; a declared key a record lacks fails naming
    it."""
    records = [{"family": "lgbm", "trials": 4, "new_column": 1}]
    assert _records(records, ("family", "trials"), "search") == [{"family": "lgbm", "trials": 4}]
    with pytest.raises(ValueError, match=r"search lacks \['seconds'\]"):
        _records(records, ("family", "seconds"), "search")


def test_considerations_are_codes_from_records() -> None:
    """Each stage's warning records enter as stage, code and values, their sentences dropped; a
    sentence or a flat record of an older version fails; a moved validation period, which only
    the audit log records, raises its own code."""
    record = build_warning("nulls_not_in_train", "t", "w", "d", features=["a"])
    expected = {"code": "nulls_not_in_train", "values": {"features": ["a"]}}
    assert _warning_codes([record], "training") == [{"stage": "training", **expected}]
    for older in ("a sentence", {"code": "nulls_not_in_train", "features": ["a"], "text": "t"}):
        with pytest.raises(ValueError, match="no record with a code and values"):
            _warning_codes([older], "evaluation")
    meta = {"validation_period": "2025-11",
            "earlier_validations": [{"validation_period": "2025-10"},
                                    {"validation_period": "2025-11"}]}  # fmt: skip
    assert _moved_validation(meta) == [{"stage": "evaluation", "code": "validation_period_moved",
                                        "values": {"earlier_periods": ["2025-10"]}}]  # fmt: skip
    assert _moved_validation({**meta, "earlier_validations": []}) == []


def test_evaluations_warnings_are_records_with_their_advice(
    variant: Callable[..., UseCaseConfig],
) -> None:
    """The effects against EDA warn once, naming each such feature with its opposing share; the
    fallen-back cut's text is its reason, its advice depends on its case (none configured, or a
    slice the test part cannot fill, named by its field); every warning is a full record."""
    effects = pd.DataFrame({"feature": ["a", "a", "b", "c"], "group": ["1", "2", "1", "1"],
                            "agreeing_share": [0.1, 0.1, 0.9, np.nan],
                            "opposing_share": [0.6, 0.6, 0.0, np.nan],
                            "against_eda": [True, True, False, False]})  # fmt: skip
    against = _against_eda_warnings(effects)
    assert [w["values"] for w in against] == [{"features": ["a"], "opposing_share": {"a": 0.6}}]
    assert "a (60%)" in against[0]["text"]
    assert _against_eda_warnings(effects.assign(against_eda=False)) == []
    unset = variant(evaluation={"slices": {"top_pct": [], "top_n": []}})
    cut = {"available": False, "slice": "top 10%", "reason": "no slice is configured"}
    (fallen,) = _cut_warnings(cut, unset)
    assert fallen["text"] == "no slice is configured on test"
    assert fallen["values"]["case"] == "none_configured"
    assert "top 10%" in fallen["why"] and "`evaluation.slices`" in fallen["what_to_do"]
    unfilled = {**cut, "reason": "the decision's top 5,000 is not available: above the part"}
    top_n = variant(decision={"type": "top_n", "n": 5000, "metric": None})
    (small,) = _cut_warnings(unfilled, top_n)
    assert small["values"]["case"] == "unavailable_on_test"
    assert "`decision.n`" in small["what_to_do"] and "nothing to change" in small["what_to_do"]
    (first,) = _cut_warnings(unfilled, variant())
    assert "first slice in `evaluation.slices`" in first["what_to_do"]
    assert _cut_warnings({**cut, "available": True}, unset) == []
    for warning in (*against, fallen, small, first):
        assert tuple(warning) == WARNING_KEYS
        assert all(warning[key] and not warning[key].endswith(".") for key in WARNING_KEYS[2:])


def _run_pieces() -> tuple[dict, dict, dict, dict, Bundle]:
    """One run's `run.json`, manifest, `training.json` and Evaluation meta, reduced to the keys
    `_check_run_pieces` and `_check_evaluation` read, and its bundle."""
    bundle = Bundle(booster=None, family="lgbm", task="binary", encoder={}, calibration={},
                    features=["a"], content={}, model_hash="m")  # fmt: skip
    run, manifest = {"run_id": "r001"}, {"run_id": "r001"}
    training = {"run_id": "r001", "final_features": ["a"]}
    meta = {"run_id": "r001", "model_hash": "m", "config_hash": "c"}
    return run, manifest, training, meta, bundle


def test_card_refuses_another_run_or_config() -> None:
    """One run's pieces under the config Evaluation ran with pass; another run id, or a config
    changed since Evaluation ran, is refused."""
    run, manifest, training, meta, bundle = _run_pieces()
    _check_run_pieces(run, manifest, training, bundle)
    _check_evaluation(run, meta, bundle, "c")
    with pytest.raises(ValueError, match="name the runs.*one folder, one run"):
        _check_run_pieces(run, manifest, {**training, "run_id": "r002"}, bundle)
    with pytest.raises(ValueError, match="meta names run r002"):
        _check_evaluation(run, {**meta, "run_id": "r002"}, bundle, "c")
    with pytest.raises(ValueError, match="Evaluation ran with config c"):
        _check_evaluation(run, meta, bundle, "d")


def test_card_refuses_a_missing_key(tmp_path: Path) -> None:
    """A `run.json` or a meta without a key the card reads fails naming the key."""
    path = tmp_path / "run.json"
    path.write_text(json.dumps({"run_schema_version": RUN_SCHEMA_VERSION, "run_id": "r001"}))
    with pytest.raises(ValueError, match="lacks the keys .*'use_case'"):
        _read_run_json(tmp_path)
    with pytest.raises(ValueError, match=r"Evaluation's meta lacks \['warnings'\]"):
        _require({"run_id": "r001"}, ("run_id", "warnings"), "Evaluation's meta")


def test_render_card_on_a_small_card() -> None:
    """Nested facts are dotted, a list of records is its own table, text is escaped, a missing
    key or a null number is blank (never `nan`) and an empty section reads `none`."""
    card = {
        "schema_version": CARD_SCHEMA_VERSION,
        "details": {"use_case": "u", "run_id": "r001", "entity": "e", "hashes": {"model": "h"}},
        "intended_use": {"population": [{"name": "<b>", "filter": "x > 1"}, {"name": "c"}]},
        "data": {"rows": [{"part": "test", "rows": None}, {"part": "validation", "rows": 3}]},
        **{name: {} for name in CARD_SECTIONS[3:]},
    }
    page = render_card(card)
    assert "hashes.model" in page and "&lt;b&gt;" in page and "<b>" not in page
    assert page.count("<p>none</p>") == len(CARD_SECTIONS) - 3
    assert ">nan<" not in page
    assert "<script" not in page


def test_render_card_refuses_another_schema_version_naming_both() -> None:
    """A card of another version, or none, is refused with its version and the one read."""
    card = {"schema_version": CARD_SCHEMA_VERSION + 1, "details": {}}
    with pytest.raises(
        ValueError,
        match=rf"schema_version {CARD_SCHEMA_VERSION + 1}.*version {CARD_SCHEMA_VERSION}",
    ):
        render_card(card)
    with pytest.raises(ValueError, match="schema_version None"):
        render_card({"details": {}})


def test_the_card_page_prints_integers_as_they_are_and_floats_plainly() -> None:
    """A seed reads 20240101, never 20,240,101; a float keeps `plain_number`'s digits."""
    details = {"use_case": "u", "run_id": "r001", "entity": "e", "seed": 20240101, "rate": 0.12345}
    card = {"schema_version": CARD_SCHEMA_VERSION, "details": details,
            **{name: {} for name in CARD_SECTIONS[1:]}}  # fmt: skip
    page = render_card(card)
    assert ">20240101<" in page and "20,240,101" not in page
    assert ">0.1235<" in page
