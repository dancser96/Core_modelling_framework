"""Drop and refit on small seeded frames without Spark: a feature that alone carries signal
loses clearly more than pure noise, a feature whose noisy copy sits in another cluster loses
little, the paired spread and the fold count are as defined, the `DROP_REFIT_TOP` cap holds, a
model of one cluster gives the empty table before any fit, and every family refits without a
constrained feature and without a categorical (docs/components/training.md)."""

import time
from collections.abc import Callable

import numpy as np
import pandas as pd
import pytest
from scipy.special import expit

from core_modelling.config import UseCaseConfig
from core_modelling.model.encoder import encode_frame, fit_encoder
from core_modelling.model.families import FAMILIES
from core_modelling.run_artifacts import BASE_COLUMN, DROP_REFIT_COLUMNS
from core_modelling.statistics.losses import fold_losses
from core_modelling.training import drop_refit
from core_modelling.training.drop_refit import drop_and_refit
from core_modelling.training.fold_models import FOLD_COLUMN, fit_fold_models
from core_modelling.training.search import Search
from core_modelling.training.search_space import family_space, fit_parameters
from core_modelling.training.train_data import TrainData

ROWS, FOLDS, SEED = 4000, 5, 11
SIGNAL = ["alone", "shared", "shared_copy", "noise"]
SMALL = {  # a few small trees per family, in FLAML's own parameter names
    "lgbm": {"n_estimators": 40, "num_leaves": 8},
    "xgboost": {"n_estimators": 40, "max_leaves": 8},
    "xgb_limitdepth": {"n_estimators": 40, "max_depth": 3},
    "catboost": {"n_estimators": 40, "depth": 4},
}


def _signal_frame() -> tuple[pd.DataFrame, np.ndarray, pd.DataFrame]:
    """One row per client in five client folds: `alone` and `shared` move the log-odds by the
    same amount, `shared_copy` is `shared` with a little noise, `noise` carries nothing."""
    rng = np.random.default_rng(SEED)
    alone, shared, noise = rng.normal(size=(3, ROWS))
    X = pd.DataFrame(
        {
            "alone": alone,
            "shared": shared,
            "shared_copy": shared + 0.1 * rng.normal(size=ROWS),
            "noise": noise,
        }
    )
    y = rng.binomial(1, expit(-1.0 + alone + shared))
    return X, y, pd.DataFrame({FOLD_COLUMN: np.arange(ROWS) % FOLDS})


def _ledger(clusters: list[int | None], features: list[str]) -> pd.DataFrame:
    """The feature ledger rows the clusters are read from."""
    return pd.DataFrame({"feature": features, "cluster": pd.array(clusters, dtype="Int64")})


def _kept_model(
    X: pd.DataFrame,
    y: np.ndarray,
    folds: pd.DataFrame,
    encoder: dict,
    monotone: dict[str, str],
    family: str,
    cfg: UseCaseConfig,
) -> tuple[TrainData, Search, np.ndarray, pd.DataFrame]:
    """The train data, a search whose best trial is `SMALL[family]`, and the kept model's
    out-of-fold margins and contributions, as Training has them after its fold models."""
    training = cfg.training
    fixed = FAMILIES[family].fixed_params(
        cfg.task,
        training.objective,
        encoder,
        monotone,
        training.seed,
        1,
        training.tweedie_variance_power,
    )
    space = family_space(family, {})
    parameters = fit_parameters(fixed, space, SMALL[family])
    search = Search(family, parameters, pd.DataFrame(), {family: space}, {}, SMALL[family])
    margins, parts = fit_fold_models(X, y, folds, family, parameters, cfg.task, 1)
    contributions = pd.DataFrame(parts, columns=[*X.columns, BASE_COLUMN])
    data = TrainData(
        X=X,
        y=y,
        folds=folds,
        encoder=encoder,
        monotone=monotone,
        entered_encoder=encoder,
        shares=None,
        selection=None,
        statistics=None,
    )
    return data, search, margins, contributions


def _numeric_encoder(names: list[str]) -> dict:
    """An encoder of numerics only."""
    return {
        "schema_version": 1,
        "unordered": "native",
        "min_level_client_count": 2,
        "features": [{"name": name, "kind": "numeric"} for name in names],
    }


@pytest.fixture(scope="module")
def signal_run(variant: Callable[..., UseCaseConfig]) -> tuple:
    """The signal frame's kept LightGBM model, its table with every feature in its own
    cluster but `shared` and `shared_copy` in two, and the seconds the table took."""
    X, y, folds = _signal_frame()
    cfg = variant()
    kept = _kept_model(X, y, folds, _numeric_encoder(SIGNAL), {}, "lgbm", cfg)
    ledger = _ledger([None, 1, 2, None], SIGNAL)
    start = time.perf_counter()
    table = drop_and_refit(*kept, ledger, cfg, 1)
    return kept, ledger, cfg, table, time.perf_counter() - start


