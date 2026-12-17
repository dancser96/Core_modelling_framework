"""Files on the workspace's disk and on HDFS, through the Hadoop file library the Spark session
already holds (D-144 (a)).

Python cannot read HDFS (`pathlib` and `open` see the disk only, T2, T3), and the `hdfs dfs`
commands check first and act second, so two people can both win. The Hadoop Java API has the two
operations a publish rests on: a create that does not overwrite (`write_bytes`) and a rename
that does not replace (`rename_exclusive`). On HDFS the NameNode itself refuses each when the
name is taken, in one step; both ran inside the bank on 2026-12-14. On the disk the same calls
check first and act second (Hadoop 3.3.4's local file system), so they are exclusive for one
writer only: a root several people write to must be on HDFS. The disk is how they are tested.

Every function takes the session and plain text paths; a path goes through `spark_path`, so one
without a scheme is the workspace's disk. An exclusive refusal raises `FileExistsError`, a
missing file `FileNotFoundError`, anything else `OSError`; each message opens with the Java
exception's class and message, which inside the bank names the user, the access and the folder.

The version store and the scoring batches publish alike: a staging folder of the call's own beside
the target, then `move_into_place`, the exclusive rename. There a taken name is a
`FileExistsError` with the caller's message (the Java one in its chain), and any other error is
noted when the target is there, since it may have come after the rename. On a failure the caller
removes its staging folder by `discard`, so the original error is the one raised.

On the disk the calls use Hadoop's raw local file system: its checksummed wrapper writes a
hidden `.crc` file beside every file. So a file the transport wrote has none; a folder Spark
wrote has them, and `copy_tree` copies what is there. The file-system object is never closed:
Hadoop hands every caller the same one, and Spark reads and writes through it.
"""

from collections.abc import Generator
from contextlib import contextmanager

from py4j.java_gateway import JavaObject, is_instance_of
from py4j.protocol import Py4JJavaError
from pyspark.errors.exceptions.captured import CapturedException
from pyspark.sql import SparkSession

from core_modelling.environment import spark_path

_HADOOP = "org.apache.hadoop"
# Java's "the name is taken" and "nothing is there", as Python's own errors
_ERRORS = {
    f"{_HADOOP}.fs.FileAlreadyExistsException": FileExistsError,
    f"{_HADOOP}.fs.PathExistsException": FileExistsError,
    "java.io.FileNotFoundException": FileNotFoundError,
    f"{_HADOOP}.fs.PathNotFoundException": FileNotFoundError,
}


def exists(spark: SparkSession, path: str) -> bool:
    """Whether a file or folder is at `path`."""
    with _java_errors():
        return bool(_file_system(spark, path).exists(_path(spark, path)))


def list_names(spark: SparkSession, folder: str) -> list[str]:
    """The names directly under `folder`, sorted; a missing folder is empty."""
    with _java_errors():
        files, target = _file_system(spark, folder), _path(spark, folder)
        if not files.exists(target):
            return []
        return sorted(status.getPath().getName() for status in files.listStatus(target))


def read_bytes(spark: SparkSession, path: str) -> bytes:
    """One file's bytes, all in memory: for records only; a folder goes by `copy_tree`."""
    with _java_errors():
        stream = _file_system(spark, path).open(_path(spark, path))
        try:
            return bytes(stream.readAllBytes())
        finally:
            stream.close()


def write_bytes(spark: SparkSession, path: str, data: bytes) -> None:
    """Create the file at `path` with `data`, its parent folders included; an existing file is
    refused (`FileExistsError`), in one step on HDFS. A write that fails after the create
    removes the partial file, which would otherwise refuse the retry."""
    with _java_errors():
        files, target = _file_system(spark, path), _path(spark, path)
        stream = files.create(target, False)
        try:
            try:
                stream.write(data)
            finally:
                stream.close()
        except BaseException:
            files.delete(target, False)
            raise


def copy_tree(spark: SparkSession, source: str, target: str) -> None:
    """Copy the folder `source` to `target` inside the JVM, either side the disk or HDFS. The
    target must not exist (`FileExistsError`): Hadoop would copy into an existing folder. That
    is checked first, not held, so `target` is a staging name only its caller uses; a copy the
    file system reports as not done is an `OSError`."""
    if exists(spark, target):
        raise FileExistsError(f"copy_tree: {target} exists; a copy never lands in a folder")
    with _java_errors():
        copied = spark._jvm.org.apache.hadoop.fs.FileUtil.copy(
            _file_system(spark, source), _path(spark, source),
            _file_system(spark, target), _path(spark, target),
            False, False, spark._jsc.hadoopConfiguration(),
        )  # fmt: skip
    if not copied:
        raise OSError(f"copy_tree: {source} was not copied to {target}, with no error reported")


