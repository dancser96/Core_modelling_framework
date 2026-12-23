"""What Evaluation compares the model with (evaluation.md → Baselines; D-141 (e)).

`resolve_baselines` turns `decision.baselines` into one list of `ResolvedBaseline`, which every
function here and `run.py` read. Two forms are one rate each and rank nothing; the others are
scored like the model, from one score column each (`ranking_baselines`), which `add_baselines`
adds to the evaluation rows before scoring. The single feature is chosen from the run's per-run
ledger alone (`choose_single_feature`), so no test row is read (§4.4). A column baseline with
nulls is judged on the rows where it is known (`known_rows`), beside the model on those same
rows (`SAME_ROWS`). `baseline_loss` decides up front, before any number (D-035), which row loss
a baseline's cells carry and which compared metrics it cannot fill, and why; nothing passes or
fails (D-032).

`choice`, as `add_baselines` reads it, holds the bundle's `features` and the `single_feature`
(`choose_single_feature`'s, None when no feature qualifies).
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from pyspark.sql import Column, DataFrame
from pyspark.sql import functions as F
from pyspark.sql.types import DoubleType, NumericType, StructField, StructType

from core_modelling.config import UseCaseConfig
from core_modelling.config.schema import DEVIANCE_METRICS, column_baselines
from core_modelling.evaluation.metrics.cells import loss_unavailable, scorer_loss
from core_modelling.evaluation.metrics.scores import BASELINE_PREFIX
from core_modelling.evaluation.metrics.tables import pooled_metrics
from core_modelling.model.encoder import CLIP, ENCODER_SCHEMA_VERSION, encode_frame
from core_modelling.stage_warnings import build_warning
from core_modelling.statistics.metrics import NAN
from core_modelling.statistics.score_cells import PARTS
from core_modelling.tasks import TASK_SPECS

NULL_SCORE = -2 * CLIP  # a null's baseline score: below every value, clipped to ±CLIP
SAME_ROWS = "model on {form} rows"  # the model's row on the rows a column baseline is known on
MEAN_PREDICTION = "mean_prediction"  # the comparison's level row: a mean score, or a rate
COMPARISON_COLUMNS = ["scorer", "part", "metric", "value", "low", "high", "unavailable",
                      "share_left_out"]  # fmt: skip
RATE_ONLY = "not available: one rate for every row ranks nothing; it is compared on its rate"
RAW_FEATURE = "not available: a raw feature's values are no prediction"
NOT_CHOSEN = "not available: no numeric or ordered categorical feature has a train concordance"
UNDEFINED = "not available: undefined on this part's rows"  # a NaN no reason was declared for
POSITION_COLUMN = "ordered_position"  # an ordered single feature's position, joined then dropped


@dataclass
class ResolvedBaseline:
    """One entry of `decision.baselines`: `source` is the column its score reads (None for a rate,
    and for a single feature when none was chosen), `rate` a rate form's one number."""

    form: str
    source: str | None
    rate: float | None

    @property
    def score_column(self) -> str:
        """The score column `add_baselines` adds for it."""
        return f"{BASELINE_PREFIX}{self.form}"


def resolve_baselines(
    cfg: UseCaseConfig, single: dict | None, base: float
) -> list[ResolvedBaseline]:
    """`decision.baselines` in config order. `single` is `choose_single_feature`'s, `base` the
    unsampled train split's rate, the `population_base_rate`'s."""
    columns = column_baselines(cfg)
    if single is not None:
        columns["single_feature"] = single["feature"]
    baselines = []
    for entry in cfg.decision.baselines:
        named = {entry: None} if isinstance(entry, str) else entry.model_dump()
        ((form, given),) = named.items()
        rate = base if form == "population_base_rate" else given
        source = columns.get(form)
        baselines.append(ResolvedBaseline(form, source, rate if source is None else None))
    return baselines


def ranking_baselines(baselines: list[ResolvedBaseline]) -> list[ResolvedBaseline]:
    """The baselines scored from a column, in the scores table's column order: the single feature,
    then the column baselines."""
    ranking = [baseline for baseline in baselines if baseline.source is not None]
    return sorted(ranking, key=lambda baseline: baseline.form != "single_feature")


