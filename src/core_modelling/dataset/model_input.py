"""The model input: the sources joined with one target column per use case, saved once and
prepared on read by every use case's own config (D-131).

`save_model_input` writes the panel of `panel.load_panel` (the keys, every feature column, one
`target_<use_case>` column per config) to the path the environment file maps for `data.model_input`,
partitioned by `period`, with the sidecar `_model_input.json`: the join definition, per use case its
target's spec hash, lineage, windows (the validation period null for an EDA-only config),
null-in-window counts per period and how far its labels reach, the columns and the join log.
Everything config-driven after the join (eligibility, the candidates, the contract, the split) is
derived on read by `panel.prepare_panel`, so a changed eligibility, window, split or candidate list
never forces a rebuild. The folder is rewritten whole on every save, so no period of an earlier
definition stays behind, and a failed sidecar write leaves a table without one, refused on read and
on the next save; a save lacking a use case the saved sidecar lists is refused, so no target leaves
a shared table by accident, and so are a save over a newer framework's table and a read or a save of
a table another entity's config saved (D-034).
The sidecar's name starts with `_` so Spark's listing skips it, never with `_metadata`, which
Spark reads as a parquet summary (T21).
Reading checks the sidecar first (`read_model_input_metadata`) and refuses a mismatch naming
`save_model_input`: the rebuild is the migration until release 1.0. Saving is the moment the
configs freeze (D-125). The path may carry a scheme (`hdfs://`, `file://`): Spark reads and
writes it through `spark_path`, and the sidecar goes through the transport, never `pathlib`
(T2, D-144).
"""

import json
from datetime import date

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

from core_modelling import __version__, transport
from core_modelling.artifacts import json_text, utc_now
from core_modelling.config import UseCaseConfig
from core_modelling.config.identities import HASH_VERSION, target_spec_hash
from core_modelling.dataset.eligibility import check_patterns_match, resolve_candidates
from core_modelling.dataset.panel import (
    join_definition,
    load_panel,
    prepare_panel,
    read_side_columns,
)
from core_modelling.environment import (
    EnvironmentConfig,
    check_entity,
    get_spark_session,
    spark_path,
)
from core_modelling.periods import period_spec
from core_modelling.sources import feature_source_names
from core_modelling.target_factory import last_labelled_period

# Bumped when a key a reader needs, a column's meaning or the split's draw changes: an older
# table is refused by name, not by chance. An optional log key whose absence means what every
# older table holds (`nan_as_null`) does not move it. 5: the null-in-window counts per
# period, not the saver's share (12-22). 4: each join entry lists its source's non-key
# columns, `columns` (11-06). 3: the table is the sources joined plus one `target_<use_case>`
# column per use case; eligibility, candidates, contract and split are derived on read,
# `period` is the unit, the sidecar holds the join definition and `targets` (10-28).
# 2: eligibility entries carry `kind`, labels in every month with a complete window, the draw
# in [0, 1) (10-28).
MODEL_INPUT_SCHEMA_VERSION = 5
METADATA_FILE = "_model_input.json"  # never `_metadata…`: Spark reads that as a parquet summary


def _model_input_path(cfg: UseCaseConfig, env: EnvironmentConfig) -> str:
    """Where the environment file maps `data.model_input`: a parquet path, which
    may carry a scheme (T2). A config of another entity than the environment's is refused
    first (`check_entity`): the sidecar's hashes do not tell two entities' tables apart."""
    check_entity(cfg, env)
    name = cfg.data.model_input
    if name is None:
        raise ValueError(
            f"the config {cfg.use_case!r} sets no data.model_input: name the model input to "
            "save there"
        )
    if name not in env.sources:
        raise ValueError(
            f"the environment file maps no source {name!r}; add the model input's path under "
            "sources"
        )
    source = env.sources[name]
    if source.format != "parquet":
        raise ValueError(f"model input {name!r} must be a parquet source, not {source.format!r}")
    return source.path


