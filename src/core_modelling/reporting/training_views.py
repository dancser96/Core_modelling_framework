"""Training's report blocks: the search, selection, calibration and sign-off views
(docs/components/training.md "The search" item 14, "Selection", "Fold models and calibration",
"The sign-off view").

Each function turns one of Training's stored tables into the blocks notebook 04 displays and
Evaluation's report embeds (Stylers, figures and HTML strings, by view key), the way
`feature_checks/report.py` builds its views; the explanation charts are `reporting/
explain_charts.py`'s and sit beside these. Everything shown is train-only evidence (D-031): the
fold metrics are optimistic, and the test split is the first honest number. The views decide
nothing and write nothing; a view with a chart and a table puts the chart first, the table under
it as the detail. `training_views` puts them together for one run. `wrong_sign_warnings` builds
the wrong-sign warning once, for the run's warnings and the sign-off view alike.
"""

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from pandas.io.formats.style import Styler

from core_modelling.config import UseCaseConfig
from core_modelling.config.identities import short
from core_modelling.config.replay import Entry
from core_modelling.reporting import blocks
from core_modelling.reporting.charts import apply_theme
from core_modelling.reporting.explain_charts import beeswarm, importance_bar
from core_modelling.reporting.formats import COUNT, SHARE, finding_number, plain_number
from core_modelling.reporting.html import paragraph, style_table
from core_modelling.reporting.theme import THEME
from core_modelling.run_artifacts import (
    LIST_COLUMNS,
    OPPOSITE,
    OUTCOMES,
    PRUNE_DRAWS,
    PRUNE_HITS,
    RULES,
    SECTIONS,
    sample_contributions,
)
from core_modelling.stage_warnings import build_warning
from core_modelling.statistics.losses import metric_value
from core_modelling.tasks import TASK_SPECS

SEARCH_COLUMNS = ["family", "trials", "seconds", "seconds_per_trial", "seconds_longest",
                  "best_fold_metric", "best_trial", "share_seconds"]  # fmt: skip
SEARCH_FORMATS = {"trials": COUNT, "seconds": "{:.1f}", "seconds_per_trial": "{:.1f}",
                  "seconds_longest": "{:.1f}", "best_fold_metric": plain_number,
                  "share_seconds": SHARE}  # fmt: skip
RULE_VALUES = (
    "value and threshold per rule: floor, the train concordance (best order when the train "
    "split marks the feature non_monotone) against 0.5 + z · SE; "
    "cluster, the train concordance against the representative's; "
    "prune, the mean out-of-fold contribution share over the draws against the mean best noise "
    "column's, with the draws the feature beat it in (hits; client_hits with the noise drawn per "
    "client); unused, the gain share in the final model (for a dropped feature, the fit that "
    "dropped it) against 0: no split"
)
# The sign-off columns each section shows (the table holds them all, null where they do not apply).
SECTION_VIEW = {
    "model": ["feature", "contribution_share", "cumulative_share", "direction_model",
              "direction_eda", "direction_agrees", "monotone", "wrong_sign", "represents",
              "source", "notes", "kept_flags"],
    "held": ["feature", "open_flags", "monotone", "direction_eda", "source", "notes",
             "kept_flags"],
    "excluded": ["feature", "exclude_entry", "exclude_reason", "monotone", "direction_eda",
                 "source", "notes"],
    # every constrained feature outside the model, whatever its section (Monotone constraints 6)
    "declared_not_in_model": ["feature", "section", "monotone", "wrong_sign", "dropped_by",
                              "open_flags", "exclude_entry", "exclude_reason", "direction_eda",
                              "source"],
}  # fmt: skip
SECTION_CAPTIONS = {
    "model": "The final list by out-of-fold contribution on train clients, largest first, with "
    "the running total; the model's direction beside EDA's; wrong_sign: the declared constraint "
    "against EDA's direction or its non_monotone mark",
    "held": "Held: an open flag holds each out of training until a person keeps or excludes it",
    "excluded": "Excluded by a person, with the exclude entry in force and its reason",
    "declared_not_in_model": "Declared, not in the model: every feature with a monotone "
    "constraint that is held, excluded or dropped by selection, its section beside it (a "
    "constraint protects nothing; keep does)",
}


