"""Environment adapter: the one seam between framework logic and where it runs (laptop vs bank).

Framework code never checks where it runs; it asks this module, and the environment file decides
(`conf/local/environment.yml`, gitignored; the example is `conf/base/environment.example.yml`,
D-130). The file has its own schema, so a modelling setting can't hide in it: the one entity it
serves, the Spark settings, the storage roots, the physical source behind every logical name, the
collect budget, the model libraries' thread count, the scores table's names and the report theme.
From it come the Spark session, source reading and path construction; `check_entity` refuses a
config of another entity. `roots.data` is the workspace's disk;
`roots.shared` holds what leaves the workspace (registered versions, published scores), and files
move there through `transport.py` (D-144); `roots.production` is reserved for M3.

The adapter keeps its own `extra="forbid"` base instead of importing `config.schema.StrictModel`:
its schema must not build on the config schema, so an environment fact can never be validated as
a modelling setting or the reverse. The shared pieces are the version-migration mechanics in
`config.migrations`, the name rule for an entity and, for the paths, the config's use case and
data-definition hash.
"""

import os
import re
import sys
from collections.abc import Callable
from typing import Annotated, Literal, Self

import yaml
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    field_validator,
    model_validator,
)
from pyspark.sql import DataFrame, SparkSession

from core_modelling.config.identities import data_definition_hash, short
from core_modelling.config.migrations import migrate
from core_modelling.config.schema import UseCaseConfig, check_entity_name

ENVIRONMENT_VARIABLE = "CORE_MODELLING_ENVIRONMENT"
ENVIRONMENT_SCHEMA_VERSION = 1
ENVIRONMENT_MIGRATIONS: dict[int, Callable[[dict], dict]] = {}
# A path that opens with any scheme (`hdfs://`, `file://`, `s3a://`…); without one it is the
# workspace's disk (D-144 (b)).
_HAS_SCHEME = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*://")
# Spark keys the file sets through a named field, and the ones the framework fixes.
NAMED_SPARK_KEYS = {
    "spark.master": "master",
    "spark.driver.memory": "driver_memory",
    "spark.sql.shuffle.partitions": "shuffle_partitions",
    "spark.sql.session.timeZone": "time_zone",
}
FIXED_SPARK_KEYS = {
    "spark.app.name",
    "spark.sql.execution.arrow.pyspark.enabled",
    "spark.sql.execution.arrow.pyspark.fallback.enabled",
    "spark.sql.ansi.enabled",
    "spark.ui.enabled",
}
# Settings fixed when the driver's JVM launches, by key prefix (T60)
LAUNCH_KEYS = ("spark.driver.memory", "spark.driver.extra")


def _check_absolute(path: str) -> str:
    """`path` unchanged when absolute or a URI; a relative one would resolve against the working
    directory (T5)."""
    if not (path.startswith("/") or _HAS_SCHEME.match(path)):
        raise ValueError(f"{path!r} must be absolute or a URI (scheme://...), not relative")
    return path


AbsolutePath = Annotated[str, AfterValidator(_check_absolute)]


class SparkSettings(BaseModel):
    """The Spark session's settings; `extra` holds any other `spark.*` key verbatim."""

    model_config = ConfigDict(extra="forbid")
    master: str = "local[*]"
    driver_memory: str = "2g"
    shuffle_partitions: int = 8
    time_zone: str = "UTC"
    extra: dict[str, str] = {}
    # Where scoring and the encoding shares run (D-144 (d)): not a Spark key, enters no hash.
    python_on: Literal["driver", "executors"] = "driver"

    @field_validator("extra")
    @classmethod
    def _check_extra_keys(cls, value: dict[str, str]) -> dict[str, str]:
        """A key with a named field, or one the framework fixes, can't be set through `extra`."""
        for key in value:
            if key in NAMED_SPARK_KEYS:
                raise ValueError(
                    f"spark.extra {key!r}: use the named field {NAMED_SPARK_KEYS[key]!r}"
                )
            if key in FIXED_SPARK_KEYS:
                raise ValueError(f"spark.extra {key!r} is fixed by the framework")
        return value


