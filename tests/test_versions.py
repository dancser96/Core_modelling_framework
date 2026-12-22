"""The version store with the shared root on a second local folder, given as a `file://` URI so
that no shared path can pass through `pathlib`: a version published whole or not at all, the
checks every read makes, the version numbers and the listing (lifecycle.md). The versions are
hand-built (a few files and a record with their hashes, no trained model), but those of a record
bound to its content at open, which take the registered card (`registered_card`) on a copy;
`open_version` on a real version is otherwise `tests/test_register.py`'s."""

import hashlib
import json
import re
import shutil
from pathlib import Path

import pytest
from conftest import Registered, copy_version_as
from pyspark.sql import SparkSession

from core_modelling import transport
from core_modelling.environment import EnvironmentConfig, Roots, registered_dir
from core_modelling.lifecycle import fetch_registered, list_registered
from core_modelling.lifecycle.versions import (
    LISTING_COLUMNS,
    RECORD_FILE,
    RECORD_KEYS,
    REGISTERED,
    STAGING,
    next_version,
    open_version,
    publish_version,
)

USE_CASE = "demo_use_case"
FILES = {
    "bundle/bundle.json": b'{"task": "binary"}\n',
    "bundle/model.txt": b"tree\n" * 2000,
    "resolved_config.yml": b"use_case: demo_use_case\n",
    "drift_reference/_drift_reference.json": b"{}\n",
    # Spark's own files beside a parquet it wrote: listed, they publish and verify like any other
    "drift_reference/.part-0.parquet.crc": b"crc",
    "drift_reference/_SUCCESS": b"",
    "reports/eda.html": b"<html></html>\n",
}


@pytest.fixture
def env(tmp_path: Path) -> EnvironmentConfig:
    """An environment whose shared root is a second local folder, given as a `file://` URI."""
    roots = Roots(data=str(tmp_path / "data"), shared=f"file://{tmp_path / 'shared'}")
    return EnvironmentConfig(schema_version=1, entity="entity_a", roots=roots)


def models_folder(tmp_path: Path) -> Path:
    """The use case's registered folder on the shared root, as the disk shows it."""
    return tmp_path / "shared" / USE_CASE / "06_models"


def tree_hashes(folder: Path) -> dict[str, str]:
    """Every file under `folder`, the record included, by its relative path with its SHA-256."""
    return {
        path.relative_to(folder).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(folder.rglob("*"))
        if path.is_file()
    }


def build_record(version: str, files: dict[str, bytes]) -> dict:
    """A record of format 1 for `version` of the use case, its `files` hashed here from `files`;
    the keys the store does not read are None."""
    return {
        **dict.fromkeys(RECORD_KEYS),
        "registration_schema_version": 1,
        "event": "registered",
        "use_case": USE_CASE,
        "entity": "entity_a",
        "model_version": version,
        "registered_at": "2026-12-15T10:00:00+00:00",
        "registered_by": "a_user",
        "task": "binary",
        "model_hash": "a" * 64,
        "resolved_input_hash": "b" * 64,
        "observation_window": {"first": "2024-01", "last": "2024-12"},
        "files": {name: hashlib.sha256(data).hexdigest() for name, data in files.items()},
    }


def stage(folder: Path, version: str, files: dict[str, bytes] = FILES) -> str:
    """A staged version at `folder`, as `register` stages one: `files` and a record listing
    them."""
    for name, data in files.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(data)
    (folder / RECORD_FILE).write_text(json.dumps(build_record(version, files), indent=2))
    return str(folder)


def flip_byte(path: Path) -> bytes:
    """Change the first byte of the file at `path`, or give an empty one a byte; returns the
    bytes it held."""
    data = path.read_bytes()
    path.write_bytes(bytes([data[0] ^ 1]) + data[1:] if data else b"\x01")
    return data


