"""`register`: a trained, evaluated and signed-off run becomes a registered version on the shared
root (`docs/components/lifecycle.md` → Flow; The version's contract).

1. The gate (`_gate`): the run is trained, evaluated with its bundle's model, signed off, trained
   by this framework version (the same major and minor number), and Training's
   `resolved_config.yml` still hashes to `run.json`'s `resolved_input_hash`. Of the config
   passed in, only the entity and the data definition are compared with the run: the audit log
   they name is the run's, which holds its sign-off and takes its `register` entry.
2. Twice: a run the log names as registered is refused, and so is a model already published
   under a version the log names, or one another run or workspace registered. A version that
   holds this run's model, trained at the same time from the same inputs, which the log does
   not name, is the one whose entry was lost after publishing: the entry is written and nothing
   is published.
3. The decisions made after training: a final feature the log would now exclude or hold is
   refused when that decision is later than the sign-off (the signer has not seen it); one the
   sign-off follows is printed and kept in the record. The version keeps the model as trained.
4. The version is staged in a temporary folder on the workspace's disk, the record last
   (`record.build_record`), and published whole (`publish_version`); the `register` entry
   follows (`record_register`).

`register` reads the run folder and the audit log, never data. The config's `product` and
`activity`, outside the resolved-input hash, are taken as they stand at registration, in the
record and in the version's copy of the card; the run folder is never written.
"""

import copy
import json
import re
import shutil
import tempfile
import uuid
from pathlib import Path

import pandas as pd
from pyspark.sql import SparkSession

from core_modelling import __version__, runs, transport
from core_modelling.artifacts import (
    json_text,
    local_path,
    read_json,
    read_parquet,
    read_stage_meta,
    utc_now,
)
from core_modelling.config.audit_log import (
    export_log,
    load_entries,
    read_registered_versions,
    read_resolved_config,
    record_register,
)
from core_modelling.config.identities import data_definition_hash, resolved_input_hash, short
from core_modelling.config.replay import (
    MODEL_HASH,
    RUN_NUMBER,
    VERSION_NUMBER,
    Entry,
    decisions_in_force,
    effective_entries,
    open_flags,
)
from core_modelling.config.schema import UseCaseConfig
from core_modelling.environment import EnvironmentConfig, audit_log_dir, models_dir
from core_modelling.evaluation.records.drift_reference import (
    DRIFT_REFERENCE_FILE,
    DRIFT_REFERENCE_SCHEMA_VERSION,
)
from core_modelling.lifecycle.record import EVENT, LABELS, Gated, build_record
from core_modelling.lifecycle.versions import (
    BUNDLE_FOLDER,
    RECORD_FILE,
    RESOLVED_CONFIG_FILE,
    file_hashes,
    next_version,
    publish_version,
    registered_records,
)
from core_modelling.reporting.card import CARD_SCHEMA_VERSION, render_card, render_card_page
from core_modelling.run_artifacts import ANALYSIS_REPORTS, RunFolder, open_run_folder

CARD_FILE = "model_card.json"
DECISIONS_FILE = "decisions.json"
DRIFT_FOLDER = "drift_reference"
FEATURES_TABLE = "tables/features.parquet"  # Evaluation's, in the run's `evaluation/` folder
# The drift reference's files, each at its place in the run's `evaluation/` folder.
DRIFT_FILES = ("tables/drift_edges.parquet", "tables/drift_features.parquet",
               "tables/drift_scores.parquet", DRIFT_REFERENCE_FILE)  # fmt: skip
# The version's reports by name, each at its place in the run folder.
REPORTS = {**{f"{name}.html": f"analysis/{file}" for name, file in ANALYSIS_REPORTS.items()},
           "model_results.html": "evaluation/report.html"}  # fmt: skip


