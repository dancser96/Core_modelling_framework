"""The feature ledger (D-134, D-136): one row per candidate of a data definition.

EDA creates it (`create_ledger`, then its statistics with `add_columns`), Feature Checks appends
its columns, and both save it with `save_ledger` as `ledger.parquet` + `_ledger.json` in
`<use_case>/04_feature/<ddh>/`, beside the stage folders; the caller passes that folder and the
sidecar records the data-definition hash and, per stage whose columns the file holds, the run
token that stage also wrote into its `<stage>.json`. A stage saves the ledger before it writes
its own folder, so `<stage>.json` is the commit marker, and `read_ledger(..., expect=...)` refuses
a ledger from another run. `read_candidates` gives the rows a step reads. The ledger
decides nothing and stores no decision: `render_decisions` derives `held`, `kept`, `excluded` and
`verdict` from the resolved config and the audit log's entries whenever a view is drawn,
`resolve_features` gives Training its feature set (candidates − lineage − unsupported − declared
baseline columns − excluded − held), `cluster_members` the model's features by redundancy cluster,
and `missing_analysis` the `STAGES` that have not run on a data definition. On the workspace's disk
(`roots.data`), through `artifacts.py` (D-144).
"""

import secrets

import numpy as np
import pandas as pd

from core_modelling import __version__
from core_modelling.artifacts import (
    local_path,
    read_json,
    read_parquet,
    utc_now,
    write_json,
    write_parquet,
)
from core_modelling.config.identities import short
from core_modelling.config.replay import (
    REVERT_HINT,
    Entry,
    check_resolved,
    decisions_in_force,
)
from core_modelling.config.schema import UseCaseConfig, column_baselines
from core_modelling.environment import EnvironmentConfig, feature_dir

LEDGER_SCHEMA_VERSION = 3  # 2: the identity column `source` (11-06); 3: the sidecar's `runs`
LEDGER_FILE = "ledger.parquet"
SIDECAR_FILE = "_ledger.json"  # starts with `_`, never `_metadata` (T21)

# The stored columns by who writes them (`feature_ledger.md`): `identity` at creation, then each
# stage its own. `levels` comes with EDA's statistics, from the snapshot's cells.
COLUMNS_BY_STAGE: dict[str, list[str]] = {
    "identity": ["feature", "kind", "source", "lineage", "unsupported"],
    "eda": [
        "levels", "concordance", "concordance_se", "direction", "concordance_best_order",
        "non_monotone", "concordance_window", "missing_share", "missing_share_window",
        "null_concordance", "null_concordance_window", "zero_share", "zero_share_window",
        "dominant_share", "dominant_share_window", "rank", "key_feature", "represented_by",
    ],
    "feature_checks": [
        "flags", "notes", "lagged_concordance", "signal_kept", "constant_share",
        "concordance_range", "heterogeneity_p", "psi_window", "psi_latest", "new_level_share",
        "cluster", "explained_by_others",
    ],
}  # fmt: skip
STAGES = ("eda", "feature_checks")  # the keys `add_columns` takes, in run order


def missing_analysis(resolved: UseCaseConfig, env: EnvironmentConfig) -> list[str]:
    """The stages of `STAGES`, in run order, without a `<stage>.json` for the resolved config's
    data definition: the ones that have not run on it (a stale one is not missing), which
    `run` reads at `autonomous` and Training's gate refuses on."""
    return [
        stage
        for stage in STAGES
        if not (local_path(feature_dir(env, resolved, stage)) / f"{stage}.json").is_file()
    ]


def create_ledger(
    candidates: list[str],
    kinds: dict[str, str],
    lineage: list[str],
    unsupported: list[str],
    sources: dict[str, str],
) -> pd.DataFrame:
    """A new ledger, one row per candidate in order, with the identity columns `feature, kind,
    source, lineage, unsupported`. An unsupported column's kind is `unsupported`; a lineage
    column EDA did not read may have none; every other candidate needs `numeric` or
    `categorical`, since Training's encoder reads it. `sources` maps a column to the source it
    comes from (the frames' `meta["column_sources"]`): every candidate has one, a lineage column
    in no source (an upstream target's) none."""
    no_kind = [f for f in candidates if f not in kinds and f not in unsupported + lineage]
    no_source = [f for f in candidates if f not in sources and f not in lineage]
    if no_kind or no_source:
        raise ValueError(f"candidates without a kind {no_kind} or without a source {no_source}")
    return pd.DataFrame(
        {
            "feature": candidates,
            "kind": ["unsupported" if f in unsupported else kinds.get(f) for f in candidates],
            "source": [sources.get(f) for f in candidates],
            "lineage": [f in lineage for f in candidates],
            "unsupported": [f in unsupported for f in candidates],
        }
    )


