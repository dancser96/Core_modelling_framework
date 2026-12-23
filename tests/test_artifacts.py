"""The stage artifact folder: written whole or not at all, read back as written, opened by the
stage's identity and refused when its data definition or settings no longer fit the resolved
config (D-136, D-137)."""

import json
import os
from collections.abc import Callable
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from core_modelling import __version__
from core_modelling.artifacts import (
    HOUSEKEEPING_KEYS,
    SETTINGS_PATHS_BY_STAGE,
    STAGE_SCHEMA_VERSIONS,
    StageResult,
    _sibling,
    check_upstream,
    list_data_definitions,
    new_run_token,
    read_stage,
    read_upstream,
    remove_stage,
    settings_digest,
    settings_meta,
    stage_identity,
    write_stage,
)
from core_modelling.config.audit_log import read_resolved_config
from core_modelling.config.identities import (
    HASH_VERSION,
    config_hash,
    data_definition_hash,
    resolved_input_hash,
)
from core_modelling.config.replay import dump_resolved
from core_modelling.config.schema import UseCaseConfig
from core_modelling.environment import EnvironmentConfig, Roots, Source, feature_dir
from core_modelling.sources import feature_source_names


def _result(config: UseCaseConfig, run: int = 1) -> StageResult:
    """A small stage result: two tables (one with list and nullable-int columns), a meta with
    dates, numpy datetimes and numpy values, one log line."""
    ranking = pd.DataFrame(
        {
            "feature": ["a", "b", "c"],
            "flags": [["leakage.too_strong", "quality.high_missing"], [], None],
            "rank": pd.array([1, None, 3], dtype="Int64"),
            "concordance": [0.71, np.nan, 0.55],
        }
    )
    cells = pd.DataFrame({"feature": ["a", "a"], "period": [date(2025, 1, 31)] * 2, "n": [3, 4]})
    meta = {
        "run": run,
        "snapshot": date(2025, 1, 31),
        "latest": np.datetime64("2025-01-31T00:00:00", "ns"),  # as `series.values.max()` gives
        "periods": np.array(["2024-12-31", "NaT"], dtype="datetime64[ns]"),
        "rows": np.int64(7),
        "ok": np.bool_(True),
    }
    return StageResult(
        tables={"ranking": ranking, "cells": cells},
        ledger=pd.DataFrame(),
        log=[{"step": "counts", "rows": np.int64(7)}],
        meta=meta,
        paths={},
        views={},
        frame=None,
        config=config,
    )


