"""Every stored format's version and keys or columns, pinned in one literal table: a release that
moves one makes what an earlier version wrote unreadable, so the table changes in the same change,
by a decision (`CLAUDE.md` §2). Nothing here needs Spark. What only a Spark run writes is pinned
where the package declares it: the `analysis/` copy's tables by their frozen columns,
`evaluation.json` by what the card reads, and the model input's sidecar by its join definition.
EDA's are written out here: only their version is read from the package. So is the version of
`WRITTEN_BY_TRAINING`, whose keys and columns `test_run_contract.py` checks on a written run.
"""

import json
from datetime import UTC, date, datetime
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest
from conftest import DEV_CONFIGS, write_environment_file
from test_bundle import written_bundle

from core_modelling import artifacts, ledger, run_artifacts, runs, transport
from core_modelling.config import audit_log as log
from core_modelling.config import load_config
from core_modelling.config.migrations import CURRENT_SCHEMA_VERSION
from core_modelling.config.replay import By, Entry, SignedFeature
from core_modelling.dataset import model_input
from core_modelling.dataset.panel import join_definition
from core_modelling.environment import feature_dir, load_environment
from core_modelling.evaluation.metrics import baselines, slices, tables
from core_modelling.evaluation.records import card, drift_reference
from core_modelling.feature_checks import findings, steps
from core_modelling.feature_checks.run import _stage_meta
from core_modelling.inference import batch
from core_modelling.inference.run import _batch_record
from core_modelling.lifecycle import record, versions
from core_modelling.model import bundle, encoder
from core_modelling.reporting.card import CARD_SCHEMA_VERSION, CARD_SECTIONS
from core_modelling.training.records import ledger_run

