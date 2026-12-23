"""The model results report's views and page: the table-shaping helpers on small constructed
tables, the skip-views check on a config, and the rendered page of the card run and of the
regression variant (Spark, through the session's `evaluated_card` and `evaluated_regression`).
"""

import re
from collections.abc import Callable
from html import escape

import pandas as pd
import plotly.graph_objects as go
import pytest
from conftest import with_evaluation
from pandas.io.formats.style import Styler

from core_modelling.artifacts import StageResult
from core_modelling.config import UseCaseConfig
from core_modelling.config.audit_log import COLUMNS
from core_modelling.config.schema import ALWAYS_VIEW
from core_modelling.evaluation.metrics.slices import SLICE_COLUMNS, slice_wording
from core_modelling.evaluation.metrics.tables import headline_names, metric_key, pooled_metrics
from core_modelling.evaluation.views.core import (
    METRIC_NAMES,
    _period_rows,
    _strata_columns_note,
    capture_view,
    curves_view,
    interval_text,
    labelled_metrics,
    metrics_view,
    threshold_rows,
    wide_metrics,
)
from core_modelling.evaluation.views.report import (
    NO_CLASSES,
    VIEWS,
    render_views,
    report_views,
)
from core_modelling.evaluation.views.summary import (
    NOT_A_SCORE,
    NOT_REFITTED,
    _headline_numbers,
    _limits,
    _pooled_validation,
    _warnings_blocks,
    baseline_table,
    how_to_read,
)
from core_modelling.reporting.blocks import warnings_block
from core_modelling.reporting.card import TRAIN_OUT_OF_FOLD
from core_modelling.reporting.html import paragraph
from core_modelling.reporting.theme import THEME
from core_modelling.statistics.metrics import SAMPLED_RATE, train_out_of_fold
from core_modelling.statistics.score_cells import PARTS
from core_modelling.tasks import TASK_SPECS

NO_DECISIONS = pd.DataFrame(columns=COLUMNS)  # the audit log's table, empty: the page's checks
SMALL_META = {  # what render_views reads of the run's meta
    "entity": "entity_a",
    "model_hash": "a" * 64,
    "trained_at": "2026-12-15T10:00:00",
    "timings": {"seconds": {"scoring": 1.0}},
    "choices": {"objective": "binary"},
}


def _metric_rows(rows: list[tuple]) -> pd.DataFrame:
    """Long metric rows from `(part, period, metric, value, low, high, events, insufficient)`,
    100 rows each, no stratum."""
    columns = ["part", "period", "metric", "value", "low", "high", "events", "insufficient"]
    return pd.DataFrame(rows, columns=columns).assign(rows=100.0, stratum=None, level=None)


def _with_metric(cfg: UseCaseConfig, metric: str) -> UseCaseConfig:
    """`cfg` with another `decision.metric`, for a view that reads only its name."""
    return cfg.model_copy(update={"decision": cfg.decision.model_copy(update={"metric": metric})})


def test_interval_text_never_reads_a_missing_number_as_precise() -> None:
    """A value with its interval; `(no interval)` after a value whose interval is NaN (a
    replicate left the metric undefined); `undefined` without a value."""
    assert interval_text(0.5, 0.25, 0.75) == "0.5 (0.25 to 0.75)"
    assert interval_text(0.031, 0.02, 0.04, "{:.1%}") == "3.1% (2.0% to 4.0%)"
    assert interval_text(0.5, float("nan"), float("nan")) == "0.5 (no interval)"
    assert interval_text(float("nan"), 0.1, 0.9) == "undefined"


def test_the_deviance_is_named_by_the_loss_the_cells_carry() -> None:
    """`deviance` reads as `meta["row_loss"]`'s name; without a row loss it is dropped."""
    rows = _metric_rows([("test", "pooled", metric, 0.5, 0.4, 0.6, 80.0, False)
                         for metric in ("rmse", "deviance")])  # fmt: skip
    named = labelled_metrics(rows, "tweedie_deviance")
    assert named["metric"].tolist() == ["root mean squared error", "tweedie_deviance"]
    assert labelled_metrics(rows, None)["metric"].tolist() == ["root mean squared error"]


