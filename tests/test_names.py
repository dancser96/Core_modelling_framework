"""The name check: every field that names columns refuses an unknown name with the closest known
ones; `known_columns` gives the ledger's candidates once EDA has run, else None, and EDA's entry
never reads the ledger. The tests at the end save a model input and need Spark."""

import json
from collections.abc import Callable
from pathlib import Path

import pytest
import yaml
from pyspark.sql import SparkSession

from core_modelling.config import UseCaseConfig, load_config
from core_modelling.config.identities import data_definition_hash
from core_modelling.config.names import (
    check_known_names,
    check_names,
    known_columns,
    named_columns,
)
from core_modelling.dataset.model_input import save_model_input
from core_modelling.eda.run import run_eda
from core_modelling.environment import EnvironmentConfig, Roots, Source, feature_dir
from core_modelling.ledger import create_ledger, save_ledger
from core_modelling.training.run import run_training

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "tests/conf/cc_acquisition.yml"
# Candidate → supported; `paper_form` is a candidate EDA cannot read.
KNOWN = {"branch_code": True, "segment": True, "onboarding_channel": True, "age": True,
         "paper_form": False}  # fmt: skip
# Each name-carrying field, as the raw edit that puts the misspelt `brnch_code` in it.
WRONG_NAME_BY_FIELD = {
    "features.kinds": {"features": {"kinds": {"brnch_code": "categorical"}}},
    "features.order": {"features": {"order": {"brnch_code": ["a", "b"]}}},
    "strata.variables": {"strata": {"variables": ["segment", "brnch_code"]}},
    "eda.key_features.include": {"eda": {"key_features": {"include": ["brnch_code"]}}},
    "training.monotone": {"training": {"monotone": {"brnch_code": "increasing"}}},
    "training.selection.protect": {"training": {"selection": {"protect": ["brnch_code"]}}},
    "decision.baselines": {"decision": {"baselines": [{"previous_model": "brnch_code"}]}},
}


def _merge(raw: dict, edit: dict) -> None:
    """Merge a nested edit into a raw config in place."""
    for key, value in edit.items():
        if isinstance(value, dict) and isinstance(raw.get(key), dict):
            _merge(raw[key], value)
        else:
            raw[key] = value


def _config(tmp_path: Path, edit: dict) -> UseCaseConfig:
    """The example config without a model input (so nothing starts Spark), with an edit."""
    raw = yaml.safe_load(EXAMPLE.read_text())
    raw["data"]["model_input"] = None
    _merge(raw, edit)
    path = tmp_path / "config.yml"
    path.write_text(yaml.safe_dump(raw))
    return load_config(path)


def _env(tmp_path: Path) -> EnvironmentConfig:
    """An environment whose data root is the test folder."""
    return EnvironmentConfig(schema_version=1, entity="entity_a", roots=Roots(data=str(tmp_path)))


def _write_eda(cfg: UseCaseConfig, env: EnvironmentConfig) -> None:
    """The ledger and `eda.json` an earlier EDA run wrote: `branch_code`, `age`, the
    unsupported `paper_form` and the lineage column `cc_flag`."""
    candidates = ["branch_code", "age", "paper_form", "cc_flag"]
    kinds = {"branch_code": "categorical", "age": "numeric", "cc_flag": "numeric"}
    sources = dict.fromkeys(["branch_code", "age", "paper_form"], "retail_mart")
    ledger = create_ledger(candidates, kinds, ["cc_flag"], ["paper_form"], sources)
    meta = {"data_definition_hash": data_definition_hash(cfg), "runs": {}}
    save_ledger(ledger, feature_dir(env, cfg), meta)
    eda = Path(feature_dir(env, cfg, "eda"))
    eda.mkdir(parents=True)
    (eda / "eda.json").write_text(json.dumps({}))


@pytest.mark.parametrize("field", list(WRONG_NAME_BY_FIELD))
def test_an_unknown_name_is_refused_with_its_closest_known_name(tmp_path: Path, field: str) -> None:
    """A misspelt name in any field fails naming the field, the name, the close match and the
    revert that undoes an entry."""
    cfg = _config(tmp_path, WRONG_NAME_BY_FIELD[field])
    assert "brnch_code" in named_columns(cfg)[field]
    match = rf"{field}( \(supported candidates only\))?: 'brnch_code' \(closest: 'branch_code'\)"
    with pytest.raises(ValueError, match=rf"{match}(.|\n)*revert_to"):
        check_names(cfg, KNOWN)


