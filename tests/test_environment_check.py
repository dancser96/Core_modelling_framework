"""The environment check reports every check as a row: all pass on the laptop, and a root that
cannot be written gives failed rows, never an exception."""

from pathlib import Path

from pyspark.sql import SparkSession

from core_modelling.environment import EnvironmentConfig, Roots
from core_modelling.environment_check import CHECKED_VERSIONS, check_environment

REQUIREMENTS = Path(__file__).resolve().parents[1] / "requirements.txt"


def test_every_check_passes_on_the_laptop(spark: SparkSession, tmp_path: Path) -> None:
    """With both roots on the disk, every row passes and the check's folders are gone."""
    roots = Roots(data=str(tmp_path / "data"), shared=f"file://{tmp_path}/shared")
    table = check_environment(EnvironmentConfig(schema_version=1, roots=roots), spark)
    assert table[~table["passed"]].empty, table[~table["passed"]].to_string()
    assert {"roots.data removal", "roots.shared removal", "python workers"} <= set(table["check"])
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
    assert len(shared) == 5 and not shared["passed"].any()
    assert shared["found"].iloc[0].split(":")[0].endswith("Exception")
    assert table[table["check"].str.startswith("roots.data")]["passed"].all()
    assert not any(tmp_path.rglob("_check-*"))


def test_the_checked_versions_are_the_requirements_pins() -> None:
    """`CHECKED_VERSIONS` is requirements.txt's pins, which an installed package cannot read."""
    pins = dict(
        line.split("==")
        for line in REQUIREMENTS.read_text().splitlines()
        if "==" in line and not line.startswith("#")
    )
    assert pins == CHECKED_VERSIONS
