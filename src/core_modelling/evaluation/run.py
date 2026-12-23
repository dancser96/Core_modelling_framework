"""`run_evaluation`: the Evaluation stage for one trained run, in the order of
docs/components/evaluation.md "How one run flows".

1. Resolve the config, check the column names it holds (`config.names`) and find the run
   (`find_run`: the latest of this data definition, or the one named; another data definition
   is refused before
   anything is read; newer runs passed over become a warning). Refuse, before any Spark work,
   what would fail only at the end: a leftover of an unfinished write beside `evaluation/` and
   a run folder that breaks the run folder's contract. The run folder is read once
   (`run_artifacts.open_run_folder`: the bundle with its hash checked, `run.json` with the run's
   objective, `training.json`, the per-run ledger, the run's own `analysis/` copy, each against
   the contract); a run whose model reads a declared baseline's column is refused; then the
   Training tables the report draws.
2. Build the evaluation rows with the bundle's features and the baselines' columns, add the
   baselines' score columns, score them where `spark.python_on` says (counting the encoder's
   nulls and unseen levels in the same call) and write the scores table beside `evaluation/`;
   every later step reads it back, so nothing is scored twice. The test part's rows with a null
   target are scored and kept for the drift reference only.
3. On the rows with a known target: the model's score cells (per split and pooled, and apart
   from them per stratum), its metric tables with intervals, each ranking baseline's metric
   rows on its own cells (a column baseline's and the model's beside it on the rows where the
   column is known), and the baselines comparison.
4. The drift reference from every scored test row and the `analysis/` copy, written with its
   sidecar (`_drift_reference.json`: its version and the model hash).
5. The explanation tables on seeded test samples: contributions, the feature table,
   permutation importance per redundancy cluster, partial dependence and ICE, and the effects
   beside EDA's lift. Training's tables the report draws are read from `training/`, never stored
   again.
6. Write `evaluation/` whole (its json, assembled by `records/meta.py`, tables, the report from
   `views/core.py` and `views/explain.py`, the model card from `records/card.py` with its one
   page, and the scores table).

It orchestrates only: every statistic is in the modules it calls. Nothing here is fitted or
chosen on test or validation (`CLAUDE.md` §4.4): the single feature comes from the per-run
ledger, the skill scores' base from train. A rerun replaces `evaluation/` and never touches
`training/`, `bundle/` or the per-run ledger.
"""

import json
import shutil
import time
from dataclasses import dataclass
from functools import partial

import numpy as np
import pandas as pd
from pyspark.sql import DataFrame, SparkSession

from core_modelling.artifacts import StageResult, check_siblings, lap, local_path, write_stage
from core_modelling.config import UseCaseConfig
from core_modelling.config.audit_log import (
    read_resolved_config,
    resolve_config,
    show_decisions,
)
from core_modelling.config.identities import short
from core_modelling.config.names import check_known_names
from core_modelling.config.schema import column_baselines
from core_modelling.dataset import Frames, build_frames
from core_modelling.environment import EnvironmentConfig, models_dir, spark_path
from core_modelling.evaluation.explanation.effects import (
    EFFECTS,
    effect_features,
    effect_table,
    key_features,
)
from core_modelling.evaluation.explanation.explain import (
    ALL_NULL,
    all_null_features,
    collect_explanation_sample,
    compute_contributions,
    contribution_shares,
    encoding_shares,
    explanation_cut,
    feature_table,
    partial_dependence,
    sampled_rows,
)
from core_modelling.evaluation.explanation.permutation import (
    PERMUTATION_COLUMNS,
    permutation_importance,
    permutation_unavailable,
)
from core_modelling.evaluation.metrics.baselines import (
    SAME_ROWS,
    add_baselines,
    baseline_loss,
    carried_columns,
    choose_single_feature,
    compare_baselines,
    describe_baseline_columns,
    has_nulls,
    known_parts,
    known_rows,
    ranking_baselines,
    resolve_baselines,
)
from core_modelling.evaluation.metrics.cells import (
    reference_score_counts,
    score_cells,
    score_edges,
    scorer_loss,
    target_edges,
)
from core_modelling.evaluation.metrics.scores import SCORES_FOLDER, score_parts, write_scores
from core_modelling.evaluation.metrics.tables import metric_rows, metric_tables
from core_modelling.evaluation.records.card import build_card
from core_modelling.evaluation.records.drift_reference import (
    DRIFT_REFERENCE_FILE,
    build_drift_reference,
    drift_reference_sidecar,
)
from core_modelling.evaluation.records.meta import Opened, build_result
from core_modelling.evaluation.views.report import render_views
from core_modelling.reporting.card import render_card_page
from core_modelling.run_artifacts import (
    REPORT_TABLES,
    RunFolder,
    open_run_folder,
    read_in_sample,
    read_training_tables,
    train_level,
)
from core_modelling.runs import earlier_decisions, find_run, scored_validations
from core_modelling.statistics.losses import metric_loss
from core_modelling.statistics.metrics import binned_concordance
from core_modelling.statistics.score_cells import pool_cells