def add_columns(ledger: pd.DataFrame, columns: pd.DataFrame, stage: str) -> pd.DataFrame:
    """The ledger with a stage's columns left-joined on `feature` (`columns`: one row per
    candidate the stage read, `feature` plus the stage's own columns; the ledger keeps its rows
    and order). Every column the stage wrote before is dropped first, so a rerun leaves none of
    its earlier columns (a skipped step's included); another stage's columns are never touched.
    The rows the stage has no value for (lineage and unsupported) hold None in its object and
    list columns, as the saved ledger reads back."""
    missing = sorted(set(read_candidates(ledger)["feature"]) - set(columns["feature"]))
    if missing:
        raise ValueError(
            f"stage {stage}: no row for the candidates {missing}; every candidate it read needs "
            "one (a null value is fine, a missing feature is not)"
        )
    earlier = [c for c in COLUMNS_BY_STAGE[stage] if c in ledger]
    merged = ledger.drop(columns=earlier).merge(
        columns, on="feature", how="left", validate="one_to_one"
    )
    for column in columns:
        if column != "feature" and merged[column].dtype == object:
            merged[column] = merged[column].where(merged[column].notna(), None)
    return merged


def _sidecar(ledger: pd.DataFrame, meta: dict) -> dict:
    """`_ledger.json`'s content: the version stamp, the `data_definition_hash` and `runs`, the
    run token of each stage whose columns the file holds, in `STAGES` order."""
    present = [stage for stage in STAGES if set(COLUMNS_BY_STAGE[stage]) & set(ledger)]
    if sorted(meta["runs"]) != sorted(present):
        raise ValueError(
            f"save_ledger's runs name {sorted(meta['runs'])}, but the ledger holds the columns of "
            f"{present}: one run token per stage whose columns it holds"
        )
    return {
        "ledger_schema_version": LEDGER_SCHEMA_VERSION,
        "framework_version": __version__,
        "written_at": utc_now(),
        "data_definition_hash": meta["data_definition_hash"],
        "runs": {stage: meta["runs"][stage] for stage in present},
    }


def save_ledger(ledger: pd.DataFrame, folder: str, meta: dict) -> None:
    """Write `ledger.parquet` and `_ledger.json` into the data definition's folder, each to a
    temporary name first (removed when a write fails) and then renamed, so a crash never leaves
    half a file. `meta` holds the `data_definition_hash` and `runs`, `{stage: run_token}` for
    every stage whose columns the ledger holds (EDA: its own; Feature Checks: the EDA run's it
    read and its own). A stage calls it before `write_stage`, so `<stage>.json` is the commit
    marker: a crash in between leaves a new ledger beside the old json, whose tokens differ and
    the next reader's `read_ledger(..., expect=...)` refuses, never an old ledger beside a new
    json."""
    sidecar = _sidecar(ledger, meta)
    target = local_path(folder)
    target.mkdir(parents=True, exist_ok=True)
    token = secrets.token_hex(8)  # unique across hosts and processes, unlike a process id
    parquet = target / f"{LEDGER_FILE}.tmp-{token}"
    stamp = target / f"{SIDECAR_FILE}.tmp-{token}"
    try:
        write_parquet(ledger, parquet)
        write_json(sidecar, stamp)
    except BaseException:
        parquet.unlink(missing_ok=True)
        stamp.unlink(missing_ok=True)
        raise
    # The sidecar first: a crash between the two then leaves the new run's tokens beside the
    # old table, which `read_ledger(..., expect=...)` refuses; the other order would pass the
    # new table under the old tokens.
    stamp.replace(target / SIDECAR_FILE)
    parquet.replace(target / LEDGER_FILE)


def read_ledger(
    folder: str, data_definition_hash: str | None = None, expect: dict[str, str] | None = None
) -> pd.DataFrame:
    """The saved ledger; a missing one asks for an EDA run, another `ledger_schema_version` is
    refused before the parquet is read, and so is a ledger written for another data definition
    than `data_definition_hash` when one is given. `expect`, `{stage: run_token}` from the stage
    jsons the caller read, refuses a ledger whose runs differ: it and that stage's folder come
    from different runs (a crash between the ledger's save and the folder's write)."""
    target = local_path(folder)
    if not (target / SIDECAR_FILE).is_file():
        raise FileNotFoundError(f"no feature ledger at {folder}: run EDA first")
    sidecar = read_json(target / SIDECAR_FILE, "rerun EDA")
    version = sidecar.get("ledger_schema_version")
    if version != LEDGER_SCHEMA_VERSION:
        raise ValueError(
            f"the feature ledger at {folder} has ledger_schema_version {version} (written by "
            f"framework {sidecar.get('framework_version')}); this version reads "
            f"{LEDGER_SCHEMA_VERSION}: rerun EDA, or raise the use case's framework pin when it "
            "is newer"
        )
    stored = sidecar.get("data_definition_hash")
    if data_definition_hash is not None and stored != data_definition_hash:
        raise ValueError(
            f"the feature ledger at {folder} was written for data definition "
            f"{short(str(stored))}, the config's is {short(data_definition_hash)}: rerun EDA"
        )
    runs = sidecar.get("runs", {})
    for stage, token in (expect or {}).items():
        if runs.get(stage) != token:
            raise ValueError(
                f"the feature ledger at {folder} and {stage}/ come from different runs (the "
                f"ledger's {stage} run token is {runs.get(stage)}, {stage}.json's {token}): "
                f"rerun {stage}"
            )
    return read_parquet(target / LEDGER_FILE)


