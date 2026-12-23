"""The run folder's contract: what Training wrote into a run folder, as every later stage reads
it (training.md → "What Training writes").

Evaluation, `compare_runs` and `register` open a run folder
through `open_run_folder`, so reading one needs neither FLAML nor Training's code. It reads
`run.json`, the bundle, `training.json`, the per-run ledger and the `analysis/` copy once, before
any Spark work, and refuses a missing file, a piece of another format version and a bundle of
another run, naming the file and what to do. The versions are exact, so no key or column is
checked. The names both the writing and the reading side use are defined here once.
"""

import json
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from core_modelling.artifacts import local_path, read_json, read_parquet, read_stage_meta
from core_modelling.config.identities import short
from core_modelling.model.bundle import MANIFEST_FILE, Bundle, build_bundle, read_bundle_files
from core_modelling.runs import read_run_record

ANALYSIS_TABLES = ("cells", "edges", "bins", "levels")  # EDA's tables a run keeps its own copy of
ANALYSIS_FILE = "_analysis.json"  # the copy's version, and which versions and runs it is a copy of
# The `analysis/` copy's own format: its tables, their columns and the two reports.
# 2: the reports and `findings`
ANALYSIS_COPY_SCHEMA_VERSION = 2
# The stages' `report.html` the copy keeps, by stage, under names that name no run
ANALYSIS_REPORTS = {"eda": "eda_report.html", "feature_checks": "feature_checks_report.html"}
_GROUP_COLUMNS = ("feature", "group", "rows", "support", "estimate", "low", "high", "lift",
                  "insufficient")  # fmt: skip
# The copy's columns per table as of `ANALYSIS_COPY_SCHEMA_VERSION`, frozen: Training writes
# exactly these, so a later EDA or ledger column changes no copy; a change here bumps the version
ANALYSIS_COLUMNS = {
    "ledger": ("feature", "kind", "source", "lineage", "unsupported", "levels", "concordance",
               "concordance_se", "direction", "concordance_best_order", "non_monotone",
               "concordance_window", "missing_share", "missing_share_window", "null_concordance",
               "null_concordance_window", "zero_share", "zero_share_window", "dominant_share",
               "dominant_share_window", "rank", "key_feature", "represented_by", "flags", "notes",
               "lagged_concordance", "signal_kept", "constant_share", "concordance_range",
               "heterogeneity_p", "psi_window", "psi_latest", "new_level_share", "cluster",
               "explained_by_others"),
    "cells": ("feature", "period", "lagged", "fold", "bin", "bin_order", "is_null", "target_bin",
              "n", "sum_y", "sum_y2"),
    # Feature Checks' stored findings, every one the run trained under (`FINDING_COLUMNS`)
    "findings": ("feature", "step", "finding", "kind", "value", "threshold", "text", "detail"),
    "edges": ("feature", "position", "edge"),
    "bins": _GROUP_COLUMNS,
    "levels": _GROUP_COLUMNS,
}  # fmt: skip
# 2: `floor_cleared_by`. 3: the sidecar's key `analysis` (was `stage2`); no outcome `undone`.
# 4: the prune columns are means over the draws; the floor runs before the cluster rule.
# 5: the `unused` rule's columns. 6: the sidecar without `analysis` (`run.json` holds the run
# tokens)
LEDGER_RUN_SCHEMA_VERSION = 6
LEDGER_RUN_FILE = "ledger_run.parquet"
SIDECAR_FILE = "_ledger_run.json"  # starts with `_`, never `_metadata` (T21)
RULES = ("floor", "cluster", "prune", "unused")  # the selection rules, in the order they run
# Importance pruning's noise draws, and the hits a feature needs among them to pass. The draws
# share the feature and the target, so its hits are not independent: measured on simulated
# panels, a column unrelated to the target passes about one time in eighteen at 7 hits (48 of
# 839; 95 of 839, one in nine, at 5; `docs/guides/modelling_faq.md` → "Folds, the search and
# selection"), not the binomial rate. Here, not in
# `training/features/selection.py`, because the selection view
# reads them and importing them from there is a circular import.
PRUNE_DRAWS = 10
PRUNE_HITS = 7
OUTCOMES = ("passed", "dropped", "protected")
SECTIONS = ("model", "held", "excluded", "declared_not_in_model")  # the sign-off table's
OPPOSITE = {"increasing": "-", "decreasing": "+"}  # EDA's direction that contradicts a constraint
LIST_COLUMNS = ("represents", "notes", "kept_flags", "open_flags")  # the sign-off's list columns
# The explanation sample: this many rows, or every row (Training's seeded train rows, Evaluation's
# first test rows in hash order)
EXPLANATION_ROWS = 5000
CONTRIBUTION_SUFFIX = "__contribution"  # a feature's contribution column in the sample
# The contributions' base value: a row's contributions and it sum to its margin
BASE_COLUMN = "base_value"
# Training's tables the model results report draws, beside Evaluation's own
REPORT_TABLES = ("signoff", "trials", "explanation_sample", "drop_refit")
# Training's `drop_refit` table (`training/fitting/drop_refit.py`): one row per refitted
# redundancy cluster of the ledger among the final features; `members` is a list column,
# `cluster` the ledger's cluster number, null for a feature alone
DROP_REFIT_COLUMNS = ["cluster", "members", "contribution_share", "loss", "loss_change",
                      "loss_change_sd", "folds"]  # fmt: skip
