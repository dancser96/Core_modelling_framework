"""The version store: a registered version published whole on the shared root, and read back
verified (`docs/components/lifecycle.md` → Publishing; Reading, fetching and retiring).

A version is the folder `<shared>/<use_case>/06_models/v003/`: `registration.json` and the files
its `files` lists, each with its SHA-256. `register` stages it on the workspace's disk and calls
`publish_version`, which copies it to `_staging-<token>` beside the versions, reads the copy back
and checks it, then moves it into place by the one rename that refuses an existing name. On HDFS
that rename is one step, so a version is published whole or not at all and never overwritten; a
number another registration took meanwhile fails, with no rewrite and no retry. A call
removes only the folders it made: a staging folder left by a killed registration is a row of
`list_registered`, never deleted.

The shared root may be `hdfs://`, which neither `pathlib` nor the bundle's loaders read, so every
reader copies the version to the workspace's disk first (`copy_tree`) and checks it there: the
files against the record at every open and fetch, and at an open also the model hash, the
resolved config's hash and what the record says of them: the record itself is hashed by nothing,
so its use case, entity, task, recipe hash, feature signature and observation window are bound
to the verified content (`_check_record_bound`).
`open_version` keeps its verified copy for the length of a `with` block, since scoring reads a
bundle from a folder. The record's format is `REGISTRATION_SCHEMA_VERSION`
with exactly `RECORD_KEYS`; `register` writes it, its `files` from `file_hashes`.
"""

import hashlib
import json
import re
import secrets
import tempfile
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
from pyspark.sql import SparkSession

from core_modelling import transport
from core_modelling.artifacts import local_path
from core_modelling.config.audit_log import read_resolved_config
from core_modelling.config.identities import (
    data_definition_hash,
    feature_signature,
    recipe_hash,
    resolved_input_hash,
    short,
    signed_features,
)
from core_modelling.config.replay import VERSION_NUMBER
from core_modelling.config.schema import UseCaseConfig
from core_modelling.environment import EnvironmentConfig, registered_dir
from core_modelling.model.bundle import Bundle, build_bundle, read_bundle_files
from core_modelling.periods import period_spec

REGISTRATION_SCHEMA_VERSION = 1
RECORD_FILE = "registration.json"
RESOLVED_CONFIG_FILE = "resolved_config.yml"
BUNDLE_FOLDER = "bundle"
STAGING_PREFIX = "_staging-"  # a name Spark, Hive and Impala skip
# Format 1's keys (lifecycle.md → `registration.json`): `register` writes exactly these.
RECORD_KEYS = ("registration_schema_version", "event", "event_id", "use_case", "entity",
               "domain", "product", "activity", "model_version", "note", "registered_at",
               "registered_by", "framework_version", "task", "model_hash", "recipe_hash",
               "feature_signature", "config_hash", "data_definition_hash", "resolved_input_hash",
               "sources_digest", "hash_version", "observation_window", "validation_period",
               "trained_at", "log_entries", "later_decisions", "metrics", "scoring_reference",
               "files")  # fmt: skip
# The record's keys `list_registered` shows as they are, between the version and the window.
LISTED_KEYS = ("registered_at", "registered_by", "entity", "domain", "product", "activity",
               "task", "note", "framework_version", "trained_at", "validation_period")  # fmt: skip
LISTING_COLUMNS = ["use_case", "version", *LISTED_KEYS, "observation_window", "model_hash",
                   "status"]  # fmt: skip
REGISTERED = "registered"  # the status of a version whose record this framework reads
STAGING = (
    "staging: left by a registration that did not finish, or one running now; the framework "
    "never deletes it"
)
RECORD_FIX = (
    "a version is read by the framework version that registered it, patch versions aside (raise "
    "the use case's pin when that is newer); a record changed by hand is never scored"
)
VERSION_FIX = (
    "a registered version never changes, so a damaged one is never scored; train the run again "
    "and register the new run (the damaged version's number is not given again)"
)
PUBLISH_FIX = "nothing was published: run register again"
STAGED_FIX = (
    "nothing was published; register writes the record it stages, so one it cannot read is a "
    "bug in the framework"
)


