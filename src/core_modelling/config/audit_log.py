"""The decision audit log (D-125): append-only entries beside a frozen config.

The config is the intent, immutable once the target is built. Every later decision, by a person or
a rule, is one small JSON file, `<seq>.json`, in the log folder of one use case and data definition
(`audit_log_dir`, which carries the entity through the hash). Entries are never edited, but for a
person's reason (`update_reason`), which is documentation: a reversal is a new entry. A stage writes
none: what it found and ran is in its own folder, and a run's facts in the run's. The entry model
and the replay (entries → resolved config) are in `replay.py`; this module stores and writes entries
and holds the public functions `record_decision`, `update_reason`, `resolve_config` and
`show_decisions` (the CLI command `decide` is in `__main__`), `copy_decisions`, which carries the
feature decisions of another data definition of the use case over, `read_resolved_config` for a
saved resolved config (`read_stored_config`: its mapping as stored, for the hashes), and
`load_entries`, a log's checked entries. `resolve_config` is the one place that reads Feature
Checks' stored findings (`stored_findings`) and hands them to the replay, which holds the features
they flag (D-134); `resolve_entries` is the same on findings just computed.
`record_sign_off` and `record_register` write those two entries, and `export_log` gives the log as
one document, a version's `decisions.json`. Every writer leaves `definition.json` beside the log
folder, once: what the data definition holds, so a log whose config is lost can still be told apart
and re-keyed. `compared_periods.json`, beside it too, lists the periods any Feature Checks run
compared, which can no longer become the validation period (D-088). The log is on the workspace's
disk (`roots.data`, D-144).
"""

import copy
import getpass
import json
import logging
import os
import re
from collections.abc import Sequence
from pathlib import Path

import pandas as pd
import yaml
from pydantic import ValidationError

from core_modelling import __version__
from core_modelling.artifacts import (
    STAGE_SCHEMA_VERSIONS,
    json_text,
    local_path,
    read_json,
    stage_json,
    utc_now,
    write_json,
)
from core_modelling.config import load_config
from core_modelling.config.identities import (
    HASH_VERSION,
    config_hash,
    data_definition_hash,
    data_definition_parts,
    feature_signature,
    resolved_input_hash,
    short,
)
from core_modelling.config.migrations import CURRENT_SCHEMA_VERSION, MIGRATIONS, migrate
from core_modelling.config.names import (
    check_names,
    describe_unknown,
    known_columns,
    named_columns,
    unchecked_reason,
)
from core_modelling.config.replay import (
    FEATURE_OPS,
    GAINED_HINT,
    LOGGABLE_SETTINGS,
    RUN_NUMBER,
    STAGE_NAMES,
    VERSION_NUMBER,
    By,
    Entry,
    check_candidates,
    check_settable,
    decisions_in_force,
    effective_entries,
    get_at,
    open_flags,
    replay,
    set_at,
    validate_raw,
    write_resolved,
)
from core_modelling.config.schema import UseCaseConfig
from core_modelling.environment import (
    EnvironmentConfig,
    audit_log_dir,
    check_entity,
    feature_dir,
    load_environment,
)
from core_modelling.periods import period_spec

__all__ = [
    "copy_decisions",
    "load_entries",
    "read_resolved_config",
    "record_decision",
    "record_register",
    "resolve_config",
    "show_decisions",
    "update_reason",
]

LOG_SCHEMA_VERSION = 1
LOG_EXPORT_SCHEMA_VERSION = 1  # the log as one document, a version's `decisions.json`
DEFINITION_SCHEMA_VERSION = 1  # `definition.json`, never rewritten, so its format is numbered
DEFINITION = "definition.json"  # beside the log folder, written once
COMPARED_SCHEMA_VERSION = 1
COMPARED = "compared_periods.json"  # beside the log folder: an EDA rerun removes `feature_checks/`
REGISTER_ATTEMPTS = 5  # a `register` entry that loses its seq to another writer takes the next
COLUMNS = ["seq", "time", "by", "stage", "op", "run", "what", "reason", "evidence"]
REASON_PLACEHOLDER = "<why>"  # the reason in the calls Feature Checks' report gives to copy
DECISION_OPS = ("exclude", "include", "keep", "set", "revert")  # `record_decision`'s operations
UNDONE = {"exclude": "excludes", "include": "includes", "keep": "keeps", "set": "settings",
          "sign_off": "sign-offs"}  # what a revert prints as undone, by operation  # fmt: skip

logger = logging.getLogger(__name__)


def _read_entry(path: Path) -> Entry:
    """One entry file; a corrupt, newer-schema or malformed entry fails naming the file."""
    try:
        data = json.loads(path.read_text())
    except ValueError as exc:  # JSONDecodeError and UnicodeDecodeError both are
        raise ValueError(f"audit log entry {path} is not valid JSON: {exc}") from exc
    version = data.get("log_schema_version") if isinstance(data, dict) else None
    if version != LOG_SCHEMA_VERSION:
        raise ValueError(
            f"audit log entry {path} has log_schema_version {version}; this version reads "
            f"{LOG_SCHEMA_VERSION}; raise the use case's framework pin when it is newer, or "
            "restore the file when it was changed by hand"
        )
    try:
        entry = Entry.model_validate(data)
    except (ValidationError, ValueError) as exc:
        raise ValueError(f"audit log entry {path} is not valid: {exc}") from exc
    if path.stem != f"{entry.seq:04d}":
        raise ValueError(f"audit log entry {path} carries seq {entry.seq}; the file name disagrees")
    return entry