def carried_columns(baselines: list[ResolvedBaseline], features: list[str]) -> list[str]:
    """What `build_frames(…, "evaluation", carry=…)` must carry for the baselines: the source
    columns that are none of the bundle's `features`, each once."""
    columns = dict.fromkeys(baseline.source for baseline in ranking_baselines(baselines))
    return [name for name in columns if name not in features]


def choose_single_feature(
    run_ledger: pd.DataFrame, analysis_ledger: pd.DataFrame, order: dict[str, list[str]]
) -> dict | None:
    """The single-feature baseline, from the ledgers alone: the per-run ledger's feature with
    the highest `train_concordance` among the numerics and the categoricals `order` (the run's
    `features.order`) names, the ledger's first on a tie; None when none has one.

    Returns `feature`, `kind` (`numeric` or `ordered`), `sign` (train's raw direction, ±1),
    `levels` (the declared order, lowest first; None for a numeric) and `train_concordance`.
    """
    kinds = analysis_ledger.set_index("feature")["kind"]
    missing = sorted(set(run_ledger["feature"]) - set(kinds.index))
    if missing:
        raise ValueError(f"choose_single_feature: the feature ledger has no row for {missing}")
    kind = run_ledger["feature"].map(kinds)
    ordered = (kind == "categorical") & run_ledger["feature"].isin(list(order))
    scorable = (kind == "numeric") | ordered
    known = run_ledger["train_concordance"].notna() & (run_ledger["train_sign"] != 0)
    usable = run_ledger.loc[scorable & known]
    if usable.empty:
        return None
    best = usable.iloc[int(np.argmax(usable["train_concordance"].to_numpy(dtype=float)))]
    name = best["feature"]
    return {
        "feature": name,
        "kind": "ordered" if kinds[name] == "categorical" else "numeric",
        "sign": int(best["train_sign"]),
        "levels": order.get(name),
        "train_concordance": float(best["train_concordance"]),
    }


def single_feature_warnings(
    cfg: UseCaseConfig, single: dict | None, run_ledger: pd.DataFrame
) -> list[dict]:
    """The `build_warning` records on the single-feature baseline (`single`,
    `choose_single_feature`'s): configured but not chosen, or chosen with nulls on train (the
    per-run ledger's `null_share`), where it was not judged though its nulls score lowest."""
    configured = "single_feature" in cfg.decision.baselines
    if configured and single is None:
        return [build_warning(
            "single_feature_baseline_not_chosen",
            f"the single-feature baseline is {NOT_CHOSEN}",
            "the model is compared with no single feature, so what it adds over its strongest "
            "input is not measured",
            "declare the order of a categorical in `features.order`, or take `single_feature` "
            "out of `decision.baselines`",
        )]  # fmt: skip
    if single is None:
        return []
    name = single["feature"]
    share = float(run_ledger.set_index("feature").loc[name, "null_share"])
    if not share > 0:
        return []
    return [build_warning(
        "single_feature_baseline_has_nulls",
        f"the single-feature baseline {name} is null on {share:.1%} of train rows, and its nulls "
        "score lowest",
        "it was chosen on the train rows where it is known, so the baseline may be weaker than "
        "the feature and the model's lead over it larger than it is",
        "read the model's lead over this baseline in the baselines view as an upper bound",
        feature=name, train_null_share=share,
    )]  # fmt: skip


def column_baseline_warnings(cfg: UseCaseConfig, comparison: pd.DataFrame) -> list[dict]:
    """A `build_warning` record per column baseline with nulls (`share_left_out` in the comparison,
    `compare_baselines`' table), naming its null share per part."""
    shares = comparison.drop_duplicates(["scorer", "part"]).set_index(["scorer", "part"])
    notes = []
    for form, column in column_baselines(cfg).items():
        by_part = {part: float(shares.loc[(form, part), "share_left_out"]) for part in PARTS}
        if not any(by_part.values()):
            continue
        listed = " and ".join(f"{share:.1%} of {part} rows" for part, share in by_part.items())
        notes.append(build_warning(
            "column_baseline_has_nulls",
            f"the {form} baseline {column} is null on {listed}",
            "it is judged only on the rows where it is known, which may be easier or harder than "
            "the rest, so its values are not comparable with the model's on every row",
            f"compare it with the row `{SAME_ROWS.format(form=form)}` of the baselines view, the "
            "model on the same rows, and point the nulls upstream if they should not occur",
            baseline=form, column=column, null_share=by_part,
        ))  # fmt: skip
    return notes


