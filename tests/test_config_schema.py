"""The config spine: the example and the template load, level defaults resolve, every rule fails
loud with a message naming the problem."""

import copy
import re
from datetime import date
from pathlib import Path
from typing import get_args, get_origin

import pytest
import yaml
from conftest import build_entry
from pydantic import BaseModel, TypeAdapter
from pydantic.fields import FieldInfo

from core_modelling.config import UseCaseConfig, load_config
from core_modelling.config.identities import (
    config_hash,
    data_definition_hash,
    resolved_input_hash,
)
from core_modelling.config.levels import (
    LEVEL_DEFAULTS,
    LEVELS,
    apply_level_defaults,
    unmark_level_filled,
)
from core_modelling.config.migrations import MIGRATIONS
from core_modelling.config.replay import replay, validate_raw
from core_modelling.config.schema import EVERY_CHECK, LOG_LINK_OBJECTIVES, snapshot_period
from core_modelling.model.calibration import LINK_BY_OBJECTIVE

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "tests/conf/cc_acquisition.yml"
TEMPLATE = ROOT / "conf/base/TEMPLATE.yml"
NOT_EXAMPLES = ("TEMPLATE.yml", "environment.example.yml")
PLACEHOLDERS = {
    "<use_case>": "cc_acquisition",
    "<domain>": "retail",
    "<entity>": "entity_a",
    "<feature_source>": "retail_mart",
    "<target_source>": "retail_holdings",
    "<unit_id_column>": "client_id",
    "<period_column>": "snapshot_month",
    "<step_name>": "non_holders",
    "<spark_sql>": "cc_flag = 0",
    "<reason>": "scored for non-holders",
    "<target_column>": "cc_flag",
    "<first_period>": "2025-03-01",
    "<last_period>": "2025-08-01",
    "<validation_period>": "2025-11-01",
    "<strata_variable>": "segment",
}
REPLAY_ONLY = {"features.excluded", "features.kept", "features.held", "housekeeping"}


@pytest.fixture
def raw() -> dict:
    """The example config as a fresh raw dict, for one test to mutate."""
    return yaml.safe_load(EXAMPLE.read_text())


@pytest.mark.parametrize(
    "example",
    [p.name for p in sorted((ROOT / "conf/base").glob("*.yml")) if p.name not in NOT_EXAMPLES],
)
def test_the_shipped_examples_load(example: str) -> None:
    """Every example in `conf/base/`, which the notebooks and the docs use, loads; the tests read
    frozen copies in `tests/conf/`, so a try-out in an example fails only here, and only when it
    no longer validates."""
    assert load_config(ROOT / "conf/base" / example).use_case == example.removesuffix(".yml")


def _load(tmp_path: Path, raw: dict) -> UseCaseConfig:
    """Write a raw dict as YAML and load it through the public path."""
    path = tmp_path / "config.yml"
    path.write_text(yaml.safe_dump(raw))
    return load_config(path)


def _error(tmp_path: Path, raw: dict) -> str:
    """The validation error message a raw dict produces (`load_config` names the file in it)."""
    with pytest.raises(ValueError, match=r"^config .*config\.yml: \d+ validation error") as info:
        _load(tmp_path, raw)
    return str(info.value)


def test_example_loads_with_level_defaults_and_explicit_values() -> None:
    """Null level fields take the assisted defaults; explicit values stay."""
    cfg = load_config(EXAMPLE)
    assert cfg.training.max_iter == 200
    assert cfg.evaluation.slices.top_pct == [0.01, 0.10]  # explicit, not the level's list
    assert cfg.training.calibration.method == "platt"
    assert cfg.features.excluded == []
    filled = {"decision.metric": "log_loss", "training.objective": "log_loss",
              "training.calibration.method": "platt"}  # fmt: skip
    assert cfg.housekeeping == {"level_filled": ["training.max_iter"], "task_filled": filled}


def test_top_n_is_a_plain_default_at_both_levels(tmp_path: Path, raw: dict) -> None:
    """EDA's key features are ten at either level, the `eda` section left out included."""
    del raw["eda"]
    for level in LEVELS:
        raw["automation_level"] = level
        cfg = _load(tmp_path, raw)
        assert cfg.eda.key_features.top_n == 10
        assert "eda.key_features.top_n" not in cfg.housekeeping["level_filled"]


def test_autonomous_level_gives_its_own_defaults(tmp_path: Path, raw: dict) -> None:
    """The same file at the autonomous level, without its `evaluation` and `training` sections,
    resolves the smaller budgets."""
    raw["automation_level"] = "autonomous"
    del raw["evaluation"], raw["training"]  # every training field defaults or is level-filled
    cfg = _load(tmp_path, raw)
    assert (cfg.eda.key_features.top_n, cfg.training.max_iter) == (10, 60)
    assert cfg.training.calibration.method == "platt"
    assert cfg.evaluation.slices.top_pct == [0.01, 0.1]
    assert cfg.housekeeping["level_filled"] == list(LEVEL_DEFAULTS)


def test_levels_match_the_schema_and_a_bad_level_fails_before_validation(raw: dict) -> None:
    """`LEVELS` is the schema's Literal; a missing or retired level stops the level fill loud."""
    assert set(LEVELS) == set(get_args(UseCaseConfig.model_fields["automation_level"].annotation))
    for level in ("standard", None):
        raw["automation_level"] = level
        with pytest.raises(ValueError, match=f"automation_level must be one of .*got {level!r}"):
            apply_level_defaults(raw)


def test_a_set_on_a_section_unmarks_the_level_paths_under_it_only() -> None:
    """A section path takes its level paths off the list; a mere name prefix does not."""
    raw = {"housekeeping": {"level_filled": ["evaluation.slices.top_pct", "training.max_iter"]}}
    assert unmark_level_filled(raw, "evaluation.sl")["housekeeping"]["level_filled"] == [
        "evaluation.slices.top_pct",
        "training.max_iter",
    ]
    assert unmark_level_filled(raw, "evaluation.slices")["housekeeping"]["level_filled"] == [
        "training.max_iter"
    ]


def test_filled_template_loads(tmp_path: Path) -> None:
    """The template loads once every placeholder is replaced."""
    text = TEMPLATE.read_text()
    for placeholder, value in PLACEHOLDERS.items():
        text = text.replace(placeholder, value)
    assert not re.search(r"<[a-z_]+>", text), "a placeholder is missing from PLACEHOLDERS"
    path = tmp_path / "filled.yml"
    path.write_text(text)
    cfg = load_config(path)
    assert cfg.use_case == "cc_acquisition"
    assert cfg.housekeeping["level_filled"] == list(LEVEL_DEFAULTS)  # the template leaves them all


def _section(field: FieldInfo) -> type[BaseModel] | None:
    """The section model a field holds (`Sampling | None`, `Quality | None`, `dict[str, Entity]`),
    else None."""
    for arg in (field.annotation, *get_args(field.annotation)):
        if isinstance(arg, type) and issubclass(arg, BaseModel):
            return arg
    return None


def _says_required(name: str, text: str) -> bool:
    """Whether a template line of key `name` carries `# required`."""
    return re.search(rf"^\s*{name}:.*# required", text, re.MULTILINE) is not None