def test_a_baseline_the_candidate_patterns_leave_out_is_known(tmp_path: Path) -> None:
    """A baseline column is never a feature, so excluding it from the candidates (or including
    only others) is no unknown name; a misspelt one the patterns still match stays refused."""
    decision = {"baselines": [{"previous_model": "old_score"}]}
    for patterns in ({"include": ["*"], "exclude": ["old_*"]}, {"include": ["b*", "s*"]}):
        cfg = _config(tmp_path, {"decision": decision, "features": {"candidates": patterns}})
        check_names(cfg, KNOWN)
    with pytest.raises(ValueError, match="decision.baselines: 'old_score'"):
        check_names(_config(tmp_path, {"decision": decision}), KNOWN)


def test_known_names_pass(tmp_path: Path) -> None:
    """The example's own names (its strata) are candidates, so nothing is refused."""
    check_names(_config(tmp_path, {}), KNOWN)


def test_strata_and_key_features_need_a_supported_candidate(tmp_path: Path) -> None:
    """An unsupported candidate may be given a kind but is no stratum: EDA cannot read it."""
    check_names(_config(tmp_path, {"features": {"kinds": {"paper_form": "categorical"}}}), KNOWN)
    unsupported = _config(tmp_path, {"strata": {"variables": ["paper_form"]}})
    with pytest.raises(ValueError, match=r"strata.variables \(supported candidates only\)"):
        check_names(unsupported, KNOWN)


def test_known_columns_are_none_before_eda_then_the_ledgers_candidates(tmp_path: Path) -> None:
    """Without a model input and before EDA there is nothing to check against; once EDA has
    written the ledger, its candidates are the list with their support, the lineage left out;
    EDA's own read skips the ledger."""
    cfg, env = _config(tmp_path, {}), _env(tmp_path)
    assert known_columns(cfg, env) is None
    _write_eda(cfg, env)
    assert known_columns(cfg, env) == {"branch_code": True, "age": True, "paper_form": False}
    assert known_columns(cfg, env, use_ledger=False) is None


def test_edas_entry_takes_a_column_the_last_ledger_lacks(tmp_path: Path) -> None:
    """A column the sources gained after the last EDA run passes EDA's entry check, which is
    what renews the ledger; the later stages' check still refuses it, naming the rerun."""
    cfg, env = _config(tmp_path, {"features": {"kinds": {"new_column": "numeric"}}}), _env(tmp_path)
    _write_eda(cfg, env)
    check_known_names(cfg, env, use_ledger=False)
    with pytest.raises(ValueError, match=r"'new_column'(.|\n)*once EDA is rerun"):
        check_known_names(cfg, env)


@pytest.fixture(scope="module")
def saved_env(
    spark: SparkSession,
    unit_env: EnvironmentConfig,
    cc_config: UseCaseConfig,
    tmp_path_factory: pytest.TempPathFactory,
) -> EnvironmentConfig:
    """The unit environment with the example's model input saved: its sidecar holds the
    candidates."""
    path = str(tmp_path_factory.mktemp("names_input") / "model_input")
    source = Source(format="parquet", path=path)
    env = unit_env.model_copy(
        update={"sources": {**unit_env.sources, cc_config.data.model_input: source}}
    )
    save_model_input(cc_config, env, spark)
    return env


def test_eda_refuses_a_misspelt_stratum_against_the_saved_model_input(
    spark: SparkSession, saved_env: EnvironmentConfig, variant: Callable[..., UseCaseConfig]
) -> None:
    """With a saved model input, EDA's entry still checks its names, before any frame is
    built."""
    cfg = variant(strata={"variables": ["segment", "segmnt"]})
    with pytest.raises(ValueError, match=r"strata.variables .*'segmnt' \(closest: 'segment'"):
        run_eda(cfg, saved_env, spark)


def test_training_refuses_a_misspelt_monotone_name_at_entry(
    spark: SparkSession, saved_env: EnvironmentConfig, variant: Callable[..., UseCaseConfig]
) -> None:
    """Training refuses a misspelt `training.monotone` name right after resolving the config,
    before its gate and any Spark job: no EDA has run in this environment."""
    cfg = variant(training={"monotone": {"incme": "increasing"}})
    with pytest.raises(ValueError, match=r"training.monotone: 'incme' \(closest: 'income'"):
        run_training(cfg, saved_env, spark)