def _known(column: Column) -> Column:
    """The column as a double, a NaN as null."""
    number = column.cast("double")
    return F.nanvl(number, F.lit(None).cast("double"))


def describe_baseline_columns(rows: DataFrame, cfg: UseCaseConfig) -> dict[str, dict]:
    """Each column baseline's facts by form, from one Spark aggregate per part over the
    evaluation rows before `add_baselines` replaces the columns: `null_share` by part (null or
    NaN), and the `min` and `max` of its known values over both parts (NaN when it has none). A
    part without rows, or a column the rows lack or that is not numeric, fails loud."""
    columns = column_baselines(cfg)
    if not columns:
        return {}
    wrong = [n for n in columns.values() if n not in rows.columns
             or not isinstance(rows.schema[n].dataType, NumericType)]  # fmt: skip
    if wrong:
        raise ValueError(
            f"the baseline columns {wrong} are not numeric columns of the evaluation rows; carry "
            "them (`carried_columns`) and give them as numbers"
        )
    aggregates = []
    for form, name in columns.items():
        value = _known(F.col(name))
        aggregates += [F.avg(value.isNull().cast("double")).alias(f"{form}_null_share"),
                       F.min(value).alias(f"{form}_min"),
                       F.max(value).alias(f"{form}_max")]  # fmt: skip
    found = rows.groupBy("part").agg(*aggregates).toPandas().set_index("part").astype(float)
    empty = [part for part in PARTS if part not in found.index]
    if empty:
        raise ValueError(f"describe_baseline_columns: the parts {empty} have no evaluation row")
    return {
        form: {"null_share": {part: float(found.loc[part, f"{form}_null_share"]) for part in PARTS},
               "min": float(found[f"{form}_min"].min()), "max": float(found[f"{form}_max"].max())}
        for form in columns
    }  # fmt: skip


def known_parts(facts: dict | None) -> tuple[str, ...]:
    """The parts a scorer has a known value in, from a column baseline's `facts`
    (`describe_baseline_columns`); every part without facts (the model, the single feature)."""
    return PARTS if facts is None else tuple(p for p in PARTS if facts["null_share"][p] < 1)


def has_nulls(facts: dict | None) -> bool:
    """Whether a column baseline is null on some row, so that it and the model need the same rows
    picked for them (`known_rows`)."""
    return facts is not None and any(share > 0 for share in facts["null_share"].values())


def known_rows(scores: DataFrame, column: str) -> DataFrame:
    """The scored rows a column baseline is known on: its score `column` above `NULL_SCORE`, where
    `add_baselines` put its nulls."""
    return scores.where(F.col(column) > NULL_SCORE)


def add_baselines(
    rows: DataFrame, cfg: UseCaseConfig, baselines: list[ResolvedBaseline], choice: dict
) -> DataFrame:
    """The evaluation rows, the same rows and columns, with one score column per ranking
    baseline: the single feature's (`_single_feature_score`), or a column baseline's values as
    doubles, a null or NaN at `NULL_SCORE`. Rows already holding a column of those names or
    `POSITION_COLUMN` are refused. The carried columns are dropped once read, unless a stratum:
    `score_parts` refuses any column it does not expect."""
    ranking, single = ranking_baselines(baselines), choice["single_feature"]
    added = {baseline.score_column for baseline in ranking}
    clashing = sorted({*added, POSITION_COLUMN} & set(rows.columns))
    if clashing:
        raise ValueError(
            f"the evaluation rows hold {clashing}, the names of the baseline score columns or "
            "of the position joined for them; rename that feature, stratum or column upstream"
        )
    joined, scores = rows, []
    for baseline in ranking:
        if baseline.form != "single_feature":
            score = F.coalesce(_known(F.col(baseline.source)), F.lit(NULL_SCORE))
        else:
            score = _single_feature_score(single)
            if single["kind"] == "ordered":
                joined = _with_positions(rows, single["feature"], single["levels"])
        scores.append(score.alias(baseline.score_column))
    carried = carried_columns(baselines, choice["features"])
    dropped = [name for name in carried if name not in cfg.strata.variables]
    return joined.select(*rows.columns, *scores).drop(*dropped)


