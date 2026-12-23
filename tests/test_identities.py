"""The identities (D-088): each hash moves with exactly the parts it covers and nothing else."""

import re
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest
import yaml

from core_modelling.artifacts import SETTINGS_PATHS_BY_STAGE, settings_digest
from core_modelling.config import UseCaseConfig, load_config
from core_modelling.config.identities import (
    HASH_VERSION,
    config_hash,
    data_definition_hash,
    feature_signature,
    recipe_hash,
    resolved_input_hash,
    short,
    signed_features,
    target_spec_hash,
)
from core_modelling.config.replay import dump_resolved, set_at
from core_modelling.model.bundle import full_recipe
from core_modelling.training.records.run_bundle import _bundle_content

EXAMPLE = Path(__file__).resolve().parents[1] / "tests/conf/cc_acquisition.yml"
# The example's digests under HASH_VERSION 1 (re-pinned 2026-12-22 when an eligibility step's
# reason left the data definition);
# test_golden_hashes_of_the_example says what a change means.
GOLDEN = {
    "data_definition": "c8f63c58b97aea75767d6266ae4810d1bcb4a79ee80107e825fbcdf122dff9a9",
    "target_spec": "ed51852ef4acb007730d569c91cbdc6780f65c21d47f8c098357275ee3594e68",
}
# The example's data-definition digest on its mart alone (`features: [retail_mart]`).
PLAIN_DATA_DEFINITION = "20ebc8653a3f8937bc935c23758682ed80a5c6ef849135462e8d933fb547113b"
# An encoder of one feature per kind, its `training.monotone` and their signature, pinned 12-15
# when the signature came to cover each final feature's kind, level order and direction.
ENCODER = {
    "unordered": "codes",
    "features": [
        {"name": "income", "kind": "numeric", "raw_type": "number"},
        {"name": "tier", "kind": "ordered", "levels": ["low", "mid", "high"], "raw_type": "text"},
        {"name": "region", "kind": "unordered", "levels": ["north", "south"], "raw_type": "text"},
    ],
}
MONOTONE = {"income": "increasing"}
GOLDEN_SIGNATURE = "603b61d599a88ef8c80b8d3f046c63f5522524b1670507c6baecee78db017f16"
CONFIGS = Path(__file__).resolve().parents[1] / "conf/base"
# Each committed example's hashes and each stage's settings digest;
# test_every_hash_of_the_committed_examples_is_pinned says what a change means.
EXAMPLE_PINS: dict[str, dict[str, str]] = {
    "cc_acquisition.yml": {
        "config": "b54da7b5c2a7aabc2aff0ddfcbb444620c9eeff00cf96dc4a74e0a33d7161eac",
        "data_definition": "c8f63c58b97aea75767d6266ae4810d1bcb4a79ee80107e825fbcdf122dff9a9",
        "target_spec": "ed51852ef4acb007730d569c91cbdc6780f65c21d47f8c098357275ee3594e68",
        "resolved_input": "8389ecd27e0ee433ab69869325e508acb293e7e253a4e04032d2d765bf02524a",
        "recipe": "56cdd748ea8dc30b0436e83e96f615d00847f45ca16cbba815868f0b7879a10d",
        "eda_settings": "c49539c8ac9e",
        "feature_checks_settings": "9e5922fb11d4",
        "training_settings": "d5deb472e6cc",
        "evaluation_settings": "a07401f63384",
    },
    "td_acquisition.yml": {
        "config": "c158d1c24be4ac7e562b19b97327b0a5c9544c82309806048247fe50dd3f640f",
        "data_definition": "91e3874e21da69f86dc03396f49517f64da94c92fbb4367d8aa9bbf17fd7a214",
        "target_spec": "93cf4f2cedcab7fbbc80bb331e4b4dfd8c68ab04569d57b458eeaec773ec2286",
        "resolved_input": "d434f3df52eff6b03d0d16d040e57dc56cc9627f9e46da3879e5e366d19eaa34",
        "recipe": "f7ac19e01124dcb4f01e3fc6eb33e799474490b2fae4cdd70c26ef7c1e3082e5",
        "eda_settings": "c49539c8ac9e",
        "feature_checks_settings": "9e5922fb11d4",
        "training_settings": "d5deb472e6cc",
        "evaluation_settings": "a07401f63384",
    },
}


@pytest.fixture
def cfg() -> UseCaseConfig:
    """The example config, loaded through the public path."""
    return load_config(EXAMPLE)