class Roots(BaseModel):
    """Storage roots, each carrying the layers of data/README.md: `data` the workspace's disk,
    `shared` what leaves it (null: `data`), `production` reserved for M3."""

    model_config = ConfigDict(extra="forbid")
    data: AbsolutePath
    shared: AbsolutePath | None = None
    production: AbsolutePath | None = None

    @model_validator(mode="before")
    @classmethod
    def _refuse_registered(cls, data: object) -> object:
        """Refuse the removed `registered` key by name, also with a null value."""
        if isinstance(data, dict) and "registered" in data:
            raise ValueError(
                "roots.registered is gone: registered versions live under roots.shared "
                "(<shared>/<use_case>/06_models); delete the key and use roots.shared"
            )
        return data

    @field_validator("data")
    @classmethod
    def _check_data_on_disk(cls, value: str) -> str:
        """Refuse a URI: the local tier is read with pathlib, which cannot read one (T2)."""
        if _HAS_SCHEME.match(value):
            raise ValueError(
                f"roots.data {value!r}: the data root is the workspace's disk and takes a path, "
                "not a URI; put what is shared under roots.shared"
            )
        return value

    @field_validator("production")
    @classmethod
    def _check_production_null(cls, value: str | None) -> str | None:
        """Refuse a production root: nothing reads it, so a value would be ignored."""
        if value is not None:
            raise ValueError(
                f"roots.production {value!r}: reserved for M3; nothing reads it, leave it null"
            )
        return value


class Source(BaseModel):
    """One physical source: parquet at `path` or a Hive `table` (the feature store: OD-26)."""

    model_config = ConfigDict(extra="forbid")
    format: Literal["parquet", "table"]
    path: AbsolutePath | None = None
    table: str | None = None

    @model_validator(mode="after")
    def _check_locator(self) -> Self:
        """A parquet source takes `path`, a table source takes `table`, never the other."""
        needed, other = ("path", "table") if self.format == "parquet" else ("table", "path")
        if getattr(self, needed) is None:
            raise ValueError(f"a {self.format} source needs `{needed}`")
        if getattr(self, other) is not None:
            raise ValueError(f"a {self.format} source takes `{needed}`, not `{other}`")
        return self


class ScoreSettings(BaseModel):
    """The published scores table's names from inside the bank: the id column and the value of
    its `source` column. Inference owns the scores schema (docs/components/inference.md)."""

    model_config = ConfigDict(extra="forbid")
    id_column: str = "cif_id"
    source: str | None = None


class EnvironmentConfig(BaseModel):
    """The environment file (D-130): where the framework runs, never what the model is."""

    model_config = ConfigDict(extra="forbid")
    schema_version: int
    entity: str  # the one entity whose data the roots and sources hold (D-034)
    spark: SparkSettings = SparkSettings()
    roots: Roots
    sources: dict[str, Source] = {}  # logical name → physical source
    collect_budget_gb: Annotated[float, Field(gt=0)] = 1.5
    # The model libraries' threads in Training's search, fits and predicts; None: the machine's
    # cores, which on a shared node or in a container may be more than the run is given. Strict:
    # `true` or "4" would otherwise be taken as a count
    threads: Annotated[int, Field(strict=True, gt=0)] | None = None
    scores: ScoreSettings = ScoreSettings()
    theme: str | None = None

    @model_validator(mode="before")
    @classmethod
    def _refuse_sources_by_entity(cls, data: object) -> object:
        """Refuse `sources` keyed by entity (an entry whose values are all mappings) by name: the
        file now names one `entity` and lists its sources flat."""
        sources = data.get("sources") if isinstance(data, dict) else None
        nested = isinstance(sources, dict) and any(
            isinstance(entry, dict) and entry and all(isinstance(v, dict) for v in entry.values())
            for entry in sources.values()
        )
        if nested:
            raise ValueError(
                "sources are no longer keyed by entity (0.8.0): the file names one entity, as "
                "`entity: <name>` at its top, and lists its sources flat, `sources.<logical "
                "name>: {format, path | table}`; another entity is another environment file"
            )
        return data

    @field_validator("entity")
    @classmethod
    def _check_entity_name(cls, value: str) -> str:
        """The config's name rule for an entity (`check_entity_name`)."""
        return check_entity_name(value)

    @field_validator("theme")
    @classmethod
    def _check_theme_null(cls, value: str | None) -> str | None:
        """Refuse a theme: nothing reads it yet, so a value would be ignored without a word."""
        if value is not None:
            raise ValueError(
                f"theme {value!r}: the report theme is not built yet (reports use the neutral "
                "theme); leave theme null"
            )
        return value


