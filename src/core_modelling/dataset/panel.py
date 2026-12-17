"""The panel: the sources joined with one target column per use case, and its preparation for
one use case (D-129, D-131).

`load_panel` takes configs sharing one data definition (the same feature sources, keys, model
input and period). It reads every source of the entity through `read_keyed_source`, left-joins
the other feature sources to the spine on the keys, then each config's targets (`load_targets`,
built over the whole target source, never a window of it) as `target_<use_case>`, and keeps the
periods from the earliest observation window's first to the spine's last. That panel, the
sources plus the target columns and nothing else, is what the model input saves, so one table
serves several use cases and a changed eligibility never forces a rebuild. `prepare_panel` is
the read side, run from the reader's own config on the saved or the in-memory panel:
`read_side_columns` plans the drops (the other use cases' target columns, and an upstream
target's label column that came in with a feature source) and the renames (a source column
named like a column the dataset adds, `HELPER_COLUMNS`, becomes `source_<name>`, the own
target column `target`),
each printed and logged; then come the eligibility steps and the candidates (`eligibility.py`),
the contract check and the split. `build_panel` is both for one config, the in-memory path.
The scoring rows (`scoring_rows.py`) call the same `join_feature_sources` and `apply_read_side`,
then `apply_eligibility`, so a feature value at scoring is the one the modelling stages read
(§4.9); the window's coverage, the targets and the split stay the panel's alone.
"""

from dataclasses import dataclass
from datetime import date

from pyspark.sql import Column, DataFrame, SparkSession
from pyspark.sql import functions as F

from core_modelling.config import UseCaseConfig
from core_modelling.config.identities import HASH_VERSION, data_definition_hash, target_spec_hash
from core_modelling.dataset.contract import check_contract
from core_modelling.dataset.eligibility import apply_eligibility, modelling_tags, resolve_candidates
from core_modelling.dataset.split import assign_split
from core_modelling.environment import EnvironmentConfig
from core_modelling.periods import Period, label_by_period, period_spec
from core_modelling.sources import (
    HELPER_COLUMNS,
    KEYS,
    check_periods_covered,
    feature_source_names,
    feature_sources_dump,
    missing_periods,
    read_keyed_source,
    rename_reserved,
    source_name,
)
from core_modelling.target_factory import last_labelled_period, load_targets, target_lineage


@dataclass(frozen=True)
class JoinedSource:
    """One source in the join: its read log, the marker column its rows carry (None for the
    spine), its role (`spine`, `joined`, `targets`) and, for a target, its use case."""

    log: dict
    marker: str | None
    role: str
    use_case: str | None = None


def target_column(use_case: str) -> str:
    """The panel's target column of a use case, `target_<use_case>` lower-cased: Spark
    compares column names ignoring case."""
    return f"target_{use_case.lower()}"


def join_definition(cfg: UseCaseConfig, entity: str) -> dict:
    """The definition a panel is joined from, as the model input's sidecar records it: the
    feature sources, the keys, the period. The configs of one model input share it, and a reader
    of the saved table must have it too."""
    return {
        "sources": {"features": feature_sources_dump(cfg, entity)},
        "keys": cfg.data.keys.model_dump(),
        "period": cfg.time.period,
    }


def load_panel(
    cfgs: list[UseCaseConfig], entity: str, env: EnvironmentConfig, spark: SparkSession
) -> tuple[DataFrame, list[dict], dict]:
    """Three results:
    - the panel, a lazy Spark frame with one row per spine row (`unit_id, period`) from the
      earliest window's first period to the spine's last: the spine's columns, the other feature
      sources' and one `target_<use_case>` per config, all left-joined on the keys;
    - the join log, one entry per source (`_join_log`, from one collected rollup);
    - the meta: `hash_version`, the join definition, the periods' first and last labels, and per
      use case (`targets`) its target's column, spec hash, lineage, source, windows and null
      share.
    """
    _check_shared_definition(cfgs, entity)
    spec = period_spec(cfgs[0])
    panel, joined = _join_sources(cfgs, entity, env, spark)
    panel, joined, targets = _join_targets(panel, joined, cfgs, entity, env, spark)
    first = min(cfg.time.observation_window.first for cfg in cfgs)
    last = joined[0].log["periods"][-1]
    panel = panel.where(F.col("period").between(first, last))
    entries, null_shares = _join_log(panel, joined, cfgs, spec)
    for use_case, share in null_shares.items():
        targets[use_case]["null_in_window_share"] = share
    meta = {
        "hash_version": HASH_VERSION,
        **join_definition(cfgs[0], entity),
        "periods": {"first": spec.label(first), "last": spec.label(last)},
        "targets": targets,
    }
    transient = [source.marker for source in joined if source.marker]
    transient += [f"_null_{t['column']}" for t in targets.values()]
    return panel.drop(*transient), entries, meta


