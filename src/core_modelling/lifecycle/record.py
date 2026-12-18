"""A registered version's record, `registration.json` (`docs/components/lifecycle.md` →
`registration.json`), built by `register` from what the run folder and the audit log store:
`register` reads no data, so every value is one a stage wrote. The identities are the manifest's
and `run.json`'s under their own names, the window and task Training's resolved config's, the
headline metrics the card's pooled rows, and the scoring reference what a scoring call compares
against: the sources as trained, each joined feature source's matched share and the eligible
rows per period of the window, the train split's mean target and each final feature's null and
unseen shares on the test split.
"""

import json
from dataclasses import dataclass

import pandas as pd

from core_modelling import __version__
from core_modelling.artifacts import local_path
from core_modelling.config.audit_log import find_evaluation_entry
from core_modelling.config.replay import Entry
from core_modelling.config.schema import UseCaseConfig
from core_modelling.evaluation.metrics.tables import metric_key
from core_modelling.lifecycle.versions import REGISTRATION_SCHEMA_VERSION, window_labels
from core_modelling.periods import period_labels, period_spec
from core_modelling.run_artifacts import RunFolder
from core_modelling.sources import feature_source_names
from core_modelling.statistics.score_cells import POOLED

EVENT = "registered"  # the record's event and the card's lifecycle state
LABELS = ("product", "activity")  # the config's labels, taken as they stand at registration
EVENT_KEYS = ("model_version", "note", "registered_at", "registered_by")  # the record's from event
# The manifest's identities the record holds under the same names.
MANIFEST_IDENTITIES = ("recipe_hash", "feature_signature", "config_hash", "data_definition_hash",
                       "resolved_input_hash")  # fmt: skip
METRIC_KEYS = ("part", "period", "metric", "value")
# The record's share of a final feature → its column in Evaluation's features table.
TEST_SHARES = {"null_share": "null_share_test", "unseen_share": "unseen_share_test"}
JOINED = "joined"  # the join role of a feature source after the spine
SPINE = "spine"  # the join role of the spine, whose entry holds its rows per period


@dataclass(frozen=True)
class Gated:
    """What `register`'s gate read and checked, each once: the run folder, Evaluation's json,
    card and features table (`tables/features.parquet`), Training's resolved config and the
    sign-off entry covering the run's features."""

    read: RunFolder
    evaluation: dict
    card: dict
    features: pd.DataFrame
    trained: UseCaseConfig
    signing: Entry


def build_record(
    gated: Gated,
    key: dict,
    cfg: UseCaseConfig,
    event: dict,
    entries: list[Entry],
    later: list[dict],
) -> dict:
    """`registration.json` but its `files`, in `RECORD_KEYS` order: the model `key`, the labels
    of `cfg` as they stand now, the `event`'s keys, the identities under the names the manifest
    and `run.json` use, the window and task of Training's resolved config, the run's own
    entries among `entries` (the audit log), the decisions made after training (`later`), the
    headline metrics and the scoring reference."""
    read, trained = gated.read, gated.trained
    manifest = read.manifest
    return {
        "registration_schema_version": REGISTRATION_SCHEMA_VERSION,
        "event": EVENT,
        "event_id": event["event_id"],
        **key,
        **{label: getattr(cfg, label) for label in LABELS},
        **{name: event[name] for name in EVENT_KEYS},
        "framework_version": __version__,
        "task": trained.task,
        "model_hash": read.bundle.model_hash,
        **{name: manifest[name] for name in MANIFEST_IDENTITIES},
        "sources_digest": read.run["sources_digest"],
        "hash_version": manifest["hash_version"],
        "observation_window": window_labels(trained),
        "validation_period": gated.evaluation["validation_period"],
        "trained_at": manifest["written_at"],
        "log_entries": _log_entries(entries, read.run, gated.evaluation, gated.signing),
        "later_decisions": later,
        "metrics": _headline_rows(gated.card, trained),
        "scoring_reference": _scoring_reference(gated),
    }


def _log_entries(entries: list[Entry], run: dict, evaluation: dict, signing: Entry) -> dict:
    """The run's own entries by their number in the working log, which `decisions.json` keeps:
    the entry Training replayed to (which the version's copy, the entries in force alone, may
    not hold), its Training and Evaluation `run` entries and the sign-off covering it. A `run`
    entry the log lacks (its write failed after the stage, `RUN_ENTRY_EFFECT`) is None, and
    printed."""
    run_id = run["run_id"]
    trained = [entry.seq for entry in entries
               if (entry.stage, entry.op, entry.run_id) == ("training", "run", run_id)]  # fmt: skip
    scored = find_evaluation_entry(entries, run_id, evaluation["validation_period"],
                                   evaluation["resolved_input_hash"])  # fmt: skip
    found = {"replayed_to": run["replayed_to"], "training": trained[-1] if trained else None,
             "evaluation": scored.seq if scored else None, "sign_off": signing.seq}  # fmt: skip
    missing = [stage for stage in ("training", "evaluation") if found[stage] is None]
    if missing:
        print(f"register: the audit log holds no {' and no '.join(missing)} run entry of run "
              f"{run_id}, so the record's log_entries name none")  # fmt: skip
    return found


