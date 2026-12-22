"""The runs of a use case (D-139): the numbered run folder, its identity record and the sign-off.

A run is one Training call and its Evaluation, in `<use_case>/06_models/r007/`. `create_run`
reserves the next number by creating that folder exclusively and writes `run.json` once: what the
run was built from (`model_bundle.md` → `run.json`), taken from the resolved config and the
environment. `next_run_id` counts the folders and every run the use case's audit logs name, so
a number an entry names is never given again, also after its folder is deleted, until a tidy
(`tidy_log`) drops the entries of the runs deleted; a crashed run that wrote no entry and whose
folder was deleted leaves no trace. `tidy_log` cuts a log down to its entries in force
(`entries_in_force`) after saving the whole log beside it. Evaluation
finds its run with `find_run`; a person reads `list_runs` and `show_run`, which print what the
files hold (`run.json`, each stage json's flat `summary`, the audit log, its sign-off and
`register` entries among them) and compute nothing of their own, and records the feature
sign-off with `sign_off`, which names the list it hashes and how each feature enters the model.
`signing_entry` and `register_entry` give a run's sign-off in force and its latest `register`
entry, which `register` reads. A run folder is the local tier, on
`roots.data` (`local_path`, D-144).
"""

import getpass
import json
import re
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from core_modelling import __version__
from core_modelling.artifacts import (
    HOUSEKEEPING_KEYS,
    local_path,
    read_json,
    stage_identity,
    stage_json,
    utc_now,
    write_json,
)
from core_modelling.config.audit_log import (
    export_log,
    load_entries,
    read_entries,
    read_run_ids,
    record_sign_off,
)
from core_modelling.config.identities import (
    HASH_VERSION,
    data_definition_hash,
    feature_signature,
    short,
    signed_features,
)
from core_modelling.config.replay import (
    RUN_NUMBER,
    Entry,
    check_resolved,
    entries_in_force,
    signed_off,
)
from core_modelling.config.schema import UseCaseConfig
from core_modelling.environment import (
    EnvironmentConfig,
    audit_log_dir,
    check_entity,
    data_path,
    models_dir,
)
from core_modelling.model.bundle import MANIFEST_SCHEMA_VERSION
from core_modelling.model.encoder import check_encoder

RUN_SCHEMA_VERSION = 2  # 2: the key `analysis` (was `stage2`)
RUN_KEYS = ("run_schema_version", "run_id", "use_case", "entity", "started_at", "started_by",
            "config_hash", "data_definition_hash", "resolved_input_hash", "replayed_to",
            "hash_version", "training_settings_digest", "training_settings", "analysis",
            "sources_digest", "framework_version")  # fmt: skip
ANALYSIS_KEYS = {"eda", "feature_checks"}  # the EDA and Feature Checks runs a run trained on
CREATE_ATTEMPTS = 5
CRASHED = "no run.json: the run crashed before it was written; inspect or remove the folder"
FIXED_COLUMNS = ["run", "started_at", "started_by", "data_definition"]
STATE_COLUMNS = ["trained", "evaluated", "signed_off"]
REGISTERED = "registered"  # list_runs' column after the states: the version the run became, or ""
UNREADABLE = "unreadable"  # list_runs' last column: why the run cannot be read, "" when it can
TIDY_TIME = "%Y%m%dT%H%M%SZ"  # the saved log's UTC time, written as a scoring call's
RECORD_FIX = ("read the run with the framework version that trained it (the use case's pin, "
              "raised when that is newer), or train a new run")  # fmt: skip


def minor_version(version: str) -> str:
    """A framework version's major and minor part: `0.6` of `0.6.2`."""
    return ".".join(version.split(".")[:2])


def _canonical_run(text: str) -> str:
    """A run number as typed (`r7`, `7`, `R007`) in its canonical form, `r007`; anything else
    fails."""
    match = re.fullmatch(r"[rR]?(\d+)", str(text).strip())
    if match is None or int(match.group(1)) == 0:
        raise ValueError(f"{text!r} is not a run number: write it as r007 (or r7, or 7)")
    return f"r{int(match.group(1)):03d}"


