"""A reporting stage's artifact folder (D-136, D-137): the one result shape, written and read back.

Every reporting stage returns one `StageResult` and writes it with `write_stage` into its folder
(`<use_case>/04_feature/<ddh>/<stage>/` for EDA and Feature Checks): `tables/<table>.parquet`,
`<stage>.json` (the meta, stamped with `schema_version`, the framework version, the time and the
tables written), `resolved_config.yml`, `log.json` and the stage's text files (its
`report.html`; each stage json has its own format version, `STAGE_SCHEMA_VERSIONS`). The folder
is written into a temporary sibling and swapped in whole, so a crash
leaves the previous run's folder (or none), never half a stage; a stage renders its report
first, saves the ledger next and writes its folder last, so `<stage>.json` is the commit marker.
A stage's meta opens with `stage_identity` (the hashes, the stage's settings and where its
sources physically are, which no hash covers) and carries the run's `new_run_token`, which the
ledger's sidecar records too, so `read_ledger` pairs the two exactly. The next stage reads it
with `read_upstream`, which refuses it when its data definition, settings (named by path) or
sources (named by source) no longer match. `local_path`, `utc_now`, `write_parquet`,
`json_text`, `write_json`, `read_json` and `read_parquet` are shared with the ledger, the
audit log, the runs and the model input's sidecar. These artifacts are the local tier, on the
workspace's disk (`roots.data`), so `pathlib` is used and a URI is refused (T2); what leaves
the workspace goes through `transport.py` (D-144).
"""

import hashlib
import json
import secrets
import shutil
import time
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from core_modelling import __version__
from core_modelling.config.identities import canonical_json, short
from core_modelling.config.replay import check_resolved, dump_resolved, get_at
from core_modelling.config.schema import UseCaseConfig
from core_modelling.environment import EnvironmentConfig, feature_dir, find_source
from core_modelling.sources import feature_source_names, source_name

# Each stage json's format version, read back by `read_stage`. EDA and Feature Checks: 2 the
# run's `run_token` (11-10), 3 the sources' digest (11-11), 4 EDA's digest narrowed to the
# decision fields it reads (11-13), 5 EDA's `edges` table, the numeric bin edges at full
# precision (11-16), so a json stored before reruns EDA, then Feature Checks. Training and
# Evaluation: 2 the audit-fix build's tables and keys (11-23), 3 the warnings as records, the
# `analysis/` copy's name, Training's `drop_refit` table and Evaluation's permutation and
# effects columns (11-24), so a run trained before is trained again. Training 4: the `selection`
# table's `hits` and `client_hits` and the rules' new order (12-09). Training 5: `drop_refit`'s
# `level` and the `unused` rule's rows; Evaluation 4: `level` in `permutation_importance` and
# the carried `training_drop_refit` (12-10). Training 6: no `analysis` (`run.json` holds the
# run tokens). EDA 6 and Feature Checks 5: the report's audit-log appendix names no run, so a
# registered version can hold the report; a folder written before is rerun. Evaluation 5: the
# passed-over warning's values, `trained_at` from the manifest, drift reference 3 (12-15).
STAGE_SCHEMA_VERSIONS = {"eda": 6, "feature_checks": 5, "training": 6, "evaluation": 5}
STAMP_KEYS = ("schema_version", "stage", "framework_version", "written_at", "tables")
HOUSEKEEPING_KEYS = ("config_hash", "data_definition_hash", "resolved_input_hash", "hash_version",
                     "replayed_to")  # fmt: skip
# EDA's settings: the validation period decides the compared periods and the population counts
# yet is outside the data-definition hash (D-088); `decision.type`, `decision.n` and
# `evaluation.slices` shape its decision-slices view (a new baseline does not rerun EDA).
_EDA_SETTINGS = ["features.kinds", "strata", "eda", "time.validation_period", "decision.type",
                 "decision.n", "evaluation.slices"]  # fmt: skip