def _headline_rows(card: dict, trained: UseCaseConfig) -> list[dict]:
    """The card's pooled rows of the headline metrics (no stratum, `period` pooled), each as
    `{part, period, metric, value}`, in the card's order; a card without one fails."""
    names = {metric_key(trained, name) for name in card["performance"]["headline"]}
    rows = [
        {key: row[key] for key in METRIC_KEYS}
        for row in card["performance"]["metrics"]
        if row["stratum"] is None and row["period"] == POOLED and row["metric"] in names
    ]
    if not rows:
        raise ValueError(
            "Evaluation's card holds no pooled row of the headline metrics: evaluate the run again"
        )
    return rows


def _scoring_reference(gated: Gated) -> dict:
    """What a scoring call compares against, each value as the run folder stores it: the
    physical sources (`training.json`), each joined feature source's matched share per period of
    the window (Training's join entries, which also hold the gap, validation and later periods),
    the eligible rows per period of the window and the train split's mean target
    (`evaluation.json`'s, whose `eligible_rows` also hold the validation period), and each final
    feature's shares on the test split (Evaluation's features table)."""
    read, evaluation, trained = gated.read, gated.evaluation, gated.trained
    validation = evaluation["validation_period"]
    eligible = evaluation["eligible_rows"]
    joined = feature_source_names(trained, read.run["entity"])[1:]  # the spine matches itself
    window = trained.time.observation_window
    labels = period_labels(window.first, window.last, period_spec(trained))
    path = str(local_path(read.folder) / "training" / "log.json")
    return {
        "sources": read.training["sources"],
        "matched_share": _matched_shares(_training_log(path), joined, labels, path),
        "eligible_rows": {label: rows for label, rows in eligible.items() if label != validation},
        "target_mean": evaluation["base"],
        "features": _test_shares(gated.features, read.bundle.features),
    }


def _training_log(path: str) -> list[dict]:
    """Training's log of a run at `path` (its `training/log.json`), its steps' entries in order; a
    file that is not a JSON list fails naming it."""
    try:
        log = json.loads(local_path(path).read_text())
    except ValueError as err:  # JSONDecodeError and UnicodeDecodeError both are
        raise ValueError(f"{path} is not valid JSON ({err}): train the run again") from err
    if not isinstance(log, list):
        raise ValueError(f"{path} holds a {type(log).__name__}, not a list: train the run again")
    return log


def _matched_shares(
    log: list[dict], joined: list[str], labels: list[str], path: str
) -> dict[str, dict[str, float]]:
    """Each feature source joined to the spine (`joined`, in that order) with the share of the
    spine's rows it matched in each of the window's periods (`labels`): its join entry's
    `matched` over the spine entry's `rows`, both per period in Training's log (`log`, read from
    `path`). The target source's entry is left out: a scoring call joins no target, so its share
    has nothing to be compared with. A log whose joined sources are not `joined`, that holds one
    twice, or that lacks one spine entry or a window period's counts fails naming `path`."""
    joins = [entry for entry in log if entry.get("step") == "join"]
    spines = [entry.get("rows") for entry in joins if entry["role"] == SPINE]
    entries = [entry for entry in joins if entry["role"] == JOINED]
    matched = {entry["source"]: entry.get("matched") for entry in entries}
    if len(matched) != len(entries) or set(matched) != set(joined):
        logged = [entry["source"] for entry in entries]
        raise ValueError(
            f"{path} holds join entries of the joined sources {logged}, the config joins "
            f"{joined} to its spine: train the run again"
        )
    counts = [*spines, *matched.values()]
    if len(spines) != 1 or not all(isinstance(c, dict) and set(labels) <= set(c) for c in counts):
        raise ValueError(
            f"{path} does not hold one spine entry's rows and each joined source's matched rows "
            f"for every period of the window, {labels[0]} to {labels[-1]}: train the run again"
        )
    rows = spines[0]
    return {name: {label: matched[name][label] / rows[label] for label in labels}
            for name in joined}  # fmt: skip


def _test_shares(features: pd.DataFrame, final: list[str]) -> dict[str, dict]:
    """Each final feature's null and unseen shares on the test split, as Evaluation's features
    table (`features`) holds them: the split no sampling touches, whose unseen share counts the
    levels the encoder never saw in train. None where a share does not apply (a numeric has no
    unseen level). A table without the columns, without a final feature or with a feature twice
    fails."""
    fix = "a version's scoring reference freezes them: evaluate the run again"
    needed = ("feature", *TEST_SHARES.values())
    if missing := [column for column in needed if column not in features.columns]:
        raise ValueError(f"Evaluation's features table lacks the columns {missing}; {fix}")
    table = features.set_index("feature")
    absent = [feature for feature in final if feature not in table.index]
    if absent or not table.index.is_unique:
        raise ValueError(
            f"Evaluation's features table lacks the final features {absent} or holds a feature "
            f"twice; {fix}"
        )
    return {feature: {name: _share(table.loc[feature, column])
                      for name, column in TEST_SHARES.items()}
            for feature in final}  # fmt: skip


def _share(value: object) -> float | None:
    """A share as a float, None for a missing one."""
    return None if pd.isna(value) else float(value)