def next_run_id(folder: str, run_ids: list[str]) -> str:
    """One above the highest run number among the names under the models `folder` (any case,
    since `R003` and `r003` are one folder on a case-insensitive file system) and `run_ids`, the
    runs the audit logs name; `r001` when there is none."""
    path = local_path(folder)
    names = [item.name.lower() for item in path.iterdir()] if path.is_dir() else []
    numbers = [int(name[1:]) for name in names if re.fullmatch(RUN_NUMBER, name)]
    numbers += [int(run_id[1:]) for run_id in run_ids]
    return f"r{max(numbers, default=0) + 1:03d}"


def _use_case_run_ids(env: EnvironmentConfig, cfg: UseCaseConfig) -> list[str]:
    """The run numbers every audit log of the use case names, one log per data definition
    (`04_feature/<ddh>/decisions`): run numbers are per use case, across data definitions. Read
    leniently (`read_run_ids`), so an entry a newer framework version wrote does not stop an
    older-pinned Training."""
    feature = local_path(data_path(env, cfg.use_case, "04_feature"))
    logs = sorted(feature.glob("*/decisions")) if feature.is_dir() else []
    return [run_id for log in logs for run_id in read_run_ids(str(log))]


def _run_record(env: EnvironmentConfig, resolved: UseCaseConfig, analysis: dict[str, str]) -> dict:
    """`run.json`'s content but the run number: the resolved config's identity, Training's
    settings digest and values, the sources digest (as `stage_identity` computes them), the
    EDA and Feature Checks run tokens, who and when."""
    if set(analysis) != ANALYSIS_KEYS:
        raise ValueError(
            f"create_run: analysis holds {sorted(analysis)}; it names exactly the run tokens of "
            f"{sorted(ANALYSIS_KEYS)} the run is trained against"
        )
    identity = stage_identity(resolved, "training", env)
    return {
        "run_schema_version": RUN_SCHEMA_VERSION,
        "use_case": resolved.use_case,
        "started_at": utc_now(),
        "started_by": getpass.getuser(),
        "entity": resolved.entity,
        **{key: identity[key] for key in HOUSEKEEPING_KEYS},
        "training_settings_digest": identity["settings_digest"],
        "training_settings": identity["settings"],
        "analysis": analysis,
        "sources_digest": identity["sources_digest"],
        "framework_version": __version__,
    }


def create_run(env: EnvironmentConfig, resolved: UseCaseConfig, analysis: dict[str, str]) -> str:
    """Reserve the next run number and write its `run.json` once; returns the number. The folder
    is created exclusively: when another run took the number meanwhile, the next one is taken,
    so nothing is ever written into an existing run folder; after `CREATE_ATTEMPTS` clashes it
    fails."""
    check_resolved(resolved, "create_run")
    record = _run_record(env, resolved, analysis)
    models = local_path(models_dir(env, resolved))
    models.mkdir(parents=True, exist_ok=True)
    run_ids = _use_case_run_ids(env, resolved)
    for _ in range(CREATE_ATTEMPTS):
        run = next_run_id(str(models), run_ids)
        try:
            (models / run).mkdir()
        except FileExistsError:  # taken between the count and the create: count again
            continue
        record["run_id"] = run
        write_json({key: record[key] for key in RUN_KEYS}, models / run / "run.json",
                   exclusive=True)  # fmt: skip
        return run
    raise RuntimeError(
        f"create_run: {CREATE_ATTEMPTS} run numbers in a row were taken under {models}; look "
        "for a folder whose name differs only in case or form from a run number"
    )


def _summary(folder: Path, stage: str) -> dict:
    """A stage json's flat `summary` block in a run folder, {} when the stage has not run; a
    truncated stage json fails naming it."""
    try:
        return stage_json(folder, stage).get("summary", {})
    except ValueError as err:
        raise ValueError(
            f"{folder / stage / f'{stage}.json'} is not valid JSON ({err}): inspect or remove "
            f"the run folder {folder}"
        ) from err


def read_run(env: EnvironmentConfig, cfg: UseCaseConfig, run: str) -> dict:
    """A run's `run.json`; a missing run fails naming the fix, and so does a `run.json` this
    version cannot read (`read_run_record`)."""
    run = _canonical_run(run)
    folder = local_path(models_dir(env, cfg, run))
    if not folder.is_dir():
        raise FileNotFoundError(f"no run {run} at {folder}: list the runs with list_runs (runs)")
    return read_run_record(folder)