# The settings each stage's digest covers, which a later stage checks (D-137, D-139): Feature
# Checks' adds its thresholds to EDA's (the cells its steps read); Training's are what it reads,
# the feature decisions among them; Evaluation's are its own section, the decision and the
# strata, so an evaluation setting or a baseline never orphans a trained run. Both carry the
# client split, outside the data-definition hash: another draw would make a run's train clients
# Evaluation's test clients.
SETTINGS_PATHS_BY_STAGE: dict[str, list[str]] = {
    "eda": _EDA_SETTINGS,
    "feature_checks": [*_EDA_SETTINGS, "feature_checks"],
    "training": ["training", "data.split", "features.order", "features.kinds",
                 "features.excluded", "features.kept", "features.held", "decision.type",
                 "decision.metric"],
    "evaluation": ["evaluation", "data.split", "decision", "strata"],
}  # fmt: skip


@dataclass
class StageResult:
    """What a reporting stage returns (D-137): its tables, the ledger, the run log, the meta
    written as `<stage>.json`, the paths written, the views the report embeds (Stylers and
    figures), the collected snapshot (`None` when nothing is collected) and the resolved config."""

    tables: dict[str, pd.DataFrame]
    ledger: pd.DataFrame
    log: list[dict]
    meta: dict
    paths: dict[str, str]
    views: dict
    frame: pd.DataFrame | None
    config: UseCaseConfig


def local_path(folder: str) -> Path:
    """A folder or file of the local tier as a `Path`; a URI is refused, since `pathlib` cannot
    read one (T2)."""
    if "://" in folder:
        raise ValueError(
            f"{folder}: a folder on the workspace's disk takes a path, not a URI (pathlib "
            "cannot read one, T2, D-144)"
        )
    return Path(folder)


def utc_now() -> str:
    """The UTC time as an ISO string to the second, with its offset."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def lap(start: float) -> tuple[float, float]:
    """The seconds since `start` (a `time.perf_counter()`), rounded, and the new start."""
    now = time.perf_counter()
    return round(now - start, 2), now


def new_run_token() -> str:
    """A short random hex token naming one stage run, written into its `<stage>.json` and the
    ledger's sidecar so the two are paired exactly."""
    return secrets.token_hex(6)


def _to_json(value: object) -> object:
    """A date, timestamp or `np.datetime64` (scalar or array) as its ISO string, a numpy scalar
    or array as Python and pandas' or numpy's missing markers as null; any other type fails
    naming it."""
    if value is pd.NaT or value is pd.NA:
        return None
    if isinstance(value, date):
        return value.isoformat()
    # Before the generic numpy branch: `.tolist()` would give nanoseconds since the epoch.
    if isinstance(value, np.datetime64):
        return None if np.isnat(value) else pd.Timestamp(value).isoformat()
    if isinstance(value, np.ndarray) and np.issubdtype(value.dtype, np.datetime64):
        return [_to_json(item) for item in value]
    if isinstance(value, np.generic | np.ndarray):
        return value.tolist()
    raise TypeError(f"{type(value).__name__} is not JSON-serialisable: {value!r}")


def json_text(data: dict | list, name: str) -> str:
    """`data` as indented JSON text, dates as ISO strings and numpy values as Python; a NaN or
    inf fails loud naming `name` (the file it is for), since strict JSON readers reject it."""
    try:
        return json.dumps(data, indent=2, default=_to_json, allow_nan=False)
    except ValueError as err:
        raise ValueError(
            f"{name}: {err}; write None for a missing value, never NaN or inf"
        ) from err


def write_json(data: dict | list, path: Path, exclusive: bool = False) -> None:
    """`data` as `json_text` gives it, in a file on the disk. `exclusive` never overwrites: an
    existing file raises `FileExistsError` (the audit log's entries)."""
    text = json_text(data, str(path))
    with open(path, "x" if exclusive else "w") as file:
        file.write(text)


def read_json(path: Path, fix: str) -> dict:
    """A JSON file that holds an object; one that is not valid JSON or holds no object (a
    truncated write, say) fails naming `path` and what to do (`fix`)."""
    try:
        data = json.loads(path.read_text())
    except ValueError as err:  # JSONDecodeError and UnicodeDecodeError both are
        raise ValueError(f"{path} is not valid JSON ({err}): {fix}") from err
    if not isinstance(data, dict):
        raise ValueError(f"{path} holds a {type(data).__name__}, not a JSON object: {fix}")
    return data