def _with_positions(rows: DataFrame, feature: str, levels: list[str]) -> DataFrame:
    """`rows` with `POSITION_COLUMN`: the ordered categorical `feature`'s position in `levels`
    as the encoder codes it, null for a null or an undeclared level. Each distinct value is coded
    once on the driver (`encode_frame`) and joined back by a broadcast join, so nothing runs
    Python on Spark's workers and no row is repeated."""
    entry = {"name": feature, "kind": "ordered", "levels": list(levels)}
    encoder = {"schema_version": ENCODER_SCHEMA_VERSION, "unordered": "codes", "features": [entry]}
    values = rows.select(feature).where(F.col(feature).isNotNull()).distinct().toPandas()
    codes, _ = encode_frame(values, encoder)
    schema = StructType([rows.schema[feature], StructField(POSITION_COLUMN, DoubleType())])
    found = values.assign(**{POSITION_COLUMN: codes[feature]})
    lookup = rows.sparkSession.createDataFrame(found, schema)  # a NaN position arrives null
    return rows.join(F.broadcast(lookup), on=feature, how="left")


def _single_feature_score(choice: dict) -> Column:
    """The single feature as a score in train's direction: `sign ·` a numeric's value clipped to
    ±`CLIP` as the encoder clips it, or an ordered categorical's `POSITION_COLUMN`. A null, a NaN
    and an undeclared level take `NULL_SCORE`, below every value."""
    column = F.col(choice["feature"])
    if choice["kind"] == "ordered":
        value = _known(F.col(POSITION_COLUMN))
    else:
        # `greatest` and `least` skip a null, so the clip alone would score a null at ±CLIP
        known = _known(column)
        value = F.when(known.isNotNull(), F.least(F.greatest(known, F.lit(-CLIP)), F.lit(CLIP)))
    return F.coalesce(F.lit(float(choice["sign"])) * value, F.lit(NULL_SCORE))


def _labels(cfg: UseCaseConfig) -> list[str]:
    """The compared metrics: the decision's, the task's other order metrics and
    `mean_prediction`."""
    order = TASK_SPECS[cfg.task]["order_metrics"]
    return [cfg.decision.metric, *[n for n in order if n != cfg.decision.metric], MEAN_PREDICTION]


def baseline_loss(
    baseline: ResolvedBaseline, cfg: UseCaseConfig, facts: dict | None, objective: str
) -> tuple[str | None, dict[str, str]]:
    """The row loss the baseline's cells carry (for `score_cells` and `metric_rows`), and each
    compared metric (`_labels`) it cannot fill with its reason, decided up front from the form
    and a column baseline's `facts` (`describe_baseline_columns`, by form; None for the others).
    `objective` is the run's (`scorer_loss`).

    A rate fills only `mean_prediction`; the single feature only the order metrics. A column
    fills every metric with the model's loss, unless the run's objective cannot give the
    decision's metric, the column leaves the task's `prediction_range` (only the order metrics),
    or a deviance meets a prediction that is not positive."""
    labels = _labels(cfg)
    level = [label for label in labels if label not in TASK_SPECS[cfg.task]["order_metrics"]]
    if baseline.rate is not None:
        return None, {label: RATE_ONLY for label in labels if label != MEAN_PREDICTION}
    if baseline.source is None:
        return None, dict.fromkeys(labels, NOT_CHOSEN)
    if baseline.form == "single_feature":
        return None, dict.fromkeys(level, RAW_FEATURE)
    loss, low, high = scorer_loss(cfg, objective), facts["min"], facts["max"]
    bounds = TASK_SPECS[cfg.task]["prediction_range"]
    if not known_parts(facts):  # nothing to judge: every cell reads that it is null throughout
        return None, {}
    if bounds is not None and not bounds[0] <= low <= high <= bounds[1]:
        reason = (f"not available: `{baseline.source}` runs from {low:g} to {high:g}, outside "
                  f"[{bounds[0]:g}, {bounds[1]:g}]: no prediction of this task")  # fmt: skip
        return None, dict.fromkeys(level, reason)
    if loss in DEVIANCE_METRICS and not low > 0:  # a deviance needs a prediction > 0
        reason = ("not available: a deviance needs a positive prediction; "
                  f"`{baseline.source}` is {low:g}")  # fmt: skip
        return None, {label: reason for label in labels if label == loss}
    return loss, _model_reasons(cfg, objective)