# The keys of `training.json`'s `metrics` the card shows
TRAIN_METRIC_KEYS = ("metric", "out_of_fold", "out_of_fold_concordance", "in_sample_concordance")
SIGNOFF_COLUMNS = [
    "section", "feature", "contribution_share", "cumulative_share", "direction_model",
    "direction_eda", "direction_agrees", "monotone", "wrong_sign", "represents", "source",
    "notes", "kept_flags", "open_flags", "exclude_entry", "exclude_reason", "dropped_by",
]  # fmt: skip
# Training's `calibration` table: one row per method the task fits, one schema for both tasks,
# null where a column does not apply; `parameters` is JSON text, so the table writes to parquet.
CALIBRATION_COLUMNS = {
    "method": "object",
    "chosen": "bool",
    "parameters": "object",
    "oof_loss": "float64",  # the task's calibration loss (binary: the log loss), else null
    "true_rate": "float64",
    "sampled_rate": "float64",
    "offset": "float64",
    "factor": "float64",
    "factor_low": "float64",
    "factor_high": "float64",
    "half_total_rows": "Int64",
}
# Training's tables a later stage reads
TRAINING_TABLES = ("signoff", "calibration", "selection", "trials", "explanation_sample", "oof",
                   "drop_refit")  # fmt: skip


@dataclass
class RunFolder:
    """A run folder as `open_run_folder` read and checked it, each piece once: the folder, its
    `run.json`, the bundle (its model hash recomputed over its files), its manifest,
    `training.json`, the per-run ledger and the `analysis/` copy (`read_analysis_copy`)."""

    folder: str
    run: dict
    bundle: Bundle
    manifest: dict
    training: dict
    run_ledger: pd.DataFrame
    analysis: dict[str, pd.DataFrame]


def open_run_folder(run_folder: str) -> RunFolder:
    """Read a run folder once, before any Spark work: `run.json`, the bundle (its model hash
    recomputed), `training.json`, the per-run ledger and the `analysis/` copy, each refused at
    another format version; Training's `resolved_config.yml` (which `compare_runs` reads) and
    `TRAINING_TABLES` must be there. A bundle other than the one `training.json` records (its
    short `model_hash`; the bundle names no run) is refused: its scores would be another run's."""
    root = local_path(run_folder)
    run = read_run_record(root)
    files = read_bundle_files(str(root / "bundle"))
    bundle = build_bundle(files, str(root / "bundle"))
    manifest = json.loads(files[MANIFEST_FILE])
    training = read_stage_meta(str(root / "training"), "training")
    tables = [f"tables/{name}.parquet" for name in TRAINING_TABLES]
    _check_files(root / "training", ["resolved_config.yml", *tables])
    if training["summary"]["model_hash"] != short(bundle.model_hash):
        raise ValueError(
            f"training.json records the model {training['summary']['model_hash']}, the bundle "
            f"holds {short(bundle.model_hash)}: the bundle belongs to another run; one folder, "
            "one run: train again"
        )
    return RunFolder(run_folder, run, bundle, manifest, training, read_run_ledger(run_folder),
                     read_analysis_copy(run_folder))  # fmt: skip


def _check_files(folder: Path, names: list[str]) -> None:
    """Refuse a folder of a run without one of the files `names`, naming those it lacks."""
    missing = [name for name in names if not (folder / name).is_file()]
    if missing:
        raise FileNotFoundError(
            f"{folder} holds no {missing}: the run was written by another framework version or "
            "did not finish; train the run again"
        )