# Each format: its version and its keys or columns, in the order written.
STORED_FORMATS: dict[str, tuple[int, str]] = {
    "eda.json": (6, "compared_periods snapshot_period over_ceiling clients headline"),
    "eda/ranking": (6, "feature raw_sign_window concordance_best_order_window unavailable"),
    "eda/concordance_per_period": (6, "feature period rows support concordance se unavailable"),
    "feature_checks/findings": (5, "feature step finding kind value threshold text detail"),
    "feature_checks/unavailable": (5, "feature finding reason"),
    "feature_checks/clusters": (5,
        "cluster feature kind concordance association_with_best explained_by_others unavailable"),
    "ledger.parquet": (3,
        "feature kind source lineage unsupported levels concordance concordance_se direction "
        "concordance_best_order non_monotone concordance_window missing_share "
        "missing_share_window null_concordance null_concordance_window zero_share "
        "zero_share_window dominant_share dominant_share_window rank key_feature represented_by "
        "flags notes lagged_concordance signal_kept constant_share concordance_range "
        "heterogeneity_p psi_window psi_latest new_level_share cluster explained_by_others"),
    "run.json": (2,
        "run_schema_version run_id use_case entity started_at started_by config_hash "
        "data_definition_hash resolved_input_hash replayed_to hash_version "
        "training_settings_digest training_settings analysis sources_digest framework_version"),
    "analysis/ledger": (2,
        "feature kind source lineage unsupported levels concordance concordance_se direction "
        "concordance_best_order non_monotone concordance_window missing_share "
        "missing_share_window null_concordance null_concordance_window zero_share "
        "zero_share_window dominant_share dominant_share_window rank key_feature represented_by "
        "flags notes lagged_concordance signal_kept constant_share concordance_range "
        "heterogeneity_p psi_window psi_latest new_level_share cluster explained_by_others"),
    "analysis/cells": (2,
        "feature period lagged fold bin bin_order is_null target_bin n sum_y sum_y2"),
    "analysis/findings": (2, "feature step finding kind value threshold text detail"),
    "analysis/edges": (2, "feature position edge"),
    "analysis/bins": (2, "feature group rows support estimate low high lift insufficient"),
    "analysis/levels": (2, "feature group rows support estimate low high lift insufficient"),
    "training.json": (6,
        "run_id resolved_input_hash summary/model_hash warnings search final_features folds "
        "reproducible_to best/family settings/training/path sampling/method timings/seconds "
        "metrics/metric metrics/out_of_fold metrics/out_of_fold_concordance "
        "metrics/in_sample_concordance"),
    "training.json search": (6, "family trials seconds"),
    "training/signoff": (6,
        "section feature contribution_share cumulative_share direction_model direction_eda "
        "direction_agrees monotone wrong_sign represents source notes kept_flags open_flags "
        "exclude_entry exclude_reason dropped_by"),
    "training/calibration": (6,
        "method chosen parameters oof_loss true_rate sampled_rate offset factor factor_low "
        "factor_high half_total_rows"),
    "training/selection": (6, "feature rule outcome hits client_hits"),
    "training/trials": (6, "family trial fold_loss seconds"),
    "training/explanation_sample": (6, "unit_id period base_value"),
    "training/oof": (6, "target score_in_sample"),
    "training/drop_refit": (6,
        "cluster members contribution_share loss loss_change loss_change_sd folds"),
    "ledger_run.parquet": (6,
        "feature selected dropped_by cluster_value cluster_threshold cluster_outcome floor_value "
        "floor_threshold floor_outcome floor_cleared_by prune_value prune_threshold "
        "prune_outcome unused_value unused_threshold unused_outcome represents protected "
        "in_model splits gain_share contribution_share contribution_rank direction_model "
        "direction_agrees levels_kept null_share infinite_share other_share monotone "
        "monotone_agrees train_concordance train_sign"),
    "evaluation.json": (5,
        "run_id model_hash config_hash validation_period eligible_rows choices "
        "earlier_validations warnings training_warnings"),
    "evaluation/metrics": (5,
        "metric part period stratum level value low high rows events insufficient"),
    "evaluation/strata": (5,
        "part stratum level rows events insufficient slice list_rows population_share list_share "
        "capture unavailable"),
    "evaluation/baselines": (5, "scorer part metric value low high unavailable share_left_out"),
    "evaluation/slices": (5,
        "part period slice configured rows target part_rows part_target capture capture_low "
        "capture_high rate rate_low rate_high lift lift_low lift_high unavailable no_interval"),
    "drift_features": (3, "feature kind period bin_order bin rows share"),
    "drift_scores": (3, "period group score_min score_max rows share"),
    "model_card.json sections": (4,
        "details intended_use data features training performance considerations sign_off "
        "lifecycle"),
    "model_card.json metrics": (4,
        "metric part period stratum level value low high rows events insufficient"),
    "model_card.json slices": (4,
        "part slice rows target capture capture_low capture_high rate rate_low rate_high lift "
        "lift_low lift_high unavailable"),
    "model_card.json train_folds": (4,
        "dealing fold rows clients converting_clients positive_rows target_min target_max"),
    "model_card.json families_searched": (4,
        "family trials seconds seconds_per_trial seconds_longest best_fold_metric best_trial "
        "share_seconds"),
    "model_card.json calibration_methods": (4,
        "method chosen parameters oof_loss true_rate sampled_rate offset factor factor_low "
        "factor_high half_total_rows"),
    "registration.json": (1,
        "registration_schema_version event event_id use_case entity domain product activity "
        "model_version note registered_at registered_by framework_version task model_hash "
        "recipe_hash feature_signature config_hash data_definition_hash resolved_input_hash "
        "sources_digest hash_version observation_window validation_period trained_at log_entries "
        "later_decisions metrics scoring_reference findings_schema_version files"),
    "registration.json scoring_reference": (1,
        "sources matched_share eligible_rows target_mean features"),
    "registration.json scoring_reference feature": (1, "null_share unseen_share"),
    "registration.json metrics": (1, "part period metric value"),
    "scores": (1,
        "product activity score source date_refreshed use_case model_version model_hash margin "
        "framework_version schema_version"),
    "scores partitions": (1, "period scoring_batch_id"),
    "log entry": (1,
        "seq time by stage op features path from to to_seq findings reason evidence "
        "data_definition_hash hash_version log_schema_version run_id feature_signature "
        "signed_features model_version model_hash"),
    "log entry by": (1, "kind id"),
    "log entry signed_features": (1, "name kind levels monotone"),
    "decisions.json": (1, "log_export_schema_version entries"),
    "definition.json": (1,
        "definition_schema_version data_definition_hash hash_version config_schema_version "
        "framework_version use_case entity hashed_fields"),
    "compared_periods.json": (1, "compared_periods_schema_version periods"),
    "resolved_config.yml housekeeping": (1,
        "framework_version resolved_at config_hash data_definition_hash resolved_input_hash "
        "replayed_to hash_version environment"),
    "_model_input.json join": (5, "sources keys period"),
    "_ledger.json": (3,
        "ledger_schema_version framework_version written_at data_definition_hash runs"),
    "feature_checks.json": (5,
        "schema_version stage framework_version written_at tables entity config_hash "
        "data_definition_hash resolved_input_hash hash_version replayed_to settings_digest "
        "settings sources_digest sources run_token snapshot_period compared_periods steps_run "
        "steps_skipped findings held eda_headline"),
    "_ledger_run.json": (6,
        "ledger_run_schema_version framework_version written_at run_id data_definition_hash"),
    "_drift_reference.json": (3,
        "drift_reference_schema_version model_hash framework_version written_at"),
    "bundle.json": (2,
        "bundle_schema_version calibration encoder family features library_version model_file "
        "recipe task"),
    "bundle.json calibration": (2, "link method offset parameters"),
    "bundle.json recipe": (2,
        "calibration data_definition_hash monotone parameters sampling split"),
    "bundle.json encoder": (2, "features min_level_client_count schema_version unordered"),
    "bundle.json encoder feature": (2, "kind levels name pooled raw_type"),
    "manifest.json": (2,
        "manifest_schema_version files model_hash recipe_hash feature_signature hash_version "
        "data_definition_hash config_hash resolved_input_hash framework_version written_at"),
    "_batch.json": (1,
        "batch_schema_version scores_schema_version scoring_batch_id started_at scored_by "
        "framework_version spark_version python_on model_library entity period from_batch "
        "use_case domain product activity task model_version version_chosen model_hash "
        "recipe_hash feature_signature config_hash data_definition_hash resolved_input_hash "
        "hash_version registered_with period_position sources matched_share eligibility "
        "id_column warnings"),
}  # fmt: skip