def register(
    cfg: UseCaseConfig,
    entity: str,
    env: EnvironmentConfig,
    spark: SparkSession,
    run: str,
    note: str | None = None,
) -> dict:
    """Register `run` of `cfg` on `entity` as the next version of its use case on the shared
    root, with the optional one-line `note`, and return the version's record
    (`registration.json`)."""
    if note is not None and ("\n" in note or "\r" in note):
        raise ValueError("a version's note is one line of text: remove its line breaks")
    gated = _gate(cfg, entity, env, run)
    run, model_hash = gated.read.run["run_id"], gated.read.bundle.model_hash
    _check_not_registered(cfg, entity, env, run)
    published = _published_with(env, spark, cfg, entity, gated.read)
    if published is not None:
        return _write_missing_entry(cfg, entity, env, run, *published)
    log_dir = audit_log_dir(env, cfg, entity)
    entries = load_entries(cfg, entity, env)
    later = _later_decisions(entries, gated.read.bundle.features)
    _check_signed_after(run, entries, later, gated.signing)
    version = next_version(env, spark, cfg.use_case, read_registered_versions(log_dir))
    _check_entry_shape(run, version, model_hash)
    event = {
        "event_id": str(uuid.uuid4()),
        "model_version": version,
        "note": note,
        "registered_at": utc_now(),
        "registered_by": transport.current_user(spark),
    }
    key = _model_key(gated.read.run, gated.trained)
    card = _registered_card(gated.card, key, cfg, gated.signing, event, later)
    record = build_record(gated, key, cfg, event, entries, later)
    with tempfile.TemporaryDirectory(prefix="core_modelling-") as temporary:
        staged = f"{temporary}/{version}"
        record = _stage_version(staged, gated.read.folder, card, export_log(log_dir), record)
        where = publish_version(env, spark, cfg.use_case, staged, version)
        # Inside the block: its exit raises when it cannot delete the folder, after publishing.
        _record_entry(cfg, entity, env, run, version, model_hash, where)
        _print_registered(version, where, later, cfg)
    return record


def _gate(cfg: UseCaseConfig, entity: str, env: EnvironmentConfig, run: str) -> Gated:
    """The run, read once and refused unless it is of the config's entity and data definition,
    trained, evaluated with its bundle's model into files of this version's formats, trained by
    this framework version (patch versions aside), with Training's resolved config as `run.json`
    records it, and signed off; each refusal says which condition failed and what to do."""
    record = runs.read_run(env, cfg, run)
    run = record["run_id"]
    _check_run_of_config(cfg, entity, record)
    folder = models_dir(env, cfg, run)
    if not (local_path(folder) / "training" / "training.json").is_file():
        raise ValueError(
            f"run {run} is not trained: {folder} holds no training/training.json; train a new run"
        )
    read = open_run_folder(folder)
    evaluation = _evaluation(read)
    card, features = _evaluation_files(read)
    _check_framework(read.manifest, run)
    trained = _trained_config(read)
    signing = runs.signing_entry(cfg, entity, env, run)
    if signing is None:
        raise ValueError(
            f"run {run}'s final feature list is signed off by no entry of the audit log: sign it "
            f"off (decide --sign-off --run {run}, or notebook 05), then register"
        )
    return Gated(read=read, evaluation=evaluation, card=card, features=features,
                 trained=trained, signing=signing)  # fmt: skip


def _check_run_of_config(cfg: UseCaseConfig, entity: str, record: dict) -> None:
    """Refuse a run (`run.json`'s `record`) of another entity or data definition than `cfg`'s
    on `entity`: the audit log the config names would then not be the run's."""
    run = record["run_id"]
    if record["entity"] != entity:
        raise ValueError(
            f"run {run} was trained on entity {record['entity']!r}, not {entity!r}: register it "
            "on its own entity"
        )
    expected = data_definition_hash(cfg, entity)
    if record["data_definition_hash"] != expected:
        raise ValueError(
            f"run {run} was trained for data definition {short(record['data_definition_hash'])}, "
            f"the config's is {short(expected)}: register it with the config it was trained "
            "from, whose audit log holds its sign-off"
        )


def _evaluation(read: RunFolder) -> dict:
    """Evaluation's json of the run, refused when the run is not evaluated, or when Evaluation
    scored another model than the bundle's."""
    run, folder = read.run["run_id"], f"{read.folder}/evaluation"
    if not (local_path(folder) / "evaluation.json").is_file():
        raise ValueError(
            f"run {run} is not evaluated: {folder} holds no evaluation.json; evaluate it (run "
            f"--stages evaluation --run {run}), then register"
        )
    evaluation = read_stage_meta(folder, "evaluation")
    if evaluation["model_hash"] != read.bundle.model_hash:
        raise ValueError(
            f"run {run}'s Evaluation scored the model {short(evaluation['model_hash'])}, its "
            f"bundle holds {short(read.bundle.model_hash)}: evaluate the run again, then register"
        )
    return evaluation