# The drift reference's tables are stored beside the feature table, whose name `features`
# they would otherwise share
DRIFT_PREFIX = "drift_"
KNOWN_TARGET = "target IS NOT NULL"  # the rows every metric, slice and baseline reads; a string,
# since a module-level Column needs a live SparkContext


@dataclass
class Request:
    """What `run_evaluation` was called with: the config as given and the environment."""

    cfg: UseCaseConfig
    env: EnvironmentConfig


def run_evaluation(
    cfg: UseCaseConfig,
    env: EnvironmentConfig,
    spark: SparkSession,
    run: str | None = None,
) -> StageResult:
    """Evaluate one trained run: `run` names it (`r007`), else the latest trained
    run of the config's data definition. Writes `<use_case>/06_models/<run>/evaluation/` whole;
    returns the result, whose meta is `evaluation.json` and whose ledger is the run's per-run
    ledger, unchanged.

    The scores table is written by Spark beside `evaluation/` before the tables are computed and
    moved in with them; a failure before `write_stage` commits removes it and leaves the run as
    it was. The meta's `timings.seconds` holds each phase's seconds up to the card; the write's
    are printed.
    """
    request, seconds, clock = Request(cfg, env), {}, time.perf_counter()
    opened = _open_run(request, run)
    seconds["open"], clock = lap(clock)
    frames, staged, facts, counts = _score_rows(opened, request, spark)
    seconds["scoring"], clock = lap(clock)
    try:
        scores = spark.read.parquet(spark_path(staged))
        tables, in_sample = _scorer_tables(opened, scores, facts, frames.meta["eligible_rows"])
        seconds["tables"], clock = lap(clock)
        cut = explanation_cut(tables["slices"], tables["curves"], opened.resolved)
        explained, entry, decided = _explanation_tables(
            opened, frames.rows.where(KNOWN_TARGET), scores.where(KNOWN_TARGET), env, cut, counts
        )
        seconds["explanation"], clock = lap(clock)
        frames.log.append(entry)
        tables = _merge_tables(tables, explained)
        result = build_result(opened, frames, tables, decided, in_sample, env, seconds)
        seconds["views"], clock = lap(clock)
        card = build_card(opened.read, result.tables, result.meta, opened.resolved)
        seconds["card"], clock = lap(clock)
        result.meta["summary"]["seconds"] = round(sum(seconds.values()), 1)
        _write(result, request, opened, staged, card)
        print(f"  written in {lap(clock)[0]:.1f} seconds")
    except BaseException as error:
        _discard(staged, error)
        raise
    return result


def _open_run(request: Request, run: str | None) -> Opened:
    """Step 1: the config resolved and its column names checked, the run found (a run of
    another data definition refused first, naming both hashes; the newer runs passed over kept
    for a warning), a leftover beside `evaluation/` refused, the run folder read and checked
    once against its contract (`open_run_folder`), a model that reads a declared baseline's
    column refused (`_check_baselines_apart`), Training's tables the report draws read,
    the single feature chosen from the ledgers, the validation periods scored before listed
    (`scored_validations`), the train level taken (`train_level`), the baselines resolved
    (`resolve_baselines`), and the `decision` sections of Training's resolved config and of the
    runs' trained before (`earlier_decisions`) read, for a warning when one changed."""
    resolved = resolve_config(request.cfg, request.env)
    check_known_names(resolved, request.env)
    run_id, passed_over = find_run(request.env, resolved, run)
    folder = models_dir(request.env, resolved, run_id)
    evaluation = local_path(models_dir(request.env, resolved, run_id, "evaluation"))
    check_siblings(evaluation, "evaluation", {}, (SCORES_FOLDER,))
    read = open_run_folder(folder)
    _check_baselines_apart(resolved, run_id, read.bundle.features)
    trained = read_training_tables(read, REPORT_TABLES)
    settings = read.run["training_settings"]
    single = choose_single_feature(read.run_ledger, read.analysis["ledger"],
                                   settings["features.order"])  # fmt: skip
    choice = {"features": read.bundle.features, "single_feature": single}
    base = train_level(read)
    print(
        f"evaluating {run_id} of {resolved.use_case} on {resolved.entity}: "
        f"{len(read.bundle.features)} features, model {short(read.bundle.model_hash)}"
    )
    earlier = scored_validations(request.env, resolved)
    trained_under = read_resolved_config(local_path(read.folder) / "training/resolved_config.yml")
    return Opened(resolved, earlier, run_id, passed_over, read, trained,
                  settings["training"]["objective"], base, choice,
                  resolve_baselines(resolved, single, base),
                  trained_under.decision.model_dump(mode="json"),
                  earlier_decisions(request.env, resolved, run_id))  # fmt: skip