# Training's formats whose keys or columns are no constant of the package
WRITTEN_BY_TRAINING = (
    "training.json",
    "training.json search",
    "training/selection",
    "training/trials",
    "training/explanation_sample",
    "training/oof",
)


def _declared_formats() -> dict[str, tuple[int, list[str]]]:
    """The formats whose keys or columns are a constant of the package, and
    `WRITTEN_BY_TRAINING`'s versions."""
    stage = artifacts.STAGE_SCHEMA_VERSIONS
    copy = run_artifacts.ANALYSIS_COLUMNS
    training = {"signoff": run_artifacts.SIGNOFF_COLUMNS,
                "calibration": run_artifacts.CALIBRATION_COLUMNS,
                "drop_refit": run_artifacts.DROP_REFIT_COLUMNS}  # fmt: skip
    card_parts = {
        "sections": CARD_SECTIONS, "metrics": card.CARD_METRIC_COLUMNS,
        "slices": card.CARD_SLICE_COLUMNS, "train_folds": card.CARD_FOLD_KEYS,
        "families_searched": card.CARD_SEARCH_KEYS,
        "calibration_methods": card.CARD_CALIBRATION_COLUMNS,
    }  # fmt: skip
    evaluation = {"metrics": tables.METRIC_COLUMNS, "strata": tables.STRATA_COLUMNS,
                  "baselines": baselines.COMPARISON_COLUMNS,
                  "slices": slices.SLICE_COLUMNS}  # fmt: skip
    checks = {"findings": findings.FINDING_COLUMNS, "unavailable": findings.UNAVAILABLE_COLUMNS,
              "clusters": steps.CLUSTER_COLUMNS}  # fmt: skip
    drift = drift_reference.DRIFT_REFERENCE_SCHEMA_VERSION
    return {
        "eda.json": (
            stage["eda"],
            ["compared_periods", "snapshot_period", "over_ceiling", "clients", "headline"],
        ),
        "eda/ranking": (
            stage["eda"],
            ["feature", "raw_sign_window", "concordance_best_order_window", "unavailable"],
        ),
        "eda/concordance_per_period": (
            stage["eda"],
            ["feature", "period", "rows", "support", "concordance", "se", "unavailable"],
        ),
        **{f"feature_checks/{k}": (stage["feature_checks"], v) for k, v in checks.items()},
        "ledger.parquet": (ledger.LEDGER_SCHEMA_VERSION,
                           [c for part in ledger.COLUMNS_BY_STAGE.values() for c in part]),
        "run.json": (runs.RUN_SCHEMA_VERSION, runs.RUN_KEYS),
        **{f"analysis/{k}": (run_artifacts.ANALYSIS_COPY_SCHEMA_VERSION, v)
           for k, v in copy.items()},
        **{k: (stage["training"], STORED_FORMATS[k][1].split()) for k in WRITTEN_BY_TRAINING},
        **{f"training/{k}": (stage["training"], v) for k, v in training.items()},
        "ledger_run.parquet": (run_artifacts.LEDGER_RUN_SCHEMA_VERSION,
                               ledger_run.LEDGER_RUN_COLUMNS),
        "evaluation.json": (stage["evaluation"], card.EVALUATION_KEYS),
        **{f"evaluation/{k}": (stage["evaluation"], v) for k, v in evaluation.items()},
        "drift_features": (drift, drift_reference.FEATURE_COLUMNS),
        "drift_scores": (drift, drift_reference.SCORE_COLUMNS),
        **{f"model_card.json {k}": (CARD_SCHEMA_VERSION, v) for k, v in card_parts.items()},
        "registration.json": (versions.REGISTRATION_SCHEMA_VERSION, versions.RECORD_KEYS),
        "registration.json metrics": (versions.REGISTRATION_SCHEMA_VERSION, record.METRIC_KEYS),
        "registration.json scoring_reference feature": (versions.REGISTRATION_SCHEMA_VERSION,
                                                        record.TEST_SHARES),
        "scores": (batch.SCORES_SCHEMA_VERSION, batch.COLUMNS_AFTER_ID),
        "scores partitions": (batch.SCORES_SCHEMA_VERSION, batch.PARTITION_COLUMNS),
    }  # fmt: skip