def _is_trained(folder: Path) -> bool:
    """Whether a run folder holds Training's commit marker, `training/training.json`."""
    return (folder / "training" / "training.json").is_file()


def _run_folders(env: EnvironmentConfig, cfg: UseCaseConfig) -> list[Path]:
    """The run folders under `06_models/`, newest (highest number) first."""
    models = local_path(models_dir(env, cfg))
    names = [p for p in models.iterdir() if p.is_dir()] if models.is_dir() else []
    folders = [p for p in names if re.fullmatch(RUN_NUMBER, p.name)]
    return sorted(folders, key=lambda p: int(p.name[1:]), reverse=True)


def _readable_record(folder: Path) -> tuple[dict | None, str]:
    """A run folder's `run.json` and "" when this version reads it; else None and why not: no
    `run.json` (a crash), not valid JSON, no JSON object, another `run_schema_version`, or a
    key of `RUN_KEYS` missing. `list_runs` and `find_run` show the reason, `read_run_record`
    raises on it."""
    path = folder / "run.json"
    if not path.is_file():
        return None, CRASHED
    try:
        record = json.loads(path.read_text())
    except ValueError as err:  # JSONDecodeError and UnicodeDecodeError both are
        return None, f"run.json is not valid JSON ({err})"
    if not isinstance(record, dict):
        return None, f"run.json holds a {type(record).__name__}, not a JSON object"
    version = record.get("run_schema_version")
    if version != RUN_SCHEMA_VERSION:
        return None, f"run_schema_version {version}"
    missing = [key for key in RUN_KEYS if key not in record]
    if missing:
        return None, f"run.json lacks the keys {missing}"
    return record, ""


def read_run_record(folder: Path) -> dict:
    """A run folder's `run.json` when this version reads it (`_readable_record`); else it fails
    with why and what to do, a missing one as a crash."""
    record, reason = _readable_record(folder)
    if record is None and reason == CRASHED:
        raise FileNotFoundError(f"{folder}: {CRASHED}")
    if record is None:
        raise ValueError(f"{folder}: {reason}; this version reads run_schema_version "
                         f"{RUN_SCHEMA_VERSION}: {RECORD_FIX}")  # fmt: skip
    return record


def _mismatch(folder: Path, current: dict) -> list[str]:
    """Why a run folder is not the one Evaluation takes, against `current` (the resolved
    config's `stage_identity` for Training): a `run.json` this version cannot read
    (`_readable_record`), another framework major or minor version (patch versions are one),
    another data definition, other Training settings, sources now mapped elsewhere, or not
    trained; [] when it is."""
    record, unreadable = _readable_record(folder)
    if record is None:
        return [unreadable]
    why = []
    if minor_version(record["framework_version"]) != minor_version(__version__):
        why.append(f"trained by framework {record['framework_version']}")
    if record["data_definition_hash"] != current["data_definition_hash"]:
        why.append(f"data definition {short(record['data_definition_hash'])}")
    if record["training_settings_digest"] != current["settings_digest"]:
        why.append("other training settings")
    if record["sources_digest"] != current["sources_digest"]:
        why.append("trained from sources the environment now maps elsewhere")
    if not _is_trained(folder):
        why.append("not trained (no training/)")
    return why


def find_run(
    env: EnvironmentConfig, resolved: UseCaseConfig, run: str | None = None
) -> tuple[str, list[str]]:
    """`(the run Evaluation reads, the newer runs it passed over)` (D-139 (d)): by default the
    latest trained run of this framework's major and minor version and of the resolved config's
    data definition, Training settings digest and sources, each newer run passed over as
    `"r007: reason, reason"` and printed; a named `run` must be of the same framework major and
    minor version, data definition, client split and sources, and trained, and passes over
    none. Never another run in its place: a refusal says why."""
    check_resolved(resolved, "find_run")
    current = stage_identity(resolved, "training", env)
    if run is not None:
        return _check_named_run(env, resolved, _canonical_run(run), current), []
    nearest = []
    for folder in _run_folders(env, resolved):
        why = _mismatch(folder, current)
        if not why:
            if nearest:
                print(f"find_run: took {folder.name}, not the newest run; passed over "
                      f"{'; '.join(nearest)}")  # fmt: skip
            return folder.name, nearest
        nearest.append(f"{folder.name}: {', '.join(why)}")
    raise ValueError(
        f"no trained run of data definition {short(current['data_definition_hash'])} with the "
        f"current training settings and sources under {models_dir(env, resolved)}; the latest "
        f"runs: {nearest[:3] or 'none'}. Run Training first"
    )


