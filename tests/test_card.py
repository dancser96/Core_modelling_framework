"""The model card: built from an evaluated run folder of the card config and of the regression
variant (the session fixtures of `conftest.py`, Spark), it holds every section in order under
its schema version, survives a JSON round trip, carries the bundle's final features and every
metric row, and is the same built from Evaluation's result in memory as from the written folder.
The page renders a card read back from JSON, names every section and embeds no script, and the
one-page card shows its seven blocks with the registered fields "not registered". The helpers'
tests (the considerations, Evaluation's warning records, the refusals, the page of a small card,
the one-page card of a filled and of an empty registration) need no Spark.
"""

import json
import re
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
from core_modelling.evaluation.records.meta import (
    _against_eda_warnings,
    _cut_warnings,
    _passed_over_warnings,
)
from core_modelling.model.bundle import Bundle, load_bundle
from core_modelling.reporting.blocks import warnings_block
from core_modelling.reporting.card import (
    CARD_SCHEMA_VERSION,
    CARD_SECTIONS,
    NOT_REGISTERED,
    PAGE_FEATURES,
    PAGE_HEADINGS,
    PAGE_WARNINGS,
    render_card,
    render_card_page,
)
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
    key None, no run named (the card travels into a registered version); Training's warnings
    among the considerations by code; the JSON round trip changes nothing."""
    card, _, _ = _written_card(evaluated)
    trained = [item["code"] for item in card["considerations"] if item["stage"] == "training"]
    assert trained == [warning["code"] for warning in evaluated.meta["training_warnings"]]
    assert list(card) == ["schema_version", *CARD_SECTIONS]
    assert card["schema_version"] == CARD_SCHEMA_VERSION
    assert card["sign_off"] == {} and card["lifecycle"] == {}
    assert card["details"]["model_key"] is None
    assert not {"run_id", "parent_run", "parent_metrics"} & set(card["details"])
    assert {"product", "activity"} <= set(card["details"])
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


def test_the_one_page_card_shows_its_seven_blocks_unregistered(evaluated: StageResult) -> None:
    """The one-page card of a card read back from JSON: the seven blocks in order, the version
    and the sign-off `not registered` (a run folder's card), no script."""
    card, _, _ = _written_card(evaluated)
    page = render_card_page(json.loads(json.dumps(card)))
    assert re.findall(r'<section id="(\w+)">', page) == list(PAGE_HEADINGS)
    assert page.count(f">{NOT_REGISTERED}<") == 2 and f"Signed off: {NOT_REGISTERED}." in page
    assert "<script" not in page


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


def test_runs_passed_over_are_counted_never_named() -> None:
    """The warning for newer runs passed over reaches the report and the card, which travel into
    a registered version: it counts the runs, and neither the report's warning nor the card's
    consideration names one."""
    passed_over = ["r008: other training settings", "r007: data definition 0123abcd4567"]
    (warning,) = _passed_over_warnings(passed_over)
    assert warning["values"] == {"newer_runs": 2} and tuple(warning) == WARNING_KEYS
    assert "2 newer runs were passed over" in warning["text"]
    shown = warnings_block([warning]) + json.dumps(_warning_codes([warning], "evaluation"))
    assert not re.search(r"\br\d{3}", shown)
    assert _passed_over_warnings([]) == []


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
                    features=["a"], content={}, model_hash="a" * 64)  # fmt: skip
    inputs = {"resolved_input_hash": "e" * 64}
    run, manifest = {"run_id": "r001", **inputs}, inputs
    training = {"run_id": "r001", **inputs, "summary": {"model_hash": "a" * 12},
                "final_features": ["a"]}  # fmt: skip
    meta = {"run_id": "r001", "model_hash": "a" * 64, "config_hash": "c"}
    return run, manifest, training, meta, bundle


def test_card_refuses_another_run_or_config() -> None:
    """One run's pieces under the config Evaluation ran with pass. `run.json` and
    `training.json` are tied by run number, `training.json` and the bundle (which names no run)
    by the model hash, and all three by the resolved inputs. Refused: another run's `run.json`
    of the same config (the same resolved inputs), a piece written from other resolved inputs,
    a bundle of another model than `training.json` records, Evaluation's meta of another run
    and a config changed since Evaluation ran."""
    run, manifest, training, meta, bundle = _run_pieces()
    _check_run_pieces(run, manifest, training, bundle)
    _check_evaluation(run, meta, bundle, "c")
    with pytest.raises(ValueError, match="run.json is of the run r002, training.json of r001"):
        _check_run_pieces({**run, "run_id": "r002"}, manifest, training, bundle)
    other = {"resolved_input_hash": "f" * 64}
    for pieces in ((run | other, manifest, training), (run, manifest | other, training),
                   (run, manifest, training | other)):  # fmt: skip
        with pytest.raises(ValueError, match="pieces of different runs; one folder, one run"):
            _check_run_pieces(*pieces, bundle)
    with pytest.raises(ValueError, match="the bundle belongs to another run"):
        _check_run_pieces(run, manifest, {**training, "summary": {"model_hash": "b" * 12}},
                          bundle)  # fmt: skip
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


SMALL_DETAILS = {"use_case": "u", "entity": "e", "hashes": {"model_hash": "a" * 64},
                 "dates": {"trained_at": "2026-12-15T10:00:00+00:00"}}  # fmt: skip