def test_the_headline_chart_is_titled_by_the_loss(
    regression_cfg: UseCaseConfig,
) -> None:
    """The chart above the metrics table names the deviance as the table does."""
    cfg = _with_metric(regression_cfg, "tweedie_deviance")
    rows = _metric_rows([("test", "2025-01", "deviance", 0.5, 0.4, 0.6, 80.0, False)])
    meta = {"row_loss": "tweedie_deviance", "unavailable": {}}
    lines, _ = metrics_view({"metrics": rows}, meta, cfg)
    assert lines.layout.title.text == "tweedie_deviance by period"


def test_a_headline_metric_the_run_cannot_give_reads_its_reason(
    regression_cfg: UseCaseConfig,
) -> None:
    """A deviance as the decision's metric on a run without a log link: the headline numbers and
    the chart's place read the reason, never `undefined`, and the other metrics stay."""
    cfg = _with_metric(regression_cfg, "tweedie_deviance")
    rows = _metric_rows([
        (part, period, metric, value, 0.1, 0.9, 80.0, False)
        for part in PARTS for period in ("2025-01", "pooled")
        for metric, value in (("deviance", float("nan")), ("concordance", 0.6))
    ])  # fmt: skip
    meta = {"row_loss": None, "unavailable": {"tweedie_deviance": "no log link"},
            "model_hash": "a" * 64, "trained_at": "2026-12-15"}  # fmt: skip
    numbers = _headline_numbers(rows, meta, cfg)
    assert numbers["test_tweedie_deviance"] == "not available: no log link"
    assert numbers["test_concordance"] == "0.6 (0.1 to 0.9)"
    text, table = metrics_view({"metrics": rows}, meta, cfg)
    assert "Not available: no log link." in text and "concordance" in table.data.columns


def test_a_displayed_header_spells_out_an_abbreviated_metric() -> None:
    """The baselines table and the metrics table read `average precision` for `ap`; the stored
    rows keep their key."""
    rows = pd.DataFrame({"scorer": ["model"] * 2, "part": ["test", "validation"],
                         "metric": ["ap", "ap"], "value": [0.5, 0.4], "low": [0.4, 0.3],
                         "high": [0.6, 0.5], "unavailable": ["", ""]})  # fmt: skip
    assert list(baseline_table(labelled_metrics(rows, None), {}).columns) == [
        "scorer", "test average precision", "validation average precision",
    ]  # fmt: skip
    assert rows["metric"].tolist() == ["ap", "ap"]
    table, _ = wide_metrics(_metric_rows([("test", "pooled", "ap", 0.5, 0.4, 0.6, 80.0, False)])
                            .pipe(labelled_metrics, None), ["part", "period"])  # fmt: skip
    assert "average precision" in table.columns


def _slices(declared: list[bool]) -> pd.DataFrame:
    """Pooled slice rows of `SLICE_COLUMNS` for the test part, one per entry of `declared`."""
    columns = {"part": "test", "period": "pooled", "rows": 100.0, "target": 5.0,
               "part_rows": 1000.0, "part_target": 50.0, "capture": 0.1, "capture_low": 0.05,
               "capture_high": 0.2, "rate": 0.05, "rate_low": 0.04, "rate_high": 0.06,
               "lift": 1.0, "lift_low": 0.9, "lift_high": 1.1, "unavailable": "",
               "no_interval": ""}  # fmt: skip
    names = [f"top {i}%" for i in range(len(declared))]
    return pd.DataFrame({"slice": names, "configured": declared}).assign(**columns)[SLICE_COLUMNS]