def search_summary(trials: pd.DataFrame, metric: str) -> pd.DataFrame:
    """One row per family in run order (`SEARCH_COLUMNS`): the trials, the seconds in total, per
    trial (median) and of the longest trial, the best fold metric (`metric` read back from the
    lowest fold loss) and the trial that first reached it, and the family's share of the run's
    seconds. `trials` is Training's trials table."""
    total = trials["seconds"].sum()
    rows = []
    for family, part in trials.groupby("family", sort=False):
        part = part.sort_values("trial")
        finite = part["fold_loss"].where(np.isfinite(part["fold_loss"]))
        if finite.isna().all():
            raise ValueError(f"every trial of the family {family!r} has a non-finite fold loss")
        best = part.loc[finite.idxmin()]
        rows.append({
            "family": family, "trials": len(part), "seconds": part["seconds"].sum(),
            "seconds_per_trial": part["seconds"].median(),
            "seconds_longest": part["seconds"].max(),
            "best_fold_metric": metric_value(metric, best["fold_loss"]),
            "best_trial": int(best["trial"]), "share_seconds": part["seconds"].sum() / total,
        })  # fmt: skip
    return pd.DataFrame(rows, columns=SEARCH_COLUMNS)


def search_table(trials: pd.DataFrame, metric: str) -> Styler:
    """The search per family (`search_summary`) as a table, the one notebook 04 and the model
    results report show."""
    caption = (
        f"The search per family; best_fold_metric is the fold {metric}, the mean over every "
        "dealing's folds, and best_trial its trial"
    )
    return style_table(search_summary(trials, metric), SEARCH_FORMATS, caption=caption)


def search_progress_chart(trials: pd.DataFrame, metric: str) -> go.Figure:
    """The best fold metric so far against the family's cumulative seconds, one stepped line per
    family in run order: how fast each family's search settles, to spend a main run's budget."""
    fig = go.Figure()
    sequence = THEME["sequence"]
    for position, (family, part) in enumerate(trials.groupby("family", sort=False)):
        part = part.sort_values("trial")
        best = [metric_value(metric, loss) for loss in part["fold_loss"].cummin()]
        fig.add_trace(go.Scatter(
            x=part["seconds"].cumsum(), y=best, mode="lines+markers", name=str(family),
            line={"color": sequence[position % len(sequence)], "shape": "hv"},
        ))  # fmt: skip
    apply_theme(fig, "Search progress per family", "Seconds since the family's search started",
                 f"Best fold {metric} so far", 380)  # fmt: skip
    fig.update_xaxes(rangemode="tozero")
    fig.update_layout(legend_title_text="Family")
    return fig


def _rule_counts(selection: pd.DataFrame) -> Styler | str:
    """The features per rule and outcome, the rules that ran in run order; a line when none ran."""
    if selection.empty:
        return paragraph("No selection rule ran: training.selection switches every rule off.")
    ran = [rule for rule in RULES if rule in set(selection["rule"])]
    counts = pd.crosstab(selection["rule"], selection["outcome"])
    counts = counts.reindex(index=ran, columns=list(OUTCOMES), fill_value=0)
    table = counts.rename_axis(index="rule", columns=None).reset_index()
    caption = (
        "Features per rule and outcome; protected: the rule would drop it, a person's keep or "
        "training.selection.protect holds it; a rule after the one that dropped a feature does "
        "not measure it"
    )
    return style_table(table, dict.fromkeys(OUTCOMES, COUNT), caption=caption)


# Under the dropped features when pruning ran: its rule, and what the per-client hits are
PRUNING_RULE = (
    f"Pruning keeps a feature that beats the best noise column in at least {PRUNE_HITS} of "
    f"{PRUNE_DRAWS} draws (hits). The draws take the seed out of the verdict; they do not make a "
    "kept noise column rarer. Measured on simulated panels: about one in eighteen columns "
    "unrelated to the target passes (one in five of those constant per client, and most of "
    "those that passed the floor by chance); every real feature with an AUC from 0.57 is kept, "
    "and four in ten of those near 0.52. client_hits counts the same draws with the noise drawn "
    "once per client: a measurement that decides nothing."
)
# A feature pruning passed with fewer hits than this is shown as kept on the margin
MARGIN_HITS = 9