def test_what_the_others_cannot_replace_loses_most(signal_run: tuple) -> None:
    """Dropping `alone` raises the loss clearly more than dropping pure noise; dropping
    `shared`, whose copy sits in another cluster, loses little; the rows come largest share
    first, one per cluster, with the table's columns."""
    *_, table, seconds = signal_run
    print(f"drop and refit of {len(table)} clusters: {seconds:.2f} s")
    assert list(table.columns) == DROP_REFIT_COLUMNS
    by_member = {
        members[0]: row for members, row in zip(table["members"], table.itertuples(), strict=True)
    }
    assert set(by_member) == set(SIGNAL)
    alone, noise, shared = by_member["alone"], by_member["noise"], by_member["shared"]
    assert alone.loss_change > 0.02 and abs(noise.loss_change) < 0.002
    assert alone.loss_change > 10 * abs(shared.loss_change)
    assert table["contribution_share"].is_monotonic_decreasing
    assert table["contribution_share"].sum() == pytest.approx(1.0)
    assert by_member["shared"].cluster == 1 and pd.isna(by_member["alone"].cluster)


def test_the_paired_spread_and_the_folds_are_as_defined(signal_run: tuple) -> None:
    """`loss` is the kept model's mean fold loss; for a cluster, `loss_change` and its sd (ddof
    1) are those of the fold-by-fold differences of an independent refit without it; `folds`
    is K."""
    (data, search, margins, _), _, cfg, table, _ = signal_run
    fold = data.folds[FOLD_COLUMN].to_numpy()
    with_all = fold_losses(cfg.decision.metric, data.y, expit(margins), fold)
    rest = ["alone", "shared", "shared_copy"]
    without, _ = fit_fold_models(
        data.X[rest], data.y, data.folds, "lgbm", search.parameters, cfg.task, 1
    )
    change = fold_losses(cfg.decision.metric, data.y, expit(without), fold) - with_all
    row = table.loc[table["members"].map(lambda members: members == ["noise"])].iloc[0]
    assert row["loss"] == pytest.approx(with_all.mean())
    assert row["loss_change"] == pytest.approx(change.mean())
    assert row["loss_change_sd"] == pytest.approx(change.std(ddof=1))
    assert (table["folds"] == FOLDS).all() and (table["loss"] == row["loss"]).all()


def test_only_the_largest_clusters_are_refitted(
    signal_run: tuple, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With `DROP_REFIT_TOP` at two, the two clusters with the largest share are the rows."""
    kept, ledger, cfg, table, _ = signal_run
    monkeypatch.setattr(drop_refit, "DROP_REFIT_TOP", 2)
    capped = drop_and_refit(*kept, ledger, cfg, 1)
    assert capped["members"].tolist() == table["members"].tolist()[:2]


def test_one_cluster_gives_the_empty_table_before_any_fit(
    signal_run: tuple, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Dropping a model's only cluster would leave no feature: the table is empty, with its
    columns, and nothing is fitted."""
    kept, _, cfg, _, _ = signal_run

    def no_fit(*arguments: object, **keywords: object) -> None:
        """A fit that must not happen."""
        raise AssertionError("drop and refit fitted a model for a model of one cluster")

    monkeypatch.setattr(drop_refit, "fit_fold_models", no_fit)
    table = drop_and_refit(*kept, _ledger([3, 3, 3, 3], SIGNAL), cfg, 1)
    assert table.empty and list(table.columns) == DROP_REFIT_COLUMNS


@pytest.mark.parametrize("family", list(FAMILIES))
def test_every_family_refits_without_a_constrained_feature_and_a_categorical(
    family: str, variant: Callable[..., UseCaseConfig]
) -> None:
    """The kept model holds a monotone-constrained numeric and a native categorical: refitting
    without either rebuilds the family's constraint and categorical parameters for the frame
    left, so each refit runs and its loss change is finite; on the full frame they are the kept
    model's own."""
    rng = np.random.default_rng(SEED)
    n = 1500
    frame = pd.DataFrame(
        {
            "unit_id": np.arange(n),
            "rising": rng.normal(size=n),
            "region": rng.choice(list("abcd"), n),
            "other": rng.normal(size=n),
        }
    )
    effect = frame["region"].map({"a": 0.0, "b": 0.5, "c": -0.5, "d": 1.0})
    y = rng.binomial(1, expit(-1.0 + frame["rising"] + effect + 0.5 * frame["other"]))
    kinds = {"rising": "numeric", "region": "categorical", "other": "numeric"}
    encoder = fit_encoder(frame, list(kinds), kinds, {}, 2, "native")
    X = encode_frame(frame, encoder)[0]
    folds = pd.DataFrame({FOLD_COLUMN: np.arange(n) % 4})
    cfg = variant()
    kept = _kept_model(X, y, folds, encoder, {"rising": "increasing"}, family, cfg)
    data, search, _, _ = kept
    assert drop_refit._parameters(data, search, list(X.columns), cfg, 1) == search.parameters
    table = drop_and_refit(*kept, _ledger([None, None, None], list(kinds)), cfg, 1)
    assert sorted(members[0] for members in table["members"]) == sorted(kinds)
    assert np.isfinite(table["loss_change"]).all() and (table["folds"] == 4).all()
