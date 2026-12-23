"""The identities (D-088): the hashes that decide what reruns.

Each hash is sha256 over the canonical JSON of a dict that names its parts, taken from the validated
model's JSON dump (dates become ISO strings), so one config hashes the same on a laptop and inside
the bank, and no two kinds of hash can coincide by content. A saved resolved config is that dump, so
its hashes are taken from the stored mapping itself: a field a later version adds with a default
moves none of them. The config hash keys the use-case definition, the data-definition hash the EDA
and Feature Checks artifacts, the target-spec hash the saved model input (D-131), the resolved-input
hash the run (D-125), the feature signature how a run's final features enter its model, which a
sign-off approves (D-139), and the recipe hash what a retrain repeats (D-052). Writers store
`HASH_VERSION` beside every hash; `short` gives the prefix used in paths and `run_id`.
"""

import hashlib
import json

from core_modelling.config.schema import UseCaseConfig

HASH_VERSION = 1
REPLAY_FIELDS = {"excluded", "kept", "held"}  # the `features` lists the replay writes
SIGNED_KEYS = ("name", "kind", "levels", "monotone")  # what a sign-off covers per final feature


def canonical_json(data: dict) -> str:
    """Sorted keys and no whitespace: the one serialisation every hash is taken over."""
    return json.dumps(data, sort_keys=True, separators=(",", ":"))


def short(digest: str) -> str:
    """The 12-character prefix of a digest, for paths and `run_id`."""
    return digest[:12]


def _sha256(text: str) -> str:
    """The full hex digest of a string."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def config_hash(cfg: UseCaseConfig) -> str:
    """Every section, without housekeeping and the replayed lists."""
    data = cfg.model_dump(mode="json", exclude={"housekeeping": True, "features": REPLAY_FIELDS})
    return _sha256(canonical_json({"config": data}))


def _as_mapping(cfg: UseCaseConfig | dict) -> dict:
    """A config's JSON dump; a saved config's stored mapping (`read_stored_config`) as it is."""
    return cfg if isinstance(cfg, dict) else cfg.model_dump(mode="json")


def data_definition_parts(cfg: UseCaseConfig | dict) -> dict:
    """What the data-definition hash is taken over: entity, task, sources, keys, eligibility,
    target, period, observation window, `w` and candidates. An eligibility step's `reason` is
    documentation and left out, and the target's lineage, a set of columns, is sorted."""
    raw = _as_mapping(cfg)
    data, time = raw["data"], raw["time"]
    eligibility = {
        name: [{key: value for key, value in step.items() if key != "reason"} for step in steps]
        for name, steps in data["eligibility"].items()
    }
    target = {**data["target"], "lineage": sorted(data["target"]["lineage"])}
    return {
        "entity": raw["entity"],
        "task": raw["task"],
        "sources": data["sources"],
        "data": {"keys": data["keys"], "eligibility": eligibility, "target": target},
        "time": {key: time[key] for key in ("period", "observation_window", "target_window")},
        "features": {"candidates": raw["features"]["candidates"]},
    }


def data_definition_hash(cfg: UseCaseConfig | dict) -> str:
    """The hash that keys the EDA and Feature Checks artifacts (`data_definition_parts`)."""
    return _sha256(canonical_json(data_definition_parts(cfg)))


def target_spec_hash(cfg: UseCaseConfig) -> str:
    """Task, target spec, keys, `w` and the target source: what one label column depends on (the
    same upstream column read as binary and as regression is two labels). The lineage, sorted,
    is covered because a saved model input carries it and its reader takes it from there: a
    leaked column added after the save must make the save stale (§4.6)."""
    target = cfg.data.target.model_dump(mode="json")
    parts = {
        "task": cfg.task,
        "target": {**target, "lineage": sorted(target["lineage"])},
        "keys": cfg.data.keys.model_dump(mode="json"),
        "target_window": cfg.time.target_window,
        "target_source": cfg.data.sources.model_dump(mode="json")["targets"],
    }
    return _sha256(canonical_json(parts))


def signed_features(encoder: dict, monotone: dict[str, str]) -> list[dict]:
    """Each final feature as a sign-off covers it, in the model's order (the encoder's): its
    `SIGNED_KEYS`, the name, the kind as the encoder has it (`numeric`, `ordered`,
    `unordered`), the declared level order (an ordered categorical's levels, else null) and the
    monotone direction (`monotone`, as `training.monotone` declares it, else null)."""
    return [
        {"name": entry["name"], "kind": entry["kind"],
         "levels": entry["levels"] if entry["kind"] == "ordered" else None,
         "monotone": monotone.get(entry["name"])}
        for entry in encoder["features"]
    ]  # fmt: skip


def feature_signature(features: list[dict]) -> str:
    """How a run's final features enter its model, in order, each as `signed_features` gives it
    (D-139 (c)): what a `sign_off` approves and the bundle's manifest records, so the two
    compare. It moves with a feature's kind, level order or direction, never with the
    hyperparameters; a feature with other keys than `SIGNED_KEYS` fails."""
    wrong = [sorted(feature) for feature in features if set(feature) != set(SIGNED_KEYS)]
    if wrong:
        raise ValueError(f"a signed feature holds exactly {list(SIGNED_KEYS)}; got {wrong[0]}")
    return _sha256(canonical_json({"feature_signature": list(features)}))


def recipe_hash(recipe: dict) -> str:
    """A run's whole recipe (the bundle's `full_recipe`, D-052): what a retrain repeats, with the
    calibration's spec and never its fitted numbers, so a production retrain keeps the hash."""
    return _sha256(canonical_json({"recipe": recipe}))


def resolved_input_hash(resolved: UseCaseConfig | dict) -> str:
    """The run's one input (config plus replayed entries, D-125), without housekeeping and
    without `product` and `activity`: labels for the scores' consumers that change no
    computation, so a label set after training needs no retrain."""
    outside = ("housekeeping", "product", "activity")
    data = {key: value for key, value in _as_mapping(resolved).items() if key not in outside}
    return _sha256(canonical_json({"resolved_input": data}))
