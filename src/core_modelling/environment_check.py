"""The environment check: the first thing a data scientist runs in a new workspace (D-144).

`check_environment` looks at the running session, the package, the default file system, each
storage root, each source's schema, Spark's Python workers and the libraries' versions, and
returns one row per check with what was found and what the result decides. A check that fails is
a failed row carrying the error's message, never an exception: reporting is this module's job, so
a refused write is a finding, not a crash. With `install` on, one `pip install` of the libraries
off their pin, which inside the bank finds the provisioned libraries, not the internet. The CLI is
`python -m core_modelling check` (docs/components/environment.md → The environment check).
"""

import json
import platform
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterator
from pathlib import Path

import pandas as pd
from py4j.protocol import Py4JError, Py4JJavaError
from pyspark.errors import (
    AnalysisException,
    IllegalArgumentException,
    PythonException,
    SparkRuntimeException,
)
from pyspark.sql import SparkSession

import core_modelling
from core_modelling import transport
from core_modelling.environment import (
    EnvironmentConfig,
    _running_value,
    read_source,
    spark_path,
)
from core_modelling.libraries import library_version

COLUMNS = ["check", "passed", "found", "decides"]
SESSION, DEFAULT_FS, WORKERS = "session", "default file system", "python workers"
# The versions the framework was checked on: requirements.txt's pins, which an installed package
# cannot read (tests/test_environment_check.py holds the two equal).
CHECKED_VERSIONS = {
    "pyspark": "3.5.8",
    "numpy": "2.4.6",
    "pandas": "2.2.3",
    "pyarrow": "19.0.1",
    "scikit-learn": "1.9.1",
    "lightgbm": "4.7.0",
    "xgboost": "3.2.0",
    "catboost": "1.2.10",
    "flaml": "2.7.0",
    "shap": "0.51.0",
    "pydantic": "2.14.1",
    "pyyaml": "6.0.3",
    "matplotlib": "3.11.2",
    "scipy": "1.17.1",
    "plotly": "7.1.0",
    "jinja2": "3.1.6",
}
# The libraries a model is scored with, compared between the driver and Spark's Python workers
MODEL_LIBRARIES = ("numpy", "pandas", "pyarrow", "scikit-learn", "lightgbm", "xgboost", "catboost")
PROBE_ROWS = 4
# The way out a failed version row names; what a fresh interpreter runs to read the versions after
# an install (the package's import applies the numpy shim a library such as flaml needs); and what
# a library installed at its pin decides
INSTALL_WAY = "run the check with install on (check --install, or INSTALL = True in the notebook)"
READ_VERSIONS = (
    "import json, sys; from core_modelling.libraries import library_version; "
    "print(json.dumps({name: library_version(name) for name in sys.argv[1:]}))"
)
RESTART = (
    "installed: restart the kernel and run the check again, since this session and Spark's "
    "Python workers still run the old version"
)
# What the workspace refuses becomes a failed row: OSError from the transport, ImportError from a
# library that does not import, Py4JError from the JVM, PythonException from a Python worker, and
# the Java exceptions PySpark raises as its own classes (AnalysisException for a source's path or
# table that is not there, IllegalArgumentException for a name service the session does not know,
# SparkRuntimeException). Anything else (a TypeError, say) is a bug here and is raised.
CAPTURED_ERRORS = (AnalysisException, IllegalArgumentException, SparkRuntimeException)
REPORTED_ERRORS = (OSError, ImportError, Py4JError, PythonException, *CAPTURED_ERRORS)


def check_environment(
    env: EnvironmentConfig, spark: SparkSession, install: bool = False
) -> pd.DataFrame:
    """One row per check (`check`, `passed`, `found`, `decides`), in the order of `CHECKS`, then
    one per library version; with `install`, the libraries off their pin are installed at it."""
    rows = [row for check in CHECKS for row in check(env, spark)]
    rows += _check_versions(install)
    return pd.DataFrame(rows, columns=COLUMNS)


def _row(check: str, passed: bool, found: str, decides: str) -> dict[str, object]:
    """One row of the check's table."""
    return {"check": check, "passed": passed, "found": found, "decides": decides}


def _reported(check: str, failed: str, attempt: Callable[..., dict], *args: object) -> dict:
    """`attempt(*args)`'s row, or a failed row with the error's message and `failed` as what it
    decides, when the workspace refuses something (`REPORTED_ERRORS`)."""
    try:
        return attempt(*args)
    except REPORTED_ERRORS as error:
        return _row(check, False, _message(error), failed)