def _log_and_stage_formats(root: Path) -> dict[str, tuple[int, list[str]]]:
    """The audit log's files, the resolved config's housekeeping, the ledgers' sidecars and
    `feature_checks.json`, each as its writer builds it for an example config."""
    cfg = load_config(DEV_CONFIGS[0])
    env = load_environment(str(write_environment_file(str(root), root)))
    folder = Path(feature_dir(env, cfg))
    folder.mkdir(parents=True)
    log.record_compared_periods(cfg, env, ["2025-10"])
    resolved = log.resolve_entries(cfg, env, [], {})
    eda_meta = {"snapshot_period": "", "compared_periods": {}, "headline": {}}
    held = pd.DataFrame({"feature": []})
    checks = _stage_meta(resolved, env, eda_meta, [], {}, held)
    entry = [field.alias or name for name, field in Entry.model_fields.items()]
    hashes = {"data_definition_hash": ""}
    return {
        "log entry": (log.LOG_SCHEMA_VERSION, entry),
        "log entry by": (log.LOG_SCHEMA_VERSION, list(By.model_fields)),
        "log entry signed_features": (log.LOG_SCHEMA_VERSION, list(SignedFeature.model_fields)),
        "decisions.json": (log.LOG_EXPORT_SCHEMA_VERSION, list(json.loads(log.export_log([])))),
        "definition.json": (log.DEFINITION_SCHEMA_VERSION, list(log._definition(cfg))),
        "compared_periods.json": (log.COMPARED_SCHEMA_VERSION,
                                  list(json.loads((folder / log.COMPARED).read_text()))),
        "resolved_config.yml housekeeping": (CURRENT_SCHEMA_VERSION, list(resolved.housekeeping)),
        "_model_input.json join": (model_input.MODEL_INPUT_SCHEMA_VERSION,
                                   list(join_definition(cfg))),
        "_ledger.json": (ledger.LEDGER_SCHEMA_VERSION,
                         list(ledger._sidecar(pd.DataFrame(), {**hashes, "runs": {}}))),
        "feature_checks.json": (artifacts.STAGE_SCHEMA_VERSIONS["feature_checks"],
                                [*artifacts.STAMP_KEYS, *checks]),
        "_ledger_run.json": (run_artifacts.LEDGER_RUN_SCHEMA_VERSION,
                             list(ledger_run._sidecar({"run_id": "r001", **hashes}))),
        "_drift_reference.json": (drift_reference.DRIFT_REFERENCE_SCHEMA_VERSION,
                                  list(drift_reference.drift_reference_sidecar(""))),
    }  # fmt: skip