@dataclass(frozen=True)
class RegisteredVersion:
    """One registered version, verified: `folder`, the local copy of the whole version (which
    exists only inside `open_version`'s `with` block), and in memory its record
    (`registration.json`), the bundle built from its verified bytes and the resolved config the
    model was trained from."""

    use_case: str
    version: str
    folder: str
    record: dict
    bundle: Bundle
    resolved: UseCaseConfig


def next_version(
    env: EnvironmentConfig, spark: SparkSession, use_case: str, logged: list[str]
) -> str:
    """The next free version of `use_case`, `v` and three digits: one above the highest of the
    version folders on the shared root and of `logged` (the versions the workspace's audit log
    names), so a number is never given twice, also after its folder was removed by hand; `v001`
    when there is none."""
    for version in logged:
        _check_version_name(version)
    names = _version_names(transport.list_names(spark, registered_dir(env, use_case)))
    numbers = [int(name[1:]) for name in [*names, *logged]]
    return f"v{max(numbers, default=0) + 1:03d}"


def publish_version(
    env: EnvironmentConfig, spark: SparkSession, use_case: str, staged: str, version: str
) -> str:
    """Publish the local folder `staged` as `version` of `use_case` on the shared root, whole or
    not at all, and return the version's path. `staged` holds `registration.json`, its
    `model_version` `version`, and exactly the files its `files` lists with their SHA-256. The
    copy beside the versions is read back and checked before the rename moves it into place; a
    number another registration took meanwhile fails naming it and publishes nothing. On
    any failure the call removes its own staging folder, and nothing else."""
    _check_version_name(version)
    record_bytes = (_local_folder(staged) / RECORD_FILE).read_bytes()
    record = _parse_record(record_bytes, f"{staged}/{RECORD_FILE}", STAGED_FIX)
    _check_names(record, use_case, version, staged)
    staging = registered_dir(env, use_case, f"{STAGING_PREFIX}{secrets.token_hex(6)}")
    target = registered_dir(env, use_case, version)
    try:
        transport.copy_tree(spark, staged, staging)
        _check_copy(spark, staging, record, record_bytes)
        transport.move_into_place(
            spark,
            staging,
            target,
            taken=f"{version} is taken: another registration published {target} meanwhile; "
            f"{PUBLISH_FIX}, which takes the next number",
            published=f"{target} is there: this call may have published it; `registered` lists "
            "it, and registering the run again writes the missing log entry",
        )
    except BaseException as error:
        transport.discard(spark, staging, error)
        raise
    return target


@contextmanager
def open_version(
    env: EnvironmentConfig, spark: SparkSession, use_case: str, version: str | None = None
) -> Generator[RegisteredVersion, None, None]:
    """`version` of `use_case`, the latest when None, copied whole to a temporary folder on the
    workspace's disk and verified there (`_read_version`), for a `with` block. The copy,
    `RegisteredVersion.folder` (scoring takes `f"{folder}/bundle"`), is there only inside the
    block and is removed on leaving it; the record, the bundle and the resolved config stay
    usable after it."""
    version, source = _find_version(env, spark, use_case, version)
    with tempfile.TemporaryDirectory(prefix="core_modelling-") as temporary:
        folder = f"{temporary}/{version}"
        transport.copy_tree(spark, source, folder)
        yield _read_version(folder, use_case, version, source)