def test_the_capture_view_shows_the_declared_slices_and_the_other_depths_in_two_tables(
    cc_config: UseCaseConfig,
) -> None:
    """The chart first, then one titled table per kind, without the `declared` column; a kind
    with no row has no table."""
    curves = pd.DataFrame({"part": "test", "depth": [0.5, 1.0], "capture": [0.7, 1.0]})
    tables = {"curves": curves, "slices": _slices([True, False, False])}
    chart, declared, other = capture_view(tables, {}, cc_config)
    assert isinstance(chart, go.Figure)
    assert [declared[0], other[0]] == ["Declared slices", "Other depths"]
    (declared_table,), (other_table,) = declared[1], other[1]
    assert declared_table.data["slice"].tolist() == ["top 0%"]
    assert other_table.data["slice"].tolist() == ["top 1%", "top 2%"]
    assert "declared" not in declared_table.data and "declared" not in other_table.data
    only = capture_view({"curves": curves, "slices": _slices([False])}, {}, cc_config)
    assert [block[0] for block in only[1:]] == ["Other depths"]


def test_the_curves_view_says_how_the_roc_and_the_capture_curve_relate(
    cc_config: UseCaseConfig,
) -> None:
    """One line before the charts: same height, different x axes, and nearly coincident at a low
    base rate."""
    curves = pd.DataFrame({"part": "test", "depth": [0.5, 1.0], "capture": [0.7, 1.0],
                           "false_positive_rate": [0.4, 1.0], "rate": [0.1, 0.05]})  # fmt: skip
    text, roc, pr = curves_view({"curves": curves}, {}, cc_config)
    assert "same height" in text and "share of negatives passed" in text
    assert "nearly coincide" in text and isinstance(roc, go.Figure) and isinstance(pr, go.Figure)


def test_the_strata_note_defines_the_columns_the_task_shows(
    cc_config: UseCaseConfig, regression_cfg: UseCaseConfig
) -> None:
    """`list_share` is named by the view's own wording of the list; `observed_to_expected` is
    defined only where the task shows it."""
    binary = _strata_columns_note(cc_config, slice_wording(cc_config))
    assert "observed_to_expected: the level's positives over the sum of its scores" in binary
    assert f"list_share: the level's share of {slice_wording(cc_config)}" in binary
    assert "observed_to_expected" not in _strata_columns_note(regression_cfg, "the top 1%")


def test_wide_metrics_keeps_the_rows_order_and_the_flags() -> None:
    """One row per part and period in the rows' order, a column per metric in theirs, the
    baselines' helper metrics left out, `insufficient` returned beside the table."""
    rows = _metric_rows([
        ("test", "2025-02", "roc_auc", 0.7, 0.6, 0.8, 10.0, True),
        ("test", "2025-02", "mean_score", 0.1, 0.1, 0.1, 10.0, True),
        ("test", "2025-02", "log_loss", 0.2, 0.1, 0.3, 10.0, True),
        ("test", "2025-01", "roc_auc", 0.9, 0.8, 1.0, 80.0, False),
        ("test", "2025-01", "log_loss", 0.4, 0.3, 0.5, 80.0, False),
    ])  # fmt: skip
    table, flags = wide_metrics(rows, ["part", "period"])
    assert list(table.columns) == ["part", "period", "rows", "events", "roc_auc", "log_loss"]
    assert table["period"].tolist() == ["2025-02", "2025-01"]
    assert table.loc[1, "roc_auc"] == "0.9 (0.8 to 1)"
    assert flags.tolist() == [True, False]


def test_baseline_table_shows_a_reason_where_a_baseline_cannot_fill_a_cell() -> None:
    """One row per scorer in the table's order, a column per part and metric; an unavailable
    cell reads its reason, never a number."""
    reason = "not available: one rate for every row ranks nothing"
    baselines = pd.DataFrame({
        "scorer": ["model", "model", "population_base_rate", "population_base_rate"],
        "part": ["test", "validation", "test", "validation"],
        "metric": ["roc_auc"] * 4,
        "value": [0.8, 0.7, float("nan"), float("nan")],
        "low": [0.7, 0.6, float("nan"), float("nan")],
        "high": [0.9, 0.8, float("nan"), float("nan")],
        "unavailable": ["", "", reason, reason],
    })  # fmt: skip
    table = baseline_table(baselines, {})
    assert table["scorer"].tolist() == ["model", "population_base_rate"]
    assert list(table.columns) == ["scorer", "test roc_auc", "validation roc_auc"]
    assert table.loc[0, "test roc_auc"] == "0.8 (0.7 to 0.9)"
    assert table.loc[1, "validation roc_auc"] == reason