def _variant(cfg: UseCaseConfig, path: str, value: object) -> UseCaseConfig:
    """The config re-validated with the field at a dotted path replaced."""
    return UseCaseConfig.model_validate(set_at(cfg.model_dump(), path, value))


def _all_hashes(cfg: UseCaseConfig) -> dict[str, str]:
    """The four identities of one config."""
    return {
        "config": config_hash(cfg),
        "data_definition": data_definition_hash(cfg),
        "target_spec": target_spec_hash(cfg),
        "resolved_input": resolved_input_hash(cfg),
    }


def _changed(before: UseCaseConfig, after: UseCaseConfig) -> set[str]:
    """The names of the identities that differ between two configs."""
    first, second = _all_hashes(before), _all_hashes(after)
    return {name for name in first if first[name] != second[name]}


def test_same_config_hashes_the_same_twice(cfg: UseCaseConfig) -> None:
    """Two loads of one file give the same four full sha256 digests, all distinct."""
    hashes = _all_hashes(cfg)
    assert hashes == _all_hashes(load_config(EXAMPLE))
    assert all(re.fullmatch(r"[0-9a-f]{64}", digest) for digest in hashes.values())
    assert len(set(hashes.values())) == 4


def test_golden_hashes_of_the_example(cfg: UseCaseConfig) -> None:
    """The example's data-definition and target-spec digests are pinned. A failure here means the
    canonical form of a hashed section changed (a renamed or added field, another dump). Until
    release 1.0 a hashed section changes in place, so re-pin the digests; from then on,
    bump `HASH_VERSION` and decide how artifacts written under the old one are read (D-088)."""
    assert HASH_VERSION == 1
    assert data_definition_hash(cfg) == GOLDEN["data_definition"]
    assert target_spec_hash(cfg) == GOLDEN["target_spec"]


def _recipe_hash(cfg: UseCaseConfig) -> str:
    """The recipe hash of a run of the config, its recipe built as Training builds it, on the
    example encoder and one LightGBM configuration."""
    hashes = {f"{name}_hash": digest for name, digest in _all_hashes(cfg).items()}
    resolved = cfg.model_copy(update={"housekeeping": hashes})
    names = [entry["name"] for entry in ENCODER["features"]]
    data = SimpleNamespace(X=pd.DataFrame(columns=names), monotone=MONOTONE, encoder=ENCODER)
    search = SimpleNamespace(recorded_parameters={"num_leaves": 31, "random_state": 7})
    content, _ = _bundle_content(resolved, data, search, {"method": "platt"})
    return recipe_hash(full_recipe({**content, "family": "lgbm"}))


@pytest.mark.parametrize("name", list(EXAMPLE_PINS))
def test_every_hash_of_the_committed_examples_is_pinned(name: str) -> None:
    """One new config field with a default moves the resolved-input hash, and every version
    registered before it is then refused; a moved settings digest makes its stage rerun."""
    cfg = load_config(CONFIGS / name)
    settings = {f"{stage}_settings": settings_digest(cfg, paths)
                for stage, paths in SETTINGS_PATHS_BY_STAGE.items()}  # fmt: skip
    found = {**_all_hashes(cfg), "recipe": _recipe_hash(cfg), **settings}
    moved = {key: digest for key, digest in found.items() if digest != EXAMPLE_PINS[name].get(key)}
    assert not moved and set(found) == set(EXAMPLE_PINS[name]), (
        f"{name}: {sorted(moved)} moved. If the example file was edited, re-pin. If the code "
        "moved them, CLAUDE.md §2 / D-007 (c) decide whether it may: artifacts and registered "
        f"versions written before would be refused. New values: {moved}"
    )


def test_validation_period_moves_only_the_config_and_resolved_input(cfg: UseCaseConfig) -> None:
    """EDA and Feature Checks never depend on the validation period (D-088)."""
    moved = _variant(cfg, "time.validation_period", date(2025, 12, 1))
    assert _changed(cfg, moved) == {"config", "resolved_input"}


def test_period_moves_the_data_definition_not_the_target_spec(cfg: UseCaseConfig) -> None:
    """Another unit of analysis is another data definition; the label column's identity stays
    with the target spec, keys and `w`."""
    weekly = _variant(cfg, "time", {**cfg.model_dump()["time"], "period": "week"})
    assert _changed(cfg, weekly) == {"config", "data_definition", "resolved_input"}