def _check_shared_definition(cfgs: list[UseCaseConfig], entity: str) -> None:
    """The use cases are distinct ignoring case and every config lists `entity` and declares the
    same join definition (`join_definition`) and model input, else the two use cases and the
    field are named."""
    if not cfgs:
        raise ValueError("load_panel needs at least one config")
    lowered = [cfg.use_case.lower() for cfg in cfgs]
    repeated = sorted({cfg.use_case for cfg in cfgs if lowered.count(cfg.use_case.lower()) > 1})
    if repeated:
        raise ValueError(
            "the use cases must be distinct ignoring case (Spark column names are "
            "case-insensitive, so target_X and target_x would collide); repeated: "
            f"{repeated}"
        )
    for cfg in cfgs:
        if entity not in cfg.entities:
            raise ValueError(
                f"unknown entity {entity!r}: the config {cfg.use_case!r} has {sorted(cfg.entities)}"
            )
    first = cfgs[0]
    shared = {**join_definition(first, entity), "model_input": first.data.model_input}
    paths = {  # where a person changes each field: the config's path, not the sidecar's key
        "sources": f"entities.{entity}.sources.features",
        "keys": "data.keys",
        "period": "time.period",
        "model_input": "data.model_input",
    }
    for cfg in cfgs[1:]:
        mine = {**join_definition(cfg, entity), "model_input": cfg.data.model_input}
        for field, value in shared.items():
            if mine[field] != value:
                raise ValueError(
                    f"the configs {first.use_case!r} and {cfg.use_case!r} differ in "
                    f"{paths[field]} ({value} vs {mine[field]}); one model input needs one data "
                    "definition"
                )


def join_feature_sources(
    cfg: UseCaseConfig, entity: str, env: EnvironmentConfig, spark: SparkSession
) -> tuple[DataFrame, list[JoinedSource]]:
    """`entity`'s feature sources joined, lazily, as the panel and the scoring rows both join
    them: one row per spine row (`unit_id, period`, every period the spine holds), the spine's
    columns, then each other feature source left-joined on the keys with its `_from_<source>`
    marker column (True where it matched). Every source is read through `read_keyed_source`.
    Also the joined sources in order, the spine first. A column two feature sources share fails
    loud."""
    entries = cfg.entities[entity].sources.features
    panel, spine_log = read_keyed_source(cfg, entity, entries[0], env, spark)
    joined = [JoinedSource(spine_log, None, "spine")]
    for entry in entries[1:]:
        name = source_name(entry)
        source, log = read_keyed_source(cfg, entity, entry, env, spark)
        _check_no_shared_column(panel, source, name)
        marker = f"_from_{name}"
        panel = panel.join(source.withColumn(marker, F.lit(True)), KEYS, "left")
        joined.append(JoinedSource(log, marker, "joined"))
    return panel, joined


def _join_sources(
    cfgs: list[UseCaseConfig], entity: str, env: EnvironmentConfig, spark: SparkSession
) -> tuple[DataFrame, list[JoinedSource]]:
    """The first config's feature sources joined (`join_feature_sources`), with the spine
    checked to cover the earliest window's first period to the latest of the configs' last
    labelled periods (`last_labelled_period`) and each other source's missing periods in that
    range noted (`_note_missing_periods`)."""
    panel, joined = join_feature_sources(cfgs[0], entity, env, spark)
    # A gap would drop a period of rows quietly; a validation period must exist to be scored.
    first = min(c.time.observation_window.first for c in cfgs)
    last, field = max((last_labelled_period(c) for c in cfgs), key=lambda reach: reach[0])
    spec = period_spec(cfgs[0])
    check_periods_covered(joined[0].log, first, last, "spine", field, spec)
    for source in joined[1:]:
        _note_missing_periods(source.log, first, last, field, spec)
    return panel, joined