def _bundle_formats(root: Path) -> dict[str, tuple[int, list[str]]]:
    """The bundle's two json files and the parts of `bundle.json`, from a bundle written."""
    folder, _, _ = written_bundle(root)
    content = json.loads((folder / bundle.BUNDLE_FILE).read_text())
    manifest = json.loads((folder / bundle.MANIFEST_FILE).read_text())
    version = bundle.BUNDLE_SCHEMA_VERSION
    return {
        "bundle.json": (version, sorted(content)),
        "bundle.json calibration": (version, sorted(content["calibration"])),
        "bundle.json recipe": (version, sorted(content["recipe"])),
        "bundle.json encoder": (encoder.ENCODER_SCHEMA_VERSION, sorted(content["encoder"])),
        "bundle.json encoder feature": (
            encoder.ENCODER_SCHEMA_VERSION,
            sorted({key for feature in content["encoder"]["features"] for key in feature}),
        ),
        "manifest.json": (bundle.MANIFEST_SCHEMA_VERSION, list(manifest)),
    }


def _scoring_reference_format(monkeypatch: pytest.MonkeyPatch) -> dict[str, tuple[int, list[str]]]:
    """The record's `scoring_reference`, from stand-ins for the run folder: without Training's
    log, so its matched shares are left empty."""
    monkeypatch.setattr(record, "_training_log", lambda path: [])
    monkeypatch.setattr(record, "_matched_shares", lambda *args: {})
    read = SimpleNamespace(folder="run", training={"sources": {}},
                           bundle=SimpleNamespace(features=[]))  # fmt: skip
    evaluation = {"validation_period": "", "eligible_rows": {}, "train_level": 0.0}
    features = pd.DataFrame(columns=["feature", *record.TEST_SHARES.values()])
    gated = SimpleNamespace(read=read, evaluation=evaluation, features=features,
                            trained=load_config(DEV_CONFIGS[0]))  # fmt: skip
    keys = list(record._scoring_reference(gated))
    return {"registration.json scoring_reference": (versions.REGISTRATION_SCHEMA_VERSION, keys)}


def _batch_formats(monkeypatch: pytest.MonkeyPatch) -> dict[str, tuple[int, list[str]]]:
    """`_batch.json` as it stands when the period's rows are read, from stand-ins for the session
    and the version; the call adds its counts and comparisons once Spark has scored."""
    monkeypatch.setattr(transport, "current_user", lambda spark: "someone")
    registered = dict.fromkeys(versions.RECORD_KEYS, "") | {
        "observation_window": {"first": "2025-01", "last": "2025-08"},
        "validation_period": "2025-11", "scoring_reference": {"sources": {}},
    }  # fmt: skip
    version = SimpleNamespace(version="v001", record=registered,
                              bundle=SimpleNamespace(content={"library_version": {}}))  # fmt: skip
    env = SimpleNamespace(entity="", spark=SimpleNamespace(python_on=""),
                          scores=SimpleNamespace(id_column=""))  # fmt: skip
    call = SimpleNamespace(started=datetime(2025, 12, 1, tzinfo=UTC), period=date(2025, 12, 1),
                           from_batch=None)  # fmt: skip
    chosen = SimpleNamespace(batch_id="", how="latest")
    read = {"sources": {}, "matched_share": {}, "eligibility": []}
    written = _batch_record(env, SimpleNamespace(version=""), chosen, call, version, read)
    return {"_batch.json": (batch.BATCH_SCHEMA_VERSION, list(written))}


def test_every_stored_format_is_as_pinned(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A key, a column or a version moved without this table. Put it back, or, when `CLAUDE.md`
    §2 (D-007 (c)) allows the change, bump the version it asks for and edit the table."""
    found = {**_declared_formats(), **_log_and_stage_formats(tmp_path),
             **_bundle_formats(tmp_path), **_batch_formats(monkeypatch),
             **_scoring_reference_format(monkeypatch)}  # fmt: skip
    assert set(found) == set(STORED_FORMATS)
    moved = {}
    for name, (version, keys) in found.items():
        pinned_version, pinned = STORED_FORMATS[name][0], STORED_FORMATS[name][1].split()
        if (version, list(keys)) != (pinned_version, pinned):
            moved[name] = {"version": (pinned_version, version),
                           "gone": sorted(set(pinned) - set(keys)),
                           "new": sorted(set(keys) - set(pinned))}  # fmt: skip
    assert not moved, (
        f"stored formats moved (both lists empty: the order or the version): {moved}. Put it back, "
        "or, if CLAUDE.md §2 / D-007 (c) allows it, bump the version and edit STORED_FORMATS"
    )