def _evaluation_files(read: RunFolder) -> tuple[dict, pd.DataFrame]:
    """Evaluation's card and features table of the run, refused when the card or the drift
    reference's sidecar is of another format than this version writes, or one of the three is
    missing."""
    folder, fix = local_path(read.folder) / "evaluation", "evaluate the run again"
    paths = (folder / CARD_FILE, folder / DRIFT_REFERENCE_FILE, folder / FEATURES_TABLE)
    if absent := [str(path) for path in paths if not path.is_file()]:
        raise FileNotFoundError(f"{' and '.join(absent)} missing, which a version needs: {fix}")
    card = read_json(folder / CARD_FILE, fix)
    sidecar = read_json(folder / DRIFT_REFERENCE_FILE, fix)
    for path, found, key, expected in (
        (folder / CARD_FILE, card, "schema_version", CARD_SCHEMA_VERSION),
        (folder / DRIFT_REFERENCE_FILE, sidecar, "drift_reference_schema_version",
         DRIFT_REFERENCE_SCHEMA_VERSION),
    ):  # fmt: skip
        if found.get(key) != expected:
            raise ValueError(
                f"{path} has {key} {found.get(key)}, this version writes {expected}: {fix}"
            )
    return card, read_parquet(folder / FEATURES_TABLE)


def _minor(version: str) -> str:
    """A framework version's major and minor part: `0.6` of `0.6.2`."""
    return ".".join(version.split(".")[:2])


def _check_framework(manifest: dict, run: str) -> None:
    """Refuse a run a framework version of another major or minor number trained (the manifest's
    `framework_version`; patch versions are one), so the record's framework version is also the
    one that trained."""
    trained = manifest["framework_version"]
    if _minor(trained) != _minor(__version__):
        raise ValueError(
            f"run {run} was trained by framework {trained}, this is {__version__}: a run is "
            f"registered by the version that trained it (the same major and minor number); "
            f"register it with framework {_minor(trained)}, or train it again with this one"
        )


def _trained_config(read: RunFolder) -> UseCaseConfig:
    """Training's resolved config of the run, refused unless it still hashes to `run.json`'s
    `resolved_input_hash`: the version holds the config its model was trained from."""
    path = f"{read.folder}/training/{RESOLVED_CONFIG_FILE}"
    trained = read_resolved_config(path)
    found, recorded = resolved_input_hash(trained), read.run["resolved_input_hash"]
    if found != recorded:
        raise ValueError(
            f"{path} hashes to {short(found)}, run.json records {short(recorded)}: the file "
            "changed after training, or this framework reads it otherwise; train the run again"
        )
    return trained


def _check_not_registered(
    cfg: UseCaseConfig, entity: str, env: EnvironmentConfig, run: str
) -> None:
    """Refuse a run the audit log names as registered (its latest `register` entry)."""
    entry = runs.register_entry(cfg, entity, env, run)
    if entry is not None:
        raise ValueError(
            f"run {run} is registered already, as {entry.version} (audit-log entry {entry.seq}): "
            "a run is registered once; list the versions with `registered`"
        )


def _published_with(
    env: EnvironmentConfig, spark: SparkSession, cfg: UseCaseConfig, entity: str, read: RunFolder
) -> tuple[str, dict] | None:
    """The version holding the run's model whose `register` entry the log lost, and its record;
    None when no version holds the model (by the record's full model hash). The model hash covers
    the model alone, so the same config trained on the same data elsewhere has it too: a version
    the log names, or one whose record is not this run's (`_is_this_run`), is refused as the
    model registered already."""
    model_hash = read.bundle.model_hash
    records = registered_records(env, spark, cfg.use_case)
    same = {name: record for name, record in records.items() if record["model_hash"] == model_hash}
    named = sorted(set(same) & set(read_registered_versions(audit_log_dir(env, cfg, entity))))
    if named:
        raise ValueError(
            f"the model {short(model_hash)} is registered already, as {named}: a model is "
            "registered once; list the versions with `registered`"
        )
    own = [(name, record) for name, record in same.items() if _is_this_run(record, read)]
    if same and not own:
        name, record = next(iter(same.items()))
        raise ValueError(
            f"the model {short(model_hash)} is registered already, as {name} (by "
            f"{record['registered_by']}, at {record['registered_at']}), from another run or "
            "workspace: a model is registered once; list the versions with `registered`"
        )
    return own[0] if own else None