def save_model_input(
    cfgs: UseCaseConfig | list[UseCaseConfig],
    env: EnvironmentConfig,
    spark: SparkSession,
) -> str:
    """The panel of the configs (one, or a list sharing one data definition) written as the
    model input at the path the environment file maps for `data.model_input`, partitioned by
    period, with `_model_input.json`; the path written. The configs freeze here (D-125)."""
    cfgs = [cfgs] if isinstance(cfgs, UseCaseConfig) else list(cfgs)
    if not cfgs:
        raise ValueError("save_model_input needs at least one config")
    path = _model_input_path(cfgs[0], env)
    _check_overwrite(path, cfgs, spark)
    table, log, meta = load_panel(cfgs, env, spark)
    feature_names = feature_source_names(cfgs[0])  # every config shares them
    for cfg in cfgs:  # a column clash on the read side fails here, not at every later read
        read_side_columns(table.columns, meta["targets"], cfg.use_case, feature_names)
    # The folder, whole, whatever the session's partition overwrite mode: a dynamic overwrite
    # would keep the earlier sidecar and the periods this table lacks.
    writer = table.write.mode("overwrite").option("partitionOverwriteMode", "static")
    writer.partitionBy("period").parquet(spark_path(path))
    metadata = {
        "schema_version": MODEL_INPUT_SCHEMA_VERSION,
        "framework_version": __version__,
        "written_at": utc_now(),
        "entity": cfgs[0].entity,
        "model_input": cfgs[0].data.model_input,
        "use_cases": [cfg.use_case for cfg in cfgs],
        **meta,
        "columns": table.columns,
        "log": log,
    }
    file = f"{path}/{METADATA_FILE}"
    transport.write_bytes(spark, file, json_text(metadata, file).encode())
    print(f"model input saved: {path} ({', '.join(metadata['use_cases'])})")
    return path


def _check_overwrite(path: str, cfgs: list[UseCaseConfig], spark: SparkSession) -> None:
    """A save is refused before anything is written, since the folder is rewritten whole, when
    the folder holds files but no sidecar (another dataset, or a save that failed), or a table
    of a newer schema, of another entity (D-034: two entities' data never mix) or with a use
    case the configs lack, whose target a shared table would silently lose. The sidecar is read
    through the transport."""
    file = f"{path}/{METADATA_FILE}"
    if not transport.exists(spark, file):
        if transport.list_names(spark, path):
            raise ValueError(
                f"{path} is not empty and has no {METADATA_FILE}: another dataset, or a save that "
                f"failed. Correct the path of {cfgs[0].data.model_input} in the environment file, "
                "or remove the folder when it is a failed save"
            )
        return
    metadata = _read_metadata(spark, file)
    if metadata.get("schema_version", 0) > MODEL_INPUT_SCHEMA_VERSION:
        raise ValueError(
            f"model input at {path} has schema_version {metadata['schema_version']} (written by "
            f"framework {metadata.get('framework_version')}), newer than this version's "
            f"{MODEL_INPUT_SCHEMA_VERSION}: raise the use case's framework pin, or map "
            f"{cfgs[0].data.model_input} to another path in the environment file"
        )
    if "use_cases" not in metadata:  # an older schema: the rebuild is the migration until 1.0
        raise ValueError(
            f"{file} lists no use_cases (an older model input): remove the folder, then save "
            "with every config that shares it"
        )
    _check_same_entity(path, metadata, cfgs[0])
    dropped = [name for name in metadata["use_cases"] if name not in {c.use_case for c in cfgs}]
    if dropped:
        raise ValueError(
            f"model input at {path} also holds the use cases {dropped}; saving without them "
            "would drop their targets: save with every config that shares it (the Target "
            "Factory notebook's CONFIGS, or `run a.yml b.yml --stages target_factory`), or "
            "remove the folder first when a use case really leaves it"
        )


def _read_metadata(spark: SparkSession, file: str) -> dict:
    """The sidecar `file` through the transport; one that is not valid JSON fails naming it."""
    try:
        return json.loads(transport.read_bytes(spark, file))
    except ValueError as err:  # JSONDecodeError and UnicodeDecodeError both are
        raise ValueError(
            f"{file} is not valid JSON ({err}): remove the folder, then save the model input again "
            "with every config that shares it"
        ) from err