def read_entries(log_dir: str) -> list[Entry]:
    """Every entry of a log folder in `seq` order; a missing folder is an empty log. A revert to
    an entry the log does not hold fails loud."""
    folder = local_path(log_dir)
    if not folder.is_dir():
        return []
    entries = sorted((_read_entry(path) for path in folder.glob("*.json")), key=lambda e: e.seq)
    held = {0, *(entry.seq for entry in entries)}
    for entry in entries:
        if entry.op == "revert" and entry.to_seq not in held:
            raise ValueError(
                f"audit log {log_dir}: entry {entry.seq} reverts to entry {entry.to_seq}, which "
                "the log does not hold: its file was removed by hand; restore it"
            )
    return entries


def _next_seq(entries: list[Entry]) -> int:
    """A new entry's number: the last entry's plus one, 1 for an empty log."""
    return entries[-1].seq + 1 if entries else 1


def _read_numbers(
    log_dir: str, field: str, pattern: str, expected: str, op: str | None = None
) -> list[str]:
    """The values of one field (`run_id`, `model_version`) a log folder's entries hold, of every
    entry or only of `op`'s, read leniently: only that field and the op, so an entry a newer
    framework version wrote does not stop the count. A file that is not JSON, or a value that
    does not match `pattern` (`expected` says what it should be), fails naming the file, since a
    number must never be given twice."""
    folder = local_path(log_dir)
    numbers = []
    for path in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        try:
            data = json.loads(path.read_text())
        except ValueError as exc:  # JSONDecodeError and UnicodeDecodeError both are
            raise ValueError(f"audit log entry {path} is not valid JSON: {exc}") from exc
        if not isinstance(data, dict):
            raise ValueError(f"audit log entry {path} is not a JSON object")
        number = data.get(field)
        if number is None or (op is not None and data.get("op") != op):
            continue
        if not isinstance(number, str) or not re.fullmatch(pattern, number):
            raise ValueError(f"audit log entry {path}: {field} {number!r} is not {expected}")
        numbers.append(number)
    return numbers


def read_run_ids(log_dir: str) -> list[str]:
    """The run numbers a log folder's entries name (`run_id`), read leniently (`_read_numbers`),
    for `create_run`."""
    return _read_numbers(log_dir, "run_id", RUN_NUMBER, "a run number such as 'r007'")


def read_registered_versions(log_dir: str) -> list[str]:
    """The version numbers a log folder's `register` entries name (`model_version`), read
    leniently (`_read_numbers`), for the next version's number."""
    return _read_numbers(
        log_dir, "model_version", VERSION_NUMBER, "a version such as 'v003'", op="register"
    )


def export_log(entries: list[Entry]) -> bytes:
    """The entries as one JSON document: `log_export_schema_version` and `entries`, each entry as
    stored; read back with `Entry.model_validate` it equals `entries`. A version's
    `decisions.json` holds the whole log as it was when the run was registered."""
    stored = [entry.model_dump(mode="json", by_alias=True, exclude_unset=True) for entry in entries]
    document = {"log_export_schema_version": LOG_EXPORT_SCHEMA_VERSION, "entries": stored}
    return json_text(document, "decisions.json").encode("utf-8")


def load_entries(
    cfg: UseCaseConfig, env: EnvironmentConfig, *, warn_if_missing: bool = True
) -> list[Entry]:
    """The entries of the use case's log, checked: one written under another data
    definition fails citing its `seq`. A reader warns when the data definition's own folder is
    missing, since a wrong root looks like an empty log (a log no person has written to yet is
    normal); a writer, which starts a new log there, passes `warn_if_missing=False`. A config of
    another entity than the environment's is refused first (`check_entity`), so no reader or
    writer of the log reaches another entity's root."""
    check_entity(cfg, env)
    log_dir = audit_log_dir(env, cfg)
    entries = read_entries(log_dir)
    if warn_if_missing and not local_path(log_dir).parent.is_dir():
        logger.warning("no audit log at %s: 0 entries replayed", log_dir)
    expected = data_definition_hash(cfg)
    for entry in entries:
        if entry.data_definition_hash != expected:
            raise ValueError(
                f"entry {entry.seq} was written for data definition "
                f"{short(entry.data_definition_hash)}, the config's is {short(expected)}"
            )
    return entries


def read_stored_config(path: str | Path) -> dict:
    """A saved resolved config's mapping as stored, neither migrated nor validated: what its
    hashes were taken over, whatever fields and defaults the schema has gained since."""
    try:
        raw = yaml.safe_load(Path(path).read_text())
    except yaml.YAMLError as exc:
        raise ValueError(f"resolved config {path} is not valid YAML: {exc}") from exc
    if not isinstance(raw, dict):
        raise ValueError(f"resolved config {path} must be a YAML mapping, got {type(raw).__name__}")
    return raw


def read_resolved_config(path: str | Path) -> UseCaseConfig:
    """A resolved config saved by `resolve_config` or a stage, migrated like every config load
    (§2) and otherwise read back as is: its replayed lists and
    housekeeping are the replay's own; a schema error names the file. The stored `housekeeping`
    (its hashes among them) describes the config as it was resolved, before any migration."""
    raw = migrate(
        read_stored_config(path), MIGRATIONS, CURRENT_SCHEMA_VERSION, f"resolved config {path}"
    )
    try:
        return UseCaseConfig.model_validate(raw)
    except ValidationError as exc:
        raise ValueError(f"resolved config {path}: {exc}") from exc