def _note_missing_periods(log: dict, first: date, last: date, field: str, spec: Period) -> None:
    """A joined feature source may lack periods (the left join leaves its columns null there,
    by design); which ones, up to the latest last labelled period (`field` names it), go into
    its log and are printed, so a missing validation period is never a silent shift between
    test and validation."""
    missing = missing_periods(log["periods"], first, last, spec)
    if missing:
        log["missing_periods"] = missing
        print(f"source {log['source']!r} has no rows in {missing} (needed up to "
              f"{spec.label(last)}, {field}): its columns are null there")  # fmt: skip


def _join_targets(
    panel: DataFrame,
    joined: list[JoinedSource],
    cfgs: list[UseCaseConfig],
    entity: str,
    env: EnvironmentConfig,
    spark: SparkSession,
) -> tuple[DataFrame, list[JoinedSource], dict]:
    """The panel with each config's targets left-joined on the keys: `target_<use_case>`, its
    `null_in_window` as the transient `_null_<column>` and a `_from_<column>` marker; the joined
    list extended with one `targets` entry per config; per use case the target's meta
    (`_target_meta`). A target column named like a source column, or a lineage entry naming no
    column, fails loud."""
    targets = {}
    feature_columns = panel.columns
    for cfg in cfgs:
        column = target_column(cfg.use_case)
        if column in (name.lower() for name in panel.columns):
            raise ValueError(
                f"the target column {column!r} of use case {cfg.use_case!r} is a column of the "
                "sources; rename it upstream"
            )
        built, log = load_targets(cfg, entity, env, spark)
        _check_lineage_names(cfg, [*feature_columns, *log["columns"]])
        marker = f"_from_{column}"
        built = built.select(
            *KEYS, F.col("target").alias(column), F.col("null_in_window").alias(f"_null_{column}")
        )
        panel = panel.join(built.withColumn(marker, F.lit(True)), KEYS, "left")
        joined.append(JoinedSource(log, marker, "targets", cfg.use_case))
        targets[cfg.use_case] = _target_meta(cfg, entity, log)
    return panel, joined, targets


def _check_lineage_names(cfg: UseCaseConfig, columns: list[str]) -> None:
    """Refuse a `data.target.lineage` entry that names no column of the feature sources or the
    target source, ignoring case as Spark matches names: a misspelt entry would exclude nothing
    and leave the column it meant a candidate (§4.6)."""
    known = {column.lower() for column in columns}
    unknown = [name for name in cfg.data.target.lineage if name.lower() not in known]
    if unknown:
        raise ValueError(
            f"data.target.lineage of {cfg.use_case!r} names {unknown}, columns of no source: an "
            "entry that matches nothing excludes nothing; correct the names (a source column "
            "named like a key is listed as `source_<name>`, one named like a column the dataset "
            f"adds ({', '.join(HELPER_COLUMNS)}) by its source name)"
        )


def read_side_target(cfg: UseCaseConfig, entity: str) -> dict:
    """The fields of a use case's target the read side reads (`read_side_columns`), as the
    panel's meta and the scoring rows both record them: its panel column, lineage, source and
    whether it is upstream."""
    sources = cfg.entities[entity].sources
    # the source `target_factory` reads the target from: the spine when `targets` is omitted
    entry = sources.features[0] if sources.targets is None else sources.targets
    return {
        "column": target_column(cfg.use_case),
        "lineage": target_lineage(cfg),
        "source": source_name(entry),
        "upstream": cfg.data.target.rule is None,
    }


def _target_meta(cfg: UseCaseConfig, entity: str, target_log: dict) -> dict:
    """One use case's target as the meta records it: what `prepare_panel` and the model input's
    checks need (the read side's fields from `read_side_target`); dates as the period's labels
    (the validation period null in an EDA-only config), but the target source's last period as
    an ISO date, which a reader turns back into a date to check its own last labelled period
    against."""
    spec, window, v = period_spec(cfg), cfg.time.observation_window, cfg.time.validation_period
    read_side = read_side_target(cfg, entity)
    return {  # the keys in the order the model input's sidecar writes them
        "column": read_side["column"],
        "target_spec_hash": target_spec_hash(cfg, entity),
        "lineage": read_side["lineage"],
        "source": read_side["source"],
        "target_last": target_log["periods"][-1].isoformat(),
        "upstream": read_side["upstream"],
        "observation_window": {"first": spec.label(window.first), "last": spec.label(window.last)},
        "target_window": cfg.time.target_window,
        "validation_period": None if v is None else spec.label(v),
    }