def test_the_observed_row_says_why_its_other_cells_are_empty() -> None:
    """`observed` has a mean prediction only: every other cell of its row, train's included,
    reads one reason, never blank."""
    rows = _comparison(["model"], ["roc_auc", "mean_prediction"])
    observed = _comparison(["observed"], ["mean_prediction"])
    named = labelled_metrics(pd.concat([rows, observed], ignore_index=True), None)
    table = baseline_table(named, {METRIC_NAMES["roc_auc"]: 0.8}).set_index("scorer")
    assert not table.isna().any(axis=None)
    assert table.loc["observed", "test mean prediction"] == "0.5 (0.4 to 0.6)"
    assert set(table.loc["observed"].drop(["test mean prediction", "validation mean prediction"])
               ) == {NOT_A_SCORE}  # fmt: skip


def _comparison(scorers: list[str], metrics: list[str]) -> pd.DataFrame:
    """Baselines comparison rows, every scorer on every part and metric at 0.5 (0.4 to 0.6)."""
    rows = [(s, p, m) for s in scorers for p in PARTS for m in metrics]
    return pd.DataFrame(rows, columns=["scorer", "part", "metric"]).assign(
        value=0.5, low=0.4, high=0.6, unavailable=""
    )


@pytest.mark.parametrize(
    ("task", "metrics", "keep_fraction", "declared"),
    [("binary", ["log_loss", "roc_auc", "ap"], None, "0.25"),
     ("binary", ["log_loss", "roc_auc", "ap"], 0.2, f"not available: {SAMPLED_RATE}"),
     ("regression", ["rmse", "concordance"], None, "0.25")],
)  # fmt: skip
def test_the_baseline_tables_train_columns_hold_the_cards_out_of_fold_numbers(
    task: str, metrics: list[str], keep_fraction: float | None, declared: str
) -> None:
    """One train (out-of-fold) column per metric Training holds, before the parts, with the
    one-page card's numbers on the model's row (the declared metric's reason in its place when
    the train split was sampled) and every baseline's cell a reason; no column for a metric
    Training holds no number of (average precision), and never the in-sample number."""
    trained = {"metric": metrics[0], "out_of_fold": 0.25, "out_of_fold_concordance": 0.875,
               "in_sample_concordance": 0.9375}  # fmt: skip
    rows = _comparison(["model", "single_feature"], metrics)
    named = labelled_metrics(rows, None)
    order_metric = TASK_SPECS[task]["order_metrics"][0]
    train = train_out_of_fold(trained, order_metric, keep_fraction)
    table = baseline_table(named, {METRIC_NAMES.get(m, m): v for m, v in train.items()})
    names = list(dict.fromkeys(named["metric"]))
    trains = [f"{TRAIN_OUT_OF_FOLD} {name}" for name in names[:2]]
    parts = [f"{part} {name}" for part in PARTS for name in names]
    assert list(table.columns) == ["scorer", *trains, *parts]
    model, baseline = table.iloc[0], table.iloc[1]
    assert model[f"{TRAIN_OUT_OF_FOLD} {names[0]}"] == declared
    assert model[f"{TRAIN_OUT_OF_FOLD} {names[1]}"] == "0.875"
    assert baseline[f"{TRAIN_OUT_OF_FOLD} {names[0]}"] == NOT_REFITTED
    assert "0.9375" not in table.to_string()