def write_parquet(frame: pd.DataFrame, path: Path) -> None:
    """One table as parquet; timestamps as microseconds, which Spark reads (T18), and a
    nanosecond part fails loud instead of being truncated."""
    frame.to_parquet(path, coerce_timestamps="us")


def read_parquet(path: Path) -> pd.DataFrame:
    """One table as written: list columns come back as Python lists, not numpy arrays, so a
    value compares, prints and serialises as it did before the round trip."""
    table = pq.read_table(path)
    frame = table.to_pandas()
    for field in table.schema:
        if pa.types.is_list(field.type):
            frame[field.name] = table.column(field.name).to_pylist()
    return frame


def _write_files(result: StageResult, temporary: Path, name: str) -> list[str]:
    """Every file of the stage into the temporary folder; returns the paths written, relative."""
    (temporary / "tables").mkdir()
    written = []
    for table, frame in result.tables.items():
        written.append(f"tables/{table}.parquet")
        write_parquet(frame, temporary / written[-1])
    stamp = {
        "schema_version": STAGE_SCHEMA_VERSIONS[name],
        "stage": name,
        "framework_version": __version__,
        "written_at": utc_now(),
        "tables": list(result.tables),
    }
    write_json({**stamp, **result.meta}, temporary / f"{name}.json")
    write_json(result.log, temporary / "log.json")
    # The same body as `write_resolved`, without its header: the entries are not in the result.
    (temporary / "resolved_config.yml").write_text(dump_resolved(result.config))
    return [*written, f"{name}.json", "log.json", "resolved_config.yml"]


def _write_texts(texts: dict[str, str], temporary: Path) -> list[str]:
    """The stage's text files (its report) into the temporary folder after its own files; a
    name that is not a plain file name, or one the stage writes itself, fails."""
    for file, text in texts.items():
        path = temporary / file
        if path.parent != temporary or path.exists():
            raise ValueError(
                f"write_stage: the text file {file!r} must be a plain file name the stage does "
                "not write itself"
            )
        path.write_text(text, encoding="utf-8")
    return list(texts)


def _sibling(target: Path, kind: str) -> Path:
    """A temporary sibling of `target`, `<folder>.<kind>-<token>`: the random token keeps two
    sessions or hosts apart, where a process id is unique per host only."""
    return target.with_name(f"{target.name}.{kind}-{secrets.token_hex(6)}")


def _swap_in(temporary: Path, target: Path) -> None:
    """Move the written folder onto `target`; an older `target` is moved aside first, moved back
    when the swap fails and removed only after it succeeds, so no failure leaves half of it.
    Once the new folder is in, the stage is committed: an aside folder that cannot be removed
    is a printed note, never an error, so the caller still records the run."""
    aside = _sibling(target, "old")
    if target.exists():
        target.rename(aside)
    try:
        temporary.rename(target)
    except BaseException:
        if aside.exists():
            aside.rename(target)
        shutil.rmtree(temporary)
        raise
    if aside.exists():
        try:
            shutil.rmtree(aside)
        except OSError as err:
            print(
                f"note: {target} is written and committed; the folder it replaced, {aside}, "
                f"could not be removed ({err}): remove it before the stage's next run"
            )


def _move_folders(staged: dict[str, Path], temporary: Path) -> list[str]:
    """Move folders written beforehand into the temporary folder, each under its name, after
    the stage's own files; a name that is not plain or that the stage writes itself fails."""
    for key, path in staged.items():
        destination = temporary / key
        if destination.parent != temporary or destination.exists():
            raise ValueError(
                f"write_stage: the folder {key!r} must be a plain name the stage does not write "
                "itself"
            )
        path.rename(destination)
    return list(staged)