def _check_baselines_apart(resolved: UseCaseConfig, run_id: str, features: list[str]) -> None:
    """Refuse a run whose model reads the column of a declared baseline: it was trained before the
    baseline was declared, and a model is not compared with one of its own inputs."""
    shared = sorted(set(column_baselines(resolved).values()) & set(features))
    if shared:
        raise ValueError(
            f"the model of {run_id} was trained on {shared}, which `decision.baselines` now "
            "declares: a declared baseline is no feature, so the comparison would not be a fair "
            "one. Train again with this config"
        )


def _score_rows(
    opened: Opened, request: Request, spark: SparkSession
) -> tuple[Frames, str, dict[str, dict], pd.DataFrame]:
    """Step 2: the evaluation frames with the bundle's features and the baselines' columns, the
    column baselines' facts on the rows with a known target (before `add_baselines` replaces
    the columns), every row scored, the test part's null-target rows too, and written beside
    `evaluation/` (`write_scores`). Returns the frames, the staged scores' path, the facts and
    the encoder's counts per part on the rows with a known target (`score_parts`)."""
    resolved, choice, env = opened.resolved, opened.choice, request.env
    baselines = opened.baselines
    frames = build_frames(resolved, env, spark, "evaluation",
                          features=opened.read.bundle.features,
                          carry=carried_columns(baselines, choice["features"]))  # fmt: skip
    facts = describe_baseline_columns(frames.rows.where(KNOWN_TARGET), resolved)
    rows = add_baselines(frames.rows, resolved, baselines, choice)
    names = [baseline.score_column for baseline in ranking_baselines(baselines)]
    bundle_folder = models_dir(env, resolved, opened.run, "bundle")
    scored, counts = score_parts(env, spark, bundle_folder, opened.read.bundle, rows, resolved,
                                 names)  # fmt: skip
    staged = write_scores(scored, models_dir(env, resolved, opened.run, "evaluation"))
    return frames, staged, facts, counts


def _scorer_tables(
    opened: Opened,
    scores: DataFrame,
    facts: dict[str, dict],
    population: dict[str, int],
) -> tuple[dict[str, pd.DataFrame], float | None]:
    """Steps 3 and 4 on the scores table. On the rows with a known target: the model's cells
    (`split` from Spark, `all` pooled from them) and, apart, each stratum's, its
    `metric_tables` and `baselines` (the comparison with each baseline). On every scored test
    row, a null target included: the drift reference (`drift_*`), on the model's score edges.
    Returns the tables and train's in-sample concordance on test's cells
    (`_in_sample_concordance`)."""
    resolved = opened.resolved
    known = scores.where(KNOWN_TARGET)
    loss = scorer_loss(resolved, opened.objective)
    edges = score_edges(known, resolved, target_edges(known, resolved))
    split = score_cells(known, resolved, ["split"], edges, loss=loss)
    cells = {"all": pool_cells(split), "split": split}
    strata = {variable: score_cells(known, resolved, [variable], edges, loss=loss)
              for variable in resolved.strata.variables}  # fmt: skip
    tables = metric_tables(cells, strata, resolved, opened.base, population, loss=loss)
    metrics = {"model": tables["metrics"], **_baseline_metrics(opened, known, facts, edges)}
    tables["baselines"] = compare_baselines(metrics, resolved, opened.baselines, facts,
                                            opened.objective)  # fmt: skip
    counts = reference_score_counts(scores, resolved, edges)
    drift = build_drift_reference(opened.read.analysis, counts, opened.read.bundle.features)
    prefixed = {f"{DRIFT_PREFIX}{name}": table for name, table in drift.items()}
    return _merge_tables(tables, prefixed), _in_sample_concordance(opened.read, edges)