def stored_findings(cfg: UseCaseConfig, env: EnvironmentConfig) -> tuple[dict[str, dict], str]:
    """What the data definition's Feature Checks result raised, finding → its `kind`, `count` and
    `features` (the json's `findings` block), and when it was written; `({}, "")` without a
    result, or with one of another format version, which is said and not refused: EDA and Feature
    Checks resolve the config before they renew it. Training (`read_upstream`) and `register`
    refuse to go on without a result this version reads."""
    meta = stage_json(local_path(feature_dir(env, cfg)), "feature_checks")
    if not meta:
        return {}, ""
    version, expected = meta.get("schema_version"), STAGE_SCHEMA_VERSIONS["feature_checks"]
    if version != expected:
        print(f"the Feature Checks result has schema_version {version}, this version reads "
              f"{expected}: its findings are not read; rerun feature_checks")  # fmt: skip
        return {}, ""
    return meta["findings"], meta["written_at"]


def resolve_config(
    cfg: UseCaseConfig,
    env: EnvironmentConfig,
    upto: int | None = None,
    save_to: str | Path | None = None,
) -> UseCaseConfig:
    """The config with the entries up to number `upto` (default: all) replayed and validated,
    its housekeeping filled; with `save_to`, also written as one YAML file. The features held are
    the ones the current Feature Checks result flags and those entries leave open. `cfg` is the
    config as loaded: a resolved one is refused, since replaying onto its replayed values would
    give another input than the file's whenever the log has changed since."""
    if "resolved_input_hash" in (cfg.housekeeping or {}):
        raise ValueError(
            "resolve_config takes the config as loaded (load_config), not a resolved one: the "
            "replay starts from the file's values"
        )
    entries = load_entries(cfg, env)
    last = entries[-1].seq if entries else 0
    if upto is not None and not 0 <= upto <= last:
        raise ValueError(f"upto={upto} is outside the log, whose last entry is {last}")
    entries = [entry for entry in entries if upto is None or entry.seq <= upto]
    raised, _ = stored_findings(cfg, env)
    resolved = resolve_entries(cfg, env, entries, raised)
    if upto is None:  # an earlier state is only looked at: every stage runs on the whole log
        _check_not_compared(resolved, env, "the replayed config is stale")
    if save_to is not None:
        write_resolved(resolved, entries, raised, save_to)
    return resolved


def resolve_entries(
    cfg: UseCaseConfig, env: EnvironmentConfig, entries: list[Entry], raised: dict[str, dict]
) -> UseCaseConfig:
    """The resolved config for these entries and findings, its housekeeping filled:
    `resolve_config` passes the stored findings, Feature Checks the ones it has just raised."""
    raw = replay(cfg, entries, raised)
    resolved = validate_raw(raw, "the replayed config")
    resolved.housekeeping = {
        "framework_version": __version__,
        "resolved_at": utc_now(),
        "config_hash": config_hash(cfg),
        "data_definition_hash": data_definition_hash(cfg),
        "resolved_input_hash": resolved_input_hash(resolved),
        "replayed_to": entries[-1].seq if entries else 0,
        "hash_version": HASH_VERSION,
        "environment": env.model_dump(mode="json"),
    }
    return resolved


def _one_operation(
    exclude: list[str] | None,
    include: list[str] | None,
    keep: list[str] | None,
    set: dict[str, object] | None,
    revert_to: int | None,
) -> tuple[str, object]:
    """The one operation given as (op, operand); none or several fail."""
    operands = {
        "exclude": exclude,
        "include": include,
        "keep": keep,
        "set": set,
        "revert": revert_to,
    }
    given = {op: value for op, value in operands.items() if value is not None}
    if len(given) != 1:
        raise ValueError(
            "a decision is exactly one of exclude / include / keep / set / revert_to; got "
            f"{sorted(given) or 'none'}"
        )
    return next(iter(given.items()))


def _check_includable(current: dict, features: list[str]) -> None:
    """`include` reverses an `exclude`: refuse a feature that is not excluded now."""
    for feature in features:
        if feature not in current["features"]["excluded"]:
            raise ValueError(f"{feature!r} is not excluded, so there is nothing to include")


def _check_keepable(current: dict, features: list[str]) -> None:
    """Refuse a `keep` of an excluded feature: it has no open flag, so the keep would settle
    nothing, and a later `include` would hold the feature again."""
    excluded = [feature for feature in features if feature in current["features"]["excluded"]]
    if excluded:
        raise ValueError(
            f"keep refused: {excluded} are excluded, so a keep settles nothing; include them "
            "first, then keep them"
        )


def _check_excludable(entries: list[Entry], features: list[str]) -> None:
    """An `exclude` is recorded once: a feature whose `exclude` is in force is refused, since a
    second one changes nothing in the config, yet the register gate reads it as a decision after
    the sign-off. The reason is corrected with `update_reason`."""
    _, excluded = decisions_in_force(entries)
    for feature in features:
        if feature in excluded:
            seq = excluded[feature]
            raise ValueError(
                f"{feature!r} is excluded already, by entry {seq}: an exclusion is recorded once; "
                f"its reason is corrected with update_reason(..., seq={seq}, reason=...) or "
                f"decide --update-reason {seq} --reason ..."
            )