def read_candidates(ledger: pd.DataFrame) -> pd.DataFrame:
    """The rows a step reads: the candidates that are neither lineage nor unsupported (the
    automatic exclusions), in the ledger's order."""
    return ledger.loc[~(ledger["lineage"] | ledger["unsupported"])]


def _check_named_features(ledger: pd.DataFrame, resolved: UseCaseConfig) -> None:
    """Refuse a name in `features.excluded`, `held` or `kept` that is no ledger row: a mistyped
    entry would otherwise change nothing (the candidate patterns accept any name)."""
    rows = set(ledger["feature"])
    unknown = {
        f"features.{name}": sorted(set(getattr(resolved.features, name)) - rows)
        for name in ("excluded", "held", "kept")
    }
    unknown = {path: names for path, names in unknown.items() if names}
    if unknown:
        raise ValueError(
            f"the resolved config names features that are not candidates of this data "
            f"definition (no ledger row): {unknown}; held names are Feature Checks' findings, "
            f"renewed by a rerun of eda and feature_checks; for the others, {REVERT_HINT}"
        )


def render_decisions(
    ledger: pd.DataFrame, resolved: UseCaseConfig, entries: list[Entry]
) -> pd.DataFrame:
    """The ledger with its derived columns, for a view: `held` (an open flag, not excluded),
    `kept` (the numbers of the `keep` entries in force), `excluded` (the number of the `exclude`
    in force, null when none) and `verdict` (`auto_excluded`, else `excluded`, else `held`, else
    `kept`, else `pass`). Excluded automatically are the lineage, the unsupported columns and the
    columns `decision.baselines` declares. `entries` are the ones `resolved` was replayed from."""
    check_resolved(resolved, "render_decisions")
    replayed_to, last = resolved.housekeeping["replayed_to"], entries[-1].seq if entries else 0
    if replayed_to != last:
        raise ValueError(
            f"the config was resolved to entry {replayed_to} and the entries end at {last}: the "
            "entry numbers would describe another state than the verdicts; pass the entries the "
            "config was resolved from"
        )
    _check_named_features(ledger, resolved)
    kept, excluded = decisions_in_force(entries)
    view = ledger.copy()
    feature = view["feature"]
    is_excluded = feature.isin(resolved.features.excluded)
    is_baseline = feature.isin(list(column_baselines(resolved).values()))
    view["held"] = feature.isin(resolved.features.held) & ~is_excluded & ~is_baseline
    view["kept"] = [kept.get(name, []) for name in feature]
    view["excluded"] = pd.array([excluded.get(name) for name in feature], dtype="Int64")
    view["verdict"] = np.select(
        [
            view["lineage"] | view["unsupported"] | is_baseline,
            is_excluded,
            view["held"],
            feature.isin(resolved.features.kept),
        ],
        ["auto_excluded", "excluded", "held", "kept"],
        default="pass",
    )
    return view


def resolve_features(ledger: pd.DataFrame, resolved: UseCaseConfig) -> list[str]:
    """Training's feature set: candidates − lineage − unsupported − the declared baseline
    columns (`column_baselines`: what the model is judged against is no input of it) − excluded −
    held, in the ledger's order. In effect, for Training, a held feature is an excluded feature
    without a final decision: the model is built without it until a person keeps or excludes it
    (§4.6, D-134). A name in the decisions that is no ledger row is refused, and so is a config that
    was only loaded: its held and excluded lists are empty until the replay fills them."""
    check_resolved(resolved, "resolve_features")
    _check_named_features(ledger, resolved)
    out = {*resolved.features.excluded, *resolved.features.held,
           *column_baselines(resolved).values()}  # fmt: skip
    read = read_candidates(ledger)
    return read.loc[~read["feature"].isin(out), "feature"].tolist()


def cluster_members(
    features: list[str], ledger: pd.DataFrame
) -> list[tuple[int | None, list[str]]]:
    """The model's features grouped by their Feature Checks cluster (the ledger's `cluster`),
    in the features' order: `(cluster, members)`, a feature with a null cluster alone under
    None; a feature without a row fails."""
    known = ledger.set_index("feature")["cluster"]
    missing = [name for name in features if name not in known.index]
    if missing:
        raise ValueError(f"the ledger has no row for the model's features {missing}")
    groups: dict[int | str, list[str]] = {}
    for name in features:
        key = name if pd.isna(known[name]) else int(known[name])  # alone: keyed by its name
        groups.setdefault(key, []).append(name)
    return [(None if isinstance(key, str) else key, members) for key, members in groups.items()]