def test_a_published_version_is_listed_and_fetched_byte_for_byte(
    spark: SparkSession, env: EnvironmentConfig, tmp_path: Path
) -> None:
    """The first version is v001; published, it is the staged folder byte for byte with no
    staging folder left, a row of the listing from its record, and fetched the same bytes
    again."""
    version = next_version(env, spark, USE_CASE, [])
    assert version == "v001"
    staged = stage(tmp_path / "staged", version)
    path = publish_version(env, spark, USE_CASE, staged, version)
    assert path == registered_dir(env, USE_CASE, "v001")
    published = models_folder(tmp_path) / "v001"
    assert tree_hashes(published) == tree_hashes(Path(staged))
    assert transport.list_names(spark, registered_dir(env, USE_CASE)) == ["v001"]
    to = str(tmp_path / "fetched")
    assert fetch_registered(env, spark, USE_CASE, "v001", to) == to
    assert tree_hashes(Path(to)) == tree_hashes(published)
    table = list_registered(env, spark)
    assert list(table.columns) == LISTING_COLUMNS and len(table) == 1
    row = table.iloc[0]
    assert (row["use_case"], row["version"], row["status"]) == (USE_CASE, "v001", REGISTERED)
    assert (row["task"], row["model_hash"]) == ("binary", "a" * 12)
    assert row["observation_window"] == "2024-01 to 2024-12"
    assert list_registered(env, spark, [USE_CASE]).equals(table)
    assert next_version(env, spark, USE_CASE, []) == "v002"


def test_a_changed_byte_in_any_file_is_refused(
    spark: SparkSession, env: EnvironmentConfig, tmp_path: Path
) -> None:
    """A byte changed in a staged file after its record was written is refused at publishing,
    which publishes nothing and leaves no staging folder; one changed in any file of a published
    version is refused by name at every open (the latest when none is named) and every fetch,
    and a refused fetch leaves no copy."""
    staged = stage(tmp_path / "staged", "v001")
    flip_byte(Path(staged) / "reports" / "eda.html")
    with pytest.raises(ValueError, match=r"_staging-\w+: \['reports/eda\.html'\] do not have"):
        publish_version(env, spark, USE_CASE, staged, "v001")
    assert transport.list_names(spark, registered_dir(env, USE_CASE)) == []
    for version in ("v001", "v002"):
        publish_version(env, spark, USE_CASE, stage(tmp_path / version, version), version)
    latest, to = models_folder(tmp_path) / "v002", tmp_path / "fetched"
    for name in FILES:
        held = flip_byte(latest / name)
        refused = rf"v002: \['{re.escape(name)}'\] do not have the SHA-256"
        with pytest.raises(ValueError, match=refused):
            with open_version(env, spark, USE_CASE):
                pass
        with pytest.raises(ValueError, match=refused):
            fetch_registered(env, spark, USE_CASE, "v002", str(to))
        assert not to.exists()
        (latest / name).write_bytes(held)
    assert fetch_registered(env, spark, USE_CASE, "v002", str(to)) == str(to)


def test_a_file_added_or_missing_is_refused(
    spark: SparkSession, env: EnvironmentConfig, tmp_path: Path
) -> None:
    """A file the record does not list (here the `.crc` file Spark leaves beside a file it
    wrote) and a listed file that is missing are each refused by name, at publishing, which
    then leaves nothing on the shared root, and at a fetch."""
    extra = Path(stage(tmp_path / "extra", "v001"))
    (extra / "bundle" / ".model.txt.crc").write_bytes(b"crc")
    with pytest.raises(ValueError, match=r"holds \['bundle/\.model\.txt\.crc'\], which"):
        publish_version(env, spark, USE_CASE, str(extra), "v001")
    missing = Path(stage(tmp_path / "missing", "v001"))
    (missing / "reports" / "eda.html").unlink()
    with pytest.raises(ValueError, match=r"holds \[\], .* lacks \['reports/eda\.html'\], which"):
        publish_version(env, spark, USE_CASE, str(missing), "v001")
    assert transport.list_names(spark, registered_dir(env, USE_CASE)) == []
    publish_version(env, spark, USE_CASE, stage(tmp_path / "staged", "v001"), "v001")
    published, to = models_folder(tmp_path) / "v001", str(tmp_path / "fetched")
    (published / "_SUCCESS").write_bytes(b"")
    with pytest.raises(ValueError, match=r"holds \['_SUCCESS'\], which"):
        fetch_registered(env, spark, USE_CASE, "v001", to)
    (published / "_SUCCESS").unlink()
    (published / "resolved_config.yml").unlink()
    with pytest.raises(ValueError, match=r"lacks \['resolved_config\.yml'\], which"):
        fetch_registered(env, spark, USE_CASE, "v001", to)
    assert not Path(to).exists()