def _check_named_run(
    env: EnvironmentConfig, resolved: UseCaseConfig, run: str, current: dict
) -> str:
    """The named run when it was trained by this framework's major and minor version
    (`check_trained_by`), is of the data definition, client split and sources of `current` (the
    resolved config's `stage_identity` for Training) and trained; refused otherwise."""
    record = read_run(env, resolved, run)
    check_trained_by(record, "evaluated")
    ddh = current["data_definition_hash"]
    if record["data_definition_hash"] != ddh:
        raise ValueError(
            f"run {run} was trained for data definition {short(record['data_definition_hash'])}, "
            f"the config's is {short(ddh)}: name a run of this data definition (list_runs)"
        )
    split = record["training_settings"].get("data.split", "(not recorded)")
    if split != current["settings"]["data.split"]:
        raise ValueError(
            f"run {run} was trained with the client split {split!r}, the config's is "
            f"{current['settings']['data.split']!r}: Evaluation would score it on its own train "
            "clients; train again with this config"
        )
    if record["sources_digest"] != current["sources_digest"]:
        raise ValueError(
            f"run {run} was trained from sources the environment now maps elsewhere (other "
            "data under the same data definition): train again on the current sources"
        )
    folder = local_path(models_dir(env, resolved, run))
    if not _is_trained(folder):
        raise ValueError(f"run {run} is incomplete: {folder} has no training/; train a new run")
    return run


def check_trained_by(record: dict, use: str) -> None:
    """Refuse a run (its `run.json`, `record`) trained by another framework major or minor
    version (patch versions are one), as `register` does: this version would read the run's
    files by its own rules, and Evaluation would record a config hash Training's does not match.
    `use` is what the caller does with the run (`evaluated`, `compared`)."""
    trained = record["framework_version"]
    if minor_version(trained) != minor_version(__version__):
        raise ValueError(
            f"run {record['run_id']} was trained by framework {trained}, this is {__version__}: "
            f"a run is {use} by the version that trained it (the same major and minor number); "
            "train it again with this one"
        )


def _readable_bundle(folder: Path) -> tuple[tuple[str, list[dict]] | None, str]:
    """A trained run's feature signature, computed from `bundle/bundle.json`'s encoder and
    recipe (`signed_features`), and the signed features, with ""; else None and why not: a
    bundle json that is missing or cannot be read, a manifest of another format, a bundle that
    lacks its encoder or the recipe's monotone directions, an encoder `check_encoder` refuses,
    or a manifest whose `feature_signature` is missing, of another hash version or not the
    bundle's."""
    bundle, fix = folder / "bundle", f"inspect or remove the run folder {folder}"
    absent = [name for name in ("bundle.json", "manifest.json") if not (bundle / name).is_file()]
    if absent:
        return None, (f"{bundle} has no {' or '.join(absent)}: the bundle is incomplete; train "
                      "the run again")  # fmt: skip
    try:
        content = read_json(bundle / "bundle.json", fix)
        manifest = read_json(bundle / "manifest.json", fix)
    except ValueError as err:
        return None, str(err)
    version = manifest.get("manifest_schema_version")
    if version != MANIFEST_SCHEMA_VERSION:
        return None, (f"{bundle}: the manifest's manifest_schema_version is {version}, this "
                      f"version reads {MANIFEST_SCHEMA_VERSION}: {RECORD_FIX}")  # fmt: skip
    recorded = manifest.get("feature_signature")
    encoder, recipe = content.get("encoder"), content.get("recipe")
    complete = isinstance(encoder, dict) and isinstance(recipe, dict) and "monotone" in recipe
    if not complete or not recorded:
        return None, (
            f"{bundle} lacks bundle.json's encoder or recipe, or the manifest's "
            "feature_signature: the run is not a complete trained run; train a new run"
        )
    if manifest.get("hash_version") != HASH_VERSION:
        return None, (
            f"{bundle}: the manifest's feature_signature was computed under hash_version "
            f"{manifest.get('hash_version')}, this version computes {HASH_VERSION}: train a new "
            "run, or use the framework version that trained it"
        )
    try:
        check_encoder(content["encoder"])
    except ValueError as err:
        return None, f"{bundle}: bundle.json's encoder cannot be read: {err}"
    signed = signed_features(content["encoder"], content["recipe"]["monotone"])
    signature = feature_signature(signed)
    if recorded != signature:
        return None, (
            f"{bundle}: the manifest's feature_signature {short(recorded)} is not the signature "
            f"of bundle.json's features ({short(signature)}): the bundle was changed; train a "
            "new run"
        )
    return (signature, signed), ""