def _feature_fields(
    cfg: UseCaseConfig,
    env: EnvironmentConfig,
    current: dict,
    entries: list[Entry],
    op: str,
    features: object,
) -> dict:
    """A feature op's entry fields, every feature checked against the data definition's
    candidates once they are known (`known_columns`), else against the candidate patterns."""
    if not isinstance(features, list) or not features:
        raise ValueError(f"{op} needs a non-empty list of feature names, got {features!r}")
    known = known_columns(cfg, env)
    if known is None:
        check_candidates(cfg, features, f"{op} refused")
        print(f"checked against the candidate patterns only: {unchecked_reason(cfg)}")
    else:
        unknown = [feature for feature in features if feature not in known]
        if unknown:
            raise ValueError(
                f"{op} refused, nothing written: no candidates of this data definition: "
                f"{describe_unknown(unknown, list(known))}; {GAINED_HINT}"
            )
    if op == "include":
        _check_includable(current, features)
    if op == "keep":
        _check_keepable(current, features)
    if op == "exclude":
        _check_excludable(entries, features)
    return {"features": features, "stage": "feature_checks"}


def _keep_findings(
    entries: list[Entry],
    raised: dict[str, dict],
    features: list[str],
    findings: list[str] | None,
) -> list[str]:
    """The findings a `keep` settles, each open on every named feature, so each stored (feature,
    finding) pair was open when written (D-134): the named ones, else the features' open flags,
    which must then be the same on each. `[]` only when none is open: the keep then protects from
    automated pruning alone; a `[]` named while flags are open settles nothing and is refused."""
    flags = open_flags(entries, raised)
    open_on = {name: flags.get(name, []) for name in features}
    split = f"open flags per feature: {open_on}; split the keep, one per finding set"
    if findings is None:
        if len({tuple(found) for found in open_on.values()}) > 1:
            raise ValueError(f"keep refused: the features' open flags differ; {split}")
        return open_on[features[0]]
    if not findings and any(open_on.values()):
        flagged = {name: found for name, found in open_on.items() if found}
        raise ValueError(
            f"keep refused: findings=[] settles nothing, but flags are open on {flagged}; name "
            "the findings it settles"
        )
    not_open = [f"{name}: {f}" for name in features for f in findings if f not in open_on[name]]
    if not_open:
        raise ValueError(f"keep refused: {not_open} are not open; {split}")
    return sorted(set(findings))


def _check_findings_known(checked_at: str, findings: list[str] | None) -> None:
    """Without a Feature Checks result (`checked_at` empty), refuse a `keep` that names findings
    and say of any other that it settles no flag."""
    if checked_at:
        return
    missing = "no Feature Checks result exists for this data definition"
    if findings:
        raise ValueError(
            f"keep refused: {missing}, so no finding is open; run feature_checks first"
        )
    print(f"{missing}, so this keep settles no flag: run feature_checks, then keep what it holds")


def _compared_periods(
    cfg: UseCaseConfig, env: EnvironmentConfig, other: str | None = None
) -> list[str]:
    """The labels of the periods any Feature Checks run of this data definition compared, or of
    the use case's data definition `other`; a file of another format version is refused."""
    folder = local_path(feature_dir(env, cfg))
    path = (folder.parent / short(other) if other else folder) / COMPARED
    if not path.exists():
        return []
    stored = read_json(path, "restore it: it lists every period Feature Checks compared")
    version = stored.get("compared_periods_schema_version")
    if version != COMPARED_SCHEMA_VERSION:
        raise ValueError(
            f"{path} has compared_periods_schema_version {version}, this version reads "
            f"{COMPARED_SCHEMA_VERSION}: restore the file, or use the framework version that wrote "
            "it; it lists every period Feature Checks compared, so do not delete it"
        )
    return stored["periods"]


def record_compared_periods(cfg: UseCaseConfig, env: EnvironmentConfig, labels: list[str]) -> None:
    """Add the periods a Feature Checks run compared to the data definition's list, which only
    grows: a period whose drift was looked at never becomes the validation period (D-088)."""
    path = local_path(feature_dir(env, cfg)) / COMPARED
    periods = sorted({*_compared_periods(cfg, env), *labels})
    staged = path.with_name(f"{path.name}.tmp")  # replaced at once, as `update_reason` does
    write_json({"compared_periods_schema_version": COMPARED_SCHEMA_VERSION, "periods": periods},
               staged)  # fmt: skip
    os.replace(staged, path)


def _check_not_compared(
    resolved: UseCaseConfig, env: EnvironmentConfig, context: str, other: str | None = None
) -> None:
    """Refuse a validation period that any Feature Checks run of this data definition, or of
    `other`, compared: its drift was looked at, so it is no longer an untouched period (D-088,
    `CLAUDE.md` §4.4)."""
    period = resolved.time.validation_period
    if period is None:
        return
    label = period_spec(resolved).label(period)
    if label in _compared_periods(resolved, env, other):
        whose = f"data definition {short(other)}" if other else "this data definition"
        raise ValueError(
            f"{context}: the validation period {label} was compared by a Feature Checks run of "
            f"{whose}, so its drift was looked at (D-088); choose a period no Feature Checks run "
            "compared"
        )