def test_task_moves_the_data_definition_and_the_target_spec(cfg: UseCaseConfig) -> None:
    """The same upstream target column read as binary and as regression is another data
    definition and another label column."""
    cfg = _variant(cfg, "data.target.rule", None)
    regression = _variant(cfg, "task", "regression")
    assert _changed(cfg, regression) >= {"data_definition", "target_spec"}


def test_candidate_pattern_moves_the_data_definition_not_the_target_spec(
    cfg: UseCaseConfig,
) -> None:
    """A candidate change reruns EDA but leaves the label column's identity alone."""
    narrowed = _variant(cfg, "features.candidates.exclude", ["login_*"])
    assert _changed(cfg, narrowed) == {"config", "data_definition", "resolved_input"}


def test_a_reason_and_the_lineage_order_leave_the_data_definition_alone(
    cfg: UseCaseConfig,
) -> None:
    """Rewording a filter's reason or reordering the lineage changes no row and no candidate, so
    EDA, the audit log and the runs stay valid; another filter condition does not."""
    listed = _variant(cfg, "data.target.lineage", ["cc_limit", "cc_balance"])
    assert _changed(listed, _variant(cfg, "data.target.lineage", ["cc_balance", "cc_limit"])) == {
        "config",
        "resolved_input",
    }
    filters = cfg.model_dump()["data"]["eligibility"]["analysis"]
    position = next(i for i, step in enumerate(filters) if step["filter"])
    reworded, narrowed = [[dict(step) for step in filters] for _ in range(2)]
    reworded[position]["reason"] += "."
    narrowed[position]["filter"] = f"({narrowed[position]['filter']}) and age > 30"
    path = "data.eligibility.analysis"
    assert _changed(cfg, _variant(cfg, path, reworded)) == {"config", "resolved_input"}
    assert "data_definition" in _changed(cfg, _variant(cfg, path, narrowed))


def test_a_lineage_column_moves_the_data_definition_and_the_target_spec(
    cfg: UseCaseConfig,
) -> None:
    """A leaked column added to the lineage reruns EDA and makes the saved model input stale: its
    reader takes the lineage from the save, so the column would stay a candidate."""
    leaked = _variant(cfg, "data.target.lineage", ["cc_limit"])
    assert _changed(cfg, leaked) == set(_all_hashes(cfg))


def test_a_stored_config_hashes_as_stored(cfg: UseCaseConfig) -> None:
    """A saved resolved config's mapping gives the config's own hashes, and one written before a
    field with a default existed keeps the hash it was recorded with (validating it first would
    fill the default and move it)."""
    stored = yaml.safe_load(dump_resolved(cfg))
    assert data_definition_hash(stored) == data_definition_hash(cfg)
    assert resolved_input_hash(stored) == resolved_input_hash(cfg)
    del stored["evaluation"]["intervals"]["level"]
    recorded = resolved_input_hash(yaml.safe_load(yaml.safe_dump(stored)))
    assert resolved_input_hash(stored) == recorded != resolved_input_hash(cfg)


def test_entity_is_in_the_data_definition_hash(cfg: UseCaseConfig) -> None:
    """Two configs that differ only in `entity` need their own EDA artifacts (D-034); the label
    column's identity does not name the entity."""
    other = _variant(cfg, "entity", "entity_b")
    assert data_definition_hash(other) != data_definition_hash(cfg)
    assert target_spec_hash(other) == target_spec_hash(cfg)


def test_training_budget_moves_only_the_config_and_resolved_input(cfg: UseCaseConfig) -> None:
    """A stage section never reruns EDA or rebuilds the model input."""
    assert _changed(cfg, _variant(cfg, "training.max_iter", 7)) == {"config", "resolved_input"}


def test_kinds_and_eda_settings_leave_the_data_definition_alone(cfg: UseCaseConfig) -> None:
    """How a column is read and EDA's knobs are outside the data-definition hash (D-088)."""
    categorical = _variant(cfg, "features.kinds", {"age": "categorical"})
    assert _changed(cfg, categorical) == {"config", "resolved_input"}
    assert _changed(cfg, _variant(cfg, "eda.bins", 20)) == {"config", "resolved_input"}


def test_replayed_exclusions_move_the_resolved_input_not_the_config(cfg: UseCaseConfig) -> None:
    """A decision in the audit log leaves the config hash unchanged (D-088)."""
    resolved = _variant(cfg, "features.excluded", ["nationality"])
    assert _changed(cfg, resolved) == {"resolved_input"}
    kept = _variant(cfg, "features.kept", ["age"])
    assert _changed(cfg, kept) == {"resolved_input"}
    held = _variant(cfg, "features.held", ["income"])
    assert _changed(cfg, held) == {"resolved_input"}


