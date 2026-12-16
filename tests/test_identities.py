"""The identities (D-088): each hash moves with exactly the parts it covers and nothing else."""

import re
from datetime import date
from pathlib import Path

import pytest

from core_modelling.config import UseCaseConfig, load_config
from core_modelling.config.identities import (
    HASH_VERSION,
    config_hash,
    data_definition_hash,
    feature_signature,
    resolved_input_hash,
    short,
    signed_features,
    target_spec_hash,
)
from core_modelling.config.replay import set_at

EXAMPLE = Path(__file__).resolve().parents[1] / "tests/conf/cc_acquisition.yml"
ENTITY = "entity_a"
# The example's digests under HASH_VERSION 1 (re-pinned 2026-10-28 when the unit of analysis
# became `time.period`, the `time` fields and `data.keys.period` were renamed and `task` joined
# both hashes); test_golden_hashes_of_the_example says what a change means.
GOLDEN = {
    "data_definition": "28f8bc322919da27178463f8c51bb2b22015a01a71f288b98584f21114e25f96",
    "target_spec": "ed51852ef4acb007730d569c91cbdc6780f65c21d47f8c098357275ee3594e68",
}
# The example's data-definition digest before it joined the extract (`features: [retail_mart]`),
# pinned since 10-26: per-source key names left plain-name configs' hashes where they were.
PLAIN_DATA_DEFINITION = "87db23cd29669a7e625562449f7aab0121b2e9847943fff60249b89be0f1a6b5"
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


@pytest.fixture
def cfg() -> UseCaseConfig:
    """The example config, loaded through the public path."""
    return load_config(EXAMPLE)


def _variant(cfg: UseCaseConfig, path: str, value: object) -> UseCaseConfig:
    """The config re-validated with the field at a dotted path replaced."""
    return UseCaseConfig.model_validate(set_at(cfg.model_dump(), path, value))


def _all_hashes(cfg: UseCaseConfig) -> dict[str, str]:
    """The four identities of one config on the example entity."""
    return {
        "config": config_hash(cfg),
        "data_definition": data_definition_hash(cfg, ENTITY),
        "target_spec": target_spec_hash(cfg, ENTITY),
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
    the December pre-release nothing is kept inside the bank, so re-pin the digests; from then on,
    bump `HASH_VERSION` and decide how artifacts written under the old one are read (D-088)."""
    assert HASH_VERSION == 1
    assert data_definition_hash(cfg, ENTITY) == GOLDEN["data_definition"]
    assert target_spec_hash(cfg, ENTITY) == GOLDEN["target_spec"]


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
    regression = _variant(cfg, "task", "regression")
    assert _changed(cfg, regression) >= {"data_definition", "target_spec"}


def test_candidate_pattern_moves_the_data_definition_not_the_target_spec(
    cfg: UseCaseConfig,
) -> None:
    """A candidate change reruns EDA but leaves the label column's identity alone."""
    narrowed = _variant(cfg, "features.candidates.exclude", ["login_*"])
    assert _changed(cfg, narrowed) == {"config", "data_definition", "resolved_input"}


def test_entity_name_is_in_the_data_definition_hash(cfg: UseCaseConfig) -> None:
    """Two entities with identical sources need their own EDA artifacts (D-034)."""
    entities = cfg.model_dump()["entities"]
    both = _variant(cfg, "entities", {**entities, "entity_b": entities[ENTITY]})
    assert data_definition_hash(both, "entity_a") != data_definition_hash(both, "entity_b")
    assert target_spec_hash(both, "entity_a") == target_spec_hash(both, "entity_b")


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


def test_unknown_entity_fails_naming_the_listed_ones(cfg: UseCaseConfig) -> None:
    """Both entity-keyed hashes refuse an entity the config doesn't list."""
    with pytest.raises(ValueError, match=r"'entity_z'.*\['entity_a'\]"):
        data_definition_hash(cfg, "entity_z")
    with pytest.raises(ValueError, match=r"'entity_z'.*\['entity_a'\]"):
        target_spec_hash(cfg, "entity_z")


def test_short_gives_twelve_characters(cfg: UseCaseConfig) -> None:
    """The prefix used in paths and `run_id` is the digest's first 12 characters."""
    digest = config_hash(cfg)
    assert short(digest) == digest[:12] and len(short(digest)) == 12


def test_plain_source_names_dump_as_before_and_own_keys_move_both_hashes(
    cfg: UseCaseConfig,
) -> None:
    """Plain source names stay strings in the dump, so the example on its mart alone keeps the
    digest pinned before per-source keys existed; a target source with its own key columns is
    another data definition and another label."""
    plain = _variant(cfg, f"entities.{ENTITY}.sources.features", ["retail_mart"])
    sources = plain.entities[ENTITY].sources.model_dump(mode="json")
    assert sources == {"features": ["retail_mart"], "targets": "retail_holdings"}
    assert data_definition_hash(plain, ENTITY) == PLAIN_DATA_DEFINITION
    own = {"source": "retail_holdings", "keys": {"unit_id": "customer_no"}}
    keyed = _variant(plain, f"entities.{ENTITY}.sources.targets", own)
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
    every sign-off stored so far stops matching (re-pin before the December pre-release)."""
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
