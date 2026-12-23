"""Training's train-split statistics and its four selection rules on constructed frames (no
Spark): a panel of clients over several periods with their `cv_fold`, a strong numeric and a
noisy copy of it in one redundancy cluster, a U-shaped numeric, pure noise, a rarely-set noise
flag, a high-cardinality noise level column and an ordered categorical; a wide frame of a few
strong and many weak features; a feature whose values are noise and whose nulls predict the
target; and a frame of seven real features beside a rarely-set flag. The floor and the pruning
are checked on a zero-heavy amount too, under regression's default objective and under Tweedie."""

from collections.abc import Callable
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest
from conftest import REGRESSION
from scipy.stats import norm
from sklearn.metrics import roc_auc_score

from core_modelling.config import UseCaseConfig
from core_modelling.model.calibration import uncalibrated
from core_modelling.model.encoder import (
    ENCODER_SCHEMA_VERSION,
    encode_frame,
    fit_encoder,
    select_encoder,
)
from core_modelling.model.families import FAMILIES
from core_modelling.run_artifacts import PRUNE_DRAWS, PRUNE_HITS
from core_modelling.statistics.concordance import concordance_se
from core_modelling.training.features import selection
from core_modelling.training.features.selection import (
    NOISE_COLUMNS,
    apply_cluster_rule,
    apply_floor,
    apply_unused_rule,
    protected_features,
    prune_by_importance,
    prune_features,
    screen_features,
    stack_rows,
)
from core_modelling.training.features.train_data import (
    TrainData,
    drop_unused_features,
    encode_and_screen,
    finish_selection,
)
from core_modelling.training.features.train_statistics import train_statistics
from core_modelling.training.fitting.fold_models import (
    FinalModel,
    features_in_model,
    fit_final_model,
    fit_fold_models,
    out_of_fold_loss,
)
from core_modelling.training.fitting.search import Search, rebuild_parameters
from core_modelling.training.fitting.search_space import family_space

CLIENTS, PERIODS, SEED = 1200, 4, 3
NUMERICS = ["strong", "strong_copy", "u_shape", "noise", "sparse_noise"]
KINDS = {**dict.fromkeys(NUMERICS, "numeric"), "level_noise": "categorical", "tier": "categorical"}
FEATURES = list(KINDS)
TIERS = ["low", "mid", "high"]
SMALL_FITS = {  # one small configuration per family, in FLAML's own parameter names
    "lgbm": {"n_estimators": 20, "num_leaves": 8, "learning_rate": 0.1},
    "xgboost": {"n_estimators": 20, "max_leaves": 8, "learning_rate": 0.1},
    "xgb_limitdepth": {"n_estimators": 20, "max_depth": 4, "learning_rate": 0.1},
    "catboost": {"n_estimators": 20, "learning_rate": 0.1},
}
TASKS = {  # each case's config sections and objective (None: the task's default)
    "binary": ({}, None),
    "regression": (REGRESSION, None),
    "tweedie": ({**REGRESSION, "decision": {"metric": "tweedie_deviance"}}, "tweedie"),
}
PANEL_OF = {"binary": "binary", "regression": "regression", "tweedie": "regression"}
ANALYSIS = pd.DataFrame(
    {
        "feature": FEATURES,
        "kind": list(KINDS.values()),
        "non_monotone": [False, False, True, False, False, False, False],
        "cluster": pd.array([1, 1, None, None, None, None, None], dtype="Int64"),
    }
)


def _panel(task: str = "binary") -> pd.DataFrame:
    """One row per client and period, the client's fold its id modulo 5: the target rises with
    `strong` and with `u_shape`'s distance from 0; every other column is noise but `tier`. The
    regression target is the binary one times a lognormal amount whose level rises with
    `strong`: zero on about two rows in three."""
    rng = np.random.default_rng(SEED)
    unit = np.repeat(np.arange(CLIENTS), PERIODS)
    n = unit.size
    strong, u_shape = rng.normal(size=n), rng.normal(size=n)
    logit = -1.0 + 1.5 * strong + 1.2 * (u_shape**2 - 1)
    levels = np.array([f"L{i}" for i in range(300)])[rng.integers(0, 300, CLIENTS)]
    frame = pd.DataFrame(
        {
            "unit_id": unit,
            "period": np.tile(
                pd.date_range("2024-01-01", periods=PERIODS, freq="MS").date, CLIENTS
            ),
            "strong": strong,
            "strong_copy": strong + rng.normal(scale=0.5, size=n),
            "u_shape": u_shape,
            "noise": rng.normal(size=n),
            "sparse_noise": (rng.random(n) < 0.02).astype(float),
            "level_noise": levels[unit],  # one level per client, about four clients per level
            "tier": np.array(TIERS)[np.digitize(strong, [-0.5, 0.5])],
            "target": (rng.random(n) < 1 / (1 + np.exp(-logit))).astype(int),
            "split": "train",
            "cv_fold": unit % 5,
        }
    )
    if task == "regression":  # drawn last, so the binary panel's draws stay as they are
        amount = np.exp(1.0 + 0.3 * strong + rng.normal(scale=0.3, size=n))
        frame["target"] = frame["target"] * amount
    return frame