def _is_this_run(record: dict, read: RunFolder) -> bool:
    """Whether a published `record` holding the run's model is the run's own: the same entity,
    data definition and resolved input, and the model trained at the same time."""
    own = {name: read.manifest[name] for name in ("data_definition_hash", "resolved_input_hash")}
    own.update(entity=read.run["entity"], trained_at=read.manifest["written_at"])
    return all(record[name] == value for name, value in own.items())


def _write_missing_entry(
    cfg: UseCaseConfig, entity: str, env: EnvironmentConfig, run: str, version: str, record: dict
) -> dict:
    """`version` holds the run's own model and the log names it in no `register` entry, so the
    entry was lost after publishing: write it, say so, and return the version's record."""
    entry = record_register(cfg, entity, env, run, version, record["model_hash"])
    print(f"register: the model of run {run} is published already, as {version}, and the audit "
          f"log lacked its register entry: wrote entry {entry.seq}; nothing new was "
          "published")  # fmt: skip
    return record


def _later_decisions(entries: list[Entry], final: list[str]) -> list[dict]:
    """The final features the log, as it stands, would exclude or hold out of training: `{feature,
    state, entry}` each, in the final list's order; `entry` is the `exclude` entry in force, or
    for a held feature the latest effective `flag` entry of one of its open findings that names
    it."""
    _, excluded = decisions_in_force(entries)
    held = open_flags(entries)
    flags = [entry for entry in effective_entries(entries) if entry.op == "flag"]
    later = []
    for feature in final:
        if feature in excluded:
            later.append({"feature": feature, "state": "excluded", "entry": excluded[feature]})
        elif feature in held:
            entry = max(flag.seq for flag in flags
                        if flag.finding in held[feature] and feature in flag.features)  # fmt: skip
            later.append({"feature": feature, "state": "held", "entry": entry})
    return later


def _check_signed_after(run: str, entries: list[Entry], later: list[dict], signing: Entry) -> None:
    """Refuse a run when the log excludes or holds one of its final features (`later`, from
    `_later_decisions`) and did not when `signing`, its sign-off, was given: the person who
    signed has not seen it. An exclusion is seen only when the `exclude` in force is the one in
    force at the sign-off: any `exclude` written after it (even on a feature already excluded,
    or after an include) is a decision the signer never saw.
    A hold is compared by its findings, not entry numbers: a stage rerun writes a finding's flag
    again whenever another feature joins or leaves it, and a finding closed and flagged again is
    the finding the person signed. A sign-off given after it, or the decision settled, lifts the
    refusal."""
    before = [entry for entry in entries if entry.seq < signing.seq]
    _, excluded_then = decisions_in_force(before)
    held_then, held_now = open_flags(before), open_flags(entries)
    unseen = []
    for item in later:
        name = item["feature"]
        if item["state"] == "excluded":
            seen = excluded_then.get(name) == item["entry"]
        else:
            seen = set(held_now[name]) <= set(held_then.get(name, []))
        if not seen:
            unseen.append(item)
    if unseen:
        named = ", ".join(f"{item['feature']} ({item['state']}, entry {item['entry']})"
                          for item in unseen)  # fmt: skip
        raise ValueError(
            f"run {run} was signed off by audit-log entry {signing.seq}, and the log excludes or "
            f"holds its final features since: {named}. Sign the run off again (decide --sign-off "
            f"--run {run}) to register it as trained, settle them (include, keep), or train again "
            "to apply them (a new run, with its own sign-off)"
        )


def _check_entry_shape(run: str, version: str, model_hash: str) -> None:
    """Refuse, before anything is published, a `register` entry the log would refuse for its
    shape: the run number, the version and the full model hash."""
    for name, value, pattern in (("run", run, RUN_NUMBER), ("version", version, VERSION_NUMBER),
                                 ("model hash", model_hash, MODEL_HASH)):  # fmt: skip
        if not re.fullmatch(pattern, value):
            raise ValueError(
                f"the {name} {value!r} does not match {pattern}, so the audit log would refuse "
                "the register entry after publishing; nothing was published"
            )