def test_the_limits_give_the_out_of_fold_optimism_and_the_in_sample_number_in_one_line(
    cc_config: UseCaseConfig,
) -> None:
    """The first line says the train (out-of-fold) numbers are optimistic and gives train's
    in-sample order metric beside test's; the decisions line and the task's statement follow."""
    metrics = _metric_rows([(part, "pooled", "roc_auc", value, 0.6, 0.8, 80.0, False)
                            for part, value in (("test", 0.75), ("validation", 0.7))])  # fmt: skip
    tables = {"metrics": metrics, "pooling": pd.DataFrame(columns=["part", "metric", "differs"])}
    training = {"metric": "log_loss", "out_of_fold": 0.25, "in_sample_concordance": 0.9375}
    meta = {"training": training, "in_sample_concordance_cells": None,
            "earlier_validations": [], "validation_period": "2025-09"}  # fmt: skip
    items = re.findall(r"<li>(.*?)</li>", _limits(tables, meta, cc_config))
    assert len(items) == 3
    assert TRAIN_OUT_OF_FOLD in items[0] and "optimistic" in items[0]
    assert "Training&#x27;s log_loss" in items[0] and "score cells" not in items[0]
    assert "in-sample roc_auc, 0.9375" in items[0] and "test&#x27;s is 0.75" in items[0]
    assert items[1].startswith("People&#x27;s feature decisions")


def test_threshold_rows_take_the_first_bin_reaching_each_depth_once() -> None:
    """Per part, the first row whose cumulative depth reaches each depth; a bin reached by two
    depths is shown once."""
    curves = pd.DataFrame({"part": ["test"] * 4, "depth": [0.05, 0.2, 0.6, 1.0],
                           "threshold": [0.9, 0.5, 0.2, 0.0]})  # fmt: skip
    picked = threshold_rows(curves, (0.01, 0.05, 0.1, 0.5))
    assert picked["depth"].tolist() == [0.05, 0.2, 0.6]


def test_period_rows_put_test_periods_then_validation_then_pooled_then_the_mean() -> None:
    """Each part's periods in time order, validation's one period after test's, test pooled,
    the periods' mean last; validation's test-split clients right after all of its clients, and
    the pooled rows of both, repeats of the period, left out."""
    rows = _metric_rows([
        (part, period, "roc_auc", 0.7, 0.6, 0.8, 80.0, False)
        for part, period in [("validation", "pooled"), ("test", "mean"), ("validation", "2025-11"),
                             ("test", "pooled"), ("test", "2025-02"), ("test", "2025-01"),
                             ("validation_test_clients", "pooled"),
                             ("validation_test_clients", "2025-11")]
    ])  # fmt: skip
    ordered = _period_rows(rows)
    assert list(zip(ordered["part"], ordered["period"], strict=True)) == [
        ("test", "2025-01"), ("test", "2025-02"), ("validation", "2025-11"),
        ("validation_test_clients", "2025-11"), ("test", "pooled"), ("test", "mean"),
    ]  # fmt: skip


def test_a_row_below_the_support_rule_is_greyed_in_the_rendered_view(
    cc_config: UseCaseConfig,
) -> None:
    """Validation's test-split clients below `strata.min_events` render greyed in the metrics
    table, still shown, and draw no line of their own in its chart."""
    rows = _metric_rows([
        ("validation", "2025-11", "roc_auc", 0.7, 0.6, 0.8, 80.0, False),
        ("validation_test_clients", "2025-11", "roc_auc", 0.9, 0.5, 1.0, 9.0, True),
    ])  # fmt: skip
    cfg = _with_metric(cc_config, "roc_auc")
    lines, table = metrics_view({"metrics": rows}, {"row_loss": None, "unavailable": {}}, cfg)
    assert "validation_test_clients" not in str(lines.to_dict())
    html = table.to_html()
    assert html.count(f"color: {THEME['insufficient']}") == 1
    assert "0.9 (0.5 to 1)" in html


def _warning(code: str, text: str) -> dict:
    """A warning record as `stage_warnings` builds it."""
    return {"code": code, "values": {}, "text": text, "why": "it matters",
            "what_to_do": "look"}  # fmt: skip