def selection_view(run_ledger: pd.DataFrame, selection: pd.DataFrame) -> dict:
    """The selection blocks: `summary` (a line: how many features entered and how many are in
    the final list, and when the floor ran, how many passed it on their nulls), `counts` (per
    rule and outcome) and `dropped` (the dropped features with their value and threshold, and on
    a prune row its hits; then the features pruning passed on the margin, `_margin_block`, when
    there are any; and `PRUNING_RULE` last when pruning ran)."""
    selected, protected = int(run_ledger["selected"].sum()), int(run_ledger["protected"].sum())
    text = (
        f"{selected} of the {len(run_ledger)} features that entered selection are in the final "
        f"list; {protected} protected (a person's keep or training.selection.protect) were "
        "measured by every rule and dropped by none."
    )
    floor = selection.loc[selection["rule"] == "floor"]
    if not floor.empty:
        on_nulls = int((floor["cleared_by"] == "null_concordance").sum())
        text += (
            f" {on_nulls} of the {len(floor)} features the floor measured passed it on their "
            "nulls: the value's concordance fell short, whether the value is missing cleared it."
        )
    summary = paragraph(text)
    dropped = selection.loc[selection["outcome"] == "dropped"]
    if dropped.empty:
        dropped_blocks: list = [paragraph("No feature was dropped by a selection rule.")]
    else:
        columns = ["feature", "rule", "value", "threshold", "hits", "client_hits", "represented_by"]
        table = dropped[columns]
        formats = {"value": finding_number, "threshold": finding_number}
        caption = f"The features dropped, one row each; {RULE_VALUES}"
        dropped_blocks = [style_table(table.reset_index(drop=True), formats, caption=caption)]
    if (selection["rule"] == "prune").any():
        dropped_blocks += [*_margin_block(selection), paragraph(PRUNING_RULE)]
    return {"summary": summary, "counts": _rule_counts(selection), "dropped": dropped_blocks}


def _margin_block(selection: pd.DataFrame) -> list[Styler]:
    """The final features pruning passed with `hits` below `MARGIN_HITS` or `client_hits` below
    `PRUNE_HITS`, as one table; none when there is no such feature."""
    passed = selection.loc[(selection["rule"] == "prune") & (selection["outcome"] == "passed")]
    dropped = selection.loc[selection["outcome"] == "dropped", "feature"]  # by the `unused` rule
    passed = passed.loc[~passed["feature"].isin(dropped)]
    margin = passed.loc[(passed["hits"] < MARGIN_HITS) | (passed["client_hits"] < PRUNE_HITS)]
    if margin.empty:
        return []
    table = margin[["feature", "value", "threshold", "hits", "client_hits"]].reset_index(drop=True)
    caption = (
        f"Kept by pruning on the margin: hits below {MARGIN_HITS} of {PRUNE_DRAWS}, or "
        f"client_hits below {PRUNE_HITS}"
    )
    formats = {"value": finding_number, "threshold": finding_number}
    return [style_table(table, formats, caption=caption)]


def _number(value: object, number_format: str) -> str:
    """A number in its format, `n/a` when missing."""
    return "n/a" if value is None or pd.isna(value) else number_format.format(value)


def _binary_line(chosen: pd.Series) -> str:
    """The bundle's method with the true and sampled rates and the offset."""
    return paragraph(
        f"The bundle's calibration: {chosen['method']}. True rate "
        f"{_number(chosen['true_rate'], '{:.2%}')}, sampled rate "
        f"{_number(chosen['sampled_rate'], '{:.2%}')}, offset {_number(chosen['offset'], '{:.4f}')}"
        " (zero without sampling and under client_sample)."
    )


def _regression_line(chosen: pd.Series) -> str:
    """The bundle's method with the level factor, its interval and the rows holding half of the
    target's total."""
    return paragraph(
        f"The bundle's calibration: {chosen['method']}. Level factor "
        f"{_number(chosen['factor'], '{:.3f}')} (interval {_number(chosen['factor_low'], '{:.3f}')}"
        f" to {_number(chosen['factor_high'], '{:.3f}')}); "
        f"{_number(chosen['half_total_rows'], COUNT)} rows hold half of the target's total."
    )


