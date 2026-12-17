"""The environment check reports every check as a row: all pass on the laptop, and a root that
cannot be written gives failed rows, never an exception."""

from pathlib import Path

from pyspark.sql import SparkSession

from core_modelling.environment import EnvironmentConfig, Roots
from core_modelling.environment_check import (
    CHECKED_VERSIONS,
    _reported,
    _root_row,
    _spark_parquet,
    check_environment,
)

REQUIREMENTS = Path(__file__).resolve().parents[1] / "requirements.txt"


def test_every_check_passes_on_the_laptop(spark: SparkSession, tmp_path: Path) -> None:
    """With both roots on the disk, every row passes, the publishing rows run on the shared root
    only, and the check's folders are gone."""
    roots = Roots(data=str(tmp_path / "data"), shared=f"file://{tmp_path}/shared")
    table = check_environment(EnvironmentConfig(schema_version=1, roots=roots), spark)
    assert table[~table["passed"]].empty, table[~table["passed"]].to_string()
    checks = set(table["check"])
    assert {"roots.data removal", "roots.shared removal", "python workers"} <= checks
    publishing = {"roots.shared disk round trip", "roots.shared Spark parquet"}
    assert publishing <= checks and "roots.data Spark parquet" not in checks
    assert not any(tmp_path.rglob("_check-*"))


def test_a_root_that_cannot_be_written_gives_failed_rows(
    spark: SparkSession, tmp_path: Path
) -> None:
    """A shared root below a regular file fails each of its operations as a row, with the Java
    message, and leaves the data root's rows passing."""
    (tmp_path / "file").write_text("not a folder")
    roots = Roots(data=str(tmp_path / "data"), shared=str(tmp_path / "file" / "shared"))
    table = check_environment(EnvironmentConfig(schema_version=1, roots=roots), spark)
    shared = table[table["check"].str.startswith("roots.shared")]
    assert len(shared) == 7 and not shared["passed"].any()
    assert shared["found"].iloc[0].split(":")[0].endswith("Exception")
    assert table[table["check"].str.startswith("roots.data")]["passed"].all()
    assert not any(tmp_path.rglob("_check-*"))


def test_a_spark_write_pyspark_raises_as_its_own_class_gives_a_failed_row(
    spark: SparkSession,
) -> None:
    """A Spark write to a name service the session does not know raises PySpark's own
    `IllegalArgumentException`, not a `Py4JError`: it is a failed row on one line, not a crash."""
    name, failed = "roots.shared Spark parquet", "publishing cannot work"
    folder = "hdfs://nameservice.invalid/_check"
    row = _reported(name, failed, _root_row, spark, name, folder, _spark_parquet, failed)
    assert not row["passed"] and row["decides"] == failed
    assert row["found"].startswith("IllegalArgumentException: ") and "\n" not in row["found"]


def test_the_checked_versions_are_the_requirements_pins() -> None:
    """`CHECKED_VERSIONS` is requirements.txt's pins, which an installed package cannot read."""
    pins = dict(
        line.split("==")
        for line in REQUIREMENTS.read_text().splitlines()
        if "==" in line and not line.startswith("#")
    )
    assert pins == CHECKED_VERSIONS