def check_siblings(
    target: Path, name: str, staged: dict[str, Path], keys: tuple[str, ...] = ()
) -> None:
    """Fail loud on a folder to move in that is not the sibling `<folder>.<key>-<token>`, and on
    siblings an unfinished earlier write left: `.tmp-*`, `.old-*`, and `.<key>-*` for each
    folder moved in (`staged`) or to be staged later (`keys`), other than the one handed in now.
    `write_stage` runs it; a stage that computes for long runs it first, with no `staged` and
    the keys of the folders it will stage, so a leftover fails before the work."""
    for key, path in staged.items():
        beside = path.parent == target.parent and path.name.startswith(f"{target.name}.{key}-")
        if not (beside and path.is_dir()):
            raise ValueError(
                f"stage {name}: the folder {key!r} must be a written folder named "
                f"{target.name}.{key}-<token> beside the stage's; got {path}"
            )
    stale = sorted(
        str(path)
        for kind in ("tmp", "old", *staged, *keys)
        for path in target.parent.glob(f"{target.name}.{kind}-*")
        if path not in staged.values()
    )
    aside = sorted(str(path) for path in target.parent.glob(f"{target.name}.old-*"))
    if aside and not target.exists():
        raise ValueError(
            f"stage {name}: {target} is missing and {aside} is beside it: a write stopped after "
            "moving the committed folder aside and before moving the new one in, so that folder "
            f"is the last committed {name}; rename it back to {target.name}, then rerun"
        )
    if stale:
        raise ValueError(
            f"stage {name}: {stale} are left from an earlier write that did not finish; look at "
            "them and remove them before rerunning"
        )


def write_stage(
    result: StageResult,
    folder: str,
    name: str,
    texts: dict[str, str] | None = None,
    folders: dict[str, str] | None = None,
) -> dict[str, str]:
    """Write a stage's artifacts into `folder` whole, replacing an older run's folder, through a
    temporary sibling that is removed when any write fails; `texts` adds text files by name (the
    rendered `report.html`), `folders` moves in folders already written as `<folder>.<key>-<token>`
    (Evaluation's scores table, which Spark writes) under their key, after the stage's own files
    and before the swap. Returns each file's full path, and each moved folder's, by its path
    relative to the folder, plus `folder`. A meta that sets a stamp key, or leftovers of an
    unfinished earlier write, fail loud. The stage saves the ledger before calling it, so
    `<name>.json` is the commit marker (`save_ledger` says why)."""
    reserved = sorted(set(STAMP_KEYS) & set(result.meta))
    if reserved:
        raise ValueError(f"stage {name}: the meta may not set {reserved}; write_stage stamps them")
    target = local_path(folder)
    staged = {key: local_path(path) for key, path in (folders or {}).items()}
    check_siblings(target, name, staged)
    temporary = _sibling(target, "tmp")
    temporary.mkdir(parents=True)
    try:
        written = _write_files(result, temporary, name) + _write_texts(texts or {}, temporary)
        written += _move_folders(staged, temporary)
    except BaseException:
        shutil.rmtree(temporary)
        raise
    _swap_in(temporary, target)
    return {"folder": str(target), **{path: str(target / path) for path in written}}


def read_stage(folder: str, name: str) -> tuple[dict, dict[str, pd.DataFrame]]:
    """A stage's json and every table it wrote, by table name; a stage not run yet, written under
    another `schema_version` than `STAGE_SCHEMA_VERSIONS` gives it, or whose tables on disk differ
    from those it wrote, fails saying what to do."""
    meta = read_stage_meta(folder, name)
    tables = local_path(folder) / "tables"
    found = {table.stem for table in tables.glob("*.parquet")}
    recorded = meta.get("tables", [])
    missing, extra = sorted(set(recorded) - found), sorted(found - set(recorded))
    if missing or extra:
        raise ValueError(
            f"{tables} lacks the {name} tables {missing} and holds {extra}, which the {name} "
            f"run did not write: rerun the {name} stage"
        )
    return meta, {table: read_parquet(tables / f"{table}.parquet") for table in recorded}


def read_stage_meta(folder: str, name: str) -> dict:
    """A stage's json alone, for a reader that needs few of its tables; a stage not run yet, a
    json that is not a JSON object (`read_json`), or one written under another `schema_version`
    than `STAGE_SCHEMA_VERSIONS` gives it, fails saying what to do."""
    if name not in STAGE_SCHEMA_VERSIONS:
        raise ValueError(
            f"{name!r} is no stage with artifacts; the stages are {list(STAGE_SCHEMA_VERSIONS)}"
        )
    path = local_path(folder) / f"{name}.json"
    if not path.is_file():
        raise FileNotFoundError(f"no {name} artifacts at {folder}: run the {name} stage first")
    fix = f"rerun the {name} stage (in a run folder: train the run again)"
    meta = read_json(path, fix)
    version, current = meta.get("schema_version"), STAGE_SCHEMA_VERSIONS[name]
    if version != current:
        raise ValueError(
            f"{path} has schema_version {version} (written by framework "
            f"{meta.get('framework_version')}); this version reads {current}: rerun the {name} "
            "stage, then the stages after it, or raise the use case's framework pin when it is "
            "newer"
        )
    return meta