def _level_problem(path: str, value: object, text: str) -> str | None:
    """A level path is null, and its own line names both levels' values."""
    levels, name = LEVEL_DEFAULTS[path], path.rsplit(".", 1)[-1]
    named = f"autonomous {levels['autonomous']} · assisted {levels['assisted']}"
    if value is None and re.search(rf"\b{name}: null\b.*{re.escape(named)}", text):
        return None
    return f"{path}: must be null with `{named}` in its line's comment"


def _template_problems(model: type[BaseModel], node: dict, prefix: str, text: str) -> list[str]:
    """`model`'s fields against the template's `node`: each is present; a required one not filled
    by the level says `# required` (a placeholder value marks itself); a level path is null with
    both values named; any other optional value is the schema default."""
    problems = []
    for name, field in model.model_fields.items():
        path, section, value = prefix + name, _section(field), node.get(name)
        if path in REPLAY_ONLY:
            continue
        if name not in node:
            problems.append(f"{path}: not in the template")
            continue
        by_level = any(key == path or key.startswith(f"{path}.") for key in LEVEL_DEFAULTS)
        placeholder = section is None and "<" in str(value)
        if field.is_required() and not (by_level or placeholder or _says_required(name, text)):
            problems.append(f"{path}: required, its line needs `# required`")
        if section is not None and get_origin(field.annotation) is dict:
            for key, item in value.items():
                problems += _template_problems(section, item, f"{path}.{key}.", text)
        elif section is not None and isinstance(value, dict):
            problems += _template_problems(section, value, f"{path}.", text)
        elif path in LEVEL_DEFAULTS:
            problems += [problem for problem in [_level_problem(path, value, text)] if problem]
        elif not field.is_required():
            default = field.get_default(call_default_factory=True)
            default = TypeAdapter(field.annotation).dump_python(default, mode="json")
            if value != default:
                problems.append(f"{path}: the template shows {value!r}, the default is {default!r}")
    return problems


def test_template_shows_every_field_with_its_default() -> None:
    """Every schema field is in the template, and the template's header key holds line by line,
    so an omitted value's default is always on display."""
    text = TEMPLATE.read_text()
    assert _template_problems(UseCaseConfig, yaml.safe_load(text), "", text) == []


def test_unknown_key_fails_naming_it(tmp_path: Path, raw: dict) -> None:
    """A leftover or misspelt key is refused by name, at any depth."""
    raw["profile"] = "standard"
    raw["training"]["max_iters"] = 10
    message = _error(tmp_path, raw)
    assert "profile" in message and "max_iters" in message


@pytest.mark.parametrize("section", [{"model": "production"}, None], ids=["filled", "empty"])
def test_inference_section_refused_by_name(tmp_path: Path, raw: dict, section: dict | None) -> None:
    """The removed `inference` section is refused saying it is gone, also when it is empty: the
    version that scores is an argument of the scoring call (D-143)."""
    raw["inference"] = section
    assert "the inference section is gone" in _error(tmp_path, raw)


@pytest.mark.parametrize("field", ["product", "activity"])
def test_product_and_activity_move_the_config_hash_only(
    tmp_path: Path, raw: dict, field: str
) -> None:
    """A label for the scores' consumers moves the config hash and leaves the data-definition
    and resolved-input hashes, so setting one moves no EDA or Feature Checks folder and needs no
    retrain."""
    unset = _load(tmp_path, raw)
    raw[field] = "credit_card"
    labelled = _load(tmp_path, raw)
    assert getattr(unset, field) is None and getattr(labelled, field) == "credit_card"
    assert config_hash(labelled) != config_hash(unset)
    assert data_definition_hash(labelled, "entity_a") == data_definition_hash(unset, "entity_a")
    assert resolved_input_hash(labelled) == resolved_input_hash(unset)


def test_a_yaml_or_schema_error_names_the_file(tmp_path: Path, raw: dict) -> None:
    """Both errors start with the config file's path, as the environment file's do."""
    broken = tmp_path / "broken.yml"
    broken.write_text("use_case: [unclosed\n")
    with pytest.raises(ValueError, match=rf"^config {re.escape(str(broken))} is not valid YAML"):
        load_config(broken)
    raw["training"]["max_iters"] = 10
    path = re.escape(str(tmp_path / "config.yml"))
    with pytest.raises(ValueError, match=rf"^config {path}: 1 validation error(?s:.*)max_iters"):
        _load(tmp_path, raw)


def test_window_first_after_last_refused(tmp_path: Path, raw: dict) -> None:
    """The observation window's first period must not be after its last."""
    raw["time"]["observation_window"]["first"] = date(2025, 9, 1)
    assert "is after last" in _error(tmp_path, raw)


def test_period_defaults_to_month(tmp_path: Path, raw: dict) -> None:
    """A config without `time.period` is monthly; the three fields read back by their new names."""
    del raw["time"]["period"]
    time = _load(tmp_path, raw).time
    assert time.period == "month"
    assert (time.observation_window.first, time.observation_window.last) == (
        date(2025, 3, 31),
        date(2025, 8, 31),
    )
    assert (time.target_window, time.validation_period) == (3, date(2025, 11, 30))


def test_validation_period_inside_target_window_refused(tmp_path: Path, raw: dict) -> None:
    """v >= tk + w: 2025-10 is two months after 2025-08 with w = 3."""
    raw["time"]["validation_period"] = date(2025, 10, 1)
    assert "at least target_window" in _error(tmp_path, raw)


def test_validation_period_exactly_at_window_end_accepted(tmp_path: Path, raw: dict) -> None:
    """v = tk + w is the earliest allowed validation period."""
    raw["time"]["validation_period"] = date(2025, 11, 1)
    raw["time"]["target_window"] = 3
    assert _load(tmp_path, raw).time.validation_period == date(2025, 11, 30)


@pytest.mark.parametrize(
    ("period", "last", "accepted", "refused"),
    [
        ("week", date(2025, 8, 31), date(2025, 9, 21), date(2025, 9, 14)),  # Sundays
        ("day", date(2025, 8, 31), date(2025, 9, 3), date(2025, 9, 2)),
    ],
)
def test_validation_period_gap_counts_in_periods(
    tmp_path: Path, raw: dict, period: str, last: date, accepted: date, refused: date
) -> None:
    """With w = 3 the validation period is at least three weeks, or three days, after the
    window's last period: one period less is refused."""
    raw["time"]["period"] = period
    raw["time"]["observation_window"]["last"] = last
    raw["time"]["validation_period"] = accepted
    assert _load(tmp_path, raw).time.validation_period == accepted
    raw["time"]["validation_period"] = refused
    assert "at least target_window (3)" in _error(tmp_path, raw)


def test_mid_month_date_refused(tmp_path: Path, raw: dict) -> None:
    """A month is written as its first or its last day; any other day is a likely typo."""
    raw["time"]["validation_period"] = date(2025, 11, 15)
    message = _error(tmp_path, raw)
    assert "time.validation_period 2025-11-15 must be the first or the last day" in message
    assert "of a month, e.g. 2025-11-30" in message


def test_week_is_written_as_any_day_and_held_as_its_sunday(tmp_path: Path, raw: dict) -> None:
    """A weekly config may name any day of a week; the three dates move to their Sunday."""
    raw["time"]["period"] = "week"
    raw["time"]["observation_window"] = {"first": date(2025, 3, 5), "last": date(2025, 8, 13)}
    raw["time"]["validation_period"] = date(2025, 9, 15)  # a Monday, three weeks after
    time = _load(tmp_path, raw).time
    assert time.observation_window.first == date(2025, 3, 9)
    assert time.observation_window.last == date(2025, 8, 17)
    assert time.validation_period == date(2025, 9, 21)