def test_housekeeping_changes_nothing(cfg: UseCaseConfig) -> None:
    """The housekeeping block records a run; it is outside every hash."""
    stamped = _variant(cfg, "housekeeping", {"framework_version": "0.1.0"})
    assert _changed(cfg, stamped) == set()


def test_short_gives_twelve_characters(cfg: UseCaseConfig) -> None:
    """The prefix used in paths and `run_id` is the digest's first 12 characters."""
    digest = config_hash(cfg)
    assert short(digest) == digest[:12] and len(short(digest)) == 12


def test_plain_source_names_dump_as_before_and_own_keys_move_both_hashes(
    cfg: UseCaseConfig,
) -> None:
    """Plain source names stay strings in the dump, so the example on its mart alone keeps its
    pinned digest; a target source with its own key columns is
    another data definition and another label."""
    plain = _variant(cfg, "data.sources.features", ["retail_mart"])
    sources = plain.data.sources.model_dump(mode="json")
    assert sources == {"features": ["retail_mart"], "targets": "retail_holdings"}
    assert data_definition_hash(plain) == PLAIN_DATA_DEFINITION
    own = {"source": "retail_holdings", "keys": {"unit_id": "customer_no"}}
    keyed = _variant(plain, "data.sources.targets", own)
    assert _changed(plain, keyed) == {"config", "data_definition", "target_spec", "resolved_input"}


def _signature(encoder: dict, monotone: dict[str, str]) -> str:
    """The feature signature of an encoder and its monotone directions."""
    return feature_signature(signed_features(encoder, monotone))


def _with_feature(position: int, **changes: object) -> dict:
    """The example encoder with one feature's entry changed."""
    features = [dict(entry) for entry in ENCODER["features"]]
    features[position].update(changes)
    return {**ENCODER, "features": features}


def test_signed_features_keep_the_encoders_order_and_only_declared_levels() -> None:
    """Each final feature in the model's order with its kind, the declared level order of an
    ordered categorical (an unordered one's levels are fitted, so null) and its direction."""
    assert signed_features(ENCODER, MONOTONE) == [
        {"name": "income", "kind": "numeric", "levels": None, "monotone": "increasing"},
        {"name": "tier", "kind": "ordered", "levels": ["low", "mid", "high"], "monotone": None},
        {"name": "region", "kind": "unordered", "levels": None, "monotone": None},
    ]


def test_golden_feature_signature() -> None:
    """The example encoder's signature is pinned; a failure means its canonical form changed, and
    every sign-off stored so far stops matching (re-pin until release 1.0)."""
    assert _signature(ENCODER, MONOTONE) == GOLDEN_SIGNATURE


def test_feature_signature_moves_with_kind_levels_direction_and_order() -> None:
    """Another kind, level order, direction or feature order is another signed list."""
    signature = _signature(ENCODER, MONOTONE)
    moved = [
        _signature(_with_feature(0, kind="ordered", levels=["0", "1"]), MONOTONE),
        _signature(_with_feature(1, levels=["high", "mid", "low"]), MONOTONE),
        _signature(ENCODER, {"income": "decreasing"}),
        _signature(ENCODER, {**MONOTONE, "tier": "increasing"}),
        _signature({**ENCODER, "features": ENCODER["features"][::-1]}, MONOTONE),
    ]
    assert signature not in moved and len(set(moved)) == len(moved)


def test_feature_signature_ignores_what_the_sign_off_does_not_cover() -> None:
    """Fitted unordered levels, the raw type, the unordered encoding and a direction declared for
    a feature that is not final leave the signature alone."""
    signature = _signature(ENCODER, MONOTONE)
    assert _signature(_with_feature(2, levels=["east"]), MONOTONE) == signature
    assert _signature(_with_feature(0, raw_type="boolean"), MONOTONE) == signature
    assert _signature({**ENCODER, "unordered": "native"}, MONOTONE) == signature
    assert _signature(ENCODER, {**MONOTONE, "dropped": "decreasing"}) == signature


def test_feature_signature_refuses_a_record_with_other_keys() -> None:
    """A signed feature holds exactly the four keys a sign-off covers."""
    with pytest.raises(ValueError, match=r"exactly \['name', 'kind', 'levels', 'monotone'\]"):
        feature_signature([{"name": "income", "kind": "numeric", "levels": None}])