def _set_fields(
    cfg: UseCaseConfig,
    env: EnvironmentConfig,
    current: dict,
    setting: object,
) -> dict:
    """A `set`'s entry fields: one listed path, under a section the config has, whose new value
    passes the schema; a null validation period, or one a Feature Checks run compared, is
    refused, and so is a column name the data definition lacks (`_check_set_names`)."""
    if not isinstance(setting, dict) or len(setting) != 1:
        raise ValueError(f"a set changes exactly one setting, as {{path: value}}; got {setting!r}")
    ((path, value),) = setting.items()
    if path not in LOGGABLE_SETTINGS:
        raise ValueError(
            f"{path!r} is not a loggable setting; listed: {sorted(LOGGABLE_SETTINGS)}. "
            "Anything else needs a new config (D-125)"
        )
    if path == "time.validation_period" and value is None:
        raise ValueError(
            "set time.validation_period = None refused: write null in the config file instead: a "
            "frozen training config does not become EDA-only through the log"
        )
    check_settable(current, path, f"set {path} refused")
    changed = validate_raw(set_at(copy.deepcopy(current), path, value), f"set {path} = {value!r}")
    if path == "time.validation_period":
        _check_not_compared(changed, env, f"set {path} refused")
    if path in named_columns(changed):
        _check_set_names(cfg, env, changed, path)
    return {
        "path": path,
        "from_value": _value_in_force(current, path),
        "to_value": value,
        "stage": LOGGABLE_SETTINGS[path],
    }


def _check_set_names(
    cfg: UseCaseConfig, env: EnvironmentConfig, changed: UseCaseConfig, path: str
) -> None:
    """A `set` on a field that names columns: the changed config's names checked against the
    known columns (`check_names`), or one line saying why they cannot be checked yet."""
    known = known_columns(cfg, env)
    if known is None:
        print(f"set {path}: its names are not checked yet, since {unchecked_reason(cfg)}; each "
              "stage checks them when it builds its frames")  # fmt: skip
        return
    try:
        check_names(changed, known)
    except ValueError as exc:  # the same refusal, said to stop the write
        raise ValueError(f"set {path} refused, nothing written: {exc}") from exc


def _value_in_force(current: dict, path: str) -> object:
    """A setting's value before a `set`: as stored, unless null or filled from the task
    (`housekeeping.task_filled`), which validation derives afresh, e.g. the calibration and the
    Tweedie power after the objective moved."""
    stored = get_at(current, path)
    if stored is None or path in (current.get("housekeeping") or {}).get("task_filled", {}):
        return get_at(validate_raw(current, "the current state").model_dump(mode="json"), path)
    return stored


def _revert_fields(
    cfg: UseCaseConfig,
    env: EnvironmentConfig,
    current: dict,
    entries: list[Entry],
    to_seq: object,
) -> dict:
    """A revert's entry fields: an earlier state, 0 being the config as written, checked like a
    `set` (D-088): it may not move the validation period to null or to one a run compared. Its
    default stage is the first undone entry's, where the trail restarts. The current state
    (the last entry's) is refused here as a no-op revert: the stored entry's own rule (`to_seq`
    below `seq`) is wider, since the new entry's `seq` is the last plus one."""
    numbers = [0, *(entry.seq for entry in entries)]
    if not isinstance(to_seq, int) or to_seq not in numbers[:-1]:
        raise ValueError(
            f"revert_to={to_seq!r} is not an earlier state: the log's last entry is {numbers[-1]}, "
            "so it can go back to 0 (the config as written) or to an entry the log holds below it"
        )
    refused = f"revert_to={to_seq} refused"
    before = [entry for entry in entries if entry.seq <= to_seq]
    target = validate_raw(replay(cfg, before, {}), f"the state after entry {to_seq}")
    if target.time.validation_period is None and current["time"]["validation_period"] is not None:
        raise ValueError(
            f"{refused}: it moves time.validation_period to null; a frozen training config does "
            "not become EDA-only through the log (write null in the config file instead)"
        )
    _check_not_compared(target, env, refused)
    first_undone = next(entry for entry in entries if entry.seq > to_seq)
    return {"to_seq": to_seq, "stage": first_undone.stage}


def _definition(cfg: UseCaseConfig) -> dict:
    """`definition.json`'s content: its format number, the full data-definition hash with its
    hash version, the config's schema version (`config_schema_version`), the framework version,
    the use case, the entity and the fields the hash is taken over (`hashed_fields`,
    `data_definition_parts`)."""
    return {"definition_schema_version": DEFINITION_SCHEMA_VERSION,
            "data_definition_hash": data_definition_hash(cfg), "hash_version": HASH_VERSION,
            "config_schema_version": cfg.schema_version, "framework_version": __version__,
            "use_case": cfg.use_case, "entity": cfg.entity,
            "hashed_fields": data_definition_parts(cfg)}  # fmt: skip


def _start_log(cfg: UseCaseConfig, env: EnvironmentConfig) -> str:
    """The log folder of the use case, with `definition.json` written beside it when
    it is not there yet (by the writer that starts the log, or the first to write to a log that
    predates the file), never rewritten; one already there is checked (`_check_definition`)."""
    log_dir = audit_log_dir(env, cfg)
    folder = local_path(log_dir).parent
    folder.mkdir(parents=True, exist_ok=True)
    if (folder / DEFINITION).exists():
        _check_definition(folder / DEFINITION, data_definition_hash(cfg))
        return log_dir
    try:
        write_json(_definition(cfg), folder / DEFINITION, exclusive=True)
    except FileExistsError:
        pass  # another writer started the log meanwhile
    return log_dir


def _check_definition(path: Path, expected: str) -> None:
    """An existing `definition.json` parses and names the folder's data definition (`expected`,
    the full hash): one truncated by a crash, or of another definition, fails naming the file
    and the fix, which is safe since the file is derived from the config."""
    fix = f"delete {path}; the next entry writes it again from the config"
    recorded = read_json(path, fix).get("data_definition_hash")
    if recorded != expected:
        raise ValueError(
            f"{path} names data definition {short(str(recorded))}, not this folder's "
            f"{short(expected)}: {fix}"
        )