# The summary line per task, a function of this module, so it stays out of `tasks.TASK_SPECS`,
# which must not import the reporting side (the table's columns and caption are its entries:
# `calibration_table_columns`, `calibration_table_caption`).
CALIBRATION_LINES = {"binary": _binary_line, "regression": _regression_line}
CALIBRATION_FORMATS = {"oof_loss": "{:.4f}", "factor": "{:.3f}", "factor_low": "{:.3f}",
                       "factor_high": "{:.3f}", "half_total_rows": COUNT}  # fmt: skip


def calibration_view(calibration: pd.DataFrame, task: str) -> dict:
    """The calibration blocks: `methods` (binary: `none`, `platt` and `beta` with their
    out-of-fold log loss; regression: the level factor with its interval; the bundle's method
    marked `chosen`) and `summary` (one line on the bundle's method)."""
    if task not in CALIBRATION_LINES:
        raise ValueError(f"no calibration view for task {task!r}; tasks: {list(CALIBRATION_LINES)}")
    spec = TASK_SPECS[task]
    chosen = calibration.loc[calibration["chosen"].astype(bool)]
    if len(chosen) != 1:
        raise ValueError(f"the calibration table marks {len(chosen)} methods chosen, not one")
    table = calibration[spec["calibration_table_columns"]].reset_index(drop=True)
    formats = {column: f for column, f in CALIBRATION_FORMATS.items() if column in table}
    return {
        "methods": style_table(table, formats, caption=spec["calibration_table_caption"]),
        "summary": CALIBRATION_LINES[task](chosen.iloc[0]),
    }


def _joined(value: list) -> str:
    """A list cell as comma-separated text."""
    return ", ".join(str(item) for item in value)


def _section_block(signoff: pd.DataFrame, section: str) -> Styler | str:
    """One section's rows with the columns it uses (`SECTION_VIEW`); a line when it is empty.
    "Declared, not in the model" takes every constrained row outside the model."""
    if section == "declared_not_in_model":
        mask = (signoff["section"] != "model") & signoff["monotone"].notna()
    else:
        mask = signoff["section"] == section
    rows = signoff.loc[mask, SECTION_VIEW[section]]
    if rows.empty:
        return paragraph(f"{section.replace('_', ' ').capitalize()}: none.")
    table = rows.reset_index(drop=True)
    for column in LIST_COLUMNS:
        if column in table:
            table[column] = table[column].map(_joined)
    formats = {"contribution_share": SHARE, "cumulative_share": SHARE, "exclude_entry": "#{}"}
    shown = {column: f for column, f in formats.items() if column in table}
    return style_table(table, shown, caption=SECTION_CAPTIONS[section])


def wrong_sign_warnings(signoff: pd.DataFrame) -> list[dict]:
    """The wrong-sign warning of the model's features as one record (`constraint_against_eda`),
    or none: a declared constraint against EDA's opposite direction or its non_monotone mark.
    `signoff` is Training's sign-off table; the run's warnings and the sign-off view both take
    the record from here."""
    warned = signoff.loc[(signoff["section"] == "model") & signoff["wrong_sign"].fillna(False)]
    if warned.empty:
        return []
    against = {}
    for row in warned.itertuples():
        opposite = row.direction_eda == OPPOSITE[row.monotone]
        reason = (
            f"EDA's direction is {row.direction_eda}" if opposite else "EDA marked it non_monotone"
        )
        against[row.feature] = f"declared {row.monotone}, but {reason}"
    listed = "; ".join(f"{name}: {reason}" for name, reason in against.items())
    return [build_warning(
        "constraint_against_eda",
        f"the constraints on {len(against)} model features go against EDA ({listed})",
        "the constraint holds in the model, so a wrong one forces the score the wrong way for "
        "these features, while a person may know more than the window shows",
        "check each constraint in training.monotone: remove a wrong one, or keep it and say why "
        "at the sign-off",
        against=against,
    )]  # fmt: skip