def test_a_number_taken_meanwhile_fails_and_the_next_call_takes_the_next(
    spark: SparkSession, env: EnvironmentConfig, tmp_path: Path
) -> None:
    """Two registrations choose v001 and the other renames first: ours fails naming v001,
    publishes nothing, leaves the other's version as it was and no staging folder, and the next
    call takes v002 (no rewrite, no retry)."""
    ours = next_version(env, spark, USE_CASE, [])
    theirs = stage(tmp_path / "theirs", "v001", {"bundle/model.txt": b"theirs"})
    publish_version(env, spark, USE_CASE, theirs, next_version(env, spark, USE_CASE, []))
    before = tree_hashes(models_folder(tmp_path) / "v001")
    with pytest.raises(FileExistsError, match="^v001 is taken"):
        publish_version(env, spark, USE_CASE, stage(tmp_path / "ours", ours), ours)
    assert transport.list_names(spark, registered_dir(env, USE_CASE)) == ["v001"]
    assert tree_hashes(models_folder(tmp_path) / "v001") == before
    again = next_version(env, spark, USE_CASE, [])
    assert again == "v002"
    publish_version(env, spark, USE_CASE, stage(tmp_path / "again", again), again)
    assert list(list_registered(env, spark)["version"]) == ["v001", "v002"]


def test_a_number_the_log_names_is_not_reused(
    spark: SparkSession, env: EnvironmentConfig, tmp_path: Path
) -> None:
    """A version removed by hand is a gap in the listing and is no longer fetched, and
    its number is not given again while the audit log names it, where the folders alone would
    give it again."""
    for version in ("v001", "v002"):
        publish_version(env, spark, USE_CASE, stage(tmp_path / version, version), version)
    shutil.rmtree(models_folder(tmp_path) / "v002")
    assert next_version(env, spark, USE_CASE, []) == "v002"
    version = next_version(env, spark, USE_CASE, ["v001", "v002"])
    assert version == "v003"
    publish_version(env, spark, USE_CASE, stage(tmp_path / "third", version), version)
    assert list(list_registered(env, spark)["version"]) == ["v001", "v003"]
    with pytest.raises(FileNotFoundError, match=r"no version v002 .* \['v001', 'v003'\]"):
        fetch_registered(env, spark, USE_CASE, "v002", str(tmp_path / "fetched"))
    with pytest.raises(ValueError, match="'2' is not a version"):
        next_version(env, spark, USE_CASE, ["2"])
    with pytest.raises(ValueError, match="is not a version"):
        fetch_registered(env, spark, USE_CASE, "../v001", str(tmp_path / "fetched"))