def _signed_features(folder: Path) -> tuple[str, list[dict]]:
    """`_readable_bundle`'s signature and signed features; a bundle it cannot read fails with
    why."""
    signed, reason = _readable_bundle(folder)
    if signed is None:
        raise ValueError(reason)
    return signed


def _log_entries(env: EnvironmentConfig, cfg: UseCaseConfig, record: dict) -> list[Entry]:
    """The audit log of a run's `run.json`'s (`record`) data definition, read once."""
    log = data_path(env, cfg.use_case, "04_feature", short(record["data_definition_hash"]),
                    "decisions")  # fmt: skip
    return read_entries(log)


def _latest_register(entries: list[Entry], run: str) -> Entry | None:
    """The latest `register` entry of `run` among `entries`; None for a run never registered.
    A revert leaves it in force: the version stays published."""
    registered = [e for e in entries if e.op == "register" and e.run_id == run]
    return registered[-1] if registered else None


def _entity_run(env: EnvironmentConfig, cfg: UseCaseConfig, run: str) -> tuple[dict, Path]:
    """A run's `run.json` and folder (`read_run`); a run trained on another entity than the
    config's fails naming both."""
    record = read_run(env, cfg, run)
    if record["entity"] != cfg.entity:
        raise ValueError(
            f"run {record['run_id']} was trained on entity {record['entity']!r}, the config is "
            f"for {cfg.entity!r}"
        )
    return record, local_path(models_dir(env, cfg, record["run_id"]))


def signing_entry(cfg: UseCaseConfig, env: EnvironmentConfig, run: str) -> Entry | None:
    """The effective `sign_off` entry whose feature signature is the run's bundle's (each final
    feature's name in order, kind, declared level order and monotone direction), from the audit
    log of the run's data definition; None for a run no sign-off covers. An incomplete run, one
    of another entity or one whose bundle cannot be read (`_readable_bundle`) fails with why."""
    record, folder = _entity_run(env, cfg, _canonical_run(run))
    if not _is_trained(folder):
        raise ValueError(f"run {record['run_id']} is incomplete: {folder} has no training/")
    return signed_off(_log_entries(env, cfg, record), _signed_features(folder)[0])


def register_entry(cfg: UseCaseConfig, env: EnvironmentConfig, run: str) -> Entry | None:
    """The latest `register` entry of the run in the audit log of its data definition; None for
    a run never registered. A run of another entity fails naming both."""
    record, _ = _entity_run(env, cfg, _canonical_run(run))
    return _latest_register(_log_entries(env, cfg, record), record["run_id"])


def _summary_columns(training: dict, evaluation: dict) -> dict:
    """The two stages' `summary` blocks as one row's columns, a key prefixed with its stage only
    when both blocks hold it or it is a fixed column."""
    taken = set(training) & set(evaluation)
    taken |= set(FIXED_COLUMNS + STATE_COLUMNS + [REGISTERED, UNREADABLE])
    return {
        (f"{stage}_{key}" if key in taken else key): value
        for stage, block in (("training", training), ("evaluation", evaluation))
        for key, value in block.items()
    }