def load_environment(path: str | None = None) -> EnvironmentConfig:
    """The environment file at `path`, else at `$CORE_MODELLING_ENVIRONMENT`; neither fails loud."""
    path = path or os.environ.get(ENVIRONMENT_VARIABLE)
    if not path:
        raise ValueError(
            "no environment file: pass its path or set the "
            f"{ENVIRONMENT_VARIABLE} variable (conf/local/environment.yml, D-130)"
        )
    with open(path) as file:  # a local file: conf/local/ is never on HDFS
        data = yaml.safe_load(file)
    if not isinstance(data, dict):
        raise ValueError(
            f"environment file {path} must be a YAML mapping, got {type(data).__name__}"
        )
    data = migrate(data, ENVIRONMENT_MIGRATIONS, ENVIRONMENT_SCHEMA_VERSION, "environment file")
    try:
        return EnvironmentConfig.model_validate(data)
    except ValidationError as exc:
        raise ValueError(f"environment file {path}: {exc}") from exc


def _spark_settings(spark: SparkSettings) -> dict[str, str]:
    """The session's settings by Spark key: the file's, the framework's fixed ones, then `extra`."""
    return {
        "spark.master": spark.master,
        "spark.app.name": "core_modelling",
        "spark.driver.memory": spark.driver_memory,
        "spark.sql.shuffle.partitions": str(spark.shuffle_partitions),
        "spark.sql.session.timeZone": spark.time_zone,
        "spark.sql.execution.arrow.pyspark.enabled": "true",
        # Without this, a failing Arrow conversion silently falls back to the slow path.
        "spark.sql.execution.arrow.pyspark.fallback.enabled": "false",
        # Scoring's type conversions, and a cast in an eligibility condition, take a value that
        # does not parse as null, which is counted; ANSI mode would raise instead.
        "spark.sql.ansi.enabled": "false",
        "spark.ui.enabled": "false",  # no port clashes between parallel runs
        **spark.extra,
    }


def _running_value(session: SparkSession, key: str) -> str | None:
    """The running session's value of `key`. A setting fixed when the driver's JVM launched is
    read from the JVM's system properties: the session's conf repeats what the builder asked,
    also where `PYSPARK_SUBMIT_ARGS` or an earlier session of the process decided another value
    (T60). A `spark.sql.*` key comes from the runtime conf, any other from the SparkConf."""
    if key.startswith(LAUNCH_KEYS):
        launched = session._jvm.java.lang.System.getProperty(key)
        if launched is not None:
            return launched
    if key.startswith("spark.sql."):
        return session.conf.get(key, None)
    return session.sparkContext.getConf().get(key)


def _setting_differences(session: SparkSession, settings: dict[str, str]) -> list[str]:
    """One line per setting the session runs with another value than `settings` asks."""
    running = {key: _running_value(session, key) for key in settings}
    return [
        f"{key}: running {running[key]!r}, requested {value!r}"
        for key, value in settings.items()
        if running[key] != value
    ]


def get_spark_session(env: EnvironmentConfig) -> SparkSession:
    """The Spark session with `env.spark`'s settings: created when none is active, else the active
    one. Either way every setting must match the file's: a difference fails loud, never reuses
    quietly (D-100 (c)), and a session just created that differs is stopped first."""
    settings = _spark_settings(env.spark)
    # getActiveSession() is thread-local; the one process-wide handle in PySpark 3.5 is this
    # private attribute, set at creation and cleared by stop().
    session = SparkSession._instantiatedSession
    created = session is None
    if created:
        if env.spark.master.startswith("local"):
            # PySpark 3.5 starts a local master's Python workers with `python3` from the PATH
            # unless this variable names one (T40). They must be the driver's interpreter, or
            # scoring inside Spark cannot import the model libraries. A cluster decides its own.
            os.environ.setdefault("PYSPARK_PYTHON", sys.executable)
        session = SparkSession.builder.config(map=settings).getOrCreate()
    differences = _setting_differences(session, settings)
    if differences and created:
        session.stop()
        submit_args = os.environ.get("PYSPARK_SUBMIT_ARGS")
        raise RuntimeError(
            "the driver's JVM was launched with other settings than the environment file asks. "
            "They are decided where it launches (PYSPARK_SUBMIT_ARGS, here "
            f"{submit_args!r}; spark-defaults.conf; an earlier session of this process): change "
            "them there or in the file, and restart the kernel:\n  " + "\n  ".join(differences)
        )
    if differences:
        raise RuntimeError(
            "a Spark session is already running with other settings; stop it (spark.stop()) "
            "or restart the kernel before changing them:\n  " + "\n  ".join(differences)
        )
    _check_shared_file_system(session, env.roots.shared)
    return session