def test_a_staging_folder_left_behind_is_listed_and_kept(
    spark: SparkSession, env: EnvironmentConfig, tmp_path: Path
) -> None:
    """A staging folder a killed registration left takes no number, is no version to open, is a
    row of the listing after the versions, and stays through a publish and a listing: the
    framework never deletes it."""
    left = models_folder(tmp_path) / "_staging-0123456789ab"
    left.mkdir(parents=True)
    (left / "bundle.json").write_bytes(b"{}")
    with pytest.raises(FileNotFoundError, match="has no registered version"):
        with open_version(env, spark, USE_CASE):
            pass
    assert next_version(env, spark, USE_CASE, []) == "v001"
    publish_version(env, spark, USE_CASE, stage(tmp_path / "staged", "v001"), "v001")
    table = list_registered(env, spark)
    assert list(table["version"]) == ["v001", "_staging-0123456789ab"]
    assert list(table["status"]) == [REGISTERED, STAGING]
    assert next_version(env, spark, USE_CASE, []) == "v002"
    assert (left / "bundle.json").read_bytes() == b"{}"
    names = transport.list_names(spark, registered_dir(env, USE_CASE))
    assert names == ["_staging-0123456789ab", "v001"]


def test_a_version_folder_copied_by_hand_is_not_readable(
    spark: SparkSession, env: EnvironmentConfig, tmp_path: Path
) -> None:
    """A published version copied by hand to the next number is a "not readable" row of the
    listing naming the version its record names, as a fetch refuses it."""
    publish_version(env, spark, USE_CASE, stage(tmp_path / "staged", "v001"), "v001")
    shutil.copytree(models_folder(tmp_path) / "v001", models_folder(tmp_path) / "v002")
    copied = "records v001 of 'demo_use_case', not v002 of 'demo_use_case'"
    registered, hand_copy = list(list_registered(env, spark)["status"])
    assert registered == REGISTERED
    assert hand_copy.startswith("not readable: ") and copied in hand_copy
    with pytest.raises(ValueError, match=copied):
        fetch_registered(env, spark, USE_CASE, "v002", str(tmp_path / "fetched"))


def test_another_record_format_is_refused_and_listed(
    spark: SparkSession, env: EnvironmentConfig, tmp_path: Path
) -> None:
    """A record of another `registration_schema_version` is refused naming both numbers at
    publishing, which publishes nothing, and at an open, and is a row of the listing saying so,
    as is a version folder without a record; a record of another version than the one
    published is refused."""
    newer = Path(stage(tmp_path / "newer", "v001"))
    record = json.loads((newer / RECORD_FILE).read_text())
    (newer / RECORD_FILE).write_text(json.dumps({**record, "registration_schema_version": 2}))
    other_format = "registration_schema_version 2; this framework reads 1"
    with pytest.raises(ValueError, match=other_format):
        publish_version(env, spark, USE_CASE, str(newer), "v001")
    assert transport.list_names(spark, registered_dir(env, USE_CASE)) == []
    # Placed by hand: a version a newer framework published, and a folder without a record
    shutil.copytree(newer, models_folder(tmp_path) / "v001")
    (models_folder(tmp_path) / "v002").mkdir()
    with pytest.raises(ValueError, match=other_format):
        with open_version(env, spark, USE_CASE, "v001"):
            pass
    table = list_registered(env, spark)
    assert list(table["version"]) == ["v001", "v002"]
    unreadable = [f"not readable: {other_format}", f"not readable: no {RECORD_FILE}"]
    assert list(table["status"]) == unreadable
    with pytest.raises(ValueError, match="records v001 of 'demo_use_case', not v003 of"):
        publish_version(env, spark, USE_CASE, stage(tmp_path / "wrong", "v001"), "v003")


def with_shared(registered: Registered, shared: Path) -> EnvironmentConfig:
    """`registered`'s environment with its shared root at `shared`, given as a `file://` URI."""
    roots = registered.env.roots.model_copy(update={"shared": f"file://{shared}"})
    return registered.env.model_copy(update={"roots": roots})


def registered_folder(registered: Registered) -> Path:
    """The folder of `registered`'s version on its shared root, as the disk shows it."""
    record = registered.record
    uri = registered_dir(registered.env, record["use_case"], record["model_version"])
    return Path(uri.removeprefix("file://"))