def _in_sample_concordance(read: RunFolder, edges: dict) -> float | None:
    """Train's concordance of its in-sample score on test's cells (`binned_concordance` on the
    score edges and target bins test's concordance reads), so the train-to-test gap compares
    like with like; None for a 0/1 target, whose cells hold the target itself and whose
    in-sample concordance Training reads on rows. A declared limit: in-sample scores above
    test's top edge tie in the last score bin, so the gap reads slightly small."""
    if edges["target"] is None:
        return None
    rows = read_in_sample(read)
    value = binned_concordance(rows["score_in_sample"].to_numpy(), rows["target"].to_numpy(),
                               edges["score"], edges["target"])  # fmt: skip
    return None if pd.isna(value) else float(value)


def _baseline_metrics(
    opened: Opened,
    scores: DataFrame,
    facts: dict[str, dict],
    edges: dict[str, np.ndarray | None],
) -> dict[str, pd.DataFrame]:
    """Each ranking baseline's `metric_rows` by form, from its own `all` cells (its own score
    edges, the model's target edges, the loss `baseline_loss` gives it): what
    `compare_baselines` reads. `scores` holds the rows with a known target only, `edges` the
    model's. A column baseline with nulls is scored on the rows where it is known
    (`known_rows`), and beside it the model on those same rows, on its own edges and loss
    (`SAME_ROWS`). A column null on every row has no table."""
    resolved = opened.resolved
    metrics: dict[str, pd.DataFrame] = {}
    for baseline in ranking_baselines(opened.baselines):
        form, column, own_facts = baseline.form, baseline.score_column, facts.get(baseline.form)
        nulls, parts = has_nulls(own_facts), known_parts(own_facts)
        if not parts:
            continue
        rows = known_rows(scores, column) if nulls else scores
        loss, _ = baseline_loss(baseline, resolved, own_facts, opened.objective)
        own = score_edges(rows, resolved, edges["target"], column)
        cells = score_cells(rows, resolved, [], own, loss=loss, column=column, parts=parts)
        metrics[form] = metric_rows({"all": cells}, resolved, opened.base, loss=loss, parts=parts)
        if nulls:
            loss = scorer_loss(resolved, opened.objective)
            cells = score_cells(rows, resolved, [], edges, loss=loss, parts=parts)
            metrics[SAME_ROWS.format(form=form)] = metric_rows(
                {"all": cells}, resolved, opened.base, loss=loss, parts=parts
            )
    return metrics


def _explanation_tables(
    opened: Opened,
    rows: DataFrame,
    scores: DataFrame,
    env: EnvironmentConfig,
    cut: dict,
    counts: pd.DataFrame,
) -> tuple[dict[str, pd.DataFrame], dict, dict]:
    """Step 5, on the rows and scores with a known target: the explanation and permutation
    samples collected at `cut` and their tables. `contributions` (the explanation sample in
    Training's `explanation_sample` shape, its waterfall rows included), then on its sampled
    rows only (`sampled_rows`) `features` (with the encoding shares from scoring's `counts`),
    `partial_dependence` (the effect features: EDA's key features the model uses and its
    largest by Training's contribution share, one null on every row left out) and `effects`
    (the mean contribution per EDA group of an effect feature beside
    EDA's lift, from the `analysis/` copy); `permutation_importance` on the permutation sample (per
    redundancy cluster of the `analysis/` ledger, at the decision's metric as a loss; empty with
    its columns when `permutation_unavailable` says why). Returns the tables, the collect's log
    entry, the choices made (`explanation_cut`, `key_features`, `effect_features`,
    `permutation_rows`) and the tables not computed, or not whole, with the reason, both as
    the meta holds them (`choices`, `unavailable`), decided before anything runs."""
    resolved, bundle, analysis = opened.resolved, opened.read.bundle, opened.read.analysis
    sample, permuted, entry = collect_explanation_sample(rows, scores, resolved, env, cut["score"])
    contributions = compute_contributions(bundle, sample, env.threads)
    counted = sampled_rows(contributions)
    effects = effect_features(opened.read.run_ledger, analysis["ledger"])
    nulls = all_null_features(counted, effects)
    unavailable = {"partial_dependence": f"{ALL_NULL}: {', '.join(nulls)}"} if nulls else {}
    importance, reason = _permutation_table(opened, permuted, counted, env.threads)
    if reason:
        unavailable["permutation_importance"] = reason
    kinds = analysis["ledger"].set_index("feature")["kind"]
    tables = {
        "contributions": contributions,
        "features": feature_table(counted, encoding_shares(counts), opened.read.run_ledger),
        "permutation_importance": importance,
        "partial_dependence": partial_dependence(bundle, counted,
                                                 [name for name in effects if name not in nulls],
                                                 env.threads),
        EFFECTS: effect_table(counted, analysis["bins"], analysis["levels"], analysis["edges"],
                              kinds, effects),
    }  # fmt: skip
    chosen = {"explanation_cut": cut, "key_features": key_features(analysis["ledger"]),
              "effect_features": effects, "permutation_rows": len(permuted)}  # fmt: skip
    return tables, entry, {"choices": chosen, "unavailable": unavailable}