def read_training_tables(read: RunFolder, names: Iterable[str]) -> dict[str, pd.DataFrame]:
    """Training's tables of `names`, by name, from a run folder `open_run_folder` checked."""
    folder = local_path(read.folder) / "training" / "tables"
    return {name: read_parquet(folder / f"{name}.parquet") for name in names}


def read_analysis_copy(run_folder: str) -> dict[str, pd.DataFrame]:
    """The run's own copy of EDA's and Feature Checks' output (`<run_folder>/analysis/`,
    `save_analysis`'s) by table name: `ledger`, `findings` and `ANALYSIS_TABLES`. `ANALYSIS_FILE`
    is read first: a copy of another `analysis_copy_schema_version`, or of none (written before
    the copy had its own version), is refused, and so is a copy without one of its tables or of
    the two `ANALYSIS_REPORTS` (which `register` copies, by path, unread here). The EDA and
    ledger versions the copy records are provenance, never checked. The only reader of
    `analysis/`'s tables."""
    folder = local_path(run_folder) / "analysis"
    stamp_file = folder / ANALYSIS_FILE
    if not stamp_file.is_file():
        raise FileNotFoundError(
            f"{folder} holds no {ANALYSIS_FILE}: the run's copy of EDA and Feature Checks is "
            "missing or unfinished; train the run again"
        )
    version = read_json(stamp_file, "train the run again").get("analysis_copy_schema_version")
    if version != ANALYSIS_COPY_SCHEMA_VERSION:
        raise ValueError(
            f"{stamp_file} has analysis_copy_schema_version {version}, this framework reads "
            f"{ANALYSIS_COPY_SCHEMA_VERSION}: read the run with the framework version that trained "
            "it, or train the run again"
        )
    tables = [f"{name}.parquet" for name in ANALYSIS_COLUMNS]
    _check_files(folder, [*tables, *ANALYSIS_REPORTS.values()])
    return {name: read_parquet(folder / f"{name}.parquet") for name in ANALYSIS_COLUMNS}


def read_run_ledger(run_folder: str) -> pd.DataFrame:
    """The saved per-run ledger; a missing one and another `ledger_run_schema_version` are refused
    before the parquet is read."""
    target = local_path(run_folder)
    if not (target / SIDECAR_FILE).is_file():
        raise FileNotFoundError(
            f"no per-run ledger at {run_folder}: the run crashed before writing it, or this is no "
            "run folder"
        )
    sidecar = read_json(target / SIDECAR_FILE, "train the run again")
    version = sidecar.get("ledger_run_schema_version")
    if version != LEDGER_RUN_SCHEMA_VERSION:
        raise ValueError(
            f"the per-run ledger at {run_folder} has ledger_run_schema_version {version} (written "
            f"by framework {sidecar.get('framework_version')}); this version reads "
            f"{LEDGER_RUN_SCHEMA_VERSION}: read the run with the framework version that wrote it "
            "(the use case's pin), or train a new run"
        )
    return read_parquet(target / LEDGER_RUN_FILE)


def train_level(read: RunFolder) -> float:
    """The unsampled train split's rate (regression: its mean), the `base` the skill scores and
    the `population_base_rate` read (D-098), from a run folder `open_run_folder` checked:
    `training.json`'s `sampling.true_rate` when Training sampled, else the target mean of
    `oof.parquet`, which then holds every train row and is read for that one column."""
    sampling = read.training["sampling"]
    if sampling["method"] is not None:
        return float(sampling["true_rate"])
    path = local_path(read.folder) / "training" / "tables" / "oof.parquet"
    return float(pd.read_parquet(path, columns=["target"])["target"].mean())


def sample_contributions(sample: pd.DataFrame, features: list[str]) -> pd.DataFrame:
    """The explanation sample's contributions under the features' own names, one column per
    feature: the shape the explanation charts take beside `sample[features]`, the raw values."""
    columns = [f"{name}{CONTRIBUTION_SUFFIX}" for name in features]
    return sample[columns].set_axis(features, axis=1)


def read_in_sample(read: RunFolder) -> pd.DataFrame:
    """Training's train rows with their `target` and in-sample score (`score_in_sample`: the
    final model's on the rows it was fitted on, on the score's scale), from `oof.parquet`, read
    for those two columns, from a run folder `open_run_folder` checked."""
    path = local_path(read.folder) / "training" / "tables" / "oof.parquet"
    return pd.read_parquet(path, columns=["target", "score_in_sample"])