def _check_no_shared_column(panel: DataFrame, source: DataFrame, name: str) -> None:
    """A non-key column in two feature sources, ignoring case as Spark does, fails loud: the
    join would carry two of it; a clash in case only names both spellings."""
    earlier = {column.lower(): column for column in panel.columns if column not in KEYS}
    shared = []
    for column in source.columns:
        other = earlier.get(column.lower())
        if column in KEYS or other is None:
            continue
        shared.append(column if other == column else f"{column} (as {other})")
    shared.sort()
    if shared:
        renamed = any(column.startswith("source_") for column in shared)
        note = " (a `source_<name>` column is a source's `<name>` read under another name)"
        raise ValueError(
            f"feature source {name!r} shares the columns {shared} with an earlier source "
            f"(Spark compares names ignoring case){note if renamed else ''}; rename them upstream"
        )


def _check_named_features(panel: DataFrame, cfg: UseCaseConfig) -> None:
    """A name in the audit log's replayed lists that is a key, a column the dataset adds or not
    a column fails loud (it would otherwise exclude nothing)."""
    for field in ("excluded", "kept", "held"):
        framework = [n for n in getattr(cfg.features, field) if n in (*KEYS, *HELPER_COLUMNS)]
        if framework:
            raise ValueError(
                f"features.{field} names {framework}, the framework's own columns; a source "
                f"column of that name is read as `source_<name>`: name it so"
            )
        unknown = [n for n in getattr(cfg.features, field) if n not in panel.columns]
        if unknown:
            raise ValueError(f"features.{field} names columns the sources don't have: {unknown}")


def _join_log(
    panel: DataFrame, joined: list[JoinedSource], cfgs: list[UseCaseConfig], spec: Period
) -> tuple[list[dict], dict]:
    """One entry per source from one rollup of the panel: the spine's rows per period, per
    joined source the rows it matched per period and their share, per target also the share of
    rows whose window held a null. A feature source matching no spine row, or a window period
    with no known value in a config's target column, fails loud (keys or periods disagree). The
    null share over each config's observation window comes back by use case, for the
    contract's callout."""
    by_period, all_rows = _rollup(panel, joined, cfgs)
    check_sources_matched(joined, all_rows)
    for cfg in cfgs:
        _check_window_labelled(by_period, cfg, spec)
    entries = [_join_entry(source, by_period, all_rows, spec) for source in joined]
    return entries, {cfg.use_case: all_rows[f"_share_{cfg.use_case}"] for cfg in cfgs}


def _rollup(
    panel: DataFrame, joined: list[JoinedSource], cfgs: list[UseCaseConfig]
) -> tuple[dict, object]:
    """One `rollup("period")` over the panel, collected: per period and over every period,
    `rows`, each marker's matched rows (under the marker's name) and per use case `_known_<u>`
    (known targets), `_nulls_<u>` (the null-in-window share) and `_share_<u>` (that share over
    its observation window). Returns the period rows keyed by period, and the total row."""
    markers = [source.marker for source in joined if source.marker]
    use_cases = [cfg.use_case for cfg in cfgs]
    counts = [F.count(marker).alias(marker) for marker in markers]
    known = [F.count(target_column(u)).alias(f"_known_{u}") for u in use_cases]
    nulls = [F.avg(_null_flag(u)).alias(f"_nulls_{u}") for u in use_cases]
    shares = [_window_null_share(cfg) for cfg in cfgs]
    rows = panel.rollup("period").agg(
        F.grouping("period").alias("_all"), F.count(F.lit(1)).alias("rows"),
        *counts, *known, *nulls, *shares,
    )  # fmt: skip
    collected = rows.orderBy("_all", "period").collect()
    return {row.period: row for row in collected if not row._all}, collected[-1]


def _null_flag(use_case: str) -> Column:
    """The use case's transient `null_in_window` as 0/1 (null where the window is incomplete or
    the target is upstream), so its average is the share among complete windows."""
    return F.col(f"_null_{target_column(use_case)}").cast("double")


def _window_null_share(cfg: UseCaseConfig) -> Column:
    """The share of the config's observation-window rows whose target window held a null, among
    the rows with a complete window; null for an upstream target, which never fills it."""
    window = cfg.time.observation_window
    in_window = F.col("period").between(window.first, window.last)
    return F.avg(F.when(in_window, _null_flag(cfg.use_case))).alias(f"_share_{cfg.use_case}")