def _try_write(entry: Entry, log_dir: str) -> bool:
    """Create `<seq>.json`, never overwriting; False when another writer took the number."""
    folder = local_path(log_dir)
    folder.mkdir(parents=True, exist_ok=True)
    data = entry.model_dump(mode="json", by_alias=True, exclude_unset=True)
    try:
        write_json(data, folder / f"{entry.seq:04d}.json", exclusive=True)
    except FileExistsError:
        return False
    if entry.seq == 1:  # a wrong root, or a log left at an old path, shows itself here
        print(f"starting a new audit log at {log_dir}")
    return True


def _write_entry(entry: Entry, log_dir: str) -> Entry:
    """Create `<seq>.json`, never overwriting: a number another writer took meanwhile fails, and
    the decision is re-run against the log as it is then."""
    if not _try_write(entry, log_dir):
        raise RuntimeError(
            f"audit log {log_dir}: entry {entry.seq} was written by another writer meanwhile; "
            "re-run the decision"
        )
    return entry


def _check_reason(reason: str) -> None:
    """Refuse a decision whose reason is empty or the placeholder of a copied call."""
    if not reason or not reason.strip():
        raise ValueError("a decision needs a non-empty reason")
    if reason.strip() == REASON_PLACEHOLDER:
        raise ValueError(
            f"the reason is still the placeholder {REASON_PLACEHOLDER!r}: write why instead"
        )


def _build_decision(cfg: UseCaseConfig, seq: int, op: str, **fields: object) -> Entry:
    """A decision (`DECISION_OPS`) of the current user as entry `seq`; `fields` are its stage,
    reason, evidence and operands."""
    return Entry(
        seq=seq,
        time=utc_now(),
        by=By(kind="person", id=getpass.getuser()),
        op=op,
        data_definition_hash=data_definition_hash(cfg),
        hash_version=HASH_VERSION,
        log_schema_version=LOG_SCHEMA_VERSION,
        **fields,
    )


def record_decision(
    config_path: str | Path,
    *,
    exclude: list[str] | None = None,
    include: list[str] | None = None,
    keep: list[str] | None = None,
    findings: list[str] | None = None,
    set: dict[str, object] | None = None,
    revert_to: int | None = None,
    reason: str,
    evidence: Sequence[str] = (),
    stage: str | None = None,
    env_path: str | None = None,
) -> Entry:
    """Append one person decision, exactly one of the five operations with a reason, to the audit
    log of `config_path`; the writer is the current user id. `findings` goes with
    `keep` only: the flags it settles, each open on every kept feature; by default the features'
    open flags, which must be the same on each. `revert_to` goes back to the state after entry n
    (0: the config as written); the undone entries stay as the trail. `stage`, when given, is
    one of `STAGE_NAMES`. Prints the entry and the call that undoes it (`_print_recorded`)."""
    if findings is not None and keep is None:
        raise ValueError("`findings` goes with `keep` only: it names the flags a keep settles")
    op, operand = _one_operation(exclude, include, keep, set, revert_to)
    _check_reason(reason)
    if stage is not None and stage not in STAGE_NAMES:
        raise ValueError(f"stage {stage!r} is no stage name; a person's entry names one of "
                         f"{list(STAGE_NAMES)}")  # fmt: skip
    cfg, env = load_config(config_path), load_environment(env_path)
    entries = load_entries(cfg, env, warn_if_missing=False)
    current = replay(cfg, entries, {})  # no check below reads the held features from it
    if op == "set":
        fields = _set_fields(cfg, env, current, operand)
    elif op == "revert":
        fields = _revert_fields(cfg, env, current, entries, operand)
    else:
        fields = _feature_fields(cfg, env, current, entries, op, operand)
    if op == "keep":
        raised, checked_at = stored_findings(cfg, env)
        _check_findings_known(checked_at, findings)
        fields["findings"] = _keep_findings(entries, raised, operand, findings)
    default_stage = fields.pop("stage")
    entry = _build_decision(
        cfg,
        _next_seq(entries),
        op,
        stage=stage or default_stage,
        reason=reason,
        evidence=list(evidence),
        **fields,
    )
    _write_entry(entry, _start_log(cfg, env))
    _print_recorded(entry, entries, config_path, env_path)
    return entry


def _print_recorded(
    entry: Entry, entries: list[Entry], config_path: str | Path, env_path: str | None
) -> None:
    """The recorded entry in one line (its number, what it did, by whom, at which stage), for a
    revert what it undid, then the call that undoes the entry (`_print_undo`)."""
    print(f"entry {entry.seq}: {entry.op} {_what(entry)} (by {entry.by.id}, stage {entry.stage})")
    if entry.op == "revert":
        _print_undone(entries, entry)
    _print_undo(entries, config_path, env_path)


def _print_undo(entries: list[Entry], config_path: str | Path, env_path: str | None) -> None:
    """The call that undoes what was written after `entries` (the log before it): a revert to the
    last of them, 0 when there is none, in the Python and the CLI form."""
    before = entries[-1].seq if entries else 0
    env_arg = "" if env_path is None else f', env_path="{env_path}"'
    env_flag = "" if env_path is None else f" --env {env_path}"
    print(f'  undo: record_decision("{config_path}", revert_to={before}, reason="..."{env_arg})')
    print(f"    or: python -m core_modelling decide {config_path} --revert-to {before} "
          f'--reason "..."{env_flag}')  # fmt: skip