def _list_row(
    env: EnvironmentConfig, cfg: UseCaseConfig, folder: Path, record: dict | None, unreadable: str
) -> dict:
    """One run folder's row of `list_runs` from its `run.json` (`record`); a folder whose
    `run.json` cannot be read (`record` None) has blank identity columns, false states and why
    in `UNREADABLE`, and a trained run whose bundle cannot be read (`_readable_bundle`) is not
    signed off, with why there. `REGISTERED` is the version the run became, "" when none."""
    if record is None:
        blank = dict.fromkeys(FIXED_COLUMNS[1:], "")
        states = dict.fromkeys(STATE_COLUMNS, False)
        return {"run": folder.name, **blank, **states, REGISTERED: "", UNREADABLE: unreadable}
    trained = _is_trained(folder)
    entries = _log_entries(env, cfg, record)
    signed, unreadable = _readable_bundle(folder) if trained else (None, "")
    entry = None if signed is None else signed_off(entries, signed[0])
    registered = _latest_register(entries, record["run_id"])
    return {"run": folder.name, "started_at": record["started_at"],
            "started_by": record["started_by"],
            "data_definition": short(record["data_definition_hash"]),
            **_summary_columns(_summary(folder, "training"), _summary(folder, "evaluation")),
            "trained": trained,
            "evaluated": (folder / "evaluation" / "evaluation.json").is_file(),
            "signed_off": entry is not None,
            REGISTERED: registered.version if registered else "",
            UNREADABLE: unreadable}  # fmt: skip


def list_runs(cfg: UseCaseConfig, env: EnvironmentConfig) -> pd.DataFrame:
    """The use case's runs on the config's entity, one row per run folder, newest first:
    `FIXED_COLUMNS`, every key of Training's and Evaluation's `summary`, `STATE_COLUMNS`,
    `REGISTERED`, then `UNREADABLE`. A folder without `training/` is an incomplete run, its
    states false; a folder whose `run.json` this version cannot read (none, a crash before it
    was written; truncated; another `run_schema_version`) is listed whatever its entity, with
    why, and so is a trained run whose bundle cannot be read. A config of another entity than
    the environment's is refused (`check_entity`): it would list no runs."""
    check_entity(cfg, env)
    rows = []
    for folder in _run_folders(env, cfg):
        record, unreadable = _readable_record(folder)
        if record is None or record["entity"] == cfg.entity:
            rows.append(_list_row(env, cfg, folder, record, unreadable))
    edges = FIXED_COLUMNS + STATE_COLUMNS + [REGISTERED, UNREADABLE]
    table = pd.DataFrame(rows, columns=None if rows else edges)
    middle = [column for column in table.columns if column not in edges]
    return table[FIXED_COLUMNS + middle + STATE_COLUMNS + [REGISTERED, UNREADABLE]]


def _lines(block: dict) -> list[str]:
    """One indented `key: value` line per key, a list or mapping as compact JSON."""
    return [
        f"  {key}: {json.dumps(value) if isinstance(value, dict | list) else value}"
        for key, value in block.items()
    ]


def _stage_lines(folder: Path, stage: str, done: bool, missing: str) -> list[str]:
    """A stage json's `summary` block as lines, or one line saying the stage has not written it."""
    if not done:
        return [f"  {missing}"]
    return _lines(_summary(folder, stage)) or [f"  {stage}/{stage}.json holds no summary"]


def show_run(cfg: UseCaseConfig, env: EnvironmentConfig, run: str) -> str:
    """A run's record as a short page of plain text: what went in, what Training did, what
    Evaluation found, the four states with the signing and the `register` entry, where the files
    are. It prints what the files hold and computes nothing."""
    run = _canonical_run(run)
    record, folder = _entity_run(env, cfg, run)
    trained = _is_trained(folder)
    evaluated = (folder / "evaluation" / "evaluation.json").is_file()
    entries = _log_entries(env, cfg, record)
    entry = signed_off(entries, _signed_features(folder)[0]) if trained else None
    signing = (
        f"yes, entry {entry.seq} by {entry.by.id} at {entry.time}, signing {entry.run_id}: "
        f"{entry.reason}"
        if entry
        else "no"
    )
    register = _latest_register(entries, run)
    registered = (
        f"{register.version}, entry {register.seq} by {register.by.id} at {register.time}"
        if register
        else "no"
    )
    return "\n".join([
        f"Run {run} of {record['use_case']} on {record['entity']}", "", "What went in",
        *_lines(record), "", "What Training did",
        *_stage_lines(folder, "training", trained, "not trained (incomplete)"),
        "", "What Evaluation found",
        *_stage_lines(folder, "evaluation", evaluated, "not evaluated"),
        "", "States", f"  trained: {trained}", f"  evaluated: {evaluated}",
        f"  signed off: {signing}", f"  registered: {registered}", "", "Files", f"  {folder}",
        *[f"  {p.name}{'/' if p.is_dir() else ''}" for p in sorted(folder.iterdir())],
    ])  # fmt: skip