def check_sources_matched(joined: list[JoinedSource], all_rows: object) -> None:
    """Every joined feature source matched some spine row, else the keys disagree: named with
    both id types (the targets have their own per-window check)."""
    spine = joined[0].log
    for source in joined:
        if source.role == "joined" and all_rows[source.marker] == 0:
            raise ValueError(
                f"feature source {source.log['source']!r} matched no spine row: do the keys "
                f"agree? its id is {source.log['id_type']}, the spine's {spine['id_type']} (both "
                "cast to string at read)"
            )


def _check_window_labelled(by_period: dict, cfg: UseCaseConfig, spec: Period) -> None:
    """Every period of the config's observation window has a known value in its target column
    (the target source matched some spine row there)."""
    window = cfg.time.observation_window
    in_window = [p for p in by_period if window.first <= p <= window.last]
    unlabelled = [spec.label(p) for p in in_window if not by_period[p][f"_known_{cfg.use_case}"]]
    if unlabelled:
        raise ValueError(
            f"no known target of use case {cfg.use_case!r} in the window's periods {unlabelled}: "
            "the target source matched no spine row there (do the keys and the periods agree?)"
        )


def _join_entry(source: JoinedSource, by_period: dict, all_rows: object, spec: Period) -> dict:
    """One source's join entry, printed: its non-key columns as read (`columns`); the spine's
    rows per period; a joined source's matched rows per period and share; a target's use case,
    column and null share per period too."""
    log, marker, role, use_case = source.log, source.marker, source.role, source.use_case
    entry = {"step": "join", "source": log["source"], "role": role, "period_tag": log["period_tag"]}
    entry["columns"] = log["columns"]  # every role's: a column's source is read from the entries
    for key in ("renamed", "keys", "missing_periods", "nan_as_null"):  # only when present
        if log.get(key):
            entry[key] = log[key]
    rows = by_period.values()
    if marker is None:
        entry["rows"] = label_by_period(rows, "rows", spec)
        print(f"spine {log['source']} ({log['period_tag']} periods): {all_rows.rows:,} rows "
              f"from {spec.label(min(by_period))} to {spec.label(max(by_period))}")  # fmt: skip
        return entry
    entry.update(matched_share=all_rows[marker] / all_rows.rows)
    entry.update(matched=label_by_period(rows, marker, spec))
    what = role if use_case is None else f"{role} of {use_case}"  # one line per use case's target
    keyed = f", keyed on {log['keys']['unit_id']}, {log['keys']['period']}" if "keys" in log else ""
    print(f"join {log['source']} ({what}, {log['period_tag']} periods{keyed}): "
          f"{entry['matched_share']:.1%} of the spine's rows matched")  # fmt: skip
    if use_case is not None:
        nulls = label_by_period(rows, f"_nulls_{use_case}", spec)
        entry.update(use_case=use_case, column=target_column(use_case), null_in_window=nulls)
    return entry


DROP_REASONS = {
    "target": "another use case's target",
    "label": "another use case's label (its upstream target column)",
    "own label": "this use case's label: its values are `target`'s",
}


def _columns_to_drop(targets: dict, use_case: str, features: list[str]) -> dict[str, str]:
    """The columns the use case's read drops, with why: the other use cases' target columns and
    every upstream target's source column that is in the panel as a label (its target source
    is one of the `features` sources); both are forward-looking, so never a candidate nor
    nameable in eligibility."""
    dropped = {}
    for name, target in targets.items():
        if name != use_case:
            dropped[target["column"]] = DROP_REASONS["target"]
        if target["upstream"] and target["source"] in features:
            reason = DROP_REASONS["own label" if name == use_case else "label"]
            dropped.setdefault(target["lineage"][0], reason)
    return dropped


def read_side_columns(
    columns: list[str], targets: dict, use_case: str, features: list[str]
) -> tuple[dict[str, str], dict[str, str], list[str], list[str]]:
    """The panel's columns the use case's read drops, with why (`_columns_to_drop`); the
    renames, in order: a remaining column named like one the dataset adds (`HELPER_COLUMNS`) as
    `source_<name>`, then the own target column as `target`; the columns as read; the own
    target's lineage under its read names. `features` are the entity's feature sources."""
    planned = _columns_to_drop(targets, use_case, features)
    dropped = {column: reason for column, reason in planned.items() if column in columns}
    remaining = [column for column in columns if column not in dropped]
    renames = rename_reserved(remaining, HELPER_COLUMNS, "the panel")
    renames[targets[use_case]["column"]] = "target"
    read = [renames.get(column, column) for column in remaining]
    # ignoring case, as the lineage is matched: `target` names a source column `Target` too
    lowered = {old.lower(): new for old, new in renames.items()}
    lineage = [lowered.get(column.lower(), column) for column in targets[use_case]["lineage"]]
    return dropped, renames, read, lineage