def _read_version(folder: str, use_case: str, version: str, origin: str) -> RegisteredVersion:
    """`version` of `use_case` from its copy at the local `folder`, verified: every file against
    the record (`_verify_folder`), the model hash the bundle's loader recomputes against the
    record's, and the resolved config's hash against the record's `resolved_input_hash`.
    `origin`, the version's folder on the shared root, names it in messages; the record is then
    bound to what was verified (`_check_record_bound`)."""
    record = _verify_folder(folder, use_case, version, origin)
    bundle = build_bundle(
        read_bundle_files(f"{folder}/{BUNDLE_FOLDER}"), f"{origin}/{BUNDLE_FOLDER}"
    )
    if bundle.model_hash != record["model_hash"]:
        raise ValueError(
            f"{origin}: the bundle's model hash is {short(bundle.model_hash)}, the record's "
            f"{short(record['model_hash'])}, so the record describes another model: {VERSION_FIX}"
        )
    resolved = read_resolved_config(f"{folder}/{RESOLVED_CONFIG_FILE}")
    found = resolved_input_hash(resolved)
    if found != record["resolved_input_hash"]:
        raise ValueError(
            f"{origin}: {RESOLVED_CONFIG_FILE} is as registered, yet hashes to {short(found)} "
            f"here and to {short(record['resolved_input_hash'])} in the record: this framework "
            f"reads it otherwise than {record['framework_version']}, which registered it; "
            f"{RECORD_FIX}"
        )
    _check_record_bound(record, bundle, resolved, origin)
    return RegisteredVersion(
        use_case=use_case,
        version=version,
        folder=folder,
        record=record,
        bundle=bundle,
        resolved=resolved,
    )


def _check_record_bound(record: dict, bundle: Bundle, resolved: UseCaseConfig, origin: str) -> None:
    """Refuse a record that says other than the verified content does, naming both values: whose
    and what model it is (`_owner_mismatch`) and the identities it repeats
    (`_identity_mismatch`). `origin` names the version in messages."""
    mismatch = _owner_mismatch(record, bundle, resolved) or _identity_mismatch(
        record, bundle, resolved
    )
    if mismatch:
        raise ValueError(
            f"{origin}: {mismatch}, so the record does not describe the version's content; "
            f"{RECORD_FIX}"
        )


def _owner_mismatch(record: dict, bundle: Bundle, resolved: UseCaseConfig) -> str:
    """Why the record's use case, entity or task is not the verified content's, "" when each is:
    its use case and entity against the resolved config's (the use case in any case),
    `data_definition_hash(resolved)`, which covers the entity, against the hash in the bundle's
    recipe (which the model hash covers) and the record's own, which ties the record's entity
    and task to the model, and its task against the bundle's."""
    entity, recipe = record["entity"], bundle.content["recipe"]["data_definition_hash"]
    if str(record["use_case"]).lower() != resolved.use_case.lower():
        mismatch = (
            f"the record's use case is {record['use_case']!r}, the resolved config's "
            f"{resolved.use_case!r}"
        )
    elif entity != resolved.entity:
        mismatch = f"the record's entity is {entity!r}, the resolved config's {resolved.entity!r}"
    elif (found := data_definition_hash(resolved)) != recipe:
        mismatch = (
            f"the resolved config's data definition hashes to {short(found)}, the bundle's "
            f"recipe holds {short(recipe)}"
        )
    elif record["data_definition_hash"] != recipe:
        mismatch = (
            f"the record's data_definition_hash is {short(str(record['data_definition_hash']))}, "
            f"the bundle's recipe holds {short(recipe)}"
        )
    elif record["task"] != bundle.task:
        mismatch = f"the record's task is {record['task']!r}, the bundle's {bundle.task!r}"
    else:
        mismatch = ""
    return mismatch


def _identity_mismatch(record: dict, bundle: Bundle, resolved: UseCaseConfig) -> str:
    """Why the record's `recipe_hash`, `feature_signature` or `observation_window` is not the
    verified content's, "" when each is: the two hashes recomputed from the bundle's recipe and
    encoder as `write_bundle` takes them for the manifest, the window the resolved config's
    `time.observation_window` in its period labels, as `build_record` stores it."""
    recipe = bundle.content["recipe"]
    signed = signed_features(bundle.encoder, recipe["monotone"])
    hashes = {"recipe_hash": recipe_hash(recipe), "feature_signature": feature_signature(signed)}
    for key, found in hashes.items():
        if record[key] != found:
            return f"the record's {key} is {short(str(record[key]))}, the bundle's {short(found)}"
    labels, stored = window_labels(resolved), record["observation_window"]
    if stored != labels:
        return (
            f"the record's observation_window is {stored['first']} to {stored['last']}, the "
            f"resolved config's {labels['first']} to {labels['last']}"
        )
    return ""


def window_labels(cfg: UseCaseConfig) -> dict[str, str]:
    """The config's observation window as its first and last period labels: the form a version's
    record stores it in."""
    window, spec = cfg.time.observation_window, period_spec(cfg)
    return {"first": spec.label(window.first), "last": spec.label(window.last)}