def _check_shared_file_system(session: SparkSession, shared: str | None) -> None:
    """Refuse a `roots.shared` without a scheme when the session's default file system is not
    the disk: there a bare path resolves on that file system, so the file must say which (D-144)."""
    if shared is None or _HAS_SCHEME.match(shared):
        return
    default_fs = session._jsc.hadoopConfiguration().get("fs.defaultFS")
    if not default_fs.startswith("file:"):
        raise ValueError(
            f"roots.shared {shared!r} has no scheme, and the session's default file system is "
            f"{default_fs!r}: write file://{shared} for the workspace's disk or "
            f"hdfs://<namenode>{shared} for HDFS"
        )


def check_entity(cfg: UseCaseConfig, env: EnvironmentConfig) -> None:
    """Refuse a config of another entity than the environment file's: its sources and roots
    hold that entity's data only, and data is never merged across entities (D-034)."""
    if cfg.entity != env.entity:
        raise ValueError(
            f"the config {cfg.use_case!r} is for entity {cfg.entity!r}, the environment file for "
            f"{env.entity!r}: use the environment file of entity {cfg.entity!r}"
        )


def find_source(env: EnvironmentConfig, name: str) -> Source:
    """`env.sources[name]`; an unknown name fails naming the known ones."""
    if name not in env.sources:
        raise ValueError(f"unknown source {name!r}: the environment file has {sorted(env.sources)}")
    return env.sources[name]


def read_source(spark: SparkSession, env: EnvironmentConfig, name: str) -> DataFrame:
    """The logical source `name` as a Spark DataFrame, as the environment maps it."""
    source = find_source(env, name)
    if source.format == "parquet":
        return spark.read.parquet(spark_path(source.path))
    return spark.table(source.table)


def spark_path(path: str) -> str:
    """`path` as Spark and Hadoop must see it: a URI unchanged, a path without a scheme with
    `file://` in front, since inside the bank a bare path resolves on HDFS (D-144 (b))."""
    return path if _HAS_SCHEME.match(path) else f"file://{_check_absolute(path)}"


def data_path(env: EnvironmentConfig, use_case: str, layer: str, *parts: str) -> str:
    """`<roots.data>/<use_case>/<layer>/<parts…>`, the arguments in that order: no entity segment,
    since the root is one entity's area (D-136). The use case is lower-cased, so names differing
    only in case share one folder on every file system; joined as text, like `shared_path`."""
    return _join_path(env.roots.data, use_case, layer, parts)


def shared_path(env: EnvironmentConfig, use_case: str, layer: str, *parts: str) -> str:
    """`<roots.shared>/<use_case>/<layer>/<parts…>`, in `data_path`'s shape; `roots.data` when
    `roots.shared` is null."""
    return _join_path(env.roots.shared or env.roots.data, use_case, layer, parts)


def _join_path(root: str, use_case: str, layer: str, parts: tuple[str, ...]) -> str:
    """`root/use_case/layer/parts…` joined as text, so that an `hdfs://` root survives (T2), the
    use case lower-cased."""
    return "/".join([root.rstrip("/"), use_case.lower(), layer, *parts])


def registered_dir(env: EnvironmentConfig, use_case: str, *parts: str) -> str:
    """`<shared>/<use_case>/06_models`, where the registered versions (`v003`, …) sit."""
    return shared_path(env, use_case, "06_models", *parts)


def scores_dir(env: EnvironmentConfig, use_case: str, *parts: str) -> str:
    """`<shared>/<use_case>/07_model_output`, where the scoring batches sit."""
    return shared_path(env, use_case, "07_model_output", *parts)


def feature_dir(env: EnvironmentConfig, cfg: UseCaseConfig, *parts: str) -> str:
    """`<use_case>/04_feature/<ddh>`, the folder of one data definition, or a folder in it
    (`decisions`, `eda`, `feature_checks`; the ledger sits in it). The entity enters only through
    the hash."""
    definition = short(data_definition_hash(cfg))
    return data_path(env, cfg.use_case, "04_feature", definition, *parts)


def audit_log_dir(env: EnvironmentConfig, cfg: UseCaseConfig) -> str:
    """Where the decision audit log of one use case and data definition lives."""
    return feature_dir(env, cfg, "decisions")


def models_dir(env: EnvironmentConfig, cfg: UseCaseConfig, *parts: str) -> str:
    """`<use_case>/06_models`, the runs of every data definition of the use case side by side, or
    a folder in it (`r007`, its `bundle`, …): no data-definition segment, since a run's
    `run.json` records the hashes it was built from (D-136, D-139)."""
    return data_path(env, cfg.use_case, "06_models", *parts)