def _message(error: Exception) -> str:
    """The error's message on one line, opening with the Java class when Java raised it (the
    transport's own errors open with it already); of a Java message only its first line is kept,
    since a failed Spark job appends the task's stack; a Python worker's error is its last line."""
    if isinstance(error, Py4JJavaError):
        java = error.java_exception
        first = (java.getMessage() or "").strip().splitlines()[:1]
        text = f"{java.getClass().getSimpleName()}: {''.join(first)}"
    elif isinstance(error, CAPTURED_ERRORS):
        text = f"{type(error).__name__}: {''.join(error.desc.strip().splitlines()[:1])}"
    elif isinstance(error, PythonException):
        text = str(error).strip().splitlines()[-1] if str(error).strip() else type(error).__name__
    elif isinstance(error, OSError):
        text = str(error)
    else:
        text = f"{type(error).__name__}: {error}"
    return " ".join(text.split())


def _check_session(env: EnvironmentConfig, spark: SparkSession) -> list[dict]:
    """What the running session is; `get_spark_session` has compared it with the file."""
    return [_reported(SESSION, "the session's settings could not be read", _session_row, spark)]


def _session_row(spark: SparkSession) -> dict:
    """The master, driver memory, time zone and catalog the session runs with."""
    memory = _running_value(spark, "spark.driver.memory")
    time_zone = spark.conf.get("spark.sql.session.timeZone")
    catalog = spark.conf.get("spark.sql.catalogImplementation")
    found = (f"master {spark.sparkContext.master}, driver memory {memory}, "
             f"time zone {time_zone}, catalog {catalog}")  # fmt: skip
    return _row(SESSION, True, found, "a source of format table is found only in a hive catalog")


def _check_package(env: EnvironmentConfig, spark: SparkSession) -> list[dict]:
    """Where `core_modelling` was imported from, and its version."""
    found = f"{core_modelling.__version__} from {core_modelling.__file__}"
    return [_row("package", True, found, "the workspace runs this code")]


def _check_default_file_system(env: EnvironmentConfig, spark: SparkSession) -> list[dict]:
    """The session's default file system, and so whether `roots.shared` needs a scheme."""
    failed = "what a path without a scheme means here is unknown"
    return [_reported(DEFAULT_FS, failed, _default_file_system_row, spark)]


def _default_file_system_row(spark: SparkSession) -> dict:
    """The default file system and what a path without a scheme means there."""
    default_fs = spark._jsc.hadoopConfiguration().get("fs.defaultFS")
    if default_fs.startswith("file:"):
        decides = "a path without a scheme is the disk, so roots.shared needs no scheme"
    else:
        decides = (f"a path without a scheme is on {default_fs}, not the disk, so roots.shared "
                   "needs its scheme (file:// or hdfs://)")  # fmt: skip
    return _row(DEFAULT_FS, True, default_fs, decides)


def _check_roots(env: EnvironmentConfig, spark: SparkSession) -> list[dict]:
    """The storage operations in `roots.data`, and in `roots.shared` when it is set: one row per
    root and operation, in a fresh folder that the last operation, the removal, takes away. The
    root publishing goes to (`roots.shared`, else `roots.data`) also takes `PUBLISH_OPERATIONS`."""
    roots = {"roots.data": env.roots.data, "roots.shared": env.roots.shared}
    rows = []
    for label, root in roots.items():
        if root is None:
            continue
        folder = f"{root.rstrip('/')}/_check-{secrets.token_hex(4)}"
        publishing = label == "roots.shared" or env.roots.shared is None
        uses = "publishing" if publishing else "local runs"
        failed = f"{uses} under {label} cannot work until this does"
        operations = {**ROOT_OPERATIONS, **(PUBLISH_OPERATIONS if publishing else {})}
        for operation, attempt in {**operations, "removal": _removal}.items():
            name = f"{label} {operation}"
            rows.append(_reported(name, failed, _root_row, spark, name, folder, attempt, failed))
    return rows


def _root_row(
    spark: SparkSession, name: str, folder: str, attempt: Callable[..., str], failed: str
) -> dict:
    """One storage operation's row: `attempt` returns "" when it saw what it should, else what
    it saw instead."""
    wrong = attempt(spark, folder)
    if wrong:
        return _row(name, False, wrong, failed)
    return _row(name, True, f"worked in {folder}", "the framework can write here")


def _write(spark: SparkSession, folder: str) -> str:
    """Write a file and read it back."""
    transport.write_bytes(spark, f"{folder}/record.txt", b"check")
    back = transport.read_bytes(spark, f"{folder}/record.txt")
    return "" if back == b"check" else f"wrote b'check', read back {back!r}"


def _exclusive_create(spark: SparkSession, folder: str) -> str:
    """Create a file twice: the second create must be refused."""
    transport.write_bytes(spark, f"{folder}/created.txt", b"first")
    try:
        transport.write_bytes(spark, f"{folder}/created.txt", b"second")
    except FileExistsError:
        return ""
    return "a second create of the same file was not refused"