def _check_same_entity(path: str, metadata: dict, cfg: UseCaseConfig) -> None:
    """The saved table holds the config's entity: an environment file copied from another
    entity's, with the model input's path left unchanged, would mix two entities' data (D-034)."""
    if metadata["entity"] != cfg.entity:
        raise ValueError(
            f"model input at {path} holds entity {metadata['entity']!r}, the config is for "
            f"{cfg.entity!r}: map {cfg.data.model_input} to this entity's own path in the "
            "environment file"
        )


def read_model_input_metadata(
    cfg: UseCaseConfig, env: EnvironmentConfig, spark: SparkSession
) -> dict:
    """The saved model input's metadata, checked in order: a missing table, another schema or
    hash version, another entity (which names the environment file's path instead), another
    join definition (the feature sources, the keys, the period), a use case the table lacks,
    another target spec for it, a target source ending before the last labelled period's labels
    are known, or periods not covering the window's first to the last labelled period
    (`last_labelled_period`) fail naming `save_model_input`. A changed
    eligibility, window, split or candidate list is derived on read and never refused. The
    sidecar is read through `spark` (the transport)."""
    path = _model_input_path(cfg, env)
    if not transport.exists(spark, f"{path}/{METADATA_FILE}"):
        raise ValueError(
            f"no model input at {path}: save it with save_model_input (the Target Factory "
            "notebook, or `run --stages target_factory`)"
        )
    metadata = _read_metadata(spark, f"{path}/{METADATA_FILE}")
    if metadata.get("schema_version") != MODEL_INPUT_SCHEMA_VERSION:
        # A model input is shared by several use cases: name the writer, so an older pin does
        # not rebuild over a newer table (D-125).
        raise ValueError(
            f"model input at {path} has schema_version {metadata.get('schema_version')} "
            f"(written by framework {metadata.get('framework_version')}); this version reads "
            f"{MODEL_INPUT_SCHEMA_VERSION}: rebuild it with save_model_input, or raise the use "
            "case's framework pin when it is newer"
        )
    if metadata["hash_version"] != HASH_VERSION:
        raise ValueError(
            f"model input at {path} was hashed with hash_version {metadata['hash_version']}, "
            f"this version uses {HASH_VERSION}; rebuild it with save_model_input"
        )
    _check_same_entity(path, metadata, cfg)
    _check_join_definition(metadata, cfg, path)
    _check_target(metadata, cfg, path)
    _check_periods(metadata, cfg, path)
    return metadata


def find_saved_model_input(
    cfgs: list[UseCaseConfig], env: EnvironmentConfig, spark: SparkSession
) -> str | None:
    """The path of the saved model input the configs share when every one of them accepts it
    (`read_model_input_metadata`), else None with the first refusal printed. Catching it hides
    nothing: the caller saves next, and what a save cannot repair `save_model_input` refuses."""
    try:
        for cfg in cfgs:
            read_model_input_metadata(cfg, env, spark)
    except ValueError as refusal:
        print(f"no saved model input to keep: {refusal}")
        return None
    path = _model_input_path(cfgs[0], env)
    print(f"model input kept: {path}; `--stages target_factory` rebuilds it")
    return path


def _check_join_definition(metadata: dict, cfg: UseCaseConfig, path: str) -> None:
    """The table was joined from the config's definition (`join_definition`: the feature
    sources, the keys, the period)."""
    for field, mine in join_definition(cfg).items():
        if metadata[field] != mine:
            raise ValueError(
                f"model input at {path} was built with {field} {metadata[field]}, the config "
                f"{cfg.use_case!r} has {mine}; rebuild it with save_model_input"
            )


def _check_target(metadata: dict, cfg: UseCaseConfig, path: str) -> None:
    """The table carries the use case's target, built from the config's target spec, and its
    target source reached far enough for the config's last labelled period to be labelled."""
    targets = metadata["targets"]
    if cfg.use_case not in targets:
        raise ValueError(
            f"model input at {path} has no target for use case {cfg.use_case!r}; its use cases: "
            f"{metadata['use_cases']}; save it with save_model_input for every config together"
        )
    if targets[cfg.use_case]["target_spec_hash"] != target_spec_hash(cfg):
        built_by = metadata["framework_version"]
        by = "" if built_by == __version__ else f" (by {built_by}, this is {__version__})"
        raise ValueError(
            f"model input at {path}: the target of {cfg.use_case!r} was built from another "
            f"target spec{by}; rebuild it with save_model_input"
        )
    _check_labels_reach(targets[cfg.use_case], cfg, path)