def list_registered(
    env: EnvironmentConfig, spark: SparkSession, use_cases: list[str] | None = None
) -> pd.DataFrame:
    """The versions of `use_cases` on the shared root (None: of every use case folder there), one
    row each with `LISTING_COLUMNS`: per use case the versions in the order of their numbers,
    then the staging folders. A version is described from its record; one whose record this
    framework cannot read, and a staging folder, are rows saying so in `status`. What is there is
    what is listed, so a removed version is a gap; nothing is deleted. Named use cases that have
    no row get one printed line, since a mistyped name otherwise lists nothing."""
    named = use_cases is not None
    if use_cases is None:  # the shared root's folders; a null root is the data root (`shared_path`)
        use_cases = transport.list_names(spark, env.roots.shared or env.roots.data)
    rows = []
    for use_case in use_cases:
        models = registered_dir(env, use_case)
        children = transport.list_names(spark, models)
        rows += [_listing_row(spark, use_case, name, f"{models}/{name}")
                 for name in _version_names(children)]  # fmt: skip
        rows += [{"use_case": use_case, "version": name, "status": STAGING}
                 for name in children if name.startswith(STAGING_PREFIX)]  # fmt: skip
    if named:
        listed = {row["use_case"] for row in rows}
        empty = [use_case for use_case in use_cases if use_case not in listed]
        if empty:
            root = env.roots.shared or env.roots.data
            print(f"no registered version of: {', '.join(empty)} under {root}; is the name right?")
    return pd.DataFrame(rows, columns=LISTING_COLUMNS)


def fetch_registered(
    env: EnvironmentConfig, spark: SparkSession, use_case: str, version: str, to: str
) -> str:
    """`version` of `use_case` copied to `to`, a new folder on the workspace's disk where its
    reports open in a browser, and every file checked there against the record; returns `to`. A
    copy that fails the check is removed again, so no unverified copy is left to open."""
    _, source = _find_version(env, spark, use_case, version)
    if _local_folder(to).exists():
        raise FileExistsError(f"{to} exists: a version is fetched into a new folder")
    try:
        transport.copy_tree(spark, source, to)
        _verify_folder(to, use_case, version, source)
    except BaseException as error:
        transport.discard(spark, to, error)
        raise
    return to


def registered_records(
    env: EnvironmentConfig, spark: SparkSession, use_case: str
) -> dict[str, dict]:
    """Every version of `use_case` on the shared root by its name, in the order of their numbers,
    with its record as published, read from the shared root alone (the files are not checked):
    what `register` reads to find a model already published. A version whose record is missing
    or that this framework cannot read fails naming it (`read_record`), since nobody can then
    tell its model."""
    names = _version_names(transport.list_names(spark, registered_dir(env, use_case)))
    return {name: read_record(env, spark, use_case, name) for name in names}


def read_record(env: EnvironmentConfig, spark: SparkSession, use_case: str, version: str) -> dict:
    """`version`'s record of `use_case` as published, read from the shared root alone (the files
    are not checked). A record that is missing, that this framework cannot read or that names
    another version or use case fails naming it."""
    _check_version_name(version)
    path = f"{registered_dir(env, use_case, version)}/{RECORD_FILE}"
    if not transport.exists(spark, path):
        raise FileNotFoundError(f"{path} is missing, so {version} is no version: {VERSION_FIX}")
    record = _parse_record(transport.read_bytes(spark, path), path, RECORD_FIX)
    _check_names(record, use_case, version, path)
    return record


def file_hashes(folder: str) -> dict[str, str]:
    """Every file under the local `folder` by its path in it (`/`-separated) with its SHA-256,
    hidden ones and Spark's `.crc` and `_SUCCESS` files included, the top-level record excluded:
    the record's `files`, as `register` writes them and every reader checks them."""
    root = _local_folder(folder)
    if not root.is_dir():
        raise FileNotFoundError(f"{folder} is not a folder")
    hashes = {}
    for path in sorted(root.rglob("*")):
        name = path.relative_to(root).as_posix()
        if path.is_file() and name != RECORD_FILE:
            with path.open("rb") as file:
                hashes[name] = hashlib.file_digest(file, "sha256").hexdigest()
    return hashes