def test_the_warnings_section_lists_evaluations_then_trainings() -> None:
    """Evaluation's own warning records come first, then a "From Training" list from
    `meta["training_warnings"]`, each passed whole so its advice shows."""
    own_records, trained_records = [_warning("a", "own")], [_warning("b", "held feature released")]
    meta = {"warnings": own_records, "training_warnings": trained_records}
    own, (heading, trained) = _warnings_blocks(meta)
    assert own == warnings_block(own_records) and "What to do: look." in own
    assert heading == "From Training" and trained == [warnings_block(trained_records)]


@pytest.mark.parametrize(
    ("decision", "slices", "expected"),
    [({"type": "top_n", "n": 5000}, {"top_pct": [0.01]}, "the decision's top 5,000"),
     ({}, {"top_pct": [0.01, 0.1], "top_n": [1000]}, "the top 1%, the first configured slice"),
     ({}, {"top_pct": [], "top_n": [1000]}, "the top 1,000, the first configured slice"),
     ({}, {"top_pct": [], "top_n": []}, "no slice (none is configured)")],
)  # fmt: skip
def test_the_slice_is_named_as_the_decisions_only_when_it_names_one(
    variant: Callable[..., UseCaseConfig], decision: dict, slices: dict, expected: str
) -> None:
    """A `top_n` decision's list is the decision's; otherwise the outputs say it is the first
    configured slice."""
    assert slice_wording(variant(decision=decision, evaluation={"slices": slices})) == expected


def test_the_scale_note_reads_the_runs_objective_not_the_configs(
    regression_cfg: UseCaseConfig,
) -> None:
    """How to read names the margin's scale of the objective the run was trained under, which
    may differ from the evaluating config's, and states it once."""
    poisson = " ".join(how_to_read({"choices": {"objective": "poisson"}}, regression_cfg))
    squared = " ".join(how_to_read({"choices": {"objective": "squared_error"}}, regression_cfg))
    assert poisson.count("margin&#x27;s scale") == 1 and "poisson" in poisson
    assert "poisson" not in squared


def test_the_d030_line_gives_validations_test_clients_only_when_there_is_a_value() -> None:
    """The pooled-validation clause reads the order metric on all and on test clients only, and
    is left out when the test clients' value is missing."""
    pooled = pd.Series(
        {("validation", "roc_auc"): 0.71, ("validation_test_clients", "roc_auc"): 0.7}
    )
    clause = _pooled_validation(pooled, "roc_auc")
    assert "pools train and test clients: roc_auc 0.71 on all, 0.7" in clause
    assert _pooled_validation(pooled.iloc[:1], "roc_auc") == ""
    assert _pooled_validation(pooled.replace(0.7, float("nan")), "roc_auc") == ""