def test_day_is_kept_as_itself(tmp_path: Path, raw: dict) -> None:
    """A daily config's dates are their own period end."""
    raw["time"]["period"] = "day"
    raw["time"]["observation_window"] = {"first": date(2025, 3, 5), "last": date(2025, 8, 13)}
    raw["time"]["validation_period"] = date(2025, 8, 16)
    time = _load(tmp_path, raw).time
    assert (time.observation_window.first, time.observation_window.last) == (
        date(2025, 3, 5),
        date(2025, 8, 13),
    )
    assert time.validation_period == date(2025, 8, 16)


def test_unknown_period_refused(tmp_path: Path, raw: dict) -> None:
    """Only the three units of analysis exist."""
    raw["time"]["period"] = "quarter"
    assert "time.period" in _error(tmp_path, raw)


def test_first_or_last_day_name_the_same_month(tmp_path: Path, raw: dict) -> None:
    """Both spellings of a month load as its last day, the framework's one convention, so they
    give the same config and the same hashes."""
    first_days = _load(tmp_path, raw)
    raw["time"]["observation_window"] = {"first": date(2025, 3, 31), "last": date(2025, 8, 31)}
    raw["time"]["validation_period"] = date(2025, 11, 30)
    assert _load(tmp_path, raw) == first_days
    assert first_days.time.observation_window.first == date(2025, 3, 31)


def test_target_window_below_one_refused(tmp_path: Path, raw: dict) -> None:
    """w >= 1: the target window never includes the observation period."""
    raw["time"]["target_window"] = 0
    assert "target_window" in _error(tmp_path, raw)


def test_old_field_names_refused_as_unknown_keys(tmp_path: Path, raw: dict) -> None:
    """The pre-period names get no migration in 0.x (D-007 (c)): each fails naming the key by
    its pydantic path."""
    raw["time"]["train_months"] = raw["time"].pop("observation_window")
    raw["time"]["target_window_months"] = raw["time"].pop("target_window")
    raw["time"]["validation_month"] = raw["time"].pop("validation_period")
    raw["data"]["keys"]["month"] = raw["data"]["keys"].pop("period")
    message = _error(tmp_path, raw)
    for path in ("time.train_months", "time.target_window_months", "time.validation_month",
                 "data.keys.month"):  # fmt: skip
        assert path in message


@pytest.mark.parametrize("name", ["cc_acquisition", "CC_Acquisition_v2", "fx-activation", "churn"])
def test_use_case_name_accepts_letters_digits_underscores_hyphens(
    tmp_path: Path, raw: dict, name: str
) -> None:
    """Any case, any number of tokens: the name only has to make a folder and a column name."""
    raw["use_case"] = name
    assert _load(tmp_path, raw).use_case == name


@pytest.mark.parametrize("name", ["cc acquisition", "cc.acq", "cc/acq", "", "-cc_acq", "_cc_acq"])
def test_use_case_name_refuses_other_characters(tmp_path: Path, raw: dict, name: str) -> None:
    """A space, a dot, a slash, an empty name or a hyphen or underscore first fails, naming the
    allowed characters."""
    raw["use_case"] = name
    assert "only letters, digits, underscores and hyphens" in _error(tmp_path, raw)


def test_top_n_decision_needs_n(tmp_path: Path, raw: dict) -> None:
    """A top-N decision without a list size is refused."""
    raw["decision"]["type"] = "top_n"
    assert "decision.n" in _error(tmp_path, raw)


def test_n_without_a_top_n_decision_is_refused(tmp_path: Path, raw: dict) -> None:
    """Only a top-N decision reads `decision.n`, so an `n` under another type is refused naming
    both fields."""
    raw["decision"]["n"] = 500
    error = _error(tmp_path, raw)
    assert "decision.n is read only when decision.type is 'top_n'" in error
    assert "decision.type is 'probability'" in error


def test_a_baseline_form_named_twice_is_refused(tmp_path: Path, raw: dict) -> None:
    """Two previous models are refused at load: each form has one score column."""
    raw["decision"]["baselines"] = [{"previous_model": "old_score"}, {"previous_model": "older"}]
    assert "decision.baselines names ['previous_model'] more than once" in _error(tmp_path, raw)


def test_metric_must_be_one_the_task_allows(tmp_path: Path, raw: dict) -> None:
    """scikit-learn's 'average_precision' is FLAML's 'ap' (T9); a regression metric is refused
    for a binary task."""
    for metric in ("average_precision", "rmse"):
        raw["decision"]["metric"] = metric
        message = _error(tmp_path, raw)
        assert f"decision.metric {metric!r} is not one the binary task allows" in message
    raw["decision"]["metric"] = "ap"
    assert _load(tmp_path, raw).decision.metric == "ap"


def test_eligibility_step_needs_exactly_one_of_define_and_filter(tmp_path: Path, raw: dict) -> None:
    """A step with both, or neither, is refused by name."""
    steps = raw["data"]["eligibility"]["analysis"]
    steps[0] = {"name": "both", "define": "a", "filter": "b", "reason": "r"}
    assert "both" in _error(tmp_path, raw) and "exactly one" in _error(tmp_path, raw)
    steps[0] = {"name": "neither"}
    assert "exactly one" in _error(tmp_path, raw)


def test_eligibility_filter_needs_a_reason(tmp_path: Path, raw: dict) -> None:
    """A filter removes rows, so it says why."""
    del raw["data"]["eligibility"]["modelling"][0]["reason"]
    assert "needs a reason" in _error(tmp_path, raw)


def test_eligibility_names_unique_across_both_lists(tmp_path: Path, raw: dict) -> None:
    """Two steps with one name, in one list or across the two, would make the tag column and the
    log ambiguous."""
    eligibility = raw["data"]["eligibility"]
    eligibility["analysis"].append(copy.deepcopy(eligibility["modelling"][0]))
    assert "repeated: ['non_holders']" in _error(tmp_path, raw)


def test_eligibility_lists_default_to_empty(tmp_path: Path, raw: dict) -> None:
    """`eligibility`, or either of its lists, may be left out: every row is then eligible."""
    del raw["data"]["eligibility"]
    eligibility = _load(tmp_path, raw).data.eligibility
    assert eligibility.analysis == [] and eligibility.modelling == []
    raw["data"]["eligibility"] = {"modelling": [{"name": "x", "filter": "a = 1", "reason": "r"}]}
    assert _load(tmp_path, raw).data.eligibility.analysis == []


def test_upstream_target_is_column_without_rule(tmp_path: Path, raw: dict) -> None:
    """An upstream target gives only the column, optionally with its lineage; a null in the
    column is the source's business, so the target spec has no null setting."""
    raw["data"]["target"] = {"column": "cc_target", "lineage": ["cc_flag"]}
    target = _load(tmp_path, raw).data.target
    assert target.rule is None and target.lineage == ["cc_flag"]
    raw["data"]["target"]["null_as"] = 0
    assert "null_as" in _error(tmp_path, raw)