def _check_labels_reach(target: dict, cfg: UseCaseConfig, path: str) -> None:
    """The labels of the target source the table was built from reach the last labelled period
    (`last_labelled_period`: the validation period, or the window's last in an EDA-only config):
    a built target's source ends w periods later or more, an upstream target has its last known
    label there or later; the refusal names the field used."""
    spec, upstream = period_spec(cfg), target["upstream"]
    w = 0 if upstream else cfg.time.target_window
    last, field = last_labelled_period(cfg)
    target_last = date.fromisoformat(target["target_last"])
    if spec.index(last) + w > spec.index(target_last):
        known_until = spec.from_index(spec.index(target_last) - w)
        needed = spec.from_index(spec.index(last) + w)
        raise ValueError(
            f"model input at {path}: the target source of {cfg.use_case!r} "
            f"{'has its last known label in' if upstream else 'ends at'} "
            f"{spec.label(target_last)}, so labels are known up to {spec.label(known_until)}; "
            f"{field} {spec.label(last)} needs it to reach {spec.label(needed)}; "
            "rebuild it with save_model_input"
        )


def _check_periods(metadata: dict, cfg: UseCaseConfig, path: str) -> None:
    """The saved periods cover the window's first to the last labelled period (the validation
    period, or the window's last in an EDA-only config). The labels sort chronologically
    (`YYYY-MM`, `YYYY-Www`, `YYYY-MM-DD`), so they compare as strings."""
    spec, saved = period_spec(cfg), metadata["periods"]
    first = spec.label(cfg.time.observation_window.first)
    last, field = last_labelled_period(cfg)
    if saved["first"] > first or saved["last"] < spec.label(last):
        raise ValueError(
            f"model input at {path} covers the periods {saved['first']} … {saved['last']}, not "
            f"{first} (time.observation_window.first) … {spec.label(last)} ({field}); "
            "rebuild it with save_model_input"
        )


def saved_candidates(cfg: UseCaseConfig, env: EnvironmentConfig) -> list[str] | None:
    """The candidate list the saved model input gives the config, for the audit log's feature
    decisions, resolved from the sidecar's columns dropped and renamed as `prepare_panel` does
    (`read_side_columns`; no Spark job, the sidecar read through `env.spark`'s session); None
    when the config names no model input or none is saved yet; a model input the environment
    doesn't map, or one the config can't read, fails loud."""
    if cfg.data.model_input is None:
        return None
    spark = get_spark_session(env)
    if not transport.exists(spark, f"{_model_input_path(cfg, env)}/{METADATA_FILE}"):
        return None
    metadata = read_model_input_metadata(cfg, env, spark)
    check_patterns_match(metadata["columns"], cfg)
    _, _, columns, lineage = read_side_columns(
        metadata["columns"], metadata["targets"], cfg.use_case, feature_source_names(cfg)
    )
    return resolve_candidates(columns, cfg, lineage)


def read_model_input(
    cfg: UseCaseConfig, env: EnvironmentConfig, spark: SparkSession
) -> tuple[DataFrame, list[dict], dict]:
    """The saved model input read lazily (the sidecar's columns, `period` cast to a date) and
    prepared for the config (`prepare_panel`, whose columns it returns), with the join log it was
    saved with followed by the preparation's log, and the preparation's meta."""
    metadata = read_model_input_metadata(cfg, env, spark)
    saved = spark.read.parquet(spark_path(_model_input_path(cfg, env)))
    # The partition column comes back as a date only while Spark's partition type inference is
    # on (its default); cast, so a session without it gives the same frames.
    panel = saved.withColumn("period", F.col("period").cast("date")).select(metadata["columns"])
    print(f"model input read: {metadata['model_input']} for {metadata['use_cases']}, "
          f"written {metadata['written_at']} by core_modelling "
          f"{metadata['framework_version']}")  # fmt: skip
    panel, log, meta = prepare_panel(panel, cfg, metadata["targets"])
    return panel, [*metadata["log"], *log], meta
