"""The model results report's summary, view 1 (docs/components/reporting.md "The model results
report", evaluation.md "What the report states").

`summary_view` states what was evaluated and chosen (D-032), the headline numbers with their
intervals, the model beside each baseline (no pass or fail), the limits of these numbers (one
line each, only those with this run's own numbers or a required disclosure) and the warnings.
Like every view it reads Evaluation's stored tables, its meta and the resolved config only.
The how-to-read notes (`how_to_read`) open the report's appendix (`report.py`): every
definition the views rely on lives there once, so a view states only this run's numbers.
"""

from html import escape

import pandas as pd

from core_modelling.config import UseCaseConfig
from core_modelling.config.identities import short
from core_modelling.config.schema import LOG_LINK_OBJECTIVES, Baseline, column_baselines
from core_modelling.evaluation.explanation.effects import MIN_GROUP_ROWS
from core_modelling.evaluation.metrics.tables import (
    VALIDATION_TEST_CLIENTS,
    headline_names,
    metric_key,
    pooled_metrics,
)
from core_modelling.evaluation.views.core import (
    METRIC_NAMES,
    few_events,
    interval_text,
    interval_texts,
    labelled_metrics,
)
from core_modelling.reporting.blocks import choices_block, headline, identity_values, warnings_block
from core_modelling.reporting.card import NOT_AVAILABLE, TRAIN_OUT_OF_FOLD
from core_modelling.reporting.formats import plain_number
from core_modelling.reporting.html import paragraph, style_table
from core_modelling.statistics.metrics import train_out_of_fold
from core_modelling.statistics.score_cells import PARTS
from core_modelling.tasks import TASK_SPECS

CHOICE_ROWS = ["automation_level", "task", "decision", "metric", "validation_period", "slices",
               "strata", "min_events", "replayed_to", "config_hash",
               "data_definition_hash"]  # fmt: skip
NOT_REFITTED = f"{NOT_AVAILABLE}: no out-of-fold number for this row"  # only the model's has one
NOT_A_SCORE = f"{NOT_AVAILABLE}: the observed level is not a score"  # `observed` has one metric


def _baseline_text(baseline: Baseline) -> str:
    """A baseline's form as the config writes it: its name, or `form: argument`."""
    if isinstance(baseline, str):
        return baseline
    return ", ".join(f"{form}: {argument}" for form, argument in baseline.model_dump().items())


def _settings_text(meta: dict, resolved: UseCaseConfig) -> str:
    """The choices the choices table has no row for: the baselines (the single feature when it
    is configured, how a column baseline's nulls are read when there is one), the intervals and
    the explanation sample's cut."""
    baselines = resolved.decision.baselines
    text = f"Baselines: {', '.join(_baseline_text(b) for b in baselines)}."
    if "single_feature" in baselines:
        single = meta["choices"]["single_feature"]
        chosen = "not chosen" if single is None else f"{single['feature']} in train's direction"
        text += f" Single feature: {chosen}; a null takes the lowest score."
    if column_baselines(resolved):
        text += (" A baseline read from a column is judged on the rows where it is known; when "
                 "some are null, the model's row below it is on those same rows.")  # fmt: skip
    intervals, cut = resolved.evaluation.intervals, meta["choices"]["explanation_cut"]
    return (
        f"{text} Intervals: {intervals.level:.0%} client bootstrap over {intervals.replicates} "
        f"replicates. The explanation sample's cut row is at the {cut['slice']} of test, score "
        f"{plain_number(cut['score'])}."
    )


def _opening(meta: dict, resolved: UseCaseConfig) -> str:
    """The report's first sentence: the model (its short hash, the use case, the entity and the
    day it was trained, never the run's number) and what it was scored on."""
    noun = TASK_SPECS[resolved.task]["estimate_noun"]
    return (
        f"Model {short(meta['model_hash'])} of {resolved.use_case} on {meta['entity']}, trained "
        f"{meta['trained_at'][:10]}: scored on the test clients over the observation window "
        f"and on the validation period {meta['validation_period']}. The skill scores are "
        f"measured against the unsampled train split's {noun}, {plain_number(meta['train_level'])}."
    )