def _encoded(train: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """The panel, its encoded frame and the encoder (levels kept from two clients)."""
    encoder = fit_encoder(train, FEATURES, KINDS, {"tier": TIERS}, 2, "native")
    return train, encode_frame(train, encoder)[0], encoder


@pytest.fixture(scope="module")
def data() -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """The binary panel, its encoded frame and the encoder."""
    return _encoded(_panel())


@pytest.fixture(scope="module")
def panels(data: tuple) -> dict[str, tuple[pd.DataFrame, pd.DataFrame, dict]]:
    """`data` and its regression twin, by panel (`PANEL_OF`)."""
    return {"binary": data, "regression": _encoded(_panel("regression"))}


@pytest.fixture(scope="module")
def make_cfg(variant: Callable[..., UseCaseConfig]) -> Callable[..., UseCaseConfig]:
    """The card config, or its regression case (`TASKS`), with the selection switches and the
    kept features given."""

    def make(kept: list[str] | None = None, task: str = "binary", **rules: object) -> UseCaseConfig:
        """The variant, validated."""
        sections, objective = TASKS[task]
        training = {"selection": rules} | ({"objective": objective} if objective else {})
        return variant(**sections, training=training, features={"kept": kept or []})

    return make


@pytest.fixture(scope="module")
def stats(data: tuple, make_cfg: Callable[..., UseCaseConfig]) -> pd.DataFrame:
    """The train statistics of the panel, indexed by feature."""
    return train_statistics(*data, make_cfg()).set_index("feature")


@pytest.fixture(scope="module")
def stats_by_task(
    stats: pd.DataFrame, panels: dict, make_cfg: Callable[..., UseCaseConfig]
) -> dict[str, pd.DataFrame]:
    """`stats` and the regression panel's train statistics, by task, indexed by feature."""
    regression = train_statistics(*panels["regression"], make_cfg(task="regression"))
    return {"binary": stats, "regression": regression.set_index("feature")}


def test_the_support_rule_moves_no_train_statistic(
    data: tuple, stats: pd.DataFrame, variant: Callable[..., UseCaseConfig]
) -> None:
    """`strata.min_events` greys charts only: another value leaves every train statistic,
    the cross-fitted level encoding's included, as it was."""
    other = train_statistics(*data, variant(strata={"min_events": 1000}))
    pd.testing.assert_frame_equal(other.set_index("feature"), stats)


def test_a_strong_numerics_concordance_agrees_with_the_auc(
    data: tuple, stats: pd.DataFrame
) -> None:
    """At 100 quantile bins the train concordance is the raw rows' AUC within the binning's
    tolerance, read in its direction, with an SE on effective clients."""
    train = data[0]
    row = stats.loc["strong"]
    assert row["concordance"] == pytest.approx(
        roc_auc_score(train["target"], train["strong"]), abs=0.003
    )
    assert (row["sign"], row["unavailable"], row["value"]) == (1, "", row["concordance"])
    assert 0.005 < row["se"] < 0.05
    assert stats.loc["tier", "concordance"] > 0.6  # the ordered categorical read by its code


def test_an_unordered_categorical_is_cross_fitted(data: tuple, stats: pd.DataFrame) -> None:
    """A pure-noise level column with a few clients per level looks strong when its encoding is
    read on the rows it was fitted on, and does not pass the floor cross-fitted."""
    train = data[0]
    in_sample = train.groupby("level_noise")["target"].transform("mean")
    floor = apply_floor(stats.reset_index(), ["level_noise"], [], 2.0).iloc[0]
    assert roc_auc_score(train["target"], in_sample) > floor["threshold"]
    assert floor["outcome"] == "dropped"
    assert stats.loc["level_noise", "concordance"] < 0.55


@pytest.mark.parametrize("task", ["binary", "regression"])
def test_the_floor_reads_the_best_order_for_a_non_monotone_feature(
    task: str, stats_by_task: dict[str, pd.DataFrame]
) -> None:
    """A U-shaped signal passes the floor on its best-order concordance, which the row names;
    its plain one would drop it. Whether a feature is non-monotone is decided on the train rows
    by EDA's rule, never from EDA's mark, which has seen test labels (§4.4): the statistics
    take no EDA input, mark the U shape themselves and judge plain noise on its plain
    concordance. The same holds for an amount, read by its concordance."""
    stats = stats_by_task[task]
    marked = apply_floor(stats.reset_index(), ["u_shape"], [], 2.0).iloc[0]
    assert stats.loc["u_shape", "non_monotone"]
    assert marked["value"] == stats.loc["u_shape", "concordance_best_order"]
    assert (marked["outcome"], marked["cleared_by"]) == ("passed", "concordance_best_order")
    plain = stats.reset_index().assign(value=stats["concordance"].to_numpy())
    assert apply_floor(plain, ["u_shape"], [], 2.0).iloc[0]["outcome"] == "dropped"
    assert not stats.loc["noise", "non_monotone"]
    assert stats.loc["noise", "value"] == stats.loc["noise", "concordance"]


def test_a_floor_drop_is_not_judged_by_the_cluster_rule(
    data: tuple, make_cfg: Callable[..., UseCaseConfig]
) -> None:
    """The floor runs first and the cluster rule judges only what it left; pruning switched off
    writes no rows."""
    cfg = make_cfg(cluster=True, floor_z=2.0, prune=False)
    final, table, _ = screen_features(*data, ANALYSIS, cfg)
    assert prune_features(*data, final, cfg, 1)[0] == final
    copy = table.loc[table["feature"] == "strong_copy"]
    assert copy[["rule", "outcome", "represented_by"]].values.tolist() == [
        ["floor", "passed", None], ["cluster", "dropped", "strong"]
    ]  # fmt: skip
    cluster = table.loc[table["rule"] == "cluster"]
    assert copy["threshold"].iloc[1] == cluster.loc[cluster["feature"] == "strong", "value"].iloc[0]
    assert table["rule"].tolist() == ["floor"] * len(FEATURES) + ["cluster"] * len(cluster)
    floor_dropped = table.loc[(table["rule"] == "floor") & (table["outcome"] == "dropped")]
    assert not set(floor_dropped["feature"]) & set(cluster["feature"])
    assert final == ["strong", "u_shape", "tier"]


def test_the_floor_runs_before_the_cluster_rule(
    make_cfg: Callable[..., UseCaseConfig], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A cluster whose strongest member fails the floor keeps a member that passes it: `loud`
    (the higher value, a wide SE) fails the floor, so the cluster rule finds `steady` alone.
    The other way round the cluster rule would drop `steady` for `loud`, and the floor `loud`."""
    names = ["loud", "steady"]
    statistics = pd.DataFrame({
        "feature": names, "value": [0.56, 0.55], "se": [0.05, 0.01], "unavailable": ["", ""],
        "non_monotone": [False, False], "null_concordance": [np.nan] * 2,
        "null_se": [np.nan] * 2, "null_pattern": ["a", "b"],
    })  # fmt: skip
    monkeypatch.setattr(selection, "train_statistics", lambda *arguments: statistics)
    X = pd.DataFrame({"loud": [0.0, 1.0], "steady": [1.0, 0.0]})
    encoder = {"schema_version": ENCODER_SCHEMA_VERSION, "unordered": "native",
               "min_level_client_count": 2,
               "features": [{"name": name, "kind": "numeric"} for name in names]}  # fmt: skip
    analysis = pd.DataFrame({"feature": names, "cluster": pd.array([1, 1], dtype="Int64")})
    cfg = make_cfg(cluster=True, floor_z=2.0, prune=False)
    final, table, _ = screen_features(pd.DataFrame(), X, encoder, analysis, cfg)
    assert final == ["steady"]
    assert table[["feature", "rule", "outcome"]].values.tolist() == [
        ["loud", "floor", "dropped"], ["steady", "floor", "passed"],
        ["steady", "cluster", "passed"],
    ]  # fmt: skip


PATTERN_CASE = {  # value, null concordance, null pattern, cluster per feature
    "a": (0.56, 0.6, "p", 1), "b": (0.51, 0.6, "p", None), "c": (0.505, 0.6, "p", None),
    "d": (0.6, np.nan, "q", 1),
}  # fmt: skip


def _pattern_screen(
    make_cfg: Callable[..., UseCaseConfig],
    monkeypatch: pytest.MonkeyPatch,
    features: dict[str, tuple],
    floor_z: float | None = 2.0,
) -> tuple[list[str], pd.DataFrame]:
    """The screen's final features and its cluster rows by feature, on statistics stubbed from
    `features` (`PATTERN_CASE`'s layout, every SE 0.01): in `PATTERN_CASE` `a`, `b` and `c`
    share a null pattern that clears the floor, only `a` passes it on its value, and `a` sits in
    one cluster with the stronger `d`."""
    names = list(features)
    value, null_concordance, null_pattern, cluster = map(list, zip(*features.values(), strict=True))
    statistics = pd.DataFrame({
        "feature": names, "value": value, "se": [0.01] * len(names),
        "unavailable": [""] * len(names), "non_monotone": [False] * len(names),
        "null_concordance": null_concordance, "null_se": [0.01] * len(names),
        "null_pattern": null_pattern,
    })  # fmt: skip
    monkeypatch.setattr(selection, "train_statistics", lambda *arguments: statistics)
    X = pd.DataFrame(0.0, index=[0, 1], columns=names)
    encoder = {"schema_version": ENCODER_SCHEMA_VERSION, "unordered": "native",
               "min_level_client_count": 2,
               "features": [{"name": name, "kind": "numeric"} for name in names]}  # fmt: skip
    analysis = pd.DataFrame({"feature": names, "cluster": pd.array(cluster, dtype="Int64")})
    cfg = make_cfg(cluster=True, floor_z=floor_z, prune=False)
    final, table, _ = screen_features(pd.DataFrame(), X, encoder, analysis, cfg)
    return final, table.loc[table["rule"] == "cluster"].set_index("feature")


def test_a_null_pattern_the_floor_cleared_survives_the_cluster_rule(
    make_cfg: Callable[..., UseCaseConfig], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The floor drops `b` and `c` for `a`, the member of their pattern that passed on its value;
    the cluster rule would then drop `a` for `d`, losing the pattern, so `a` passes there,
    `cleared_by` `null_pattern` at `d`'s value."""
    final, cluster = _pattern_screen(make_cfg, monkeypatch, PATTERN_CASE)
    assert final == ["a", "d"]
    assert cluster.loc["a", ["outcome", "cleared_by", "threshold"]].tolist() == [
        "passed", "null_pattern", 0.6
    ]  # fmt: skip


def test_a_member_that_cleared_the_floor_on_its_nulls_survives_the_cluster_rule(
    make_cfg: Callable[..., UseCaseConfig], monkeypatch: pytest.MonkeyPatch
) -> None:
    """`x` fails the floor on its value and passes on its nulls; the cluster rule would drop it
    for `y`, so it passes there, `cleared_by` `null_pattern`."""
    features = {"x": (0.51, 0.6, "p", 1), "y": (0.6, np.nan, "q", 1)}
    final, cluster = _pattern_screen(make_cfg, monkeypatch, features)
    assert final == ["x", "y"]
    assert cluster.loc["x", ["outcome", "cleared_by"]].tolist() == ["passed", "null_pattern"]


def test_a_null_pattern_that_survives_through_another_member_changes_nothing(
    make_cfg: Callable[..., UseCaseConfig], monkeypatch: pytest.MonkeyPatch
) -> None:
    """`e` of the same pattern passes alone, so the cluster rule drops `a` for `d` as usual."""
    features = {**PATTERN_CASE, "e": (0.55, 0.6, "p", None)}
    final, cluster = _pattern_screen(make_cfg, monkeypatch, features)
    assert final == ["d", "e"]
    assert cluster.loc["a", ["outcome", "represented_by"]].tolist() == ["dropped", "d"]
    assert cluster["cleared_by"].isna().all()


def test_cluster_mates_that_passed_the_floor_on_their_values_are_clustered_as_usual(
    make_cfg: Callable[..., UseCaseConfig], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two cluster mates pass the floor on their values, each alone in a null pattern that
    clears it: the floor promised no pattern, so the cluster rule drops the weaker."""
    features = {"short": (0.56, 0.6, "p", 1), "long": (0.6, 0.6, "q", 1)}
    final, cluster = _pattern_screen(make_cfg, monkeypatch, features)
    assert final == ["long"]
    assert cluster.loc["short", ["outcome", "represented_by"]].tolist() == ["dropped", "long"]
    assert cluster["cleared_by"].isna().all()


def test_without_the_floor_no_null_pattern_is_kept_by_the_cluster_rule(
    make_cfg: Callable[..., UseCaseConfig], monkeypatch: pytest.MonkeyPatch
) -> None:
    """With the floor off no pattern was cleared, so `a` is dropped for `d` like any member."""
    final, cluster = _pattern_screen(make_cfg, monkeypatch, PATTERN_CASE, None)
    assert final == ["b", "c", "d"]
    assert cluster.loc["a", ["outcome", "represented_by"]].tolist() == ["dropped", "d"]
    assert cluster["cleared_by"].isna().all()


def _prune(
    train: pd.DataFrame,
    X: pd.DataFrame,
    encoder: dict,
    names: list[str],
    protected: list[str],
    cfg: UseCaseConfig,
) -> pd.DataFrame:
    """`prune_by_importance`'s rows on the panel's columns `names`, its clients by `unit_id`."""
    rows, _ = prune_by_importance(
        X[names], train["target"].to_numpy(), train[["cv_fold"]], train["unit_id"].to_numpy(),
        select_encoder(encoder, names), protected, cfg, 1,
    )  # fmt: skip
    return rows


def test_a_protected_feature_is_measured_and_never_dropped(
    data: tuple, stats: pd.DataFrame, make_cfg: Callable[..., UseCaseConfig]
) -> None:
    """The protected set is the kept features, then `training.selection.protect`. Each rule
    shows a protected feature's value and marks it `protected` where it would drop it; in a
    cluster the strongest member represents it and a weaker protected member stays beside it,
    with two protected members likewise."""
    assert protected_features(make_cfg(kept=["noise"], protect=["tier", "noise"])) == [
        "noise", "tier"
    ]  # fmt: skip
    statistics = stats.reset_index()
    assert stats.loc["strong", "value"] > stats.loc["strong_copy", "value"]
    cluster = apply_cluster_rule(statistics, ANALYSIS, FEATURES, ["strong_copy"], [])
    cluster = cluster.set_index("feature")
    assert cluster.loc[["strong", "strong_copy"], "outcome"].tolist() == ["passed", "protected"]
    assert cluster.loc["strong_copy", "threshold"] == stats.loc["strong", "value"]
    protected = ["strong", "strong_copy"]
    both = apply_cluster_rule(statistics, ANALYSIS, FEATURES, protected, [])
    assert both.set_index("feature").loc[["strong", "strong_copy"], "outcome"].tolist() == [
        "passed", "protected"
    ]  # fmt: skip
    floor = apply_floor(statistics, ["noise"], ["noise"], 2.0).iloc[0]
    assert (floor["outcome"], floor["value"]) == ("protected", stats.loc["noise", "value"])
    pruned = _prune(*data, ["strong", "sparse_noise"], ["sparse_noise"], make_cfg())
    assert pruned.set_index("feature").loc["sparse_noise", "outcome"] == "protected"


@pytest.mark.parametrize("task", list(TASKS))
def test_pruning_drops_what_the_best_noise_column_beats(
    task: str, panels: dict, make_cfg: Callable[..., UseCaseConfig]
) -> None:
    """A rarely-set flag beats the best noise column in fewer than half the draws and is
    dropped; the real features beat it in every draw. The rows name the frame's features only,
    each against the one mean best noise share, with both hit counts."""
    names = ["strong", "u_shape", "sparse_noise"]
    rows = _prune(*panels[PANEL_OF[task]], names, [], make_cfg(task=task))
    assert rows["feature"].tolist() == names
    assert rows["outcome"].tolist() == ["passed", "passed", "dropped"]
    assert rows["hits"].tolist()[:2] == [PRUNE_DRAWS, PRUNE_DRAWS]
    assert rows["hits"].iloc[2] < PRUNE_HITS
    assert rows["client_hits"].between(0, PRUNE_DRAWS).all()
    assert rows["threshold"].nunique() == 1
    assert rows["value"].iloc[2] <= rows["threshold"].iloc[0] < rows["value"].iloc[0]


RARE_NAMES = [*(f"w{i}" for i in range(7)), "rare"]


def _rare_frame(task: str, effect: float) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """1,500 clients over four periods: seven real numerics (one strong, six weak) and `rare`, a
    flag set on 0.5% of the rows that moves the log-odds by `effect` (0: pure noise); the binary
    target, or for regression that target times a lognormal amount. Returns the frame with its
    target, `cv_fold` and `unit_id`, the encoded frame and its encoder."""
    rng = np.random.default_rng(SEED)
    unit = np.repeat(np.arange(1500), 4)
    real = rng.normal(size=(unit.size, 7))
    rare = (rng.random(unit.size) < 0.005).astype(float)
    logit = -1.5 + real @ np.array([1.2] + [0.3] * 6) + effect * rare
    target = (rng.random(unit.size) < 1 / (1 + np.exp(-logit))).astype(int)
    if PANEL_OF[task] == "regression":
        target = target * np.exp(1.0 + 0.3 * real[:, 0])
    X = pd.DataFrame(real, columns=RARE_NAMES[:7]).assign(rare=rare)
    encoder = {"schema_version": ENCODER_SCHEMA_VERSION, "unordered": "native",
               "min_level_client_count": 2,
               "features": [{"name": name, "kind": "numeric"} for name in RARE_NAMES]}  # fmt: skip
    return X.assign(target=target, cv_fold=unit % 5, unit_id=unit), X, encoder


@pytest.mark.parametrize("task", list(TASKS))
def test_a_pure_noise_rare_flag_is_dropped(
    task: str, make_cfg: Callable[..., UseCaseConfig]
) -> None:
    """A flag on 0.5% of the rows without any effect beats the best noise column in fewer than
    `PRUNE_HITS` draws and is dropped; the seven real features stay."""
    cfg = make_cfg(task=task, cluster=False, floor_z=None, prune=True)
    final, table, empty_draws = prune_features(*_rare_frame(task, 0.0), RARE_NAMES, cfg, 1)
    rare = table.set_index("feature").loc["rare"]
    assert rare["hits"] < PRUNE_HITS and rare["outcome"] == "dropped"
    assert final == RARE_NAMES[:7] and empty_draws == {"row": 0, "client": 0}


def test_bad_inputs_and_an_emptied_list_fail_loud(
    data: tuple, make_cfg: Callable[..., UseCaseConfig]
) -> None:
    """A train row without a client fold is refused, and a rule of the screen that drops every
    feature names itself: the screen fits no model, so Training refuses there, before it takes
    a run number (the end-to-end check is `test_training.py`'s)."""
    train, X, encoder = data
    unfolded = train.assign(cv_fold=train["cv_fold"].astype("Int64").mask(train.index == 0))
    with pytest.raises(ValueError, match="cv_fold"):
        train_statistics(unfolded, X, encoder, make_cfg())
    with pytest.raises(ValueError, match="the floor rule left no feature"):
        screen_features(*data, ANALYSIS, make_cfg(floor_z=50.0))


def test_select_features_returns_the_encoders_order_without_noise(
    data: tuple, make_cfg: Callable[..., UseCaseConfig]
) -> None:
    """Every rule on: the final features keep the encoder's order, a kept feature stays, and no
    noise column appears in any returned table."""
    cfg = make_cfg(kept=["noise"], cluster=True, floor_z=2.0, prune=True)
    screened, _, _ = encode_and_screen(data[0], data[2], ANALYSIS, cfg)
    selected, _, _ = finish_selection(data[0], data[2], screened, cfg, 1)
    final, table, statistics = list(selected.X.columns), selected.selection, selected.statistics
    assert final == [name for name in FEATURES if name in final]
    assert "noise" in final and "strong_copy" not in final
    returned = {*final, *table["feature"], *statistics["feature"]}
    assert not returned & set(NOISE_COLUMNS)
    assert set(table["rule"]) == {"cluster", "floor", "prune"}


def test_a_nan_statistic_never_clears_the_floor() -> None:
    """A concordance or an SE that came out NaN without a reason is no evidence: the feature is
    dropped, never passed by a comparison with NaN."""
    statistics = pd.DataFrame(
        {"feature": ["nan_value", "nan_se"], "value": [np.nan, 0.9], "se": [0.01, np.nan],
         "unavailable": ["", ""], "non_monotone": [False, False],
         "null_concordance": [np.nan, np.nan], "null_se": [np.nan, np.nan],
         "null_pattern": ["a", "b"]}
    )  # fmt: skip
    rows = apply_floor(statistics, ["nan_value", "nan_se"], [], 2.0)
    assert rows["outcome"].tolist() == ["dropped", "dropped"]
    assert rows["cleared_by"].isna().all()


def _wide_frame(rows: int = 30000, weak: int = 47) -> tuple[pd.DataFrame, np.ndarray, pd.DataFrame]:
    """One row per client, a 15% event rate, three strong features (single-feature AUC 0.65)
    and `weak` weak ones (0.53), each drawn given the target as N(mu · y, 1) and so each
    carrying signal of its own; the client folds by row."""
    rng = np.random.default_rng(0)
    aucs = [0.65] * 3 + [0.53] * weak
    names = [f"strong_{i}" for i in range(3)] + [f"weak_{i}" for i in range(weak)]
    y = (rng.random(rows) < 0.15).astype(int)
    shift = np.outer(y, np.sqrt(2) * norm.ppf(aucs))
    X = pd.DataFrame(rng.standard_normal((rows, len(aucs))) + shift, columns=names)
    return X, y, pd.DataFrame({"cv_fold": np.arange(rows) % 5})


def test_pruning_on_a_wide_frame_compares_with_noise_and_keeps_every_real_feature(
    make_cfg: Callable[..., UseCaseConfig],
) -> None:
    """With more columns than the search's start model can split, its noise columns got no
    split and every unsplit real feature was dropped. The pruning model sized to the frame
    offers each column to about ten trees: the noise columns get splits, so the features are
    compared with noise, and none of the fifty real features is pruned."""
    X, y, folds = _wide_frame()
    names = list(X.columns)
    encoder = {"schema_version": ENCODER_SCHEMA_VERSION, "unordered": "native",
               "min_level_client_count": 2,
               "features": [{"name": name, "kind": "numeric"} for name in names]}  # fmt: skip
    rows, empty = prune_by_importance(X, y, folds, np.arange(len(X)), encoder, [], make_cfg(), 1)
    assert (rows["threshold"] > 0).all() and empty == {"row": 0, "client": 0}
    assert rows["outcome"].eq("passed").all()


def test_a_best_noise_share_of_zero_prunes_nothing_and_warns(
    data: tuple, make_cfg: Callable[..., UseCaseConfig], monkeypatch: pytest.MonkeyPatch
) -> None:
    """When no noise column got a split, the draw compared nothing with noise: a feature without
    a split either is not pruned, every `prune` row passes at a threshold of 0, and the run's
    warning says in how many of the draws it happened."""

    def without_noise_splits(*arguments: object) -> tuple[np.ndarray, np.ndarray]:
        """The fold models, with no contribution from the noise columns nor `sparse_noise`."""
        margins, parts = fit_fold_models(*arguments)
        columns = list(arguments[0].columns)
        unsplit = [columns.index(n) for n in [*NOISE_COLUMNS, "sparse_noise"] if n in columns]
        parts[:, unsplit] = 0.0
        return margins, parts

    monkeypatch.setattr(selection, "fit_fold_models", without_noise_splits)
    cfg = make_cfg(cluster=False, floor_z=None, prune=True)
    screened, _, _ = encode_and_screen(data[0], data[2], ANALYSIS, cfg)
    selected, _, notes = finish_selection(data[0], data[2], screened, cfg, 1)
    pruned = selected.selection
    assert list(selected.X.columns) == FEATURES
    assert pruned["outcome"].eq("passed").all() and pruned["threshold"].eq(0).all()
    assert [warning["code"] for warning in notes] == ["pruning_without_yardstick"]
    assert notes[0]["values"]["empty_draws"] == {"row": PRUNE_DRAWS, "client": PRUNE_DRAWS}


def test_pruning_that_would_drop_every_feature_fails_loud(
    data: tuple, make_cfg: Callable[..., UseCaseConfig], monkeypatch: pytest.MonkeyPatch
) -> None:
    """When no feature does better than the best noise column pruning refuses, unless a kept
    feature stays: it is `protected` and the others are dropped."""

    def only_noise_splits(*arguments: object) -> tuple[np.ndarray, np.ndarray]:
        """The fold models, with no contribution from any column but the noise columns."""
        margins, parts = fit_fold_models(*arguments)
        columns = list(arguments[0].columns)
        parts[:, [columns.index(n) for n in columns if n not in NOISE_COLUMNS]] = 0.0
        return margins, parts

    monkeypatch.setattr(selection, "fit_fold_models", only_noise_splits)
    names = ["strong", "u_shape"]
    with pytest.raises(ValueError, match="every feature would be dropped"):
        _prune(*data, names, [], make_cfg())
    rows = _prune(*data, names, ["strong"], make_cfg())
    assert rows["outcome"].tolist() == ["protected", "dropped"]


def test_a_feature_passes_on_seven_hits_of_ten_and_an_empty_draw_counts_as_a_hit(
    make_cfg: Callable[..., UseCaseConfig], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Stubbed shares over the ten draws: `a` beats the draw's best noise share in five draws,
    `b` in four; in the two draws whose best noise share is 0 nothing was compared, so each
    counts as a hit for both. `a` passes on seven hits, `b` is dropped on six; the row's value
    and threshold are the means over the draws."""
    best = pd.Series([0.1] * 8 + [0.0] * 2)
    shares = pd.DataFrame({"a": [0.2] * 5 + [0.05] * 3 + [0.0] * 2,
                           "b": [0.2] * 4 + [0.05] * 4 + [0.0] * 2})  # fmt: skip
    monkeypatch.setattr(selection, "_noise_shares", lambda *arguments: (shares, best))
    X = pd.DataFrame({"a": [0.0], "b": [0.0]})
    rows, empty = prune_by_importance(X, np.zeros(1), X, np.zeros(1), {}, [], make_cfg(), 1)
    assert empty == {"row": 2, "client": 2}
    assert rows["hits"].tolist() == [PRUNE_HITS, PRUNE_HITS - 1] == rows["client_hits"].tolist()
    assert PRUNE_HITS == 7 and rows["outcome"].tolist() == ["passed", "dropped"]
    assert rows["value"].tolist() == pytest.approx([0.115, 0.1])
    assert rows["threshold"].tolist() == pytest.approx([0.08, 0.08])


def _unused_case(cfg: UseCaseConfig) -> tuple[TrainData, Search, FinalModel]:
    """2,000 rows of 500 clients in five client folds: `strong` drives the target, `flat` and
    `flat_kept` are constants no model can split on; `strong` and `flat_kept` are constrained.
    The train data as `finish_selection` leaves it, a search whose best `lgbm` trial is a small
    configuration with its parameters built for this frame, and the final model fitted there."""
    rng = np.random.default_rng(SEED)
    strong = rng.normal(size=2000)
    X = pd.DataFrame({"strong": strong, "flat": 1.0, "flat_kept": 0.0})
    y = (rng.random(2000) < 1 / (1 + np.exp(1.0 - 1.5 * strong))).astype(int)
    encoder = {"schema_version": ENCODER_SCHEMA_VERSION, "unordered": "native",
               "min_level_client_count": 2,
               "features": [{"name": name, "kind": "numeric"} for name in X.columns]}  # fmt: skip
    monotone = {"strong": "increasing", "flat_kept": "increasing"}
    data = TrainData(
        X=X, y=y, folds=pd.DataFrame({"cv_fold": (np.arange(2000) // 4) % 5}), encoder=encoder,
        monotone=monotone, entered_encoder=encoder, shares=None, selection=stack_rows([]),
        statistics=None,
    )  # fmt: skip
    configuration = {"n_estimators": 20, "num_leaves": 8}
    search = Search("lgbm", {}, pd.DataFrame(), {"lgbm": family_space("lgbm", {})}, {},
                    configuration)  # fmt: skip
    search = replace(search, parameters=rebuild_parameters(search, encoder, monotone, cfg, 1))
    final = fit_final_model(X, y, "lgbm", search.parameters, cfg.task, 1)
    return data, search, final


def test_the_unused_rule_drops_a_feature_without_a_split_and_refits(
    make_cfg: Callable[..., UseCaseConfig],
) -> None:
    """The final model never splits on the constants: the unprotected `flat` is dropped, the
    protected `flat_kept` stays `protected`, `strong` passes on its gain share. The model is
    fitted again on the narrower frame, whose parameters hold one constraint per column left,
    and every feature left has a split or is protected; a model without any split fails loud."""
    cfg = make_cfg(protect=["flat_kept"], prune=True)
    data, search, final, entry = drop_unused_features(*_unused_case(cfg), cfg, 1)
    rows = data.selection.set_index("feature")
    assert rows["rule"].eq("unused").all() and rows["threshold"].eq(0.0).all()
    assert rows["outcome"].to_dict() == {
        "strong": "passed", "flat": "dropped", "flat_kept": "protected"
    }  # fmt: skip
    assert rows.loc["strong", "value"] == 1.0 and rows["hits"].isna().all()
    assert list(data.X.columns) == ["strong", "flat_kept"] == list(final.description["features"])
    assert [entry["name"] for entry in data.encoder["features"]] == ["strong", "flat_kept"]
    assert set(data.monotone) == {"strong", "flat_kept"}
    assert len(search.parameters["monotone_constraints"].split(",")) == 2
    used = features_in_model(final.description)
    assert all(used[name] or name == "flat_kept" for name in data.X.columns)
    assert entry == {"step": "selection_unused", "entered": 3, "final": 2, "dropped": ["flat"],
                     "fits": 2}  # fmt: skip
    without_split = {"features": ["a"], "gain": {"a": 0.0}, "splits": None}
    with pytest.raises(ValueError, match="would drop every feature"):
        apply_unused_rule(without_split, [])


def test_per_client_noise_is_constant_within_a_client(data: tuple) -> None:
    """Drawn per client, each noise column holds one value per client, repeated on its periods;
    drawn per row it varies within the client."""
    train, X, encoder = data
    clients = train["unit_id"].to_numpy()
    per_client, extended = selection._with_noise(X, encoder, [SEED, 0], clients)
    assert (per_client[NOISE_COLUMNS].groupby(clients).nunique() == 1).all().all()
    assert (per_client[NOISE_COLUMNS].nunique() == CLIENTS).all()
    assert [entry["name"] for entry in extended["features"]][-5:] == NOISE_COLUMNS
    per_row, _ = selection._with_noise(X, encoder, [SEED, 0])
    assert (per_row[NOISE_COLUMNS].groupby(clients).nunique() == PERIODS).all().all()


def _null_panel() -> pd.DataFrame:
    """1,500 clients over three periods: a strong numeric, and `nully`, filled for 40% of the
    clients with pure-noise values; a filled client's log-odds are 1 higher."""
    rng = np.random.default_rng(0)
    clients, periods = 1500, 3
    unit = np.repeat(np.arange(clients), periods)
    filled = (rng.random(clients) < 0.4)[unit]
    strong = rng.normal(size=unit.size)
    logit = -2.0 + strong + 1.0 * filled
    dates = pd.date_range("2024-01-01", periods=periods, freq="MS").date
    return pd.DataFrame(
        {
            "unit_id": unit,
            "period": np.tile(dates, clients),
            "strong": strong,
            "nully": np.where(filled, rng.normal(size=unit.size), np.nan),
            "target": (rng.random(unit.size) < 1 / (1 + np.exp(-logit))).astype(int),
            "cv_fold": unit % 5,
        }
    )


@pytest.mark.parametrize("family", FAMILIES)
def test_a_feature_whose_nulls_predict_the_target_passes_the_floor(
    family: str, make_cfg: Callable[..., UseCaseConfig]
) -> None:
    """The floor read the value's concordance on the known rows only and dropped a feature
    whose being filled predicts the target. It now passes on its null indicator's concordance,
    against a threshold on that statistic's own SE, and the row says so; a feature without
    nulls has no null concordance. Every family takes nulls natively and gains from it: the
    fold models' loss on grouped folds is lower with the feature than without."""
    train = _null_panel()
    names = ["strong", "nully"]
    encoder = fit_encoder(train, names, dict.fromkeys(names, "numeric"), {}, 2, "native")
    X = encode_frame(train, encoder)[0]
    statistics = train_statistics(train, X, encoder, make_cfg())
    assert np.isnan(statistics.set_index("feature").loc["strong", "null_concordance"])
    floor = apply_floor(statistics, names, [], 2.0).set_index("feature").loc["nully"]
    value = statistics.set_index("feature").loc["nully"]
    assert value["value"] < 0.5 + 2.0 * value["se"]  # the value alone would be dropped
    assert (floor["outcome"], floor["cleared_by"]) == ("passed", "null_concordance")
    assert floor["value"] == value["null_concordance"] >= floor["threshold"]
    y, folds = train["target"].to_numpy(), train[["cv_fold"]]
    losses = []
    for columns in (["strong"], names):
        chosen = select_encoder(encoder, columns)
        fixed = FAMILIES[family].fixed_params("binary", "log_loss", chosen, {}, SEED, 1, None)
        margins, _ = fit_fold_models(
            X[columns], y, folds, family, {**fixed, **SMALL_FITS[family]}, "binary"
        )
        fold = folds["cv_fold"].to_numpy()
        losses.append(
            out_of_fold_loss("log_loss", y, margins, fold, uncalibrated("log_loss"), "binary")
        )
    assert losses[1] < losses[0] - 0.005


def _floor_rows(
    train: pd.DataFrame, names: list[str], cfg: UseCaseConfig, kept: list[str] | None = None
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The train statistics of the numerics `names` and the floor's rows at z = 2, both by
    feature."""
    encoder = fit_encoder(train, names, dict.fromkeys(names, "numeric"), {}, 2, "native")
    statistics = train_statistics(train, encode_frame(train, encoder)[0], encoder, cfg)
    rows = apply_floor(statistics, names, kept or [], 2.0)
    return statistics.set_index("feature"), rows.set_index("feature")


def test_a_shared_null_pattern_clears_one_feature_not_all(
    make_cfg: Callable[..., UseCaseConfig],
) -> None:
    """Three noise features null on the same rows, whose being filled predicts the target, share
    one null indicator: the one with the highest value passes on it, the other two are dropped
    naming it, and a kept one is protected. Each alone would have passed."""
    train = _null_panel()
    train = train.assign(nully_b=train["nully"] * 0.5 + np.random.default_rng(1).normal(
        size=len(train)), nully_c=-train["nully"])  # fmt: skip
    train[["nully_b", "nully_c"]] = train[["nully_b", "nully_c"]].where(train["nully"].notna())
    names = ["nully", "nully_b", "nully_c"]
    statistics, rows = _floor_rows(train, names, make_cfg())
    assert statistics["null_pattern"].nunique() == 1
    carrier = max(names, key=lambda name: statistics.loc[name, "value"])
    assert rows.loc[carrier, "cleared_by"] == "null_concordance"
    others = [name for name in names if name != carrier]
    assert (rows.loc[others, "outcome"] == "dropped").all()
    assert (rows.loc[others, "represented_by"] == carrier).all()
    _, kept_rows = _floor_rows(train, names, make_cfg(), kept=others[:1])
    assert kept_rows.loc[others[0], "outcome"] == "protected"
    assert kept_rows.loc[others[1], "represented_by"] == carrier


def test_a_pattern_whose_group_passes_on_a_value_clears_nobody_else(
    make_cfg: Callable[..., UseCaseConfig],
) -> None:
    """When a member of the null pattern passes on its value, the pattern is in the model
    through it: a noise member null on the same rows is dropped, naming that member."""
    train = _null_panel()
    train["signal"] = train["strong"].where(train["nully"].notna())
    _, rows = _floor_rows(train, ["signal", "nully"], make_cfg())
    assert (rows.loc["signal", "outcome"], rows.loc["signal", "cleared_by"]) == (
        "passed", "concordance"
    )  # fmt: skip
    assert (rows.loc["nully", "outcome"], rows.loc["nully", "represented_by"]) == (
        "dropped", "signal"
    )  # fmt: skip


def _rare_null_frame(effect: float, seed: int) -> pd.DataFrame:
    """3,000 clients in one period, about 15% events: `rare` is noise, null on 1% of the rows,
    whose log-odds are `effect` higher."""
    rng = np.random.default_rng(seed)
    rows = 3000
    null = rng.random(rows) < 0.01
    logit = -1.7 + effect * null
    return pd.DataFrame(
        {
            "unit_id": np.arange(rows),
            "period": pd.Timestamp("2024-01-01").date(),
            "rare": np.where(null, np.nan, rng.normal(size=rows)),
            "target": (rng.random(rows) < 1 / (1 + np.exp(-logit))).astype(int),
            "cv_fold": np.arange(rows) % 5,
        }
    )


def test_a_rare_null_pattern_with_a_real_signal_passes_on_the_tie_corrected_se(
    make_cfg: Callable[..., UseCaseConfig],
) -> None:
    """A null indicator is two-valued, so its concordance's SE carries the tie correction
    `sqrt(3·p·(1 − p))`; without it, at 1% nulls, the SE was about six times too large (here
    it is floored at `SE_FLOOR`) and a real null signal was dropped. A noise feature with
    random nulls stays dropped."""
    train = _rare_null_frame(2.0, 0)
    statistics, rows = _floor_rows(train, ["rare"], make_cfg())
    row, events = statistics.loc["rare"], int(train["target"].sum())
    former = 0.5 + 2.0 * concordance_se(row["null_concordance"], events, len(train) - events)
    assert row["null_concordance"] < former  # the uncorrected SE would have dropped it
    assert (rows.loc["rare", "outcome"], rows.loc["rare", "cleared_by"]) == (
        "passed", "null_concordance"
    )  # fmt: skip
    noise = _null_panel().assign(nully=lambda f: f["nully"].sample(frac=1, random_state=0).values)
    _, rows = _floor_rows(noise, ["nully"], make_cfg())
    assert rows.loc["nully", "outcome"] == "dropped"


def test_catboosts_null_note_names_final_features_only(
    data: tuple, variant: Callable[..., UseCaseConfig]
) -> None:
    """The note on constrained features with nulls under CatBoost names the features the model
    is trained on: a constrained feature the floor dropped is left out of it."""
    train = data[0].assign(
        strong=data[0]["strong"].mask(data[0].index % 10 == 0),
        noise=data[0]["noise"].mask(data[0].index % 10 == 1),
    )
    names = ["strong", "noise"]
    encoder = fit_encoder(train, names, dict.fromkeys(names, "numeric"), {}, 2, "native")
    cfg = variant(
        training={
            "estimator_list": ["lgbm", "catboost"],
            "monotone": {"strong": "increasing", "noise": "increasing"},
            "selection": {"cluster": False, "floor_z": 2.0, "prune": False},
        }
    )
    screened, _, screen_notes = encode_and_screen(train, encoder, ANALYSIS, cfg)
    _, _, notes = finish_selection(train, encoder, screened, cfg, 1)
    assert screened.features == ["strong"]
    catboost = [w for w in [*screen_notes, *notes] if w["code"] == "constrained_nulls_in_catboost"]
    assert len(catboost) == 1 and catboost[0]["values"]["features"] == ["strong"]