def _print_undone(entries: list[Entry], revert: Entry) -> None:
    """The decisions in force before `revert` and not after it, one line per kind (`UNDONE`). A
    `register` entry is not listed: the version it records stays published."""
    left = {entry.seq for entry in effective_entries([*entries, revert])}
    undone = [entry for entry in effective_entries(entries) if entry.seq not in left]
    for op, kind in UNDONE.items():
        listed = [f"#{entry.seq} {_what(entry)}" for entry in undone if entry.op == op]
        if listed:
            print(f"  undone {kind}: {'; '.join(listed)}")


def copy_decisions(
    config_path: str | Path, from_definition: str, env_path: str | None = None
) -> list[Entry]:
    """Copy the feature decisions in force under another data definition of the use case
    (`from_definition`, its folder name under `04_feature/`) into the log of `config_path`, after
    Feature Checks has run here, and return the entries written. A copy is the current user's
    entry with the original's reason and evidence, its origin added to the evidence; a keep
    settles only the findings open here. What is not copied is printed with why (`_plan_copies`).
    The copies were decided knowing the periods Feature Checks compared there: a validation
    period among them is refused, and they join this data definition's list (D-088)."""
    cfg, env = load_config(config_path), load_environment(env_path)
    entries = load_entries(cfg, env, warn_if_missing=False)
    source = _read_other_log(cfg, env, from_definition)
    raised, checked_at = stored_findings(cfg, env)
    known = known_columns(cfg, env)
    if not checked_at or known is None:
        raise ValueError(
            "copy refused: this data definition has no EDA and Feature Checks results, so which "
            "features are candidates and which flags are open is unknown; run eda and "
            "feature_checks first"
        )
    _check_not_compared(resolve_config(cfg, env), env, "copy refused", from_definition)
    record_compared_periods(cfg, env, _compared_periods(cfg, env, from_definition))
    planned, left_out = _plan_copies(source, entries, list(known), open_flags(entries, raised))
    copies = []
    for seq, (origin, fields) in enumerate(planned, start=_next_seq(entries)):
        copied = (f"copied from data definition {short(origin.data_definition_hash)}, entry "
                  f"{origin.seq} (by {origin.by.id}, {origin.time})")  # fmt: skip
        entry = _build_decision(cfg, seq, origin.op, stage=origin.stage, reason=origin.reason,
                                evidence=[*origin.evidence, copied], **fields)  # fmt: skip
        copies.append(_write_entry(entry, _start_log(cfg, env)))
        print(f"entry {seq}: {entry.op} {_what(entry)} (copied from entry {origin.seq})")
    for why, features in left_out.items():
        print(f"  not copied, {why}: {', '.join(features)}")
    if copies:
        _print_undo(entries, config_path, env_path)
    else:
        print(f"no feature decision to copy from data definition {short(from_definition)}")
    return copies


def _read_other_log(cfg: UseCaseConfig, env: EnvironmentConfig, definition: str) -> list[Entry]:
    """The entries of another data definition's log of the use case; one without a log is
    refused, naming those that have one."""
    folder = local_path(feature_dir(env, cfg))
    logs = {path.parent.name: path for path in sorted(folder.parent.glob("*/decisions"))
            if path.parent.name != folder.name}  # fmt: skip
    if short(definition) not in logs:
        raise ValueError(
            f"copy refused: no audit log of another data definition {definition!r} in "
            f"{folder.parent}; the ones with a log: {list(logs)} (each folder's {DEFINITION} says "
            "what it covers)"
        )
    return read_entries(str(logs[short(definition)]))


def _plan_copies(
    source: list[Entry], entries: list[Entry], known: list[str], flags: dict[str, list[str]]
) -> tuple[list[tuple[Entry, dict]], dict[str, list[str]]]:
    """What `copy_decisions` writes: each exclude and keep in force in `source` with the operands
    it takes here, a keep split by the findings it settles, since each must be open (`flags`) on
    every feature it names; and why → the features left out: no candidate (`known`), named by a
    decision in `entries` already, or flagged here on other findings than the keep settled."""
    decided = {name for entry in effective_entries(entries) if entry.op in FEATURE_OPS
               for name in entry.features}  # fmt: skip
    _, excluded = decisions_in_force(source)
    planned, left_out = [], {}
    for entry in effective_entries(source):
        if entry.op not in ("exclude", "keep"):
            continue
        # A feature excluded there carries its exclude in force alone, no keep nor undone exclude.
        in_force = entry.seq if entry.op == "exclude" else None
        groups: dict[tuple[str, ...], list[str]] = {}
        for name in entry.features:
            if excluded.get(name) != in_force:
                continue
            open_here = flags.get(name, [])
            settles = tuple(f for f in entry.findings or [] if f in open_here)
            if name not in known:
                why = "no candidate here"
            elif name in decided:
                why = "decided here already"
            elif entry.op == "keep" and not settles and (entry.findings or open_here):
                why = "the flags kept there are not the ones open here"
            else:
                groups.setdefault(settles, []).append(name)
                continue
            left_out.setdefault(why, []).append(name)
        for settles, names in groups.items():
            findings = {"findings": list(settles)} if entry.op == "keep" else {}
            planned.append((entry, {"features": names, **findings}))
    return planned, left_out