def prepare_panel(
    panel: DataFrame, cfg: UseCaseConfig, entity: str, targets: dict
) -> tuple[DataFrame, list[dict], dict]:
    """The panel of `load_panel` (or the saved model input) prepared for `cfg`, lazily: the
    read-side drops and renames (`read_side_columns`), eligibility applied (the analysis filters
    drop rows; one row per unit and period that passes them), the candidates resolved, the
    contract checked, the split assigned. Columns: the keys, the candidates, the modelling tags,
    `eligible`, `target` and `split`. Also the log (read side, eligibility, contract) and the
    meta (the hashes, the lineage under its read names, the candidates, the tags)."""
    if cfg.use_case not in targets:
        raise ValueError(
            f"the panel has no target for use case {cfg.use_case!r}; its use cases: "
            f"{sorted(targets)}"
        )
    own = targets[cfg.use_case]
    features = feature_source_names(cfg, entity)
    panel, read_log, read, lineage = apply_read_side(panel, targets, cfg.use_case, features)
    _check_named_features(panel, cfg)
    panel, eligibility_log = apply_eligibility(panel, cfg.data.eligibility, period_spec(cfg))
    # the columns as read, as `saved_candidates` resolves them: eligibility adds only its tags
    # and `eligible`, which are never candidates
    candidates = resolve_candidates(read, cfg, lineage)
    tags = modelling_tags(cfg)
    contract_log = check_contract(panel, cfg, own["null_in_window_share"])
    panel = assign_split(panel, cfg)
    columns = [*KEYS, *candidates, *tags, "eligible", "target", "split"]
    meta = {
        "data_definition_hash": data_definition_hash(cfg, entity),
        "target_spec_hash": target_spec_hash(cfg, entity),
        "hash_version": HASH_VERSION,
        "lineage": lineage,
        "candidates": candidates,
        "tags": tags,
    }
    return panel.select(columns), [*read_log, *eligibility_log, *contract_log], meta


def apply_read_side(
    panel: DataFrame, targets: dict, use_case: str, features: list[str]
) -> tuple[DataFrame, list[dict], list[str], list[str]]:
    """The use case's read side on a joined panel, lazily, as the panel and the scoring rows
    both read it: the columns `read_side_columns` plans to drop dropped and its renames applied
    in order (`source_target` before `target_<use_case>`, a rename of a column the panel lacks
    is a no-op). Also the read side's log (`_read_side_log`, printed), the columns as read and
    the own target's lineage under its read names. `features` are the entity's feature
    sources."""
    dropped, renames, read, lineage = read_side_columns(panel.columns, targets, use_case, features)
    panel = panel.drop(*dropped)
    for old, new in renames.items():
        panel = panel.withColumnRenamed(old, new)
    renamed = {old: new for old, new in renames.items() if old != targets[use_case]["column"]}
    return panel, _read_side_log(dropped, renamed), read, lineage


def _read_side_log(dropped: dict[str, str], renamed: dict[str, str]) -> list[dict]:
    """The columns dropped, with why, and the source columns read under another name, printed:
    a `drop` then a `rename` entry, each only when there is one."""
    for column, reason in dropped.items():
        print(f"column {column!r} dropped: {reason}")
    for old, new in renamed.items():
        hint = (
            "; if it is a label, list it in data.target.lineage" if old.lower() == "target" else ""
        )
        print(f"column {old!r} of the sources read as {new!r} (the dataset adds its own "
              f"{old.lower()!r}){hint}")  # fmt: skip
    log = [{"step": "drop", "dropped": dropped}] if dropped else []
    return log + ([{"step": "rename", "renamed": renamed}] if renamed else [])


def build_panel(
    cfg: UseCaseConfig, entity: str, env: EnvironmentConfig, spark: SparkSession
) -> tuple[DataFrame, list[dict], dict]:
    """The panel built in memory for one config: `load_panel` of the one config, then
    `prepare_panel`; the prepared panel with the join log followed by the preparation's log,
    and the preparation's meta."""
    panel, log, meta = load_panel([cfg], entity, env, spark)
    panel, prepared_log, prepared_meta = prepare_panel(panel, cfg, entity, meta["targets"])
    return panel, [*log, *prepared_log], prepared_meta