def contribution_scale(meta: dict, resolved: UseCaseConfig) -> str:
    """The margin's scale the contributions are on, under the run's own objective
    (`meta["choices"]["objective"]`, from its `run.json`): a named run may have been trained
    under another than the evaluating config's."""
    spec, objective = TASK_SPECS[resolved.task], meta["choices"]["objective"]
    if spec["log_link_scale"] and objective in LOG_LINK_OBJECTIVES:
        return spec["log_link_scale"].format(objective=objective)
    return spec["margin_scale"]


def _explanation_notes(meta: dict, resolved: UseCaseConfig) -> list[str]:
    """The reading notes of the explanation views: the contributions and their scale, the
    contribution share, shuffled, dropped and refitted, why the two loss rises are not one
    scale, partial dependence and ICE, and the agreement with EDA."""
    return [
        "Contributions are the model library's own, on the margin's scale "
        f"({contribution_scale(meta, resolved)}), before calibration: a row's contributions and "
        "the base value sum to its margin. A feature's contribution share is its share of the "
        "mean absolute contribution: what moves the scores.",
        "Shuffled is the rise of the loss when a feature, or a redundancy cluster's members "
        "together, are permuted on test rows, as a share of the model's loss there: what the "
        "model as fitted relies on.",
        "Dropped and refitted is the rise of Training's out-of-fold loss when the fold models "
        "are refitted without the feature or the redundancy cluster, at the kept configuration "
        "without a new search, so it is an upper bound on what the other features cannot "
        "replace. Its ± is the standard deviation (SD) of the K folds' differences; a rise "
        "counts when its mean exceeds t(0.95, K - 1) × SD / √K: enough to tell a rise clearly "
        'above zero, nothing finer (no ranking of features, no reading of "no rise").',
        "The two loss rises are not one scale: for a feature nothing replaces, shuffled is "
        "about twice dropped and refitted. Read each against zero.",
        "Partial dependence is the mean score with one feature set in turn to each point of its "
        "grid on every sampled row, the rest kept; ICE draws the same for single rows.",
        f"A group of EDA's with at least {MIN_GROUP_ROWS} sample rows (fewer are grey) and EDA's "
        "support agrees with EDA when its mean contribution's interval and EDA's lift interval "
        "sit on the same side of 0 and 1, and opposes on opposite sides. Agreement is expected, "
        "since EDA's lift holds the train clients' labels the model was fitted on: it is no "
        "test, and only the opposition is worth a person's time.",
    ]


def how_to_read(meta: dict, resolved: UseCaseConfig) -> list[str]:
    """The reading notes, the appendix's first subsection: the five of a report that shows a
    concordance (reporting.md requirement 8: concordance, lift, intervals, grey, null), then the
    explanation views' (`_explanation_notes`), each a paragraph."""
    noun, intervals = TASK_SPECS[resolved.task]["estimate_noun"], resolved.evaluation.intervals
    notes = [
        "Concordance says how well the score orders clients by the target: 0.5 is no better "
        "than chance, 1 a perfect ordering. For a yes/no target it is the AUC.",
        f"Lift is a slice's {noun} divided by its part's {noun}: 1 is the part's level, 2 twice "
        "it.",
        f"Intervals are {intervals.level:.0%}, from a client bootstrap over "
        f"{intervals.replicates} replicates: a client's rows move together. They are written "
        "after each value, value (low to high), and drawn as error bars. A value reads "
        "undefined where the data leave the metric without one, and (no interval) follows it "
        "where the metric was undefined in at least one bootstrap replicate.",
        f"Grey means too little support, still shown: {few_events(resolved)} (the events "
        "column) in a period or a level. An outcome counts once in every period whose target "
        "window holds it, so a pooled row can count it up to the window's length in periods. "
        "Read the interval, not the point.",
        "null is a missing feature value: grey in the explanation charts, its own group last.",
        *_explanation_notes(meta, resolved),
    ]
    return [paragraph(note) for note in notes]