@pytest.mark.parametrize(
    ("key", "value", "refused"),
    [
        (
            "entity",
            "entity_b",
            "record's entity is 'entity_b', the resolved config's 'entity_a'",
        ),
        ("task", "regression", "record's task is 'regression', the bundle's 'binary'"),
        (
            "recipe_hash",
            "0" * 64,
            "record's recipe_hash is 000000000000, the bundle's [0-9a-f]{12}",
        ),
        (
            "feature_signature",
            "0" * 64,
            "record's feature_signature is 000000000000, the bundle's [0-9a-f]{12}",
        ),
        (
            "observation_window",
            {"first": "2000-01", "last": "2000-12"},
            r"record's observation_window is 2000-01 to 2000-12, the resolved config's \S+ to \S+",
        ),
    ],
)
def test_a_record_changed_by_hand_is_refused_at_open(
    spark: SparkSession,
    registered_card: Registered,
    tmp_path: Path,
    key: str,
    value: object,
    refused: str,
) -> None:
    """A record whose entity, task, recipe hash, feature signature or observation window was
    rewritten by hand, every file as registered, is refused at open naming both values, on a copy
    of the shared root."""
    record = registered_card.record
    folder = tmp_path / "shared" / record["use_case"] / "06_models" / record["model_version"]
    shutil.copytree(registered_folder(registered_card), folder)
    (folder / RECORD_FILE).write_text(json.dumps({**record, key: value}))
    env = with_shared(registered_card, tmp_path / "shared")
    with pytest.raises(ValueError, match=rf"{refused}, so the record does not describe"):
        with open_version(env, spark, record["use_case"], record["model_version"]):
            pass


def test_a_version_copied_under_another_use_case_with_its_record_renamed_is_refused(
    spark: SparkSession, registered_card: Registered, tmp_path: Path
) -> None:
    """A version folder copied under another use case's name with only its record renamed is
    refused at open naming both use cases; the copy registering the same run under that name
    would give (`copy_version_as`) opens as that use case's."""
    record, shared = registered_card.record, tmp_path / "shared"
    use_case, version = record["use_case"], record["model_version"]
    env = with_shared(registered_card, shared)
    copy_version_as(registered_card, shared, "cc_twin")
    with open_version(env, spark, "cc_twin", version) as opened:
        assert (opened.record["use_case"], opened.resolved.use_case) == ("cc_twin", "cc_twin")
    folder = shared / "cc_copy" / "06_models" / version
    shutil.copytree(registered_folder(registered_card), folder)
    (folder / RECORD_FILE).write_text(json.dumps({**record, "use_case": "cc_copy"}))
    refused = f"record's use case is 'cc_copy', the resolved config's '{use_case}'"
    with pytest.raises(ValueError, match=refused):
        with open_version(env, spark, "cc_copy", version):
            pass


def test_a_mistyped_use_case_is_named_in_the_listing_and_the_fetch(
    spark: SparkSession,
    env: EnvironmentConfig,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Needs the `spark` fixture. `list_registered` returns the same table and prints one line
    naming the named use cases with no version; `fetch_registered` of such a use case asks
    whether the name is right instead of showing an empty list."""
    publish_version(env, spark, USE_CASE, stage(tmp_path / "staged", "v001"), "v001")
    capsys.readouterr()
    table = list_registered(env, spark, [USE_CASE, "demo_use_cse"])
    assert list(table["use_case"]) == [USE_CASE]
    printed = capsys.readouterr().out
    assert re.fullmatch(
        r"no registered version of: demo_use_cse under .*; is the name right\?\n", printed
    )
    list_registered(env, spark)
    assert capsys.readouterr().out == ""
    with pytest.raises(FileNotFoundError, match=r"no registered version under .*name right\?"):
        fetch_registered(env, spark, "demo_use_cse", "v001", str(tmp_path / "to"))