def _check_copy(spark: SparkSession, staging: str, record: dict, record_bytes: bytes) -> None:
    """Refuse the staging copy on the shared root unless, read back to the workspace's disk, its
    record has the staged record's bytes and it holds exactly the record's files with their
    SHA-256 (`_check_files`)."""
    with tempfile.TemporaryDirectory(prefix="core_modelling-") as temporary:
        back = f"{temporary}/copy"
        transport.copy_tree(spark, staging, back)
        if (_local_folder(back) / RECORD_FILE).read_bytes() != record_bytes:
            raise ValueError(
                f"{staging}: the copy's {RECORD_FILE} is not the staged one; {PUBLISH_FIX}"
            )
        _check_files(back, record, staging, PUBLISH_FIX)


def _find_version(
    env: EnvironmentConfig, spark: SparkSession, use_case: str, version: str | None
) -> tuple[str, str]:
    """`version` of `use_case`, the latest when None, and its folder on the shared root; one
    that is not there fails naming the versions that are."""
    if version is not None:
        _check_version_name(version)
    models = registered_dir(env, use_case)
    names = _version_names(transport.list_names(spark, models))
    chosen = names[-1] if version is None and names else version
    if chosen not in names:
        wanted = "registered version" if version is None else f"version {version}"
        if not names:
            raise FileNotFoundError(
                f"use case {use_case!r} has no registered version under {models}: "
                "is the use case's name right?"
            )
        raise FileNotFoundError(
            f"use case {use_case!r} has no {wanted} under {models}; its versions: {names}"
        )
    return chosen, registered_dir(env, use_case, chosen)


def _verify_folder(folder: str, use_case: str, version: str, origin: str) -> dict:
    """The record of the version copied to the local `folder`, after checking that this
    framework reads its format, that it is `version` of `use_case`, and that the folder holds
    exactly its files with their SHA-256; `origin` names the version's folder in messages."""
    path = _local_folder(folder) / RECORD_FILE
    if not path.is_file():
        raise FileNotFoundError(f"{origin} holds no {RECORD_FILE}: it is no registered version")
    record = _parse_record(path.read_bytes(), f"{origin}/{RECORD_FILE}", RECORD_FIX)
    _check_names(record, use_case, version, origin)
    _check_files(folder, record, origin, VERSION_FIX)
    return record


def _check_files(folder: str, record: dict, origin: str, fix: str) -> None:
    """Refuse the local `folder` unless it holds exactly the record's `files` beside the record,
    each with the SHA-256 the record gives, naming every file that differs; `origin` names the
    folder in the message and `fix` says what to do."""
    found, listed = file_hashes(folder), record["files"]
    extra, missing = sorted(set(found) - set(listed)), sorted(set(listed) - set(found))
    if extra or missing:
        raise ValueError(
            f"{origin}: the folder holds {extra}, which {RECORD_FILE} does not list, and lacks "
            f"{missing}, which it lists; a version holds exactly its record's files: {fix}"
        )
    changed = sorted(name for name, digest in listed.items() if found[name] != digest)
    if changed:
        raise ValueError(
            f"{origin}: {changed} do not have the SHA-256 {RECORD_FILE} records, so they changed "
            f"after it was written: {fix}"
        )


def _listing_row(spark: SparkSession, use_case: str, name: str, folder: str) -> dict:
    """One version folder's row of `list_registered`, from its record on the shared root; a
    record that is missing, that this framework cannot read, or that names another version or
    use case (`_name_mismatch`: a folder copied by hand, which open, fetch and `register` refuse)
    is a row saying why."""
    path = f"{folder}/{RECORD_FILE}"
    if not transport.exists(spark, path):
        return {"use_case": use_case, "version": name, "status": f"not readable: no {RECORD_FILE}"}
    record, reason = _readable_record(transport.read_bytes(spark, path))
    reason = reason or _name_mismatch(record, use_case, name)
    if reason:
        return {"use_case": use_case, "version": name, "status": f"not readable: {reason}"}
    window = record["observation_window"]
    return {"use_case": use_case, "version": name, **{key: record[key] for key in LISTED_KEYS},
            "observation_window": f"{window['first']} to {window['last']}",
            "model_hash": short(record["model_hash"]), "status": REGISTERED}  # fmt: skip