def sign_off(cfg: UseCaseConfig, env: EnvironmentConfig, run: str, reason: str) -> Entry:
    """Record a person's feature sign-off for a trained run (D-031): the final features of
    `bundle/bundle.json`, each with its kind, declared level order and monotone direction, and
    their signature, which the manifest must record, with the reason. It covers every run of the
    same data definition with the same signature (D-125 (c)), so a retrain that changes only
    hyperparameters too. A person signs off, never an LLM (`CLAUDE.md` §4.13). A run that is
    incomplete or of another data definition is refused."""
    run = _canonical_run(run)
    record = read_run(env, cfg, run)
    expected = data_definition_hash(cfg)
    if record["data_definition_hash"] != expected:
        raise ValueError(
            f"sign-off refused: run {run} was trained for data definition "
            f"{short(record['data_definition_hash'])}, the config defines "
            f"{short(expected)}"
        )
    folder = local_path(models_dir(env, cfg, run))
    if not _is_trained(folder):
        raise ValueError(f"sign-off refused: run {run} is incomplete ({folder} has no training/)")
    _, signed = _signed_features(folder)
    return record_sign_off(cfg, env, run_id=run, signed_features=signed, reason=reason)


def _kept_runs(
    env: EnvironmentConfig, cfg: UseCaseConfig, entries: list[Entry]
) -> tuple[set[str], set[str]]:
    """The runs whose entries a tidy keeps, every run folder on disk and every run a `register`
    entry names, and the feature signatures of the trained folders' final lists; a folder not
    trained counts by its number only. A trained folder whose bundle this version cannot read
    (`_readable_bundle`) is refused, naming why: a sign-off covering it by signature alone would
    otherwise be dropped."""
    folders = _run_folders(env, cfg)
    runs = {folder.name for folder in folders}
    runs |= {entry.run_id for entry in entries if entry.op == "register"}
    signatures, unreadable = set(), []
    for folder in filter(_is_trained, folders):
        signed, reason = _readable_bundle(folder)
        if signed is None:
            unreadable.append(f"{folder.name}: {reason}")
        else:
            signatures.add(signed[0])
    if unreadable:
        raise ValueError(
            f"tidy refused, nothing written: this version cannot read the bundle of trained runs, "
            f"so a sign-off covering one could be dropped: {'; '.join(unreadable)}. Tidy with the "
            "framework version that trained them, or delete those run folders"
        )
    return runs, signatures


def tidy_log(cfg: UseCaseConfig, env: EnvironmentConfig) -> list[Entry]:
    """Cut the audit log of `cfg` down to its entries in force (`entries_in_force`
    over `_kept_runs`): every decision and revert stays, and of what stages wrote only what is
    still needed, each entry with its number. The whole log is saved first as
    `decisions_before_tidy_<UTC time>.json` beside the log folder; returns the kept entries. A
    log with nothing to drop is left as it is. No run folder is touched: a run keeps its own
    resolved config."""
    entries = load_entries(cfg, env)
    log_dir = audit_log_dir(env, cfg)
    kept = entries_in_force(entries, *_kept_runs(env, cfg, entries))
    if len(kept) == len(entries):
        print(f"tidy: all {len(entries)} entries of {log_dir} are in force; nothing to remove")
        return entries
    folder = local_path(log_dir)
    saved = folder.parent / f"decisions_before_tidy_{datetime.now(UTC):{TIDY_TIME}}.json"
    saved.write_bytes(export_log(entries))
    numbers = {entry.seq for entry in kept}
    for entry in entries:
        if entry.seq not in numbers:
            (folder / f"{entry.seq:04d}.json").unlink()
    print(f"tidy: kept {len(kept)} of {len(entries)} entries of {log_dir}, each with its "
          f"number; the whole log is saved at {saved}")  # fmt: skip
    print(f"tidy: the next run is {next_run_id(models_dir(env, cfg), _use_case_run_ids(env, cfg))}")
    return kept
