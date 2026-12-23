"""The environment check reports every check as a row: all pass on the laptop, and a root that
cannot be written gives failed rows, never an exception."""

import json
import subprocess
import sys
from pathlib import Path

import pytest
from pyspark.sql import SparkSession

from core_modelling import environment_check
from core_modelling.environment import EnvironmentConfig, Roots, Source
from core_modelling.environment_check import (
    CHECKED_VERSIONS,
    READ_VERSIONS,
    _check_sources,
    _check_versions,
    _reported,
    _root_row,
    _spark_parquet,
    check_environment,
)
from core_modelling.libraries import library_version

REQUIREMENTS = Path(__file__).resolve().parents[1] / "requirements.txt"


def test_every_check_passes_on_the_laptop(spark: SparkSession, tmp_path: Path) -> None:
    """With both roots on the disk, every row passes, the publishing rows run on the shared root
    only, and the check's folders are gone."""
    roots = Roots(data=str(tmp_path / "data"), shared=f"file://{tmp_path}/shared")
    table = check_environment(
        EnvironmentConfig(schema_version=1, entity="entity_a", roots=roots), spark
    )
    assert table[~table["passed"]].empty, table[~table["passed"]].to_string()
    checks = set(table["check"])
    assert {"roots.data removal", "roots.shared removal", "python workers"} <= checks
    assert "driver memory 2g, time zone UTC, catalog in-memory" in table["found"].iloc[0]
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
    table = check_environment(
        EnvironmentConfig(schema_version=1, entity="entity_a", roots=roots), spark
    )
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


def test_each_source_gives_a_row_from_its_schema(spark: SparkSession, tmp_path: Path) -> None:
    """A source that is there passes with its number of columns; a folder and a table that are
    not there are failed rows on one line, not crashes."""
    spark.range(3).write.parquet(f"file://{tmp_path}/mart")
    sources = {
        "mart": Source(format="parquet", path=str(tmp_path / "mart")),
        "no_folder": Source(format="parquet", path=str(tmp_path / "absent")),
        "no_table": Source(format="table", table="default.absent"),
    }
    roots = Roots(data=str(tmp_path))
    env = EnvironmentConfig(schema_version=1, entity="entity_a", roots=roots, sources=sources)
    mart, no_folder, no_table = _check_sources(env, spark)
    assert (mart["check"], mart["passed"], mart["found"]) == ("source mart", True, "1 columns")
    for row, error in ((no_folder, "PATH_NOT_FOUND"), (no_table, "TABLE_OR_VIEW_NOT_FOUND")):
        assert not row["passed"] and "save_model_input" in row["decides"]
        assert row["found"].startswith(f"AnalysisException: [{error}]")


def test_the_checked_versions_are_the_requirements_pins() -> None:
    """`CHECKED_VERSIONS` is requirements.txt's pins, which an installed package cannot read."""
    pins = dict(
        line.split("==")
        for line in REQUIREMENTS.read_text().splitlines()
        if "==" in line and not line.startswith("#")
    )
    assert pins == CHECKED_VERSIONS


# pyyaml off its pin, so the install runs; jinja2 and pydantic at theirs
FAKE_PINS = {
    "pyyaml": "0.0.1",
    "jinja2": library_version("jinja2"),
    "pydantic": library_version("pydantic"),
}
PIP = [sys.executable, "-m", "pip", "install", "--no-input", "--no-deps", "pyyaml==0.0.1"]


def _fake_run(
    monkeypatch: pytest.MonkeyPatch, pins: dict[str, str], outputs: list[tuple[int, str, str]]
) -> list[list[str]]:
    """Stand `subprocess.run` in for the install's processes, with `pins` as the checked
    versions: each call takes the next `(exit code, stdout, stderr)`; the commands run are
    returned. A real `pip install` would change the dev environment, so this is the one place a
    stand-in is right."""
    monkeypatch.setattr(environment_check, "CHECKED_VERSIONS", pins)
    commands: list[list[str]] = []

    def run(command: list[str], **kwargs: object) -> subprocess.CompletedProcess:
        """The next output, recording the command."""
        expected = {"stdin": subprocess.DEVNULL, "capture_output": True, "text": True}
        assert kwargs == {**expected, "check": False}
        commands.append(command)
        return subprocess.CompletedProcess(command, *outputs[len(commands) - 1])

    monkeypatch.setattr(environment_check.subprocess, "run", run)
    return commands


def test_an_install_runs_only_when_asked_and_a_version_differs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """With install off nothing runs and the failed row names `check --install`; with every
    library at its pin, install on runs nothing either."""
    commands = _fake_run(monkeypatch, FAKE_PINS, [])
    rows = _check_versions(install=False)
    assert commands == [] and [row["passed"] for row in rows] == [False, True, True]
    assert rows[0]["found"] == f"{library_version('pyyaml')} (pin 0.0.1)"
    assert "check --install" in rows[0]["decides"]
    at_pins = _fake_run(monkeypatch, {"jinja2": FAKE_PINS["jinja2"]}, [])
    assert [row["passed"] for row in _check_versions(install=True)] == [True]
    assert at_pins == []


@pytest.mark.parametrize(
    ("now", "found", "decides"),
    [
        ("0.0.1", "0.0.1 after pip install; was {was}", "installed: restart the kernel"),
        ("0.0.2", "was {was}; now 0.0.2", "pyyaml is not at 0.0.1 after pip install"),
    ],
)
def test_the_install_takes_only_the_library_off_its_pin(
    monkeypatch: pytest.MonkeyPatch, now: str, found: str, decides: str
) -> None:
    """pip and the fresh read get pyyaml alone, without its dependencies: at its pin it asks for
    a restart, still off it for the platform team; the other rows stay passed."""
    outputs = [(0, "Successfully installed", ""), (0, json.dumps({"pyyaml": now}) + "\n", "")]
    commands = _fake_run(monkeypatch, FAKE_PINS, outputs)
    pyyaml, *others = _check_versions(install=True)
    assert commands == [PIP, [sys.executable, "-c", READ_VERSIONS, "pyyaml"]]
    assert not pyyaml["passed"] and pyyaml["decides"].startswith(decides)
    assert pyyaml["found"] == found.format(was=f"{library_version('pyyaml')} (pin 0.0.1)")
    assert all(row["passed"] for row in others)


def test_a_failed_install_shows_pips_last_line(monkeypatch: pytest.MonkeyPatch) -> None:
    """pip fails: one attempt, the library off its pin fails with pip's last error line, the
    others stay passed."""
    error = "ERROR: Could not find a version\nERROR: No matching distribution found for pyyaml\n"
    commands = _fake_run(monkeypatch, FAKE_PINS, [(1, "Looking in indexes", error)])
    pyyaml, *others = _check_versions(install=True)
    assert commands == [PIP] and not pyyaml["passed"] and all(row["passed"] for row in others)
    assert pyyaml["found"].endswith(
        "pip install failed: ERROR: No matching distribution found for pyyaml"
    )
    assert pyyaml["decides"] == "ask the platform team for the pins"


def test_the_fresh_interpreter_reads_the_installed_versions() -> None:
    """The command run after an install prints the versions this process reads (no install)."""
    names = ["pyyaml", "scikit-learn"]
    read = subprocess.run(
        [sys.executable, "-c", READ_VERSIONS, *names], capture_output=True, text=True, check=True
    )
    assert json.loads(read.stdout) == {name: library_version(name) for name in names}