def test_render_card_on_a_small_card() -> None:
    """The title names the model by the use case, the entity, its short hash and the day it was
    trained; nested facts are dotted, a list of records is its own table, text is escaped, a
    missing key or a null number is blank (never `nan`) and an empty section reads `none`."""
    card = {
        "schema_version": CARD_SCHEMA_VERSION,
        "details": SMALL_DETAILS,
        "intended_use": {"population": [{"name": "<b>", "filter": "x > 1"}, {"name": "c"}]},
        "data": {"rows": [{"part": "test", "rows": None}, {"part": "validation", "rows": 3}]},
        **{name: {} for name in CARD_SECTIONS[3:]},
    }
    page = render_card(card)
    assert "Model card: u on e, model aaaaaaaaaaaa trained 2026-12-15" in page
    assert "hashes.model_hash" in page and "&lt;b&gt;" in page and "<b>" not in page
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
    details = {**SMALL_DETAILS, "seed": 20240101, "rate": 0.12345}
    card = {"schema_version": CARD_SCHEMA_VERSION, "details": details,
            **{name: {} for name in CARD_SECTIONS[1:]}}  # fmt: skip
    page = render_card(card)
    assert ">20240101<" in page and "20,240,101" not in page
    assert ">0.1235<" in page


def _page_card() -> dict:
    """A registered card with the keys the one-page card reads: six considerations and nine
    final features, so the page cuts both."""
    baselines = [{"scorer": scorer, "part": part, "metric": metric, "value": 0.7, "low": 0.6,
                  "high": 0.8, "available": scorer == "model"}
                 for scorer in ("model", "single_feature") for part in PARTS
                 for metric in ("log_loss", "roc_auc", "ap")]  # fmt: skip
    return {
        "schema_version": CARD_SCHEMA_VERSION,
        "details": {**SMALL_DETAILS, "product": "card", "activity": None, "family": "xgboost",
                    "hashes": {"model_hash": "a" * 64, "config_hash": "b" * 64,
                               "data_definition_hash": "c" * 64},
                    "framework_versions": {"training": "0.6.0", "card": "0.6.0"}},
        "intended_use": {
            "decision": {"metric": "log_loss"},
            "population": [{"list": "analysis", "name": "adult", "filter": "age >= 18"}],
            "target": {"column": "flag", "rule": "flag_goes_up", "window_periods": 3,
                       "period": "month"},
            "score": {"column": "score", "estimate": "rate", "conditional_on": "staying"},
        },
        "data": {"observation_window": {"first": "2025-01", "last": "2025-06"},
                 "validation_period": "2025-09",
                 "train_folds": [{"dealing": d, "rows": 10, "positive_rows": 1}
                                 for d in (1, 1, 2)],
                 "rows_pooled": [{"part": part, "rows": 5.0, "events": 1.0} for part in PARTS]},
        "features": {"final": [{"feature": f"f{i}", "share_train_oof": i / 45,
                                "direction_model": "+"} for i in range(9)],
                     "held": [{"feature": "h"}], "excluded": []},
        "performance": {"headline": ["log_loss", "roc_auc"], "intervals": {"level": 0.95},
                        "baselines": baselines},
        "considerations": [{"stage": "training", "code": f"code_{i}", "values": {"n": i}}
                           for i in range(PAGE_WARNINGS + 1)],
        "sign_off": {"signed_by": "approver", "signed_at": "2026-12-16T09:00:00+00:00",
                     "reason": "reviewed", "entry": 7, "later_decisions": []},
        "lifecycle": {"state": "registered", "model_version": "v003",
                      "registered_at": "2026-12-17T09:00:00+00:00", "registered_by": "owner"},
    }  # fmt: skip


def test_the_one_page_card_of_a_filled_and_an_empty_registration() -> None:
    """A registered card shows its version, its registration and who signed off; the same card
    with an empty sign-off and lifecycle reads `not registered` in their place. Both show the
    seven blocks, the headline metrics only, eight features and five warnings with the count
    of the rest; train's rows are its first dealing's."""
    card = _page_card()
    pages = [render_card_page(card), render_card_page({**card, "sign_off": {}, "lifecycle": {}})]
    registered, unregistered = pages
    assert ">v003<" in registered and ">2026-12-17 by owner<" in registered
    assert "Signed off by approver on 2026-12-16 (audit-log entry 7): reviewed" in registered
    assert NOT_REGISTERED not in registered
    assert unregistered.count(f">{NOT_REGISTERED}<") == 2
    assert f"Signed off: {NOT_REGISTERED}." in unregistered
    for page in pages:
        assert re.findall(r'<section id="(\w+)">', page) == list(PAGE_HEADINGS)
        assert ">roc_auc on validation<" in page and "ap on" not in page
        assert ">0.7 [0.6, 0.8]<" in page and ">not available<" in page
        assert ">f8<" in page and f">f{8 - PAGE_FEATURES}<" not in page
        assert ">code_4<" in page and ">code_5<" not in page and "1 more in the model card" in page
        assert ">20<" in page and ">2<" in page
        assert "<script" not in page


def test_both_card_pages_name_the_decisions_the_sign_off_followed() -> None:
    """A registered card's `later_decisions` read as one line each, on the full card's sign-off
    and on the one-page card, never as a table; with none, neither page has such a line."""
    later = [{"feature": "f1", "state": "excluded", "entry": 12},
             {"feature": "f2", "state": "held", "entry": 13}]  # fmt: skip
    card = {**_page_card(), "training": {}}
    signed = {**card, "sign_off": {**card["sign_off"], "later_decisions": later}}
    lines = [
        "<p>At this sign-off the audit log excludes f1 (entry 12); the model keeps it as "
        "trained.</p>",
        "<p>At this sign-off the audit log holds f2 on an open flag (entry 13); the model keeps "
        "it as trained.</p>",
    ]
    for render in (render_card, render_card_page):
        page = render(signed)
        assert all(line in page for line in lines) and "later_decisions" not in page
        assert "At this sign-off" not in render(card)