def _fail_second_parquet(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make the second `to_parquet` call of the test raise, as a full disk would."""
    original, calls = pd.DataFrame.to_parquet, []

    def to_parquet(frame: pd.DataFrame, *args: object, **kwargs: object) -> object:
        """The real write, except the second call fails."""
        calls.append(1)
        if len(calls) == 2:
            raise OSError("planted: disk full")
        return original(frame, *args, **kwargs)

    monkeypatch.setattr(pd.DataFrame, "to_parquet", to_parquet)


def test_a_stage_reads_back_as_written(cc_config: UseCaseConfig, tmp_path: Path) -> None:
    """Tables (list and nullable-int columns included), the stamped meta, the log and the
    resolved config survive the round trip; numpy datetimes are written as ISO strings."""
    result = _result(cc_config)
    paths = write_stage(result, str(tmp_path / "eda"), "eda")
    meta, tables = read_stage(str(tmp_path / "eda"), "eda")

    assert set(paths) == {
        "folder", "tables/ranking.parquet", "tables/cells.parquet", "eda.json", "log.json",
        "resolved_config.yml",
    }  # fmt: skip
    assert all(Path(path).exists() for path in paths.values())
    pd.testing.assert_frame_equal(tables["ranking"], result.tables["ranking"])
    pd.testing.assert_frame_equal(tables["cells"], result.tables["cells"])
    assert tables["ranking"]["flags"][0] == ["leakage.too_strong", "quality.high_missing"]
    assert meta["schema_version"] == STAGE_SCHEMA_VERSIONS["eda"] and meta["stage"] == "eda"
    assert meta["tables"] == ["ranking", "cells"]
    assert meta["framework_version"] == __version__ and meta["written_at"]
    assert (meta["snapshot"], meta["rows"], meta["ok"]) == ("2025-01-31", 7, True)
    assert meta["latest"] == "2025-01-31T00:00:00"
    assert meta["periods"] == ["2024-12-31T00:00:00", None]
    assert read_resolved_config(paths["resolved_config.yml"]) == cc_config
    assert Path(paths["log.json"]).read_text().count('"rows": 7') == 1


def test_the_resolved_config_is_written_as_before(cc_config: UseCaseConfig, tmp_path: Path) -> None:
    """`dump_resolved` is the one YAML form, byte for byte the dump every writer wrote before."""
    before = yaml.safe_dump(cc_config.model_dump(mode="json"), sort_keys=False, allow_unicode=True)
    assert dump_resolved(cc_config) == before
    paths = write_stage(_result(cc_config), str(tmp_path / "eda"), "eda")
    assert Path(paths["resolved_config.yml"]).read_text() == before


def test_a_nan_in_the_meta_fails_loud(cc_config: UseCaseConfig, tmp_path: Path) -> None:
    """A NaN would be written as a bare `NaN`, which strict JSON readers reject; nothing is left."""
    result = _result(cc_config)
    result.meta["concordance"] = np.float64("nan")
    with pytest.raises(ValueError, match="write None for a missing value"):
        write_stage(result, str(tmp_path / "eda"), "eda")
    assert list(tmp_path.iterdir()) == []


def test_a_failed_first_write_leaves_no_folder(
    cc_config: UseCaseConfig, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A write failing on its second table leaves neither the stage folder nor a temporary one."""
    _fail_second_parquet(monkeypatch)
    with pytest.raises(OSError, match="planted"):
        write_stage(_result(cc_config), str(tmp_path / "eda"), "eda")
    assert list(tmp_path.iterdir()) == []


def test_a_failed_rewrite_keeps_the_previous_stage(
    cc_config: UseCaseConfig, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A rerun failing mid-write leaves the previous run's folder whole and nothing beside it."""
    folder = str(tmp_path / "eda")
    write_stage(_result(cc_config, run=1), folder, "eda")
    _fail_second_parquet(monkeypatch)
    with pytest.raises(OSError, match="planted"):
        write_stage(_result(cc_config, run=2), folder, "eda")
    meta, tables = read_stage(folder, "eda")
    assert meta["run"] == 1 and set(tables) == {"ranking", "cells"}
    assert [path.name for path in tmp_path.iterdir()] == ["eda"]


def test_a_failed_swap_restores_the_previous_stage(
    cc_config: UseCaseConfig, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """When moving the new folder in fails after the old one was moved aside, the old one is
    moved back and the new one removed."""
    folder = str(tmp_path / "eda")
    write_stage(_result(cc_config, run=1), folder, "eda")
    original = Path.rename

    def rename(self: Path, target: Path) -> Path:
        """The real rename, except moving the written folder in fails."""
        if ".tmp-" in self.name:
            raise OSError("planted: rename failed")
        return original(self, target)

    monkeypatch.setattr(Path, "rename", rename)
    with pytest.raises(OSError, match="planted"):
        write_stage(_result(cc_config, run=2), folder, "eda")
    assert read_stage(folder, "eda")[0]["run"] == 1
    assert [path.name for path in tmp_path.iterdir()] == ["eda"]


@pytest.mark.skipif(os.geteuid() == 0, reason="root removes a read-only folder all the same")
def test_an_aside_folder_that_cannot_be_removed_is_a_note(
    cc_config: UseCaseConfig, tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """Once the new folder is in, the stage is committed: when the folder it replaced cannot be
    removed (here a read-only subfolder inside it), the write prints a note and returns, and the
    next write names the leftover."""
    folder = str(tmp_path / "eda")
    write_stage(_result(cc_config, run=1), folder, "eda")
    locked = tmp_path / "eda" / "locked"
    locked.mkdir()
    (locked / "file").write_text("x")
    locked.chmod(0o500)
    try:
        write_stage(_result(cc_config, run=2), folder, "eda")
        assert read_stage(folder, "eda")[0]["run"] == 2
        assert "is written and committed; the folder it replaced" in capsys.readouterr().out
        (aside,) = tmp_path.glob("eda.old-*")
        with pytest.raises(ValueError, match="did not finish"):
            write_stage(_result(cc_config, run=3), folder, "eda")
    finally:
        for path in tmp_path.glob("eda.old-*/locked"):
            path.chmod(0o700)


def test_a_left_over_temporary_folder_is_refused(cc_config: UseCaseConfig, tmp_path: Path) -> None:
    """A `.tmp-*` or `.old-*` sibling from a crashed write is named, never reused or removed; an
    `.old-*` one without the folder is the last committed folder, to be renamed back."""
    (tmp_path / "eda.old-123").mkdir()
    with pytest.raises(ValueError, match=r"eda\.old-123.*is the last committed eda; rename it"):
        write_stage(_result(cc_config), str(tmp_path / "eda"), "eda")
    assert [path.name for path in tmp_path.iterdir()] == ["eda.old-123"]
    (tmp_path / "eda").mkdir()
    with pytest.raises(ValueError, match=r"eda\.old-123.*did not finish"):
        write_stage(_result(cc_config), str(tmp_path / "eda"), "eda")


def test_a_temporary_sibling_carries_a_random_token(
    cc_config: UseCaseConfig, tmp_path: Path
) -> None:
    """Two temporary siblings of one folder in one process get different names, so another
    session or host with the same process id cannot collide; a left-over one is still named."""
    target = tmp_path / "eda"
    first, second = _sibling(target, "tmp"), _sibling(target, "tmp")
    assert first != second and first.name.startswith("eda.tmp-")
    first.mkdir()
    with pytest.raises(ValueError, match=rf"{first.name}.*did not finish"):
        write_stage(_result(cc_config), str(target), "eda")


def test_a_rerun_rewrites_the_folder_whole(cc_config: UseCaseConfig, tmp_path: Path) -> None:
    """A rerun's folder holds only its own files: a table the earlier run wrote is gone."""
    folder = str(tmp_path / "eda")
    write_stage(_result(cc_config, run=1), folder, "eda")
    rerun = _result(cc_config, run=2)
    del rerun.tables["cells"]
    write_stage(rerun, folder, "eda")
    meta, tables = read_stage(folder, "eda")
    assert meta["run"] == 2 and set(tables) == {"ranking"}
    assert [path.name for path in tmp_path.iterdir()] == ["eda"]


def test_a_text_file_is_committed_with_the_stage(cc_config: UseCaseConfig, tmp_path: Path) -> None:
    """A text file handed to `write_stage` (the report) is in the folder after the commit and in
    the returned paths; a name the stage writes itself or a subfolder fails, leaving nothing."""
    folder = str(tmp_path / "eda")
    paths = write_stage(_result(cc_config), folder, "eda", texts={"report.html": "<p>é</p>"})
    assert Path(paths["report.html"]).read_text(encoding="utf-8") == "<p>é</p>"
    for clash in ("log.json", "sub/report.html"):
        with pytest.raises(ValueError, match="plain file name"):
            write_stage(_result(cc_config), str(tmp_path / "other"), "eda", texts={clash: "x"})
    assert [path.name for path in tmp_path.iterdir()] == ["eda"]


def test_a_folder_written_beforehand_is_moved_in_with_the_stage(
    cc_config: UseCaseConfig, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A folder handed to `write_stage` (Evaluation's scores, which Spark writes beside the stage
    as `<folder>.scores-<token>`) is inside the stage folder after the commit and in the returned
    paths, the stamp's tables unchanged; a write failing before the swap leaves no stage folder
    and the handed-in folder where it was, which a later write names as left over."""
    folder, staged = tmp_path / "evaluation", tmp_path / "evaluation.scores-1"
    staged.mkdir()
    (staged / "part-0.parquet").write_bytes(b"rows")
    scores = {"scores": str(staged)}
    paths = write_stage(_result(cc_config), str(folder), "evaluation", folders=scores)
    assert Path(paths["scores"], "part-0.parquet").read_bytes() == b"rows"
    assert [path.name for path in tmp_path.iterdir()] == ["evaluation"]
    assert read_stage(str(folder), "evaluation")[0]["tables"] == ["ranking", "cells"]
    other, staged = tmp_path / "other", tmp_path / "other.scores-2"
    staged.mkdir()
    _fail_second_parquet(monkeypatch)
    with pytest.raises(OSError, match="planted"):
        write_stage(_result(cc_config), str(other), "evaluation", folders={"scores": str(staged)})
    assert sorted(path.name for path in tmp_path.iterdir()) == ["evaluation", "other.scores-2"]
    (tmp_path / "other.scores-3").mkdir()
    again = {"scores": str(tmp_path / "other.scores-3")}
    with pytest.raises(ValueError, match=r"other\.scores-2'\] are left from an earlier write"):
        write_stage(_result(cc_config), str(other), "evaluation", folders=again)
    with pytest.raises(ValueError, match=r"must be a written folder named other\.scores-<token>"):
        write_stage(_result(cc_config), str(other), "evaluation", folders={"scores": str(folder)})


def test_the_meta_may_not_set_the_stamp(cc_config: UseCaseConfig, tmp_path: Path) -> None:
    """`schema_version` and the other stamped keys come from `write_stage` only."""
    result = _result(cc_config)
    result.meta["schema_version"] = 2
    with pytest.raises(ValueError, match="schema_version"):
        write_stage(result, str(tmp_path / "eda"), "eda")
    assert list(tmp_path.iterdir()) == []


def test_read_stage_refuses_a_missing_stage_and_another_version(
    cc_config: UseCaseConfig, tmp_path: Path
) -> None:
    """A stage not run yet names the stage to run; another `schema_version` is refused, such as an
    EDA json stored before its digest narrowed to the decision fields it reads (version 3), naming
    the stages to rerun."""
    folder = str(tmp_path / "eda")
    with pytest.raises(FileNotFoundError, match="run the eda stage first"):
        read_stage(folder, "eda")
    with pytest.raises(
        ValueError, match=r"'edaa' is no stage with artifacts; the stages are \['eda'"
    ):
        read_stage(folder, "edaa")
    write_stage(_result(cc_config), folder, "eda")
    path = tmp_path / "eda" / "eda.json"
    current, other = f'"schema_version": {STAGE_SCHEMA_VERSIONS["eda"]}', '"schema_version": 3'
    path.write_text(path.read_text().replace(current, other))
    reads = (
        f"schema_version 3 .* reads {STAGE_SCHEMA_VERSIONS['eda']}: "
        "rerun the eda stage, then the stages after it"
    )
    with pytest.raises(ValueError, match=reads):
        read_stage(folder, "eda")


def test_read_stage_refuses_a_missing_or_extra_table(
    cc_config: UseCaseConfig, tmp_path: Path
) -> None:
    """A table the run wrote that is gone, or one it did not write, is named with the stage to
    rerun."""
    folder = str(tmp_path / "eda")
    paths = write_stage(_result(cc_config), folder, "eda")
    Path(paths["tables/cells.parquet"]).unlink()
    with pytest.raises(ValueError, match=r"lacks the eda tables \['cells'\].*rerun the eda"):
        read_stage(folder, "eda")
    pd.DataFrame({"x": [1]}).to_parquet(tmp_path / "eda" / "tables" / "cells.parquet")
    pd.DataFrame({"x": [1]}).to_parquet(tmp_path / "eda" / "tables" / "stray.parquet")
    with pytest.raises(ValueError, match=r"holds \['stray'\]"):
        read_stage(folder, "eda")


def test_a_uri_is_refused_for_a_stage_folder(cc_config: UseCaseConfig) -> None:
    """A stage's folder is on the workspace's disk (T2, D-144)."""
    with pytest.raises(ValueError, match="takes a path, not a URI"):
        write_stage(_result(cc_config), "hdfs://namenode/root/eda", "eda")


def _resolved(variant: Callable[..., UseCaseConfig], **sections: object) -> UseCaseConfig:
    """A config variant carrying the housekeeping `resolve_config` would give it."""
    resolved = variant(**sections)
    resolved.housekeeping = {
        **resolved.housekeeping,
        "config_hash": config_hash(resolved),
        "data_definition_hash": data_definition_hash(resolved),
        "resolved_input_hash": resolved_input_hash(resolved),
        "hash_version": HASH_VERSION,
        "replayed_to": 0,
    }
    return resolved


def _env(cfg: UseCaseConfig, root: str = "/data") -> EnvironmentConfig:
    """An environment mapping every source `cfg` reads to a parquet folder under
    `root`, plus one source it does not read."""
    names = [*feature_source_names(cfg), cfg.data.sources.targets,
             cfg.data.model_input, "unread_source"]  # fmt: skip
    sources = {n: Source(format="parquet", path=f"{root}/{n}") for n in names if n is not None}
    return EnvironmentConfig(
        schema_version=1, entity=cfg.entity, roots=Roots(data=root), sources=sources
    )


def _eda_meta(resolved: UseCaseConfig) -> dict:
    """The meta EDA would store for the resolved config, as read back from its json."""
    identity = stage_identity(resolved, "eda", _env(resolved))
    stamp = {"stage": "eda", "framework_version": __version__}
    meta = {**stamp, **identity, "run_token": new_run_token()}
    return json.loads(json.dumps(meta))


def test_stage_identity_opens_the_meta_with_the_hashes_and_the_settings(
    variant: Callable[..., UseCaseConfig],
) -> None:
    """The housekeeping keys, the digest and values of the stage's settings, then the digest and
    entries of the sources the config reads (not the environment's others); a loaded config is
    refused; run tokens are short and fresh."""
    resolved = _resolved(variant)
    identity = stage_identity(resolved, "feature_checks", _env(resolved))
    assert list(identity) == ["entity", *HOUSEKEEPING_KEYS, "settings_digest", "settings",
                              "sources_digest", "sources"]  # fmt: skip
    assert list(identity["settings"]) == SETTINGS_PATHS_BY_STAGE["feature_checks"]
    assert SETTINGS_PATHS_BY_STAGE["feature_checks"][:-1] == SETTINGS_PATHS_BY_STAGE["eda"]
    read = [*feature_source_names(resolved), "retail_holdings", "retail_acquisition_input"]
    assert list(identity["sources"]) == read
    assert identity["sources"]["retail_mart"] == {
        "format": "parquet", "path": "/data/retail_mart", "table": None,
    }  # fmt: skip
    with pytest.raises(ValueError, match="stage_identity for eda needs the resolved config"):
        stage_identity(variant(), "eda", _env(resolved))
    tokens = {new_run_token() for _ in range(3)}
    assert len(tokens) == 3 and all(len(token) == 12 for token in tokens)


def test_check_upstream_names_the_changed_path(variant: Callable[..., UseCaseConfig]) -> None:
    """Unchanged settings pass; a changed kind, strata setting or validation period (it decides
    the compared periods, outside the data-definition hash) is refused naming its path."""
    meta = _eda_meta(_resolved(variant))
    check_upstream(meta, _resolved(variant), _env(_resolved(variant)))
    moved = _resolved(variant, time={"validation_period": None})
    with pytest.raises(ValueError, match=r"time\.validation_period"):
        check_upstream(meta, moved, _env(moved))
    kinds = _resolved(variant, features={"kinds": {"income": "categorical"}})
    with pytest.raises(ValueError, match=r"features\.kinds = \{\}.*'income': 'categorical'"):
        check_upstream(meta, kinds, _env(kinds))
    strata = _resolved(variant, strata={"max_levels": 5})
    with pytest.raises(ValueError, match="eda ran with strata = .*rerun eda"):
        check_upstream(meta, strata, _env(strata))


def test_check_upstream_notes_another_framework_version(
    variant: Callable[..., UseCaseConfig], capsys: pytest.CaptureFixture
) -> None:
    """Artifacts of another version that still fit pass with one printed line naming both
    versions; the running version's print nothing."""
    resolved = _resolved(variant)
    meta = _eda_meta(resolved)
    check_upstream(meta, resolved, _env(resolved))
    assert capsys.readouterr().out == ""
    check_upstream({**meta, "framework_version": "0.0.1"}, resolved, _env(resolved))
    out = capsys.readouterr().out
    assert f"eda artifacts were written by core_modelling 0.0.1, this is {__version__}" in out


def test_a_changed_decision_or_slice_makes_eda_stale(variant: Callable[..., UseCaseConfig]) -> None:
    """EDA's decision-slices view reads `decision.type`, `decision.n` and `evaluation.slices`,
    so a change to any refuses EDA's artifacts, naming the path; a new baseline does not."""
    meta = _eda_meta(_resolved(variant))
    decision = _resolved(variant, decision={"type": "top_n", "n": 500})
    with pytest.raises(ValueError, match=r"eda ran with decision\.type = .*rerun eda"):
        check_upstream(meta, decision, _env(decision))
    baseline = _resolved(variant, decision={"baselines": [{"previous_model": "old_score"}]})
    check_upstream(meta, baseline, _env(baseline))
    slices = _resolved(variant, evaluation={"slices": {"top_n": [500]}})
    with pytest.raises(ValueError, match=r"eda ran with evaluation\.slices = .*rerun eda"):
        check_upstream(meta, slices, _env(slices))


def test_read_upstream_reads_and_checks_the_stage_folder(
    variant: Callable[..., UseCaseConfig], tmp_path: Path
) -> None:
    """The stage's json and tables come back from its folder of the data definition; a missing
    stage asks for it and a stale one is refused."""
    resolved = _resolved(variant)
    env = _env(resolved, str(tmp_path))
    with pytest.raises(FileNotFoundError, match="run the eda stage first"):
        read_upstream(env, resolved, "eda")
    result = _result(resolved)
    result.meta = {**stage_identity(resolved, "eda", env), "run_token": new_run_token()}
    write_stage(result, feature_dir(env, resolved, "eda"), "eda")
    meta, tables = read_upstream(env, resolved, "eda")
    assert meta["settings_digest"] == result.meta["settings_digest"] and set(tables) == {
        "ranking", "cells",
    }  # fmt: skip
    slices = _resolved(variant, evaluation={"slices": {"top_pct": [0.05]}})
    with pytest.raises(ValueError, match=r"evaluation\.slices"):
        read_upstream(env, slices, "eda")


def test_check_upstream_refuses_artifacts_read_from_moved_sources(
    variant: Callable[..., UseCaseConfig],
) -> None:
    """A source the environment file maps elsewhere (same logical name, so the same data
    definition) refuses the stage, naming the source and both entries; a source the
    config does not read changes nothing."""
    resolved = _resolved(variant)
    meta, env = _eda_meta(resolved), _env(resolved)
    unread = env.model_copy(deep=True)
    unread.sources["unread_source"] = Source(format="table", table="db.other")
    check_upstream(meta, resolved, unread)
    moved = env.model_copy(deep=True)
    moved.sources["retail_mart"] = Source(format="parquet", path="/elsewhere/mart")
    with pytest.raises(ValueError, match=r"retail_mart was .*/data/retail_mart.*/elsewhere/mart"):
        check_upstream(meta, resolved, moved)


def test_check_upstream_refuses_another_data_definition(
    variant: Callable[..., UseCaseConfig],
) -> None:
    """Artifacts written for another data definition are refused, and so is a config that is not
    resolved (no hash to compare)."""
    resolved = _resolved(variant)
    meta = {**_eda_meta(resolved), "data_definition_hash": "0" * 64}
    with pytest.raises(ValueError, match="data definition 000000000000"):
        check_upstream(meta, resolved, _env(resolved))
    with pytest.raises(ValueError, match="check_upstream needs the resolved config, not a loaded"):
        check_upstream(meta, variant(), _env(variant()))


def test_check_upstream_refuses_an_incomplete_meta_and_an_unknown_path(
    variant: Callable[..., UseCaseConfig],
) -> None:
    """A meta without the keys it compares is refused naming them; a dotted path the config does
    not have is named in full."""
    resolved = _resolved(variant)
    meta = _eda_meta(resolved)
    del meta["stage"], meta["settings_digest"], meta["run_token"]
    with pytest.raises(ValueError, match=r"lacks \['stage', 'settings_digest', 'run_token'\]"):
        check_upstream(meta, resolved, _env(resolved))
    with pytest.raises(KeyError, match=r"no setting at eda\.binz"):
        settings_meta(resolved, ["eda.binz"])


def test_list_data_definitions_puts_the_one_in_use_first(
    variant: Callable[..., UseCaseConfig], tmp_path: Path
) -> None:
    """The config's folder comes first, also before its first run; another data definition's
    follows with the times its stage jsons stored."""
    cfg = variant()
    env = _env(cfg, str(tmp_path))
    other = Path(feature_dir(env, cfg)).parent / "0123456789ab" / "eda"
    other.mkdir(parents=True)
    ran = "2026-11-01T00:00:00+00:00"
    (other / "eda.json").write_text(json.dumps({"entity": cfg.entity, "written_at": ran}))
    table = list_data_definitions(env, cfg)
    assert table["in_use"].tolist() == [True, False] and table.at[0, "eda_run"] == ""
    assert table.at[0, "entity"] == cfg.entity
    columns = ["data_definition", "entity", "eda_run", "feature_checks_run"]
    assert table.loc[1, columns].tolist() == ["0123456789ab", cfg.entity, ran, ""]


def test_a_damaged_stage_json_is_named_and_stops_no_listing(
    variant: Callable[..., UseCaseConfig], tmp_path: Path
) -> None:
    """A truncated `eda.json` gives its row the reason; the other data definitions are listed."""
    cfg = variant()
    env = _env(cfg, str(tmp_path))
    ran = "2026-11-01T00:00:00+00:00"
    for name, text in (("aaaaaaaaaaaa", '{"ent'), ("bbbbbbbbbbbb", f'{{"written_at": "{ran}"}}')):
        folder = Path(feature_dir(env, cfg)).parent / name / "eda"
        folder.mkdir(parents=True)
        (folder / "eda.json").write_text(text)
    runs = list_data_definitions(env, cfg).set_index("data_definition")["eda_run"]
    assert "aaaaaaaaaaaa/eda/eda.json is not valid JSON" in runs["aaaaaaaaaaaa"]
    assert runs["bbbbbbbbbbbb"] == ran


def test_remove_stage_removes_the_folder(cc_config: UseCaseConfig, tmp_path: Path) -> None:
    """A stage folder goes; a missing one is fine."""
    folder = str(tmp_path / "feature_checks")
    write_stage(_result(cc_config), folder, "feature_checks")
    remove_stage(folder)
    remove_stage(folder)
    assert list(tmp_path.iterdir()) == []


def test_training_and_evaluation_digests_cover_what_each_reads(
    variant: Callable[..., UseCaseConfig],
) -> None:
    """Training's digest moves with a training setting, a feature decision, the client split and
    `eda.bins` (its train statistics bin on it), never with an evaluation setting or a baseline,
    so those never orphan a trained run (D-139); Evaluation's moves with both and with the split."""
    base = _resolved(variant)
    changes = {
        "skip_views": dict(evaluation={"skip_views": ["reliability"]}),
        "baseline": dict(decision={"baselines": ["population_base_rate"]}),
        "budget": dict(training={"max_iter": 7}),
        "held": dict(features={"held": ["age"]}),
        "split": dict(data={"split": {"seed": 7}}),
        "bins": dict(eda={"bins": 50}),
    }
    moved = {stage: set() for stage in ("training", "evaluation")}
    for name, sections in changes.items():
        changed = _resolved(variant, **sections)
        for stage, paths in SETTINGS_PATHS_BY_STAGE.items():
            if stage in moved and settings_digest(changed, paths) != settings_digest(base, paths):
                moved[stage].add(name)
    assert moved == {
        "training": {"budget", "held", "split", "bins"},
        "evaluation": {"skip_views", "baseline", "split"},
    }
