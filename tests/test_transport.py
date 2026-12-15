"""The transport on local folders, through the session's real Hadoop classes (D-144 (a)): the
calls are the ones that ran on HDFS inside the bank, where only the file system differs."""

import hashlib
from pathlib import Path

import pytest
from pyspark.sql import SparkSession

from core_modelling import transport


def file_hashes(folder: Path) -> dict[str, str]:
    """Every file under `folder` by its relative path, with its SHA-256."""
    return {
        str(path.relative_to(folder)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(folder.rglob("*"))
        if path.is_file()
    }


def test_bytes_round_trip_and_leave_no_checksum_file(spark: SparkSession, tmp_path: Path) -> None:
    """A file is created with its parent folders and read back byte for byte, a path with and
    without `file://` being the same place; nothing but the file is written beside it."""
    target = tmp_path / "new" / "folder" / "record.json"
    data = bytes(range(256)) * 40
    transport.write_bytes(spark, str(target), data)
    assert target.read_bytes() == data
    assert transport.read_bytes(spark, f"file://{target}") == data
    assert transport.exists(spark, str(target))
    assert transport.list_names(spark, str(target.parent)) == ["record.json"]
    assert [path.name for path in target.parent.iterdir()] == ["record.json"]


def test_a_second_create_is_refused_and_the_file_is_kept(
    spark: SparkSession, tmp_path: Path
) -> None:
    """`write_bytes` never overwrites: the second create raises and the first bytes stay."""
    target = str(tmp_path / "record.json")
    transport.write_bytes(spark, target, b"first")
    with pytest.raises(FileExistsError, match="FileAlreadyExistsException"):
        transport.write_bytes(spark, target, b"second")
    assert transport.read_bytes(spark, target) == b"first"


def test_a_rename_onto_an_existing_name_is_refused(spark: SparkSession, tmp_path: Path) -> None:
    """A folder is renamed to a free name, its missing parent made; onto an existing folder or
    file the rename raises and both sides stay as they were (a plain rename would nest into
    the folder on HDFS and replace on the disk)."""
    for name in ("staged_a", "staged_b"):
        transport.write_bytes(spark, str(tmp_path / name / "part.txt"), name.encode())
    published = tmp_path / "table" / "v001"
    transport.rename_exclusive(spark, str(tmp_path / "staged_a"), str(published))
    assert (published / "part.txt").read_bytes() == b"staged_a"
    assert not (tmp_path / "staged_a").exists()
    with pytest.raises(FileExistsError, match="FileAlreadyExistsException"):
        transport.rename_exclusive(spark, str(tmp_path / "staged_b"), str(published))
    with pytest.raises(FileExistsError):
        transport.rename_exclusive(
            spark, str(tmp_path / "staged_b" / "part.txt"), str(published / "part.txt")
        )
    assert (published / "part.txt").read_bytes() == b"staged_a"
    assert (tmp_path / "staged_b" / "part.txt").read_bytes() == b"staged_b"
    assert transport.list_names(spark, str(published)) == ["part.txt"]


def test_a_tree_copied_out_and_back_keeps_every_byte(spark: SparkSession, tmp_path: Path) -> None:
    """A folder with nested folders, a hidden name and an empty file is copied out and back
    with every file's SHA-256 unchanged and no file added; a copy onto an existing folder is
    refused instead of landing inside it."""
    source = tmp_path / "source"
    for name, data in {"a.json": b"{}", "bundle/model.txt": b"tree" * 5000,
                       "tables/_sidecar.json": b"[1]", "empty": b""}.items():  # fmt: skip
        (source / name).parent.mkdir(parents=True, exist_ok=True)
        (source / name).write_bytes(data)
    out, back = tmp_path / "shared" / "out", tmp_path / "back"
    transport.copy_tree(spark, str(source), str(out))
    transport.copy_tree(spark, f"file://{out}", str(back))
    assert file_hashes(out) == file_hashes(source) == file_hashes(back)
    with pytest.raises(FileExistsError, match="never lands in a folder"):
        transport.copy_tree(spark, str(source), str(out))
    transport.remove_tree(spark, str(out))
    assert not out.exists() and transport.list_names(spark, str(out)) == []
    transport.remove_tree(spark, str(out))


def test_a_failure_opens_with_the_java_class_and_message(
    spark: SparkSession, tmp_path: Path
) -> None:
    """What Hadoop refuses reaches the caller as an `OSError` whose message opens with the Java
    exception's class and message, the Java stack in its chain; inside the bank that message
    names the user, the access and the folder."""
    missing = str(tmp_path / "missing.json")
    with pytest.raises(FileNotFoundError, match="^FileNotFoundException: .*missing.json") as raised:
        transport.read_bytes(spark, missing)
    assert "java.io.FileNotFoundException" in str(raised.value.__cause__)
    (tmp_path / "file").write_bytes(b"x")
    (tmp_path / "folder").mkdir()
    with pytest.raises(OSError, match=r"^\w+Exception: ") as refused:
        transport.rename_exclusive(spark, str(tmp_path / "folder"), str(tmp_path / "file"))
    assert type(refused.value) is OSError  # a folder onto a file is no FileExistsError
    # PySpark raises this Java exception as its own class, not py4j's: an OSError all the same
    with pytest.raises(OSError, match="^IllegalArgumentException: .*UnknownHostException") as lost:
        transport.exists(spark, "hdfs://nameservice.invalid/shared")
    assert type(lost.value) is OSError
    assert transport.current_user(spark)