def signoff_view(signoff: pd.DataFrame, signed: Entry | None) -> dict:
    """The sign-off blocks: `status` (a line: whether this feature list is signed off, and by
    which entry, who, when and the feature signature it covers; never the signed run, since
    `register` copies the report into a version, which names no run), `sections` (section → its
    table, or a line when empty, in `SECTIONS` order) and `warnings` (the wrong-sign warning,
    `wrong_sign_warnings`, as a numbered list)."""
    if signed is None:
        status = paragraph(
            "This feature list is not signed off: a person signs off the final list before the "
            "model is registered (notebook 05)."
        )
    else:
        status = paragraph(
            f"This feature list is signed off by entry #{signed.seq} ({signed.by.id}, "
            f"{signed.time}), which covers feature signature {short(signed.signature)}: "
            f"{signed.reason}"
        )
    return {
        "status": status,
        "sections": {section: _section_block(signoff, section) for section in SECTIONS},
        "warnings": blocks.warnings_block(wrong_sign_warnings(signoff)),
    }


def _best_table(best: dict) -> Styler:
    """The chosen family and the parameters every later fit uses (`training.json`'s `best`,
    without the thread count), one row each."""
    rows = [("family", best["family"]), *best["parameters"].items()]
    table = pd.DataFrame(rows, columns=["parameter", "value"]).astype({"value": str})
    return style_table(table, caption="The chosen family and its parameters")


def _metrics_table(metrics: dict) -> Styler:
    """The run's train-side numbers (`training.json`'s `metrics`), one row each."""
    rows = [
        (f"{metrics['metric']}, out of fold", metrics["out_of_fold"]),
        ("concordance, out of fold", metrics["out_of_fold_concordance"]),
        ("concordance, in sample", metrics["in_sample_concordance"]),
    ]
    caption = f"{metrics['note']} The concordance is the AUC for a binary target."
    table = pd.DataFrame(rows, columns=["number", "value"])
    return style_table(table, {"value": "{:.4f}"}, caption=caption)


def training_views(
    manifest: dict,
    opening: dict,
    warnings: list[dict],
    tables: dict[str, pd.DataFrame],
    run_ledger: pd.DataFrame,
    resolved: UseCaseConfig,
    signed: Entry | None,
    best: dict,
    metrics: dict,
) -> dict:
    """One run's views by key, what notebook 04 shows and Evaluation's report embeds: `opening`
    (the model, named by its short hash and the day the bundle's `manifest` was written, never
    the run's number, and the feature set in force, from the gate's log entry `opening`),
    `warnings` (the run's warning records), `search` (its `progress` chart, then its `summary`
    per family and the `best` family's parameters), `selection`,
    `calibration` (with the train-side `metrics`), `signoff` and `explanation` (the `importance`
    bars and the `beeswarm` on the explanation sample). `tables` are Training's, `signed` the
    `sign_off` entry covering the final list, if any, `best` and `metrics` `training.json`'s."""
    metric = resolved.decision.metric
    final = run_ledger.loc[run_ledger["selected"], "feature"].tolist()
    sample = tables["explanation_sample"]
    contributions = sample_contributions(sample, final)
    entity, trained = resolved.housekeeping["entity"], manifest["written_at"][:10]
    model = f"Model {short(manifest['model_hash'])} of {resolved.use_case} on {entity}"
    return {
        "opening": paragraph(
            f"{model}, trained {trained}: {opening['features']} features in force; held "
            f"{', '.join(opening['held']) or 'none'}; excluded "
            f"{', '.join(opening['excluded']) or 'none'}; kept "
            f"{', '.join(opening['kept']) or 'none'}. Feature Checks' run held "
            f"{opening['held_by_feature_checks']}. For Training a held feature is an excluded "
            f"feature without a final decision. The fold metric is {metric}."
        ),
        "warnings": blocks.warnings_block(warnings),
        "search": {
            "progress": search_progress_chart(tables["trials"], metric),
            "summary": search_table(tables["trials"], metric),
            "best": _best_table(best),
        },
        "selection": selection_view(run_ledger, tables["selection"]),
        "calibration": {
            **calibration_view(tables["calibration"], resolved.task),
            "metrics": _metrics_table(metrics),
        },
        "signoff": signoff_view(tables["signoff"], signed),
        "explanation": {
            "importance": importance_bar(contributions),
            "beeswarm": beeswarm(contributions, sample[final]),
        },
    }