def rename_exclusive(spark: SparkSession, source: str, target: str) -> None:
    """Rename a file or folder within one file system; an existing target is refused
    (`FileExistsError`; a folder onto a file or a file onto a folder is an `OSError`), in one
    step on HDFS. The target's parent folder is made first. A plain rename would nest into an
    existing folder on HDFS and replace on the disk; this one raises on both."""
    hadoop = spark._jvm.org.apache.hadoop.fs
    never_replace = spark.sparkContext._gateway.new_array(hadoop.Options.Rename, 1)
    never_replace[0] = hadoop.Options.Rename.NONE
    settings = spark._jsc.hadoopConfiguration()
    with _java_errors():
        origin, goal = _path(spark, source), _path(spark, target)
        if not _file_system(spark, target).mkdirs(goal.getParent()):
            raise OSError(f"rename_exclusive: {goal.getParent()} was not made, no error reported")
        hadoop.FileContext.getFileContext(origin.toUri(), settings).rename(
            origin, goal, never_replace
        )


def remove_tree(spark: SparkSession, folder: str) -> None:
    """Remove `folder` and everything in it; a missing folder is left as it is, and one that
    is still there after the removal is an `OSError`."""
    with _java_errors():
        files, target = _file_system(spark, folder), _path(spark, folder)
        if not files.delete(target, True) and files.exists(target):
            raise OSError(f"remove_tree: {folder} was not removed, with no error reported")


def move_into_place(
    spark: SparkSession, staging: str, target: str, taken: str, published: str
) -> None:
    """A publish's last step: rename the caller's folder `staging` to `target` by
    `rename_exclusive`. A taken `target` is a `FileExistsError` with the message `taken`. Any
    other error may come after the store applied the rename (a dropped gateway, an interrupt),
    so it is re-raised with the note `published` when `target` is there."""
    try:
        rename_exclusive(spark, staging, target)
    except FileExistsError as error:
        raise FileExistsError(taken) from error
    except BaseException as error:
        _note_published(spark, target, published, error)
        raise


def discard(spark: SparkSession, folder: str, error: BaseException) -> None:
    """Remove `folder`, which the calling publish or fetch made, after `error`; a folder that is
    not there (the copy never began, or the rename moved it) is left alone. When the removal
    fails too, `error` stays the one raised, with a note naming what may be left."""
    try:
        if exists(spark, folder):
            remove_tree(spark, folder)
            error.add_note(f"{folder}, made by this call, is removed")
    # Any error (a py4j one `_java_errors` does not map, an AttributeError from a stopped
    # session): the handler only adds a note, and the caller re-raises the original error.
    except Exception as cleanup:
        error.add_note(f"{folder}, made by this call, may be left ({cleanup}): remove it by hand")


def current_user(spark: SparkSession) -> str:
    """The session's Hadoop user name: "who" in a version's and a batch's record."""
    with _java_errors():
        users = spark._jvm.org.apache.hadoop.security.UserGroupInformation
        return str(users.getCurrentUser().getShortUserName())


def _note_published(spark: SparkSession, target: str, note: str, error: BaseException) -> None:
    """Add `note` to `error` when `target` is there, since the failed call may have published
    it; when that cannot be checked either, note so."""
    try:
        if exists(spark, target):
            error.add_note(note)
    # Any error: the handler only adds a note, and the caller re-raises the original error.
    except Exception as check:
        error.add_note(f"whether {target} was published could not be checked ({check})")


def _path(spark: SparkSession, path: str) -> JavaObject:
    """`path` as a Hadoop `Path`, through `spark_path`."""
    return spark._jvm.org.apache.hadoop.fs.Path(spark_path(path))


def _file_system(spark: SparkSession, path: str) -> JavaObject:
    """The Hadoop file system `path` lives on; for the disk the raw one below every wrapper
    (Hadoop's checksummed one, Hive's proxy around it), which writes no `.crc` file. Never
    closed: it is the session's own. Called inside the caller's `_java_errors`."""
    files = _path(spark, path).getFileSystem(spark._jsc.hadoopConfiguration())
    if files.getUri().getScheme() == "file":
        while is_instance_of(spark.sparkContext._gateway, files, f"{_HADOOP}.fs.FilterFileSystem"):
            files = files.getRawFileSystem()
    return files


@contextmanager
def _java_errors() -> Generator[None, None, None]:
    """Turn a Java exception into `FileExistsError`, `FileNotFoundError` or `OSError`, the
    message opening with the Java class and its message when it has one; the Java stack stays
    in the chain. PySpark raises some Java exceptions as its own classes (an
    `IllegalArgumentException` for a name service the session does not know, say): those
    become an `OSError` too."""
    try:
        yield
    except CapturedException as error:
        raise OSError(f"{type(error).__name__}: {error.desc}") from error
    except Py4JJavaError as error:
        java = error.java_exception
        kind = _ERRORS.get(java.getClass().getName(), OSError)
        message = java.getMessage()
        name = java.getClass().getSimpleName()
        raise kind(f"{name}: {message}" if message else name) from error