def test_sampling_parameter_must_match_method(tmp_path: Path, raw: dict) -> None:
    """negative_downsampling takes keep_fraction, client_sample takes share, never the other."""
    raw["training"]["sampling"] = {"method": "negative_downsampling", "share": 0.3}
    assert "takes keep_fraction only" in _error(tmp_path, raw)
    raw["training"]["sampling"] = {"method": "client_sample", "keep_fraction": 0.1}
    assert "takes share only" in _error(tmp_path, raw)
    raw["training"]["sampling"] = {"method": "client_sample", "share": 1.0}
    assert "share" in _error(tmp_path, raw)
    raw["training"]["sampling"] = {"method": "negative_downsampling", "keep_fraction": 0.1}
    assert _load(tmp_path, raw).training.sampling.keep_fraction == 0.1
    raw["training"]["sampling"]["seed"] = 7  # it draws with training.seed, never loggable
    assert "training.sampling.seed" in _error(tmp_path, raw)


def test_forest_estimator_refused(tmp_path: Path, raw: dict) -> None:
    """The scikit-learn forests are never in the list (D-037); the message names the entry."""
    raw["training"]["estimator_list"] = ["lgbm", "rf"]
    message = _error(tmp_path, raw)
    assert "training.estimator_list.1" in message and "Input should be 'lgbm'" in message
    raw["training"]["estimator_list"] = []
    assert "estimator_list" in _error(tmp_path, raw)


def test_slice_entries_are_checked_one_by_one(tmp_path: Path, raw: dict) -> None:
    """A share outside (0, 1] or a count below 1 is refused naming its position."""
    raw["evaluation"]["slices"] = {"top_pct": [0.01, 1.5], "top_n": [0]}
    message = _error(tmp_path, raw)
    assert "evaluation.slices.top_pct.1" in message and "evaluation.slices.top_n.0" in message


def test_future_schema_version_refused(tmp_path: Path, raw: dict) -> None:
    """A config from a newer framework stops the load before validation."""
    raw["schema_version"] = 99
    with pytest.raises(ValueError, match="newer than this framework"):
        _load(tmp_path, raw)
    del raw["schema_version"]
    with pytest.raises(ValueError, match="integer schema_version"):
        _load(tmp_path, raw)