def test_a_new_view_is_one_row_of_the_views(
    cc_config: UseCaseConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A row (title, section, view) added to `VIEWS` renders under its title in its section,
    with no second structure to edit."""
    row = {"title": "A new view", "section": "extended", "view": lambda *_: []}
    monkeypatch.setitem(VIEWS, "new_view", row)
    meta = SMALL_META
    views = {ALWAYS_VIEW: [paragraph("the summary")], "new_view": [paragraph("shown")]}
    log = [{"step": "collect", "frame": "explanation_sample", "rows": 10, "columns": 3}]
    page = render_views(views, meta, cc_config, log, NO_DECISIONS)
    assert page.index(">Extended</h") < page.index(">A new view</h") < page.index(">Appendix</h")


def test_the_page_ends_with_the_appendix(cc_config: UseCaseConfig) -> None:
    """The rendered page holds the appendix, opening with how to read the report: the resolved
    config, the audit log, the frames collected and the timings."""
    meta = SMALL_META
    collect = {"step": "collect", "frame": "explanation_sample", "rows": 10, "columns": 3}
    log = [{"step": "join", "source": "spine"}, collect]
    views = {ALWAYS_VIEW: [paragraph("the summary")]}
    page = render_views(views, meta, cc_config, log, NO_DECISIONS)
    for heading in ("Appendix", "How to read", "Resolved config", "Audit log", "Collected frames",
                    "Timings"):  # fmt: skip
        assert f">{heading}</h" in page
    assert page.index(">Summary</h") < page.index(">Appendix</h") < page.index(">How to read</h")
    assert "explanation_sample" in page


def _titles() -> list[str]:
    """Every view's title, in the report's order."""
    return [row["title"] for row in VIEWS.values()]


def _headings(page: str) -> list[str]:
    """The views' titles found in the page as headings."""
    return [title for title in _titles() if f">{title}</h" in page.replace("&#x27;", "'")]


def _headline_texts(result: StageResult) -> list[str]:
    """The pooled value and interval of each headline metric on each part, as the summary prints
    them, from the stored metrics table."""
    cfg = result.config
    pooled = pooled_metrics(result.tables["metrics"]).set_index(["part", "metric"])
    rows = [pooled.loc[(part, metric_key(cfg, name))] for part in PARTS
            for name in headline_names(cfg)]  # fmt: skip
    return [interval_text(row["value"], row["low"], row["high"]) for row in rows]


def _assert_numbers_on_the_page(result: StageResult, page: str) -> None:
    """The headline numbers, every warning's sentence (Evaluation's and Training's) and the
    metrics view's pooled test row of the decision's metric are on the page."""
    assert all(text in page for text in _headline_texts(result))
    for warning in result.meta["warnings"]:
        assert escape(warning["text"]) in page
    for warning in result.meta["training_warnings"]:
        assert escape(warning["text"]) in page
    cfg = result.config
    pooled = pooled_metrics(result.tables["metrics"]).set_index(["part", "metric"])
    first = pooled.loc[("test", metric_key(cfg, cfg.decision.metric))]
    _, table = VIEWS["metrics"]["view"](result.tables, result.meta, cfg)
    assert isinstance(table, Styler)
    assert interval_text(first["value"], first["low"], first["high"]) in table.to_html()


def test_the_card_report_holds_every_view(evaluated_card: StageResult) -> None:
    """Every view's heading is on the binary page, none declared impossible for the task, its
    headline numbers and warnings are printed, and plotly.js is embedded once, never loaded
    from a CDN."""
    result = evaluated_card
    page = render_views(result.views, result.meta, result.config, result.log, NO_DECISIONS)
    assert _headings(page) == _titles()
    _assert_numbers_on_the_page(result, page)
    assert ">Appendix</h" in page
    assert f"Not available: {NO_CLASSES}." not in page
    assert page.count('<script type="text/javascript">/**') == 1
    assert '<script src="http' not in page


def test_the_regression_report_says_what_an_amount_cannot_show(
    evaluated_regression: StageResult,
) -> None:
    """The regression page holds every heading and its headline numbers, and the views declared
    impossible for an amount read "not available" with their reason."""
    result = evaluated_regression
    page = render_views(result.views, result.meta, result.config, result.log, NO_DECISIONS)
    assert _headings(page) == _titles()
    _assert_numbers_on_the_page(result, page)
    views = [entry["view"] for entry in VIEWS.values()]
    impossible = [view["regression"] for view in views if isinstance(view, dict)]
    assert impossible == [NO_CLASSES] * 3
    assert page.count(f"Not available: {NO_CLASSES}.") == 3


def test_a_skipped_view_is_one_line_and_leaves_the_page(
    cc_config: UseCaseConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A view named in `evaluation.skip_views` stays in the views as one line, so a notebook can
    display it by name, and leaves the page; the summary always renders."""
    monkeypatch.setitem(VIEWS[ALWAYS_VIEW], "view", lambda *_: [paragraph("the summary")])
    cfg = with_evaluation(cc_config, skip_views=[name for name in VIEWS if name != ALWAYS_VIEW])
    views = report_views({}, SMALL_META, cfg)
    assert list(views) == list(VIEWS)
    assert views["curves"] == [paragraph("Not shown: evaluation.skip_views names this view.")]
    log = [{"step": "collect", "frame": "explanation_sample", "rows": 10, "columns": 3}]
    page = render_views(views, SMALL_META, cfg, log, NO_DECISIONS)
    assert _headings(page) == ["Summary"] and "Not shown" not in page