def _model_reasons(cfg: UseCaseConfig, objective: str) -> dict[str, str]:
    """The compared metric the model cannot fill, with its reason: the decision's, when the run's
    `objective` cannot give it (`loss_unavailable`); empty when it can."""
    reason = loss_unavailable(cfg, objective)
    return {} if reason is None else {cfg.decision.metric: f"not available: {reason}"}


def compare_baselines(
    metrics: dict[str, pd.DataFrame],
    cfg: UseCaseConfig,
    baselines: list[ResolvedBaseline],
    facts: dict[str, dict],
    objective: str,
) -> pd.DataFrame:
    """The model beside each baseline, on test and on validation; no pass or fail.

    `metrics` holds the `metric_rows` of `model`, of each ranking baseline by its form (none for
    a column null on every row) and, for a column baseline with nulls, the model's on its known
    rows as `SAME_ROWS`, shown right after it; `facts` the column baselines'
    (`describe_baseline_columns`); `objective` the run's.

    Returns one row per scorer, part and metric (`COMPARISON_COLUMNS`): the scorers `model`, the
    forms in config order and `observed` (the part's observed rate or mean); the metrics
    `_labels`; `share_left_out` the share of the part's rows a column baseline is null on. A cell
    a scorer cannot fill is NaN with its reason in `unavailable`, `UNDEFINED` when none was
    declared: a cell is available only with no reason and a finite value.
    """
    labels = _labels(cfg)
    keys = {**TASK_SPECS[cfg.task]["metric_keys"], MEAN_PREDICTION: "mean_score"}
    model = _pooled(metrics["model"])
    model_reasons = _model_reasons(cfg, objective)
    rows = _comparison_rows("model", model, labels, model_reasons, None, keys)
    for baseline in baselines:
        form, own = baseline.form, facts.get(baseline.form)
        _, reasons = baseline_loss(baseline, cfg, own, objective)
        pooled = _pooled(metrics[form]) if form in metrics else None
        rows += _comparison_rows(form, pooled, labels, reasons, baseline.rate, keys, own)
        if has_nulls(own) and known_parts(own):
            same_rows = SAME_ROWS.format(form=form)
            rows += _comparison_rows(same_rows, _pooled(metrics[same_rows]), labels,
                                     model_reasons, None, keys, own)  # fmt: skip
    for part in PARTS:
        value, low, high = model.loc[(part, "mean_target")]
        rows.append(dict(zip(COMPARISON_COLUMNS, ["observed", part, MEAN_PREDICTION, value, low,
                                                  high, "", 0.0], strict=True)))  # fmt: skip
    table = pd.DataFrame(rows, columns=COMPARISON_COLUMNS)
    undefined = table["unavailable"].eq("") & ~np.isfinite(table["value"].to_numpy(dtype=float))
    return table.assign(unavailable=table["unavailable"].mask(undefined, UNDEFINED))


def _pooled(table: pd.DataFrame) -> pd.DataFrame:
    """A scorer's pooled rows of test and validation without strata, by part and metric:
    `value, low, high`."""
    pooled = pooled_metrics(table)
    pooled = pooled.loc[pooled["part"].isin(PARTS)]
    return pooled.set_index(["part", "metric"])[["value", "low", "high"]]


def _comparison_rows(
    scorer: str,
    table: pd.DataFrame | None,
    labels: list[str],
    reasons: dict[str, str],
    rate: float | None,
    keys: dict[str, str],
    facts: dict | None = None,
) -> list[dict]:
    """One scorer's rows per part and metric label: NaN with its reason on a part where the
    column baseline is null throughout (`facts`) or for a label `reasons` names, else `rate` (a
    rate form's, no interval) or the value and interval of `table` under the label's key in the
    cell metrics (`keys`, else the label itself)."""
    rows = []
    for part in PARTS:
        left_out = 0.0 if facts is None else facts["null_share"][part]
        absent = "" if part in known_parts(facts) else f"not available: null on every {part} row"
        for label in labels:
            why = absent or reasons.get(label, "")
            value, low, high = NAN, NAN, NAN
            if not why and rate is not None:
                value = float(rate)
            elif not why:
                value, low, high = table.loc[(part, keys.get(label, label))]
            rows.append(dict(zip(COMPARISON_COLUMNS, [scorer, part, label, value, low, high, why,
                                                      left_out], strict=True)))  # fmt: skip
    return rows