def test_old_schema_version_migrates_with_a_warning(
    tmp_path: Path, raw: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A version-0 file loads through its migration and warns; without one it fails naming it."""
    raw["schema_version"] = 0
    raw["training"]["selection"] = {"z_floor": 2.5}  # the old name a migration would rename

    def rename_floor(old: dict) -> dict:
        """The dummy 0 → 1 migration."""
        old["training"]["selection"] = {"floor_z": old["training"]["selection"]["z_floor"]}
        return {**old, "schema_version": 1}

    with pytest.raises(ValueError, match="no migration from config schema_version 0"):
        _load(tmp_path, raw)
    monkeypatch.setitem(MIGRATIONS, 0, rename_floor)
    with pytest.warns(DeprecationWarning, match="config schema_version 0 is deprecated"):
        cfg = _load(tmp_path, raw)
    assert cfg.training.selection.floor_z == 2.5


def test_file_with_replay_fields_refused(tmp_path: Path, raw: dict) -> None:
    """The replayed lists and housekeeping come from the audit log, never from the file (D-125)."""
    for field, text in (
        ("excluded", "record an exclude entry"),
        ("kept", "record a keep entry"),
        ("held", "record a keep or an exclude entry"),
    ):
        raw["features"][field] = ["cc_flag"]
        with pytest.raises(
            ValueError, match=f"features.{field} is written by the audit log.*{text}"
        ):
            _load(tmp_path, raw)
        raw["features"][field] = []
    raw["housekeeping"] = {"framework_version": "0.1.0"}
    with pytest.raises(ValueError, match="housekeeping is written by resolve_config"):
        _load(tmp_path, raw)


def test_missing_entities_refused(tmp_path: Path, raw: dict) -> None:
    """A use case lists at least one entity (D-034)."""
    raw["entities"] = {}
    assert "entities" in _error(tmp_path, raw)


def test_negative_downsampling_needs_a_binary_target(tmp_path: Path, raw: dict) -> None:
    """Regression has no positives to keep: it samples clients (D-117)."""
    raw["task"] = "regression"
    raw["data"]["target"] = {"rule": "forward_sum", "column": "spend_cc_vol"}
    raw["training"]["sampling"] = {"method": "negative_downsampling", "keep_fraction": 0.2}
    assert "needs a binary target" in _error(tmp_path, raw)
    raw["training"]["sampling"] = {"method": "client_sample", "share": 0.5}
    assert _load(tmp_path, raw).training.sampling.share == 0.5


def test_source_entry_with_own_keys_loads_and_a_plain_name_stays_a_string(
    tmp_path: Path, raw: dict
) -> None:
    """A joined or target source may name its own key columns; a plain name dumps as itself, so
    the hashes and the sidecar of a config without own keys are unchanged."""
    own = {"source": "extract", "keys": {"unit_id": "customer_no"}}
    raw["entities"]["entity_a"]["sources"] = {"features": ["retail_mart", own], "targets": own}
    dumped = {**own, "keys": {"unit_id": "customer_no", "period": None}}
    sources = _load(tmp_path, raw).entities["entity_a"].sources
    assert sources.model_dump(mode="json") == {
        "features": ["retail_mart", dumped],
        "targets": dumped,
    }


@pytest.mark.parametrize(
    "features, message",
    [
        (
            [{"source": "retail_mart", "keys": {"unit_id": "id"}}],
            "'retail_mart' is the spine, keyed",
        ),
        (
            ["retail_mart", "extra", {"source": "extra", "keys": {"unit_id": "id"}}],
            r"twice: \['extra'\]",
        ),
        (["retail_mart", {"source": "extra", "keys": {}}], "'extra': keys names no column"),
    ],
    ids=["spine with own keys", "named twice", "no own key"],
)
def test_spine_with_own_keys_or_a_source_named_twice_refused(
    tmp_path: Path, raw: dict, features: list, message: str
) -> None:
    """The spine is keyed by `data.keys`, a logical source joins once, and an entry names at
    least one own key."""
    raw["entities"]["entity_a"]["sources"]["features"] = features
    assert re.search(message, _error(tmp_path, raw))


@pytest.mark.parametrize(
    "features, targets, refused",
    [
        (["retail_mart"], {"source": "retail_mart", "keys": {"period": "load_date"}}, True),
        (["retail_mart", "FS"], None, False),
        (["retail_mart", "fs"], "retail_holdings", False),
        (["retail_mart", {"source": "fs", "keys": {"unit_id": "id"}}], "fs", True),
    ],
    ids=["spine re-keyed", "no target source", "another source", "feature twin re-keyed"],
)
def test_target_source_keyed_unlike_its_feature_entry_refused(
    tmp_path: Path, raw: dict, features: list, targets: object, refused: bool
) -> None:
    """A target source that is also a feature source reads the same rows: under another period
    column it would shift the target against the features (§4.1)."""
    raw["entities"]["entity_a"]["sources"] = {"features": features, "targets": targets}
    if refused:
        assert "is also a feature source: key it exactly as" in _error(tmp_path, raw)
    else:
        _load(tmp_path, raw)


def test_eda_and_feature_checks_fields_round_trip(tmp_path: Path, raw: dict) -> None:
    """Every EDA and Feature Checks field set off its default loads as written and survives the
    JSON dump that the replay validates again."""
    raw["features"]["kinds"] = {"branch_code": "categorical", "segment_code": "numeric"}
    raw["eda"] = {
        "snapshot": date(2025, 6, 30),
        "bins": 20,
        "key_features": {"top_n": 5, "include": ["age"], "max_correlation": 0.8},
    }
    nulls = {"missing_min": 0.3}  # the other parameter keeps its default
    raw["feature_checks"]["quality"] = {"max_levels": 30, "nulls_may_be_zeros": nulls}
    raw["time"]["validation_period"] = None
    cfg = _load(tmp_path, raw)
    assert cfg.features.kinds == {"branch_code": "categorical", "segment_code": "numeric"}
    assert cfg.eda.model_dump(mode="json") == {
        "snapshot": "2025-06-30",
        "bins": 20,
        "key_features": {"top_n": 5, "include": ["age"], "max_correlation": 0.8},
    }
    quality = cfg.feature_checks.quality
    assert (quality.max_levels, quality.dominant_share_max) == (30, 0.99)
    assert quality.nulls_may_be_zeros.model_dump() == {"missing_min": 0.3, "zero_share_max": 0.005}
    stability = cfg.feature_checks.stability
    assert (stability.psi_note_min, stability.psi_max) == (0.10, 0.25)  # the example's `{}`
    assert cfg.time.validation_period is None
    assert UseCaseConfig.model_validate(cfg.model_dump(mode="json")) == cfg


def test_feature_checks_left_out_runs_every_step_with_its_defaults(
    tmp_path: Path, raw: dict
) -> None:
    """Without the section, all five steps run with the finding table's defaults."""
    del raw["feature_checks"]
    checks = _load(tmp_path, raw).feature_checks
    assert checks == EVERY_CHECK
    assert (checks.leakage.concordance_max, checks.stability.psi_max) == (0.80, 0.25)
    assert checks.stability.psi_note_min == 0.10
    assert checks.quality.nulls_may_be_zeros.zero_share_max == 0.005


def test_step_left_out_of_a_present_mapping_is_not_run(tmp_path: Path, raw: dict) -> None:
    """A present mapping runs only the steps it names, each with its defaults filled (V6)."""
    raw["feature_checks"] = {"leakage": {"concordance_max": 0.9}}
    checks = _load(tmp_path, raw).feature_checks
    assert (checks.leakage.concordance_max, checks.leakage.rare_effect_max) == (0.9, 0.8)
    assert checks.leakage.dominant_share_min == 0.90
    left_out = [checks.quality, checks.time_alignment, checks.stability, checks.redundancy]
    assert left_out == [None] * 4


@pytest.mark.parametrize(
    ("step", "leaf", "value"),
    [("leakage", "dominant_share_min", 0.5), ("leakage", "dominant_share_min", 1.0),
     ("leakage", "rare_effect_max", 0.0), ("leakage", "rare_effect_max", 5.0),
     ("stability", "concordance_range_min", 2.01), ("stability", "concordance_range_floor", 1.01)],
)  # fmt: skip
def test_feature_checks_leaves_refuse_values_outside_their_bounds(
    tmp_path: Path, raw: dict, step: str, leaf: str, value: float
) -> None:
    """A dominant value must hold more than half of the filled rows and less than all of them,
    the rare effect (Cohen's h or d) bound is positive, the relative concordance range is at
    most 2 (from the full signal to its mirror image) and its absolute floor at most 1."""
    raw["feature_checks"] = {step: {leaf: value}}
    assert leaf in _error(tmp_path, raw)


def test_present_mapping_naming_no_step_refused(tmp_path: Path, raw: dict) -> None:
    """`feature_checks: {}` would run no check at all (§4.5): refused naming the five steps."""
    raw["feature_checks"] = {}
    message = _error(tmp_path, raw)
    assert "must name at least one step" in message
    assert "quality, leakage, time_alignment, stability, redundancy" in message


def test_nulls_informative_min_must_lie_below_the_leak_bound(tmp_path: Path, raw: dict) -> None:
    """With both steps run, the note's floor above the leak flag's bound is refused naming both
    values; the default pair loads."""
    raw["feature_checks"] = {"quality": {}, "leakage": {}}
    checks = _load(tmp_path, raw).feature_checks
    assert (checks.quality.nulls_informative_min, checks.leakage.null_concordance_max) == (
        0.55,
        0.70,
    )
    raw["feature_checks"] = {
        "quality": {"nulls_informative_min": 0.9},
        "leakage": {"null_concordance_max": 0.6},
    }
    message = _error(tmp_path, raw)
    assert "nulls_informative_min 0.9 must be below" in message
    raw["feature_checks"] = {"quality": {"nulls_informative_min": 0.75}}
    assert "must be below feature_checks.leakage.null_concordance_max 0.7" in _error(tmp_path, raw)
    assert "null_concordance_max 0.6" in message


def test_psi_note_min_above_psi_max_refused(tmp_path: Path, raw: dict) -> None:
    """The PSI note's floor above the flag's bound is refused naming both leaves and values; equal
    loads (the note then never fires)."""
    raw["feature_checks"]["stability"] = {"psi_note_min": 0.3, "psi_max": 0.2}
    message = _error(tmp_path, raw)
    assert "feature_checks.stability.psi_note_min 0.3 must be at most" in message
    assert "feature_checks.stability.psi_max 0.2" in message
    raw["feature_checks"]["stability"] = {"psi_note_min": 0.25}
    assert _load(tmp_path, raw).feature_checks.stability.psi_note_min == 0.25


def test_unknown_step_or_parameter_refused_naming_it(tmp_path: Path, raw: dict) -> None:
    """A misspelt parameter or a step that doesn't exist fails by its path."""
    raw["feature_checks"]["stability"]["psi_maximum"] = 0.2
    raw["feature_checks"]["eligibility_constant"] = {}
    message = _error(tmp_path, raw)
    assert "feature_checks.stability.psi_maximum" in message
    assert "feature_checks.eligibility_constant" in message


def test_retired_eda_and_feature_checks_fields_refused_naming_them(
    tmp_path: Path, raw: dict
) -> None:
    """`feature_checks.steps` and `eda.chart_sample_share` went in place, with no migration
    (D-136): an old config fails naming them."""
    raw["feature_checks"] = {"steps": [{"name": "quality", "params": {}}]}
    raw["eda"]["chart_sample_share"] = None
    message = _error(tmp_path, raw)
    assert "feature_checks.steps" in message and "eda.chart_sample_share" in message


def test_snapshot_is_held_as_its_period_end(tmp_path: Path, raw: dict) -> None:
    """`last` resolves to the window's last period; a month written as its first day is held as
    its last, and any other day is a likely typo."""
    assert snapshot_period(_load(tmp_path, raw)) == date(2025, 8, 31)
    raw["eda"]["snapshot"] = date(2025, 6, 1)
    cfg = _load(tmp_path, raw)
    assert cfg.eda.snapshot == snapshot_period(cfg) == date(2025, 6, 30)
    raw["eda"]["snapshot"] = date(2025, 6, 15)
    assert "eda.snapshot 2025-06-15 must be the first or the last day of a month" in _error(
        tmp_path, raw
    )


@pytest.mark.parametrize(("snapshot", "label"), [(date(2025, 9, 1), "2025-09"),
                                                 (date(2025, 2, 28), "2025-02")])  # fmt: skip
def test_snapshot_outside_the_window_refused(
    tmp_path: Path, raw: dict, snapshot: date, label: str
) -> None:
    """A snapshot after the window's last or before its first period fails naming both."""
    raw["eda"]["snapshot"] = snapshot
    message = _error(tmp_path, raw)
    assert f"eda.snapshot {label} is outside the observation window 2025-03 … 2025-08" in message


def test_weekly_snapshot_compares_by_period_index(tmp_path: Path, raw: dict) -> None:
    """Any day of the window's last week is inside it; the next Monday is the next week (T19)."""
    raw["time"]["period"] = "week"
    raw["time"]["observation_window"] = {"first": date(2025, 3, 5), "last": date(2025, 8, 13)}
    raw["time"]["validation_period"] = date(2025, 9, 15)
    raw["eda"]["snapshot"] = date(2025, 8, 16)
    assert _load(tmp_path, raw).eda.snapshot == date(2025, 8, 17)
    raw["eda"]["snapshot"] = date(2025, 8, 18)
    assert "eda.snapshot 2025-W34 is outside" in _error(tmp_path, raw)


def test_bins_null_turns_binning_off_and_one_bin_is_refused(tmp_path: Path, raw: dict) -> None:
    """`null` makes every value its own bin; one bin would hold everything."""
    raw["eda"]["bins"] = None
    assert _load(tmp_path, raw).eda.bins is None
    raw["eda"]["bins"] = 1
    assert "eda.bins" in _error(tmp_path, raw)


def test_validation_period_null_is_an_eda_only_config(tmp_path: Path, raw: dict) -> None:
    """`null` is accepted and skips the v rules; the line itself stays required."""
    raw["time"]["validation_period"] = None
    assert _load(tmp_path, raw).time.validation_period is None
    del raw["time"]["validation_period"]
    message = _error(tmp_path, raw)
    assert "time.validation_period" in message and "Field required" in message


def test_kind_override_must_be_numeric_or_categorical(tmp_path: Path, raw: dict) -> None:
    """A kind other than the two fails naming its column."""
    raw["features"]["kinds"] = {"branch_code": "categorical", "age": "integer"}
    message = _error(tmp_path, raw)
    assert "features.kinds.age" in message and "features.kinds.branch_code" not in message


def _regression(raw: dict) -> dict:
    """The example's raw dict as a regression use case on the card spend."""
    raw["task"] = "regression"
    raw["data"]["target"] = {"rule": "forward_sum", "column": "spend_cc_vol"}
    return raw


def test_modelling_fields_load_with_their_defaults(tmp_path: Path, raw: dict) -> None:
    """The sections left out take every modelling default; the task-decided nulls are filled from
    the binary probability decision."""
    del raw["training"], raw["evaluation"], raw["decision"]["baselines"]
    cfg = _load(tmp_path, raw)
    training = cfg.training
    assert cfg.decision.baselines == ["population_base_rate", "single_feature"]
    assert cfg.features.order == {}
    assert training.estimator_list == ["lgbm", "xgboost", "xgb_limitdepth", "catboost"]
    assert (training.trials, training.folds, training.fold_repeats) == (None, 5, 1)
    assert (training.objective, training.tweedie_variance_power) == ("log_loss", None)
    assert (training.monotone, training.search_space) == ({}, {})
    assert training.selection.model_dump() == {
        "cluster": True, "floor_z": 2.0, "prune": True, "protect": []
    }  # fmt: skip
    assert training.categoricals.model_dump() == {"min_level_client_count": 50,
                                                  "unordered": "native"}  # fmt: skip
    assert (cfg.decision.metric, training.calibration.method) == ("log_loss", "platt")
    assert cfg.evaluation.skip_views == []
    assert cfg.evaluation.intervals.model_dump() == {"replicates": 200, "level": 0.95}


@pytest.mark.parametrize(
    ("decision", "metric", "calibration"),
    [("probability", "log_loss", "platt"), ("threshold", "log_loss", "none"),
     ("ranking", "roc_auc", "none"), ("top_n", "roc_auc", "none")],
)  # fmt: skip
def test_binary_nulls_follow_the_decision(
    tmp_path: Path, raw: dict, decision: str, metric: str, calibration: str
) -> None:
    """The metric and the calibration come from the decision type (D-049)."""
    raw["decision"] = {"type": decision, "n": 500 if decision == "top_n" else None}
    cfg = _load(tmp_path, raw)
    assert (cfg.decision.metric, cfg.training.calibration.method) == (metric, calibration)


@pytest.mark.parametrize(
    ("objective", "power", "calibration"),
    [(None, None, "none"), ("tweedie", 1.5, "mean"), ("poisson", None, "mean"),
     ("huber", None, "none")],
)  # fmt: skip
def test_regression_nulls_follow_the_objective(
    tmp_path: Path, raw: dict, objective: str | None, power: float | None, calibration: str
) -> None:
    """Regression's metric is rmse whatever the objective; the power is filled under tweedie and
    the calibration is `mean` under tweedie and poisson."""
    raw = _regression(raw)
    raw["training"]["objective"] = objective
    training = _load(tmp_path, raw).training
    assert (training.objective or "", training.tweedie_variance_power) == (
        objective or "squared_error",
        power,
    )
    assert training.calibration.method == calibration


def test_modelling_fields_round_trip(tmp_path: Path, raw: dict) -> None:
    """Every modelling field set off its default loads as written and survives the JSON dump that
    the replay validates again."""
    raw["decision"]["baselines"] = [
        "population_base_rate", {"previous_model": "old_score"},
        {"historic_predicted_rate": "campaign_rate"},
    ]  # fmt: skip
    raw["features"]["order"] = {"risk_band": ["low", "medium", "high"]}
    range_leaf = {"low": 8, "high": 127, "log": True, "integer": True, "start": 31}
    raw["training"].update(
        estimator_list=["lgbm", "catboost"], trials={"lgbm": 30, "catboost": 10}, folds=4,
        fold_repeats=3, monotone={"income": "increasing", "risk_band": "decreasing"},
        search_space={"lgbm": {"num_leaves": range_leaf, "max_bin": {"value": 63}}},
        selection={"cluster": False, "floor_z": None, "prune": False},
        categoricals={"min_level_client_count": 20, "unordered": "codes"},
        calibration={"method": "beta"},
    )  # fmt: skip
    raw["evaluation"].update(skip_views=["reliability"], intervals={"replicates": 50})
    cfg = _load(tmp_path, raw)
    dumped = cfg.model_dump(mode="json")
    assert dumped["decision"]["baselines"] == raw["decision"]["baselines"]
    assert dumped["training"]["search_space"]["lgbm"]["num_leaves"] == range_leaf
    assert dumped["training"]["search_space"]["lgbm"]["max_bin"] == {"value": 63}
    assert dumped["training"]["calibration"] == {"method": "beta"}
    assert dumped["evaluation"]["intervals"] == {"replicates": 50, "level": 0.95}
    assert UseCaseConfig.model_validate(dumped) == cfg


def test_a_historic_predicted_rate_given_as_a_number_round_trips(tmp_path: Path, raw: dict) -> None:
    """The number form of `historic_predicted_rate` (one rate in use) loads as a number and
    survives the JSON dump; the column form is the modelling round trip's."""
    raw["decision"]["baselines"] = ["population_base_rate", {"historic_predicted_rate": 0.02}]
    cfg = _load(tmp_path, raw)
    dumped = cfg.model_dump(mode="json")
    assert dumped["decision"]["baselines"] == raw["decision"]["baselines"]
    assert UseCaseConfig.model_validate(dumped) == cfg


def test_a_task_change_on_a_dump_derives_the_filled_values_again(cfg_dump: dict) -> None:
    """A value the task filled is derived again when the dump is validated with another task; a
    value written explicitly stays (and is checked)."""
    cfg_dump["task"] = "regression"
    regression = UseCaseConfig.model_validate(cfg_dump)
    assert (regression.decision.metric, regression.training.objective) == ("rmse", "squared_error")
    assert regression.training.calibration.method == "none"
    # Why the record holds values: an edit of a filled path outside the log stays explicit.
    edited = regression.model_dump(mode="json")
    edited["training"]["objective"] = "tweedie"
    tweedie = UseCaseConfig.model_validate(edited).training
    assert (tweedie.objective, tweedie.calibration.method) == ("tweedie", "mean")
    cfg_dump["training"]["calibration"]["method"] = "beta"
    with pytest.raises(ValueError, match="'beta' is not one the regression task allows"):
        UseCaseConfig.model_validate(cfg_dump)


@pytest.fixture
def cfg_dump() -> dict:
    """The example config, loaded and dumped as the replay holds it."""
    return load_config(EXAMPLE).model_dump(mode="json")


def test_a_set_of_the_objective_refills_the_calibration(tmp_path: Path, raw: dict) -> None:
    """The replay starts from the loaded config's dump; a `set` of the objective there refills the
    calibration and the power, while the declared metric stays. A calibration set explicitly
    stays through a later objective change, and a `set` to null derives it again."""
    cfg = _load(tmp_path, _regression(raw))
    training = cfg.training
    assert (training.objective, training.calibration.method) == ("squared_error", "none")

    def resolved(*changes: tuple[str, object]) -> UseCaseConfig:
        """The config after one `set` entry per (path, value), in order."""
        entries = [
            build_entry(seq, "set", stage="training", path=path, to=value)
            for seq, (path, value) in enumerate(changes, start=1)
        ]
        return validate_raw(replay(cfg, entries), "the replay")

    tweedie = resolved(("training.objective", "tweedie")).training
    assert (tweedie.calibration.method, tweedie.tweedie_variance_power) == ("mean", 1.5)
    kept = resolved(("training.calibration.method", "none"), ("training.objective", "tweedie"))
    assert kept.training.calibration.method == "none" and kept.decision.metric == "rmse"
    back = resolved(("training.calibration.method", "none"), ("training.objective", "poisson"),
                    ("training.calibration.method", None))  # fmt: skip
    assert back.training.calibration.method == "mean"


@pytest.mark.parametrize(
    ("path", "value", "message"),
    [
        ("training.objective", "tweedie", "training.objective 'tweedie' is not one the binary"),
        ("training.calibration.method", "mean", "'mean' is not one the binary task allows"),
        ("training.calibration.method", "isotonic", "'isotonic' is not one the binary task"),
        ("training.tweedie_variance_power", 1.5, "is read only under training.objective"),
        ("training.trials", {"lgbm": 10}, "must name exactly the listed families"),
        ("training.search_space", {"rf": {}}, "training.search_space.rf"),
        ("training.folds", 1, "training.folds"),
        ("training.fold_repeats", 0, "training.fold_repeats"),
        ("training.monotone", {"income": "up"}, "training.monotone.income"),
        ("training.categoricals", {"unordered": "onehot"}, "training.categoricals.unordered"),
        ("evaluation.intervals", {"level": 1.0}, "evaluation.intervals.level"),
        ("evaluation.intervals", {"replicates": 19}, "evaluation.intervals.replicates"),
        ("training.estimator_list", ["lgbm", "catboost", "lgbm"], "repeats ['lgbm']"),
    ],
)
def test_training_and_evaluation_refusals_name_the_field(
    tmp_path: Path, raw: dict, path: str, value: object, message: str
) -> None:
    """Each value the schema or the binary task does not allow is refused naming its field."""
    *sections, leaf = path.split(".")
    node = raw
    for name in sections:
        node = node[name]
    node[leaf] = value
    assert message in _error(tmp_path, raw)


def test_search_space_of_an_unlisted_family_refused(tmp_path: Path, raw: dict) -> None:
    """An override for a family the list leaves out would never be read."""
    raw["training"].update(estimator_list=["lgbm"], search_space={"catboost": {}})
    assert "names ['catboost'], which training.estimator_list does not list" in _error(
        tmp_path, raw
    )


@pytest.mark.parametrize(
    ("leaf", "message"),
    [
        ({"low": 0.01}, "Field required"),
        ({"low": 1, "high": 9, "log": True, "integer": True, "step": 2}, "Extra inputs"),
        ({"value": 3, "low": 1}, "Extra inputs"),
        ({"low": 9, "high": 9, "log": False, "integer": True}, "low 9 must be below high 9"),
        ({"low": 0, "high": 1, "log": True, "integer": False}, "a log range needs low above 0"),
        ({"low": 1.5, "high": 9, "log": False, "integer": True}, "takes whole numbers"),
        ({"low": 4, "high": 255, "log": True, "integer": True, "start": 300},
         "start 300 lies outside 4 … 255"),
    ],
)  # fmt: skip
def test_search_space_leaf_is_a_range_or_a_constant(
    tmp_path: Path, raw: dict, leaf: dict, message: str
) -> None:
    """A leaf is `{low, high, log, integer, start}` with `start` optional, or `{value}`; anything
    else, an empty or inverted range, a log range from 0 and a start outside fail naming it."""
    raw["training"]["search_space"] = {"lgbm": {"num_leaves": leaf}}
    error = _error(tmp_path, raw)
    assert "training.search_space.lgbm.num_leaves" in error and message in error


@pytest.mark.parametrize(
    ("family", "parameter"),
    [("xgboost", "scale_pos_weight"), ("lgbm", "is_unbalance"), ("lgbm", "class_weight"),
     ("catboost", "class_weights"), ("catboost", "auto_class_weights"),
     ("xgboost", "Scale_Pos_Weight")],
)  # fmt: skip
def test_class_weights_refused_pointing_to_sampling(
    tmp_path: Path, raw: dict, family: str, parameter: str
) -> None:
    """A class weight shifts every score behind the calibration's back, whatever its case."""
    raw["training"]["search_space"] = {family: {parameter: {"value": 10}}}
    message = _error(tmp_path, raw)
    assert f"training.search_space.{family} sets ['{parameter}']" in message
    assert "sampling: {method: negative_downsampling" in message


@pytest.mark.parametrize(
    ("parameter", "message"),
    [("objective", "objective: use training.objective"),
     ("Random_State", "Random_State: use training.seed"),
     ("missing", "missing: fixed by the framework"),
     ("cat_features", "cat_features: use features.kinds")],
)  # fmt: skip
def test_parameters_the_framework_sets_refused(
    tmp_path: Path, raw: dict, parameter: str, message: str
) -> None:
    """A name `fixed_params` sets for every fit is refused in any case, naming the field to use."""
    raw["training"]["search_space"] = {"catboost": {parameter: {"value": 1}}}
    error = _error(tmp_path, raw)
    assert "training.search_space.catboost sets what the framework sets" in error
    assert message in error


@pytest.mark.parametrize(
    ("family", "parameter"),
    [("xgboost", "interaction_constraints"), ("catboost", "Ignored_Features")],
)  # fmt: skip
def test_column_positions_refused(tmp_path: Path, raw: dict, family: str, parameter: str) -> None:
    """A parameter naming columns by position is refused, in any case and with every selection
    rule off: drop and refit narrows the frame too."""
    raw["training"]["search_space"] = {family: {parameter: {"value": "[[0, 1]]"}}}
    raw["training"]["selection"] = {"cluster": False, "floor_z": None, "prune": False}
    message = _error(tmp_path, raw)
    assert f"training.search_space.{family} sets ['{parameter}']" in message
    assert "names columns by position" in message


def test_lgbm_monotone_methods_that_break_the_constraint_refused(tmp_path: Path, raw: dict) -> None:
    """`advanced` broke the constraint; `intermediate` with `colsample_bynode` falls back to
    `basic`; `intermediate` alone loads."""
    space = raw["training"]["search_space"] = {
        "lgbm": {"monotone_constraints_method": {"value": "advanced"}}
    }
    assert "advanced broke the monotone constraint" in _error(tmp_path, raw)
    space["lgbm"]["monotone_constraints_method"] = {"value": "Advanced"}
    assert "advanced broke the monotone constraint" in _error(tmp_path, raw)
    space["lgbm"]["monotone_constraints_method"] = {"low": 1, "high": 3, "log": False,
                                                    "integer": True}  # fmt: skip
    assert "names a method, written {value: intermediate}, not a range" in _error(tmp_path, raw)
    space["lgbm"]["monotone_constraints_method"] = {"value": "intermediate"}
    assert _load(tmp_path, raw).training.search_space["lgbm"]
    space["lgbm"]["colsample_bynode"] = {"value": 0.8}
    assert "fall back to basic with only a warning" in _error(tmp_path, raw)


@pytest.mark.parametrize(
    ("levels", "message"),
    [([], "features.order.risk_band is empty"),
     (["low", "high", "low"], "features.order.risk_band repeats ['low']")],
)  # fmt: skip
def test_order_list_empty_or_repeating_a_level_refused(
    tmp_path: Path, raw: dict, levels: list[str], message: str
) -> None:
    """A level's position is its code, so the list holds each level once."""
    raw["features"]["order"] = {"risk_band": levels}
    assert message in _error(tmp_path, raw)


def test_regression_choices_are_checked_against_the_task(tmp_path: Path, raw: dict) -> None:
    """A binary metric or calibration is refused for regression; the power lies in (1, 2)."""
    raw = _regression(raw)
    raw["decision"]["metric"] = "log_loss"
    assert "decision.metric 'log_loss' is not one the regression task allows" in _error(
        tmp_path, raw
    )
    raw["decision"]["metric"] = "tweedie_deviance"
    raw["training"].update(objective="tweedie", tweedie_variance_power=2.0)
    assert "training.tweedie_variance_power" in _error(tmp_path, raw)
    raw["training"]["tweedie_variance_power"] = 1.2
    cfg = _load(tmp_path, raw)
    assert cfg.training.tweedie_variance_power == 1.2
    raw["training"]["objective"] = "poisson"
    assert "leave the power null in the config file" in _error(tmp_path, raw)
    entry = build_entry(1, "set", stage="training", path="training.objective", to="poisson")
    with pytest.raises(ValueError, match="set training.tweedie_variance_power to null first"):
        replay(cfg, [entry])


def test_a_deviance_metric_needs_a_log_link_objective(tmp_path: Path, raw: dict) -> None:
    """A deviance is not defined for a prediction at or below zero, which only a log link rules
    out: the pair is refused at load instead of stopping a run mid-search. The lists agree with
    the families' links."""
    raw = _regression(raw)
    raw["decision"]["metric"] = "poisson_deviance"
    error = _error(tmp_path, raw)
    assert "'poisson_deviance' needs a training.objective of tweedie or poisson" in error
    raw["training"]["objective"] = "huber"
    assert "under 'huber' a prediction can be zero or negative" in _error(tmp_path, raw)
    for objective in LOG_LINK_OBJECTIVES:
        raw["training"]["objective"] = objective
        assert _load(tmp_path, raw).decision.metric == "poisson_deviance"
    log_links = {name for name, link in LINK_BY_OBJECTIVE.items() if link == "log"}
    assert log_links == set(LOG_LINK_OBJECTIVES)


def test_the_absolute_error_takes_no_monotone_constraint(tmp_path: Path, raw: dict) -> None:
    """`absolute_error` with a constraint is refused at load, whatever the families (T43), also
    when a `set` brings the pair about; alone it loads, and `huber` loads with the constraint."""
    raw = _regression(raw)
    raw["training"].update(objective="absolute_error", estimator_list=["catboost"])
    assert _load(tmp_path, raw).training.objective == "absolute_error"
    raw["training"]["monotone"] = {"age": "increasing"}
    error = _error(tmp_path, raw)
    assert "'absolute_error' takes no monotone constraint" in error and "['age']" in error
    raw["training"]["objective"] = "huber"
    cfg = _load(tmp_path, raw)
    entry = build_entry(1, "set", stage="training", path="training.objective", to="absolute_error")
    with pytest.raises(ValueError, match="takes no monotone constraint"):
        replay(cfg, [entry])


@pytest.mark.parametrize(
    ("section", "key", "value"),
    [("decision", "gate_metric", None), ("training.selection", "univariate_floor", 0.515),
     ("training.selection", "importance_floor", None),
     ("training.categoricals", "min_level_count", 50), ("evaluation", "views", [])],
)  # fmt: skip
def test_removed_modelling_keys_fail_as_unknown(
    tmp_path: Path, raw: dict, section: str, key: str, value: object
) -> None:
    """The modelling fields removed changed in place, with no migration (D-136): an old config
    fails naming the key."""
    node = raw
    for name in section.split("."):
        node = node[name]
    node[key] = value
    message = _error(tmp_path, raw)
    assert f"{section}.{key}" in message and "Extra inputs are not permitted" in message


def test_lifecycle_section_fails_as_unknown(tmp_path: Path, raw: dict) -> None:
    """The section returns when M2.4 gives it content; until then it is an unknown key."""
    raw["lifecycle"] = {"promotion_gate": {"min": None}}
    assert "lifecycle" in _error(tmp_path, raw)


@pytest.mark.parametrize(("level", "budget"), [("autonomous", 60), ("assisted", 200)])
def test_trial_budget_by_level(tmp_path: Path, raw: dict, level: str, budget: int) -> None:
    """60 trials at `autonomous`, 200 at `assisted` (D-132); an explicit budget stays."""
    raw["automation_level"] = level
    assert _load(tmp_path, raw).training.max_iter == budget
    raw["training"]["max_iter"] = 7
    assert _load(tmp_path, raw).training.max_iter == 7