def _model_key(run: dict, trained: UseCaseConfig) -> dict:
    """The model key: the use case and entity as `run.json` records them, Training's domain."""
    return {"use_case": run["use_case"], "entity": run["entity"], "domain": trained.domain}


def _registered_card(
    card: dict, key: dict, cfg: UseCaseConfig, signing: Entry, event: dict, later: list[dict]
) -> dict:
    """A copy of Evaluation's card with what registration fills: the model `key`, the config's
    `product` and `activity` as they stand now, `sign_off` from the entry covering the feature
    list with the decisions made after training (`later`, the record's `later_decisions`),
    `lifecycle` from the `event`, and this framework version as the card's writer, since
    `register` renders both pages again. The run folder's card is unchanged."""
    out = copy.deepcopy(card)
    out["details"].update(model_key=key, **{label: getattr(cfg, label) for label in LABELS})
    out["details"]["framework_versions"]["card"] = __version__
    out["sign_off"] = {"signed_by": signing.by.id, "signed_at": signing.time,
                       "reason": signing.reason, "entry": signing.seq,
                       "later_decisions": later}  # fmt: skip
    out["lifecycle"] = {"state": EVENT, "model_version": event["model_version"],
                        "registered_at": event["registered_at"],
                        "registered_by": event["registered_by"]}  # fmt: skip
    return out


def _stage_version(
    staged: str, run_folder: str, card: dict, decisions: bytes, record: dict
) -> dict:
    """Write the version at the new local folder `staged` (lifecycle.md → The version's folder)
    and return its record: the run's bundle and drift reference byte for byte, Training's
    resolved config, the reports, the registered `card` with both pages rendered again from it,
    `decisions` (the audit log's export) and, last, `record` with every other file's SHA-256."""
    root, run = Path(staged), local_path(run_folder)
    shutil.copytree(run / "bundle", root / BUNDLE_FOLDER)
    shutil.copyfile(run / "training" / RESOLVED_CONFIG_FILE, root / RESOLVED_CONFIG_FILE)
    _copy_files({Path(name).name: run / "evaluation" / name for name in DRIFT_FILES},
                root / DRIFT_FOLDER)  # fmt: skip
    _copy_files({name: run / path for name, path in REPORTS.items()}, root / "reports")
    (root / CARD_FILE).write_text(json.dumps(card, indent=2, allow_nan=False), encoding="utf-8")
    (root / "model_card.html").write_text(render_card(card), encoding="utf-8")
    (root / "model_card_page.html").write_text(render_card_page(card), encoding="utf-8")
    (root / DECISIONS_FILE).write_bytes(decisions)
    text = json_text({**record, "files": file_hashes(staged)}, RECORD_FILE)
    (root / RECORD_FILE).write_text(text, encoding="utf-8")
    return json.loads(text)


def _copy_files(sources: dict[str, Path], folder: Path) -> None:
    """Copy each source file into `folder` under its name, byte for byte; a missing file fails
    naming it."""
    folder.mkdir(parents=True)
    for name, source in sources.items():
        if not source.is_file():
            raise FileNotFoundError(
                f"{source} is missing, and a version holds it: evaluate the run again"
            )
        shutil.copyfile(source, folder / name)


def _record_entry(
    cfg: UseCaseConfig,
    entity: str,
    env: EnvironmentConfig,
    run: str,
    version: str,
    model_hash: str,
    where: str,
) -> None:
    """Append the `register` entry once the version is published; a failure says the version is
    published, where, and that registering the run again writes the entry."""
    try:
        record_register(cfg, entity, env, run, version, model_hash)
    except BaseException as error:
        error.add_note(
            f"{version} is published at {where}; only the register entry is missing: run "
            "register on the run again to write it"
        )
        raise


def _print_registered(version: str, where: str, later: list[dict], cfg: UseCaseConfig) -> None:
    """The printout: the version and where it is, each decision made after training, and a note
    when the config sets no `product` or `activity`."""
    print(f"register: registered {version} at {where}")
    for item in later:
        print(f"register: {item['feature']} is {item['state']} by audit-log entry {item['entry']}, "
              "made after training; the version keeps the model as trained: train again to "
              "apply it")  # fmt: skip
    unset = [label for label in LABELS if getattr(cfg, label) is None]
    if unset:
        print(f"register: the config sets no {' and no '.join(unset)}, so {version} carries "
              "none; a version keeps the labels it was registered with")  # fmt: skip