def update_reason(
    config_path: str | Path, seq: int, reason: str, env_path: str | None = None
) -> Entry:
    """Replace the reason of entry `seq`, a person's decision (`DECISION_OPS`), in its file, and
    return the entry: nothing else in it changes and no entry is appended. A reason is
    documentation: no hash, replay or gate reads it, and the files written before keep the old
    text."""
    _check_reason(reason)
    cfg, env = load_config(config_path), load_environment(env_path)
    entries = load_entries(cfg, env)
    entry = next((entry for entry in entries if entry.seq == seq), None)
    if entry is None:
        raise ValueError(
            f"the audit log holds no entry {seq} (show_decisions lists the entries it holds)"
        )
    if entry.by.kind != "person" or entry.op not in DECISION_OPS:
        raise ValueError(
            f"entry {seq} is a {entry.by.kind}'s {entry.op!r}: only the reason of a person's "
            f"decision ({', '.join(DECISION_OPS)}) is updated in place"
        )
    updated = entry.model_copy(update={"reason": reason})
    path = local_path(audit_log_dir(env, cfg)) / f"{seq:04d}.json"
    # The new text goes to a file the log's readers skip (they read `*.json`), then replaces the
    # entry at once, so an interrupted write leaves the old entry whole.
    staged = path.with_name(f"{path.name}.tmp")
    write_json(updated.model_dump(mode="json", by_alias=True, exclude_unset=True), staged)
    os.replace(staged, path)
    return updated


def record_register(
    cfg: UseCaseConfig, env: EnvironmentConfig, run: str, version: str, model_hash: str
) -> Entry:
    """Append the `register` entry, by the current user id on stage `register`, once `run` is
    published as `version`: the run, the version and the model hash. It changes nothing at
    replay, so when another writer takes its seq meanwhile it takes the next one
    (`REGISTER_ATTEMPTS` times): the version is already published when it is written."""
    log_dir = _start_log(cfg, env)
    for _ in range(REGISTER_ATTEMPTS):
        entry = Entry(
            seq=_next_seq(load_entries(cfg, env, warn_if_missing=False)),
            time=utc_now(),
            by=By(kind="person", id=getpass.getuser()),
            stage="register",
            op="register",
            reason=f"registered as {version}",
            data_definition_hash=data_definition_hash(cfg),
            hash_version=HASH_VERSION,
            log_schema_version=LOG_SCHEMA_VERSION,
            run_id=run,
            model_version=version,
            model_hash=model_hash,
        )
        if _try_write(entry, log_dir):
            return entry
    raise RuntimeError(
        f"audit log {log_dir}: entry {entry.seq} was written by another writer meanwhile, "
        f"{REGISTER_ATTEMPTS} times in a row, so the `register` entry of run {run} was not "
        "written. The version is published and stays; only this workspace's log lacks its entry. "
        "Run `register` on the run again, which finds the version by its model hash and writes "
        "the entry."
    )


def record_sign_off(
    cfg: UseCaseConfig,
    env: EnvironmentConfig,
    *,
    run_id: str,
    signed_features: list[dict],
    reason: str,
) -> Entry:
    """Append a person's `sign_off` entry (D-031, D-125 (c)), by the current user id on stage
    `sign_off`: the run, the final list it approves, by name (`features`) and as the signature
    covers it (`signed_features`: each feature's name, kind, declared level order and monotone
    direction), and their feature signature. `runs.sign_off` reads them from the run's bundle
    and calls it; a person signs off, never an LLM (`CLAUDE.md` §4.13)."""
    if not reason.strip():
        raise ValueError("a sign-off needs a non-empty reason")
    entries = load_entries(cfg, env, warn_if_missing=False)
    entry = Entry(
        seq=_next_seq(entries),
        time=utc_now(),
        by=By(kind="person", id=getpass.getuser()),
        stage="sign_off",
        op="sign_off",
        reason=reason,
        data_definition_hash=data_definition_hash(cfg),
        hash_version=HASH_VERSION,
        log_schema_version=LOG_SCHEMA_VERSION,
        run_id=run_id,
        feature_signature=feature_signature(signed_features),
        features=[feature["name"] for feature in signed_features],
        signed_features=signed_features,
    )
    return _write_entry(entry, _start_log(cfg, env))


def _what(entry: Entry) -> str:
    """The features (a keep's followed by the findings it settles), `path: from → to`, `to #n`
    for a revert, a sign-off's list size and signature, or a registration's version and model;
    never the run's number, which has its own column."""
    if entry.op == "revert":
        return f"to #{entry.to_seq}"
    if entry.op == "sign_off":
        return f"{len(entry.features)} features (signature {short(entry.feature_signature)})"
    if entry.op == "register":
        return f"{entry.model_version} (model {short(entry.model_hash)})"
    if entry.op == "set":
        return f"{entry.path}: {entry.from_value} → {entry.to_value}"
    settles = f" (settles {', '.join(entry.findings)})" if entry.findings else ""
    return ", ".join(entry.features) + settles


def show_decisions(cfg: UseCaseConfig, env: EnvironmentConfig) -> pd.DataFrame:
    """The log as a table, one row per entry: who, stage, op, run (the run's number, "" for an
    entry without one), what, reason and evidence."""
    rows = [
        {
            "seq": entry.seq,
            "time": entry.time,
            "by": f"{entry.by.kind} {entry.by.id}",
            "stage": entry.stage,
            "op": entry.op,
            "run": entry.run_id or "",
            "what": _what(entry),
            "reason": entry.reason,
            "evidence": "; ".join(entry.evidence),
        }
        for entry in load_entries(cfg, env)
    ]
    return pd.DataFrame(rows, columns=COLUMNS)