def _settings(resolved: UseCaseConfig, paths: list[str]) -> dict[str, object]:
    """The resolved config's values at the dotted paths, as JSON-ready data."""
    raw = resolved.model_dump(mode="json")
    settings = {}
    for path in paths:
        try:
            settings[path] = get_at(raw, path)
        except (KeyError, TypeError) as err:
            raise KeyError(f"the resolved config has no setting at {path}") from err
    return settings


def settings_digest(resolved: UseCaseConfig, paths: list[str]) -> str:
    """A short sha256 of the canonical JSON of the values at the dotted `paths` (a stage's are in
    `SETTINGS_PATHS_BY_STAGE`)."""
    return _digest(_settings(resolved, paths))


def settings_meta(resolved: UseCaseConfig, paths: list[str]) -> dict:
    """The meta keys `check_upstream` reads: the digest of the values at `paths`, and the values,
    so a refusal can name the path that changed."""
    return {
        "settings_digest": settings_digest(resolved, paths),
        "settings": _settings(resolved, paths),
    }


def _sources(env: EnvironmentConfig, resolved: UseCaseConfig) -> dict[str, dict]:
    """Every logical source the config names (the feature sources, the target
    source, the model input) with its environment entry (format, path or table): where the data
    physically is, which the data-definition hash, on logical names, does not cover. The
    feature and target sources count also when a stage reads the model input only: the model
    input is built from them, so a moved one means it should be rebuilt."""
    targets = resolved.data.sources.targets
    names = [*feature_source_names(resolved), source_name(targets) if targets else None,
             resolved.data.model_input]  # fmt: skip
    return {
        name: find_source(env, name).model_dump(mode="json")
        for name in dict.fromkeys(names)
        if name is not None
    }


def stage_identity(resolved: UseCaseConfig, stage: str, env: EnvironmentConfig) -> dict:
    """The head of a stage's meta: the config's `entity` and `HOUSEKEEPING_KEYS`, the digest and
    values of the stage's settings (`SETTINGS_PATHS_BY_STAGE`), the ones the run used, and the
    digest and entries of its sources in `env` (`sources_digest`, `sources`)."""
    check_resolved(resolved, f"stage_identity for {stage}")
    sources = _sources(env, resolved)
    return {
        "entity": resolved.entity,
        **{key: resolved.housekeeping[key] for key in HOUSEKEEPING_KEYS},
        **settings_meta(resolved, SETTINGS_PATHS_BY_STAGE[stage]),
        "sources_digest": _digest(sources),
        "sources": sources,
    }


def _digest(values: dict) -> str:
    """A short sha256 of the canonical JSON of `values`."""
    return short(hashlib.sha256(canonical_json(values).encode("utf-8")).hexdigest())