def _exclusive_rename(spark: SparkSession, folder: str) -> str:
    """Rename a folder onto a free name, then onto a taken one: the second must be refused."""
    transport.write_bytes(spark, f"{folder}/staged/part.txt", b"staged")
    transport.write_bytes(spark, f"{folder}/taken/part.txt", b"taken")
    transport.rename_exclusive(spark, f"{folder}/staged", f"{folder}/published")
    try:
        transport.rename_exclusive(spark, f"{folder}/published", f"{folder}/taken")
    except FileExistsError:
        return ""
    return "a rename onto an existing name was not refused"


def _copy(spark: SparkSession, folder: str) -> str:
    """Copy a small tree and read its file back from the copy."""
    transport.write_bytes(spark, f"{folder}/tree/inner/part.txt", b"tree")
    transport.copy_tree(spark, f"{folder}/tree", f"{folder}/tree_copy")
    back = transport.read_bytes(spark, f"{folder}/tree_copy/inner/part.txt")
    return "" if back == b"tree" else f"copied b'tree', read back {back!r}"


def _disk_round_trip(spark: SparkSession, folder: str) -> str:
    """Copy a small tree from the machine's temp folder into `folder` and back to the disk, as
    `register` publishes a version and a reader fetches it; the temp folder is removed after."""
    local = Path(tempfile.mkdtemp(prefix="core_modelling-check-"))
    try:
        (local / "tree" / "inner").mkdir(parents=True)
        (local / "tree" / "inner" / "part.bin").write_bytes(b"tree")
        transport.copy_tree(spark, str(local / "tree"), f"{folder}/from_disk")
        transport.copy_tree(spark, f"{folder}/from_disk", str(local / "back"))
        back = (local / "back" / "inner" / "part.bin").read_bytes()
    finally:
        shutil.rmtree(local)
    return "" if back == b"tree" else f"copied b'tree', read back {back!r}"


def _spark_parquet(spark: SparkSession, folder: str) -> str:
    """Write three rows as parquet with Spark into `folder` and count them back, as inference
    writes a scoring batch."""
    target = spark_path(f"{folder}/parquet")
    spark.range(3).write.parquet(target)
    count = spark.read.parquet(target).count()
    return "" if count == 3 else f"wrote 3 rows, read back {count}"


def _removal(spark: SparkSession, folder: str) -> str:
    """Remove the check's folder: it must have been there, and be gone after."""
    if not transport.exists(spark, folder):
        return f"nothing was written in {folder}, so its removal could not be checked"
    transport.remove_tree(spark, folder)
    return f"{folder} is still there after its removal" if transport.exists(spark, folder) else ""


def _check_sources(env: EnvironmentConfig, spark: SparkSession) -> list[dict]:
    """One row per source of the file, from its schema alone: no data row is read."""
    failed = ("a stage that reads this source cannot run until this does; a model input is "
              "there only once save_model_input has written it")  # fmt: skip
    return [
        _reported(f"source {name}", failed, _source_row, env, spark, name) for name in env.sources
    ]


def _source_row(env: EnvironmentConfig, spark: SparkSession, name: str) -> dict:
    """The number of columns in the schema of the source `name`."""
    columns = len(read_source(spark, env, name).schema)
    decides = "the source is there; its rows are first read by the stage that uses it"
    return _row(f"source {name}", True, f"{columns} columns", decides)


def _check_workers(env: EnvironmentConfig, spark: SparkSession) -> list[dict]:
    """A probe on Spark's Python workers: whether `spark.python_on: executors` can score there."""
    keep_driver = "spark.python_on: executors is not usable here; keep driver"
    return [_reported(WORKERS, keep_driver, _workers_row, spark, keep_driver)]


def _workers_row(spark: SparkSession, keep_driver: str) -> dict:
    """The workers' Python and model libraries against the driver's; the host and interpreter
    path are shown, not compared."""
    probe = spark.range(PROBE_ROWS, numPartitions=PROBE_ROWS)
    rows = probe.mapInPandas(_describe_workers, "host string, executable string, versions string")
    workers = rows.distinct().toPandas()
    driver = _describe_python()
    seen = "; ".join(f"{w.host}: {w.executable}, {w.versions}" for w in workers.itertuples())
    if (workers["versions"] != driver["versions"]).any():
        found = f"driver {driver['executable']}, {driver['versions']}; workers {seen}"
        return _row(WORKERS, False, found, keep_driver)
    decides = "the workers run the driver's versions, so spark.python_on: executors is usable"
    return _row(WORKERS, True, seen, decides)


def _describe_workers(batches: Iterator[pd.DataFrame]) -> Iterator[pd.DataFrame]:
    """Runs in Spark's Python workers: one row per batch, from `_describe_python`."""
    for _ in batches:
        yield pd.DataFrame([_describe_python()])


