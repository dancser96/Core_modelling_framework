"""Environment adapter: the environment file, Spark session, source reading and paths (D-130)."""

import os
import subprocess
import sys
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest
from pydantic import ValidationError
from pyspark.sql import SparkSession

from core_modelling.config import UseCaseConfig
from core_modelling.config.identities import data_definition_hash, short
from core_modelling.environment import (
    ENVIRONMENT_MIGRATIONS,
    ENVIRONMENT_VARIABLE,
    EnvironmentConfig,
    Roots,
    ScoreSettings,
    Source,
    SparkSettings,
    _running_value,
    _spark_settings,
    audit_log_dir,
    check_entity,
    data_path,
    feature_dir,
    get_spark_session,
    load_environment,
    models_dir,
    read_source,
    registered_dir,
    scores_dir,
    shared_path,
    spark_path,
)
from synthetic.checks.mart import snapshot_columns
from synthetic.output import read_output

EXAMPLE = Path(__file__).resolve().parents[1] / "conf" / "base" / "environment.example.yml"
ENTITY = "entity_a"


def _write_environment(folder: Path, text: str) -> str:
    """`text` written as `folder/environment.yml`; its path."""
    file = folder / "environment.yml"
    file.write_text(text)
    return str(file)


def test_example_file_loads_once_its_placeholders_are_filled(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The example loads by path and through the variable: the local defaults and every source."""
    path = _write_environment(
        tmp_path, EXAMPLE.read_text().replace("/ABSOLUTE/PATH", str(tmp_path))
    )
    env = load_environment(path)
    assert env.schema_version == 1 and env.entity == ENTITY and env.spark == SparkSettings()
    assert env.roots == Roots(data=f"{tmp_path}/data")
    assert sorted(env.sources) == [
        "retail_acquisition_input",
        "retail_fs_extract",
        "retail_holdings",
        "retail_mart",
    ]
    assert env.sources["retail_mart"].path == f"{tmp_path}/data/01_raw/synthetic_dev/mart"
    assert (env.collect_budget_gb, env.theme, env.threads) == (1.5, None, None)
    assert env.scores == ScoreSettings(id_column="cif_id", source=None)
    assert env.spark.python_on == "driver" and env.roots.shared is None
    monkeypatch.setenv(ENVIRONMENT_VARIABLE, path)
    assert load_environment() == env


def test_new_keys_refuse_wrong_values() -> None:
    """`python_on` takes driver or executors; `roots.production` takes no value until M3;
    `roots.data` takes no URI."""
    with pytest.raises(ValidationError, match="Input should be 'driver' or 'executors'"):
        SparkSettings(python_on="cluster")
    with pytest.raises(ValidationError, match="reserved for M3"):
        Roots(data="/data", production="/production")
    with pytest.raises(ValidationError, match="takes a path, not a URI.*roots.shared"):
        Roots(data="hdfs://namenode/data")


def test_spark_path_prefixes_only_a_bare_path() -> None:
    """A URI reaches Spark unchanged; a path without a scheme gets `file://` (D-144 (b))."""
    assert spark_path("hdfs://namenode/shared/x") == "hdfs://namenode/shared/x"
    assert spark_path("file:///data/x") == "file:///data/x"
    assert spark_path("/data/x") == "file:///data/x"


def test_load_environment_fails_loud(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Neither a path nor the variable, a non-mapping file, a missing schema_version, an unknown
    key and a relative parquet path each fail naming the problem."""
    monkeypatch.delenv(ENVIRONMENT_VARIABLE, raising=False)
    with pytest.raises(ValueError, match=ENVIRONMENT_VARIABLE):
        load_environment()
    path = _write_environment(tmp_path, "- a list\n")
    with pytest.raises(ValueError, match="environment.yml must be a YAML mapping, got list"):
        load_environment(path)
    path = _write_environment(tmp_path, f"roots: {{data: {tmp_path}}}\n")
    with pytest.raises(ValueError, match="environment file needs an integer schema_version"):
        load_environment(path)
    head = f"schema_version: 1\nentity: {ENTITY}\nroots: {{data: {tmp_path}}}\n"
    path = _write_environment(tmp_path, head + "training: {max_iter: 5}\n")
    with pytest.raises(ValueError, match="training\n  Extra inputs are not permitted"):
        load_environment(path)
    relative = {"format": "parquet", "path": "data/01_raw/synthetic_dev/mart"}
    path = _write_environment(tmp_path, head + f"sources: {{retail_mart: {relative}}}\n")
    with pytest.raises(ValueError, match="must be absolute or a URI"):
        load_environment(path)


def test_old_environment_file_migrates_with_a_warning(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A version-0 environment file loads through its migration and warns; without one it fails
    naming it (CLAUDE.md §2)."""
    old_file = f"schema_version: 0\nentity: {ENTITY}\ndata_root: {tmp_path}\n"
    path = _write_environment(tmp_path, old_file)

    def nest_data_root(old: dict) -> dict:
        """The dummy 0 → 1 migration."""
        roots = {"data": old.pop("data_root")}
        return {**old, "roots": roots, "schema_version": 1}

    with pytest.raises(ValueError, match="no migration from environment file schema_version 0"):
        load_environment(path)
    monkeypatch.setitem(ENVIRONMENT_MIGRATIONS, 0, nest_data_root)
    with pytest.warns(FutureWarning, match="environment file schema_version 0 is deprecated"):
        env = load_environment(path)
    assert env.roots.data == str(tmp_path)


def test_check_entity_refuses_a_config_of_another_entity(cc_config: UseCaseConfig) -> None:
    """A config runs only with its own entity's environment file: the message names both
    entities and the file to use (D-034)."""
    roots = Roots(data="/data")
    check_entity(cc_config, EnvironmentConfig(schema_version=1, entity=ENTITY, roots=roots))
    other = EnvironmentConfig(schema_version=1, entity="entity_b", roots=roots)
    with pytest.raises(ValueError, match="entity 'entity_a', the environment file for 'entity_b'"):
        check_entity(cc_config, other)


def test_source_takes_the_locator_of_its_format() -> None:
    """A table source has no `path`, a parquet source no `table`; the feature store is not a format
    yet (OD-26)."""
    with pytest.raises(ValidationError, match="a table source takes `table`, not `path`"):
        Source(format="table", table="db.t", path="/x")
    with pytest.raises(ValidationError, match="a parquet source needs `path`"):
        Source(format="parquet", table="db.t")
    with pytest.raises(ValidationError, match="Input should be 'parquet' or 'table'"):
        Source(format="feature_store")


def test_a_theme_is_refused_until_it_is_built() -> None:
    """Nothing reads `theme` yet, so a value would be ignored; null loads."""
    with pytest.raises(
        ValidationError, match="the report theme is not built yet.*leave theme null"
    ):
        EnvironmentConfig(
            schema_version=1, entity=ENTITY, roots=Roots(data="/data"), theme="corporate.yml"
        )
    assert (
        EnvironmentConfig(schema_version=1, entity=ENTITY, roots=Roots(data="/data")).theme is None
    )


def test_threads_is_an_optional_positive_count(tmp_path: Path) -> None:
    """The file may set the model libraries' thread count; absent it is None (the machine's
    cores), and a count below one is refused, as are a boolean and a quoted number."""
    head = f"schema_version: 1\nentity: {ENTITY}\nroots: {{data: {tmp_path}}}\n"
    assert load_environment(_write_environment(tmp_path, head + "threads: 4\n")).threads == 4
    assert load_environment(_write_environment(tmp_path, head)).threads is None
    with pytest.raises(ValueError, match="threads\n  Input should be greater than 0"):
        load_environment(_write_environment(tmp_path, head + "threads: 0\n"))
    for value in ("true", '"4"', "2.0"):
        with pytest.raises(ValueError, match="threads\n  Input should be a valid integer"):
            load_environment(_write_environment(tmp_path, head + f"threads: {value}\n"))


def test_spark_extra_refuses_named_and_fixed_keys() -> None:
    """A key with a named field, or one the framework fixes, is refused with the way to set it."""
    with pytest.raises(ValidationError, match="use the named field 'shuffle_partitions'"):
        SparkSettings(extra={"spark.sql.shuffle.partitions": "4"})
    with pytest.raises(ValidationError, match="'spark.ui.enabled' is fixed by the framework"):
        SparkSettings(extra={"spark.ui.enabled": "true"})
    assert SparkSettings(extra={"spark.sql.adaptive.enabled": "false"}).extra


def test_read_source_reads_the_written_mart(
    spark: SparkSession, unit_env: EnvironmentConfig, unit_output: tuple[str, dict]
) -> None:
    """The unit mart read through the environment: every month of the synthetic data, every
    row, the snapshot's columns (Spark puts the partition column last) and the written types."""
    sdf = read_source(spark, unit_env, "retail_mart")
    assert sdf.select("snapshot_month").distinct().count() == 24
    assert sdf.count() == len(read_output(unit_output[0], "mart", ["client_id"]))
    snapshot = snapshot_columns()
    assert sdf.columns == [c for c in snapshot if c != "snapshot_month"] + ["snapshot_month"]
    types = dict(sdf.dtypes)
    assert {t for c, t in types.items() if c.endswith("_flag")} == {"int"}
    assert (types["cc_limit"], types["snapshot_month"]) == ("decimal(18,2)", "date")


def test_read_source_fails_loud(spark: SparkSession, unit_env: EnvironmentConfig) -> None:
    """An unknown name fails naming the known ones."""
    with pytest.raises(ValueError, match="unknown source 'retail_unknown'.*retail_holdings"):
        read_source(spark, unit_env, "retail_unknown")


def test_second_session_request_checks_the_settings(
    spark: SparkSession, unit_env: EnvironmentConfig
) -> None:
    """The same settings return the running session; other settings fail naming the key and both
    values, never reusing the session quietly (D-100 (c))."""
    assert get_spark_session(unit_env) is spark
    other = unit_env.model_copy(update={"spark": SparkSettings(shuffle_partitions=16)})
    with pytest.raises(
        RuntimeError, match="spark.sql.shuffle.partitions: running '8', requested '16'"
    ):
        get_spark_session(other)


def test_a_session_launched_with_other_settings_is_refused(tmp_path: Path) -> None:
    """Driver memory decided outside the file (`PYSPARK_SUBMIT_ARGS`) fails naming both values and
    the variable, in a process of its own: the new session's conf would repeat the file's (T60)."""
    script = (
        "from core_modelling.environment import EnvironmentConfig, Roots, get_spark_session\n"
        f"env = EnvironmentConfig(schema_version=1, entity={ENTITY!r}, "
        f"roots=Roots(data={str(tmp_path)!r}))\n"
        "get_spark_session(env)\n"
    )
    launched = {**os.environ, "PYSPARK_SUBMIT_ARGS": "--driver-memory 1g pyspark-shell"}
    result = subprocess.run(  # noqa: S603 - the test's own interpreter and script
        [sys.executable, "-c", script], env=launched, capture_output=True, text=True, timeout=120
    )
    assert result.returncode != 0
    assert "spark.driver.memory: running '1g', requested '2g'" in result.stderr
    assert "'--driver-memory 1g pyspark-shell'" in result.stderr


def test_a_launch_setting_the_jvm_lacks_is_not_read_from_the_conf() -> None:
    """A JVM launched without the driver's memory (a plain session came first, then
    `spark.stop()`) gives None, not the conf's value, which only repeats what was asked (T60)."""
    system = SimpleNamespace(getProperty=lambda key: None)
    session = SimpleNamespace(
        _jvm=SimpleNamespace(java=SimpleNamespace(lang=SimpleNamespace(System=system))),
        sparkContext=SimpleNamespace(getConf=lambda: {"spark.driver.memory": "10g"}),
    )
    assert _running_value(session, "spark.driver.memory") is None


def test_ansi_mode_is_fixed_off(spark: SparkSession, unit_env: EnvironmentConfig) -> None:
    """A new session runs with ANSI mode off, `spark.extra` cannot switch it on, and a running
    session switched on is refused: scoring's type conversions count a value that does not parse
    as null, where ANSI mode would raise."""
    assert _spark_settings(SparkSettings())["spark.sql.ansi.enabled"] == "false"
    with pytest.raises(ValidationError, match="'spark.sql.ansi.enabled' is fixed"):
        SparkSettings(extra={"spark.sql.ansi.enabled": "true"})
    spark.conf.set("spark.sql.ansi.enabled", "true")
    try:
        with pytest.raises(RuntimeError, match="ansi.enabled: running 'true', requested 'false'"):
            get_spark_session(unit_env)
    finally:
        spark.conf.set("spark.sql.ansi.enabled", "false")


def _in_thread(env: EnvironmentConfig) -> SparkSession | Exception:
    """`get_spark_session(env)` run in another thread: its session or the exception it raised."""
    outcome: list[SparkSession | Exception] = []

    def run() -> None:
        """Collect the result or the error."""
        try:
            outcome.append(get_spark_session(env))
        except Exception as exc:  # noqa: BLE001 - the test asserts on it
            outcome.append(exc)

    thread = threading.Thread(target=run)
    thread.start()
    thread.join()
    return outcome[0]


def test_running_session_is_seen_from_another_thread(
    spark: SparkSession, unit_env: EnvironmentConfig
) -> None:
    """The check is process-wide: a thread (a notebook's background cell, a parallel test) finds the
    running session and its settings, since getActiveSession() alone is thread-local."""
    assert _in_thread(unit_env) is spark
    other = unit_env.model_copy(update={"spark": SparkSettings(shuffle_partitions=16)})
    outcome = _in_thread(other)
    assert isinstance(outcome, RuntimeError) and "requested '16'" in str(outcome)


@pytest.mark.parametrize("shared", ["hdfs://namenode/shared/", None])
def test_paths_run_root_use_case_layer(cc_config: UseCaseConfig, shared: str | None) -> None:
    """Root, use case (lower-cased), layer, with no entity segment: the entity enters through the
    data-definition hash (D-136). The shared paths fall back to `roots.data`; string joins, so an
    hdfs:// root survives (pathlib would make it hdfs:/, T2)."""
    roots = Roots(data="/local/data/", shared=shared)
    env = EnvironmentConfig(schema_version=1, entity=ENTITY, roots=roots)
    base = "/local/data"
    shared_base = (shared or base).rstrip("/")
    assert shared_path(env, "CC_Acquisition", "08_x", "a") == f"{shared_base}/cc_acquisition/08_x/a"
    assert registered_dir(env, "CC_Acquisition", "v003") == (
        f"{shared_base}/cc_acquisition/06_models/v003"
    )
    assert scores_dir(env, "CC_Acquisition") == f"{shared_base}/cc_acquisition/07_model_output"
    assert (
        data_path(env, "CC_Acquisition", "06_models", "r1") == f"{base}/cc_acquisition/06_models/r1"
    )
    folder = f"{base}/cc_acquisition/04_feature/{short(data_definition_hash(cc_config))}"
    assert feature_dir(env, cc_config) == folder
    assert feature_dir(env, cc_config, "eda") == f"{folder}/eda"
    assert audit_log_dir(env, cc_config) == f"{folder}/decisions"
    models = f"{base}/cc_acquisition/06_models"  # no data-definition segment (D-139)
    assert models_dir(env, cc_config) == models
    assert models_dir(env, cc_config, "r007", "bundle") == f"{models}/r007/bundle"