def _parse_record(data: bytes, where: str, fix: str) -> dict:
    """The record from its bytes; one this framework cannot read is refused naming why, and
    `fix` says what to do."""
    record, reason = _readable_record(data)
    if record is None:
        raise ValueError(f"{where}: {reason}; {fix}")
    return record


def _readable_record(data: bytes) -> tuple[dict | None, str]:
    """A record's bytes as the record and "" when this framework reads it; else None and why
    not: not valid JSON, no JSON object, another `registration_schema_version` (both numbers
    named), keys other than `RECORD_KEYS`, `files` no mapping, `observation_window` no mapping
    with `first` and `last`, or `model_hash` no text. `list_registered` shows the reason, the
    readers raise on it."""
    try:
        record = json.loads(data)
    except ValueError as err:  # JSONDecodeError and UnicodeDecodeError both are
        return None, f"{RECORD_FILE} is not valid JSON ({err})"
    if not isinstance(record, dict):
        return None, f"{RECORD_FILE} holds a {type(record).__name__}, not a JSON object"
    found = record.get("registration_schema_version")
    if found != REGISTRATION_SCHEMA_VERSION:
        return None, (
            f"registration_schema_version {found}; this framework reads "
            f"{REGISTRATION_SCHEMA_VERSION}"
        )
    if sorted(record) != sorted(RECORD_KEYS):
        missing = sorted(set(RECORD_KEYS) - set(record))
        extra = sorted(set(record) - set(RECORD_KEYS))
        return None, f"{RECORD_FILE} lacks the keys {missing} and carries {extra}"
    if not isinstance(record["files"], dict):
        return None, f"{RECORD_FILE}'s files is not a mapping of each file's path to its SHA-256"
    window = record["observation_window"]
    if not (isinstance(window, dict) and {"first", "last"} <= set(window)):
        return None, f"{RECORD_FILE}'s observation_window is not a mapping with first and last"
    if not isinstance(record["model_hash"], str):
        return None, f"{RECORD_FILE}'s model_hash is not text"
    return record, ""


def _name_mismatch(record: dict, use_case: str, version: str) -> str:
    """Why `record` is not that of `version` of `use_case`, "" when it is (the use case in any
    case, as its folder's name is lower-cased)."""
    if record["model_version"] == version and str(record["use_case"]).lower() == use_case.lower():
        return ""
    return (
        f"{RECORD_FILE} records {record['model_version']} of {record['use_case']!r}, not "
        f"{version} of {use_case!r}; a record belongs to the one folder it is published as"
    )


def _check_names(record: dict, use_case: str, version: str, where: str) -> None:
    """Refuse a record of another version or use case than the one it is published as or read
    from, naming `where` it was found."""
    if mismatch := _name_mismatch(record, use_case, version):
        raise ValueError(f"{where}: {mismatch}")


def _check_version_name(version: str) -> None:
    """Refuse a name that is not a version's (`v003`): it would also lead a path elsewhere."""
    if not isinstance(version, str) or not re.fullmatch(VERSION_NUMBER, version):
        raise ValueError(f"{version!r} is not a version: v and three digits or more, such as v003")


def _version_names(names: list[str]) -> list[str]:
    """The version folders (`v003`) among `names`, in the order of their numbers. The store's
    names are its format, so a folder renamed by hand to any other name is outside it and is not
    a version anywhere, the listing included."""
    versions = [name for name in names if re.fullmatch(VERSION_NUMBER, name)]
    return sorted(versions, key=lambda name: int(name[1:]))


def _local_folder(folder: str) -> Path:
    """`folder` on the workspace's disk as a `Path`; a URI (`local_path`) and a relative path,
    which would resolve against the working directory (T5), are refused."""
    path = local_path(folder)
    if not path.is_absolute():
        raise ValueError(f"{folder} is relative: give an absolute folder on the workspace's disk")
    return path