def _describe_python() -> dict[str, str]:
    """This process's host, interpreter, and the versions of Python and the model libraries."""
    libraries = ", ".join(f"{name} {library_version(name)}" for name in MODEL_LIBRARIES)
    return {
        "host": socket.gethostname(),
        "executable": sys.executable,
        "versions": f"Python {platform.python_version()}, {libraries}",
    }


def _check_versions(install: bool) -> list[dict]:
    """Each library's installed version beside the version the framework was checked on; with
    `install`, one pip install of the libraries off their pin and their rows from the versions
    read after it. `--no-deps`, so that pip leaves the others alone: inside the bank it cannot
    see the provisioned xgboost and would install another over it."""
    rows = [_version_check(library, pin) for library, pin in CHECKED_VERSIONS.items()]
    off_pin = [
        library for library, row in zip(CHECKED_VERSIONS, rows, strict=True) if not row["passed"]
    ]
    if not install or not off_pin:
        return rows
    pins = [f"{library}=={CHECKED_VERSIONS[library]}" for library in off_pin]
    pip = _run_python("-m", "pip", "install", "--no-input", "--no-deps", *pins)
    if pip.returncode != 0:
        found = f"pip install failed: {_last_line(pip)}"
        failed = "ask the platform team for the pins"
        return [
            row
            if row["passed"]
            else _row(row["check"], False, f"was {row['found']}; {found}", failed)
            for row in rows
        ]
    return _rows_after_install(rows, _run_python("-c", READ_VERSIONS, *off_pin))


def _version_check(library: str, pin: str) -> dict:
    """The version row of `library`, a failed row when it does not import."""
    checked = f"the framework was checked on {library} {pin}"
    other = f"{checked}; this one may behave differently: {INSTALL_WAY}"
    return _reported(f"{library} version", other, _version_row, library, pin, other)


def _version_row(library: str, pin: str, other: str) -> dict:
    """The installed version of `library` against its pin."""
    installed = library_version(library)
    if installed != pin:
        return _row(f"{library} version", False, f"{installed} (pin {pin})", other)
    return _row(f"{library} version", True, installed, "the framework was checked on this version")


def _rows_after_install(rows: list[dict], read: subprocess.CompletedProcess) -> list[dict]:
    """The version rows after a good pip install, from `read`, a fresh interpreter's versions of
    the installed libraries (this one keeps the modules it imported): a library still off its pin
    is a failed row; one now at its pin stays failed until the kernel restarts; the rest stay."""
    if read.returncode == 0:
        versions = json.loads(read.stdout.strip().splitlines()[-1])
    else:
        versions = dict.fromkeys(CHECKED_VERSIONS, f"unreadable ({_last_line(read)})")
    after = []
    for row, (library, pin) in zip(rows, CHECKED_VERSIONS.items(), strict=True):
        if row["passed"]:
            after.append(row)
        elif versions[library] != pin:
            found = f"was {row['found']}; now {versions[library]}"
            failed = f"{library} is not at {pin} after pip install: ask the platform team for it"
            after.append(_row(row["check"], False, found, failed))
        else:
            found = f"{pin} after pip install; was {row['found']}"
            after.append(_row(row["check"], False, found, RESTART))
    return after


def _run_python(*args: str) -> subprocess.CompletedProcess:
    """This interpreter run on `args` in a fresh process, no shell and no input (a prompt would
    wait unseen), its output captured as text; a non-zero exit is the caller's to report."""
    command = [sys.executable, *args]
    return subprocess.run(
        command, stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False
    )


def _last_line(result: subprocess.CompletedProcess) -> str:
    """The last line a process printed, its errors first, else its exit code."""
    lines = (result.stderr.strip() or result.stdout.strip()).splitlines()
    return lines[-1] if lines else f"exit code {result.returncode}"


# The storage operations, each run in the check's folder under one root; the removal of the
# folder follows them.
ROOT_OPERATIONS = {
    "write": _write,
    "exclusive create": _exclusive_create,
    "exclusive rename": _exclusive_rename,
    "copy": _copy,
}
# What `register` and `infer` do on the root they publish to, beyond copies inside it
PUBLISH_OPERATIONS = {"disk round trip": _disk_round_trip, "Spark parquet": _spark_parquet}
# The checks in the order the table lists them: each takes the file and the session and returns
# its rows. The versions' rows follow them (`_check_versions`), which take the install flag
# instead.
CHECKS: list[Callable[[EnvironmentConfig, SparkSession], list[dict]]] = [
    _check_session,
    _check_package,
    _check_default_file_system,
    _check_roots,
    _check_sources,
    _check_workers,
]