def _limits(tables: dict[str, pd.DataFrame], meta: dict, resolved: UseCaseConfig) -> str:
    """The limits of these numbers, one line each, as a list (evaluation.md "What the report
    states"): why the baselines table's train (out-of-fold) numbers are optimistic (chosen by
    Training's metric on the same folds; a regression's order metric is on rows there and on
    score cells on test), with train's in-sample order metric, optimistic too, beside test's
    (a regression's read on test's score cells, `in_sample_concordance_cells`), the test
    labels people's feature decisions saw (D-030), the validation periods earlier runs scored
    when there are any, the pooling note when it applies and the task's own statement
    (`summary_statement`) when it has one."""
    training, on_cells = meta["training"], meta["in_sample_concordance_cells"]
    order = TASK_SPECS[resolved.task]["order_metrics"][0]
    pooled = pooled_metrics(tables["metrics"]).set_index(["part", "metric"])["value"]
    earlier = sorted({entry["validation_period"] for entry in meta["earlier_validations"]})
    differs = tables["pooling"].loc[tables["pooling"]["differs"].astype(bool)]
    train = training["in_sample_concordance"] if on_cells is None else on_cells
    items = [
        f"The {TRAIN_OUT_OF_FOLD} numbers are optimistic: the features and the configuration were "
        f"chosen on the same folds, by Training's {training['metric']}, where any calibration was "
        "fitted too"
        + (f"; their {order} is the mean of the folds on rows, where test's is read on score cells"
           if on_cells is not None else "")
        + f". Train's in-sample {order}, {plain_number(train)} on the rows the model was fitted on"
        + (", read on test's score cells" if on_cells is not None else "")
        + ", is optimistic too: the model has seen those rows; test's is "
        f"{plain_number(pooled[('test', order)])}.",
        "People's feature decisions in EDA and Feature Checks saw test labels; the validation "
        "period is the one part they never saw." + _pooled_validation(pooled, order),
    ]  # fmt: skip
    if earlier:
        included = " (this one included)" if meta["validation_period"] in earlier else ""
        items.append(
            f"Earlier Evaluation runs scored the validation periods {', '.join(earlier)}{included}."
        )
    if len(differs):
        items.append(
            f"The pooled and the per-period {', '.join(sorted(set(differs['metric'])))} differ "
            f"on {', '.join(sorted(set(differs['part'])))}: the base rate moved inside the "
            "window; read the values per period."
        )
    statement = TASK_SPECS[resolved.task]["summary_statement"]
    items += [statement] if statement else []
    return "<ul>" + "".join(f"<li>{escape(item)}</li>" for item in items) + "</ul>"


def _pooled_validation(pooled: pd.Series, order: str) -> str:
    """The clause saying validation's headline pools train and test clients, with this run's
    order metric on all of them and on its test clients only; empty when the test clients'
    value is not available."""
    alone = pooled.get((VALIDATION_TEST_CLIENTS, order))
    if alone is None or pd.isna(alone):
        return ""
    every = plain_number(pooled[("validation", order)])
    return (
        f" Its headline pools train and test clients: {order} {every} on all, "
        f"{plain_number(alone)} on test clients only."
    )


def _headline_numbers(metrics: pd.DataFrame, meta: dict, resolved: UseCaseConfig) -> dict:
    """The model's short hash, its training date and each headline metric pooled per part with
    its interval, as text (`interval_text`), or why the run cannot give it
    (`meta["unavailable"]`)."""
    pooled = pooled_metrics(metrics).set_index(["part", "metric"])
    numbers: dict[str, object] = {"model": short(meta["model_hash"]),
                                  "trained": meta["trained_at"][:10]}  # fmt: skip
    for part in PARTS:
        for name in headline_names(resolved):
            row = pooled.loc[(part, metric_key(resolved, name))]
            reason = meta["unavailable"].get(name)
            text = interval_text(row["value"], row["low"], row["high"])
            numbers[f"{part}_{name}"] = text if reason is None else f"{NOT_AVAILABLE}: {reason}"
    return numbers