def check_upstream(meta: dict, resolved: UseCaseConfig, env: EnvironmentConfig) -> None:
    """Refuse an upstream stage's artifacts that no longer fit the resolved config and `env`:
    written for another data definition, read from sources `env` now maps elsewhere (naming the
    first one that moved), or computed with other values at the stage's settings paths
    (`SETTINGS_PATHS_BY_STAGE`, naming the first one that changed)."""
    check_resolved(resolved, "check_upstream")
    required = ("stage", "data_definition_hash", "settings_digest", "sources_digest", "run_token")
    missing = [k for k in required if k not in meta]
    if missing:
        stage = meta.get("stage", "the upstream stage")
        raise ValueError(
            f"{stage}'s meta lacks {missing}: write_stage stamps `stage`, and the stage's meta "
            "carries stage_identity(...) and its run_token (an older framework's artifacts lack "
            f"some); rerun {stage}"
        )
    stage = meta["stage"]
    paths = SETTINGS_PATHS_BY_STAGE[stage]
    expected = resolved.housekeeping["data_definition_hash"]
    stored = meta["data_definition_hash"]
    if stored != expected:
        raise ValueError(
            f"the {stage} artifacts were written for data definition {short(str(stored))}, the "
            f"config's is {short(expected)}: rerun {stage}"
        )
    _check_sources(meta, _sources(env, resolved))
    if meta["settings_digest"] == settings_digest(resolved, paths):
        return
    current, recorded = _settings(resolved, paths), meta.get("settings", {})
    changed = next((p for p in paths if p not in recorded or recorded[p] != current[p]), None)
    if changed is None:
        raise ValueError(
            f"the {stage} settings digest differs from the resolved config's over {paths}, "
            f"though no recorded value does: rerun {stage}"
        )
    raise ValueError(
        f"{stage} ran with {changed} = {recorded.get(changed, '(not recorded)')!r}; the resolved "
        f"config has {current[changed]!r}: rerun {stage}"
    )


def _check_sources(meta: dict, current: dict[str, dict]) -> None:
    """Refuse a stage whose sources' entries differ from `current` (the environment's now)."""
    if meta["sources_digest"] == _digest(current):
        return
    stage, recorded = meta["stage"], meta.get("sources", {})
    moved = next((n for n in sorted({*current, *recorded}) if recorded.get(n) != current.get(n)),
                 None)  # fmt: skip
    where = (
        f"{moved} was {recorded.get(moved, '(not read)')}, the environment file has "
        f"{current.get(moved, '(not read)')}"
        if moved
        else "no recorded entry differs, but the digest does"
    )
    raise ValueError(
        f"the {stage} artifacts were read from other data ({where}): rerun {stage}, after "
        "target_factory when the config reads a model input built from the moved source"
    )


def read_upstream(
    env: EnvironmentConfig, resolved: UseCaseConfig, stage: str
) -> tuple[dict, dict[str, pd.DataFrame]]:
    """An upstream stage's json and tables from its folder of the data definition, refused by
    `read_stage` when missing and by `check_upstream` when stale or read from other sources."""
    meta, tables = read_stage(feature_dir(env, resolved, stage), stage)
    check_upstream(meta, resolved, env)
    return meta, tables


def list_data_definitions(env: EnvironmentConfig, cfg: UseCaseConfig) -> pd.DataFrame:
    """The use case's data-definition folders (`<use_case>/04_feature/<ddh>/`), one row each:
    `data_definition` (the folder's name), `in_use` (the one `cfg` defines, listed
    first, also before its first run), `entity` (EDA's record; `cfg.entity` for the one in use),
    `eda_run` and `feature_checks_run` (when each
    stage last wrote its folder, '' when it has not; read whatever the stage json's format
    version) and `path`; the others by their last EDA run, newest first."""
    in_use = local_path(feature_dir(env, cfg))
    parent = in_use.parent
    folders = {p for p in parent.iterdir() if p.is_dir()} if parent.is_dir() else set()
    rows = []
    for folder in sorted(folders | {in_use}):
        eda, checks = stage_json(folder, "eda"), stage_json(folder, "feature_checks")
        rows.append({"data_definition": folder.name, "in_use": folder == in_use,
                     "entity": eda.get("entity", cfg.entity if folder == in_use else ""),
                     "eda_run": eda.get("written_at", ""),
                     "feature_checks_run": checks.get("written_at", ""),
                     "path": str(folder)})  # fmt: skip
    table = pd.DataFrame(rows)
    return table.sort_values(["in_use", "eda_run"], ascending=False).reset_index(drop=True)


def stage_json(folder: Path, stage: str) -> dict:
    """`<stage>/<stage>.json` under a data definition's or a run's folder as stored, whatever its
    format version, or {} when the stage has not run."""
    path = folder / stage / f"{stage}.json"
    return json.loads(path.read_text()) if path.is_file() else {}


def remove_stage(folder: str) -> None:
    """Remove a stage folder (an EDA run removes a stale `feature_checks/`); a missing one is
    fine."""
    target = local_path(folder)
    if target.exists():
        shutil.rmtree(target)