def _permutation_table(
    opened: Opened, permuted: pd.DataFrame, counted: pd.DataFrame, threads: int | None
) -> tuple[pd.DataFrame, str | None]:
    """Permutation importance on the permutation sample and None, or, when
    `permutation_unavailable` gives a reason, the empty table with its columns and that
    reason. The units are the `analysis/` ledger's clusters; the loss is the decision's metric;
    the shares are the explanation sample's (`counted`); `threads` the environment file's."""
    resolved, bundle = opened.resolved, opened.read.bundle
    reason = permutation_unavailable(permuted, resolved, opened.objective)
    if reason:
        return pd.DataFrame(columns=PERMUTATION_COLUMNS), reason
    clusters = opened.read.analysis["ledger"][["feature", "cluster"]]
    table = permutation_importance(bundle, permuted, clusters,
                                   contribution_shares(counted, bundle.features),
                                   partial(metric_loss, resolved.decision.metric),
                                   resolved.training.seed, threads)  # fmt: skip
    return table, None


def _merge_tables(*parts: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """The tables of `parts` in one dict, in order; a name two parts hold fails loud, naming
    it, so no table silently replaces another (the drift reference's are prefixed for that)."""
    merged: dict[str, pd.DataFrame] = {}
    for part in parts:
        clashing = sorted(set(merged) & set(part))
        if clashing:
            raise ValueError(f"Evaluation's tables {clashing} are each written by two steps")
        merged.update(part)
    return merged


def _write(result: StageResult, request: Request, opened: Opened, staged: str, card: dict) -> None:
    """Step 6: `evaluation/` written whole in one `write_stage` (its tables; among the texts
    `report.html` from the views already built, the model card as `model_card.json` and
    `model_card_page.html`, and the drift reference's sidecar; the staged scores moved in as
    `scores/`; `evaluation.json` is the commit marker)."""
    resolved, folder = opened.resolved, models_dir(request.env, opened.resolved, opened.run,
                                                    "evaluation")  # fmt: skip
    decisions = show_decisions(request.cfg, request.env)
    sidecar = drift_reference_sidecar(opened.read.bundle.model_hash)
    texts = {"report.html": render_views(result.views, result.meta, resolved, result.log,
                                         decisions),
             "model_card.json": json.dumps(card, indent=2, allow_nan=False),
             "model_card_page.html": render_card_page(card),
             DRIFT_REFERENCE_FILE: json.dumps(sidecar, indent=2)}  # fmt: skip
    result.paths = write_stage(result, folder, "evaluation", texts=texts,
                               folders={SCORES_FOLDER: staged})  # fmt: skip
    print(f"evaluation of {opened.run} written: {folder}")


def _discard(staged: str, error: BaseException) -> None:
    """Remove the scores table an Evaluation that failed staged beside its folder; once moved
    into `evaluation/`, nothing is left to remove. When the removal fails too, `error` stays
    the one raised, with a note naming what is left."""
    path = local_path(staged)
    try:
        if path.exists():
            shutil.rmtree(path)
    except OSError as cleanup:
        error.add_note(f"the staged scores table {path} could not be removed ({cleanup}): "
                       "remove it before rerunning")  # fmt: skip