def baseline_table(baselines: pd.DataFrame, train: dict[str, float | str]) -> pd.DataFrame:
    """The baselines comparison (one row per scorer, part and metric) as one row per scorer and
    one column per part and metric, in the table's order: the value with its interval, or the
    reason a scorer cannot fill the cell (`observed`, the one scorer without a row for every
    cell, `NOT_A_SCORE`). Before the parts, one `TRAIN_OUT_OF_FOLD` column per
    metric of `train` (`train_out_of_fold`, keyed by the names `baselines` carry) the table
    holds (`_train_rows`)."""
    reasons = baselines["unavailable"].fillna("")
    cells = [r or t for r, t in zip(reasons, interval_texts(baselines, "value"), strict=True)]
    long = pd.concat([_train_rows(baselines, train), baselines.assign(cell=cells)])
    long = long.assign(column=long["part"] + " " + long["metric"])
    wide = long.pivot(index="scorer", columns="column", values="cell").fillna(NOT_A_SCORE)
    wide = wide.reindex(index=list(dict.fromkeys(baselines["scorer"])),
                        columns=list(dict.fromkeys(long["column"])))  # fmt: skip
    return wide.rename_axis(index=None, columns=None).reset_index(names="scorer")


def _train_rows(baselines: pd.DataFrame, train: dict[str, float | str]) -> pd.DataFrame:
    """The train cells as rows of the comparison (part `TRAIN_OUT_OF_FOLD`, a `cell` each), for
    every scorer and metric of `train` that test's rows hold: the model's number, or `not
    available: ` and the reason `train` gives in its place; a baseline's `NOT_REFITTED`."""
    rows = baselines.loc[baselines["part"].eq(PARTS[0]) & baselines["metric"].isin(train)]
    cells = []
    for scorer, metric in zip(rows["scorer"], rows["metric"], strict=True):
        value = train[metric]
        model = f"{NOT_AVAILABLE}: {value}" if isinstance(value, str) else plain_number(value)
        cells.append(model if scorer == "model" else NOT_REFITTED)
    return rows.assign(part=TRAIN_OUT_OF_FOLD, cell=cells)


def _warnings_blocks(meta: dict) -> list:
    """The Warnings section: Evaluation's own warning records, then Training's under "From
    Training" (`meta["training_warnings"]`), each record with why it matters and what to do."""
    own = warnings_block(meta["warnings"])
    return [own, ("From Training", [warnings_block(meta["training_warnings"])])]


def summary_view(tables: dict[str, pd.DataFrame], meta: dict, resolved: UseCaseConfig) -> list:
    """View 1: what was evaluated and chosen (D-032), the headline numbers with their intervals,
    the model beside each baseline (with the one-page card's train out-of-fold numbers,
    `train_out_of_fold`), the limits of these numbers and the warnings: Evaluation's and
    Training's."""
    numbers = _headline_numbers(tables["metrics"], meta, resolved)
    order_metric = TASK_SPECS[resolved.task]["order_metrics"][0]
    train = train_out_of_fold(meta["training"], order_metric, meta["training_keep_fraction"])
    named = {METRIC_NAMES.get(metric, metric): value for metric, value in train.items()}
    comparison = style_table(
        baseline_table(labelled_metrics(tables["baselines"], meta["row_loss"]), named),
        caption="The model beside each baseline, each value with its interval; no pass or fail",
    )
    return [
        paragraph(_opening(meta, resolved)),
        headline(numbers, dict.fromkeys(numbers, "{}")),
        ("Choices", [choices_block(resolved, CHOICE_ROWS, identity_values(meta)),
                     paragraph(_settings_text(meta, resolved))]),
        ("Baselines", [comparison]),
        ("Limits of these numbers", [_limits(tables, meta, resolved)]),
        ("Warnings", _warnings_blocks(meta)),
    ]  # fmt: skip
