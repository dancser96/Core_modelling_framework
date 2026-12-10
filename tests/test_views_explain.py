"""Tests of the model results report's explanation views on small constructed tables, no Spark:
each view builds for both tasks, the partial dependence chart draws a numeric and a categorical,
the beeswarm's rows are seeded and capped, the waterfall labels read `feature = value`, the
statistics read the sampled rows only, a table not computed, or not whole, shows its reason,
the importance view's loss rises say which are not available and which features and families
are measurable (`views/importance.py`), and the effects view draws only the features against
EDA."""

from collections.abc import Callable
from html import escape

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import pytest
from pandas.io.formats.style import Styler

from core_modelling.config import UseCaseConfig
from core_modelling.evaluation.explanation.effects import EFFECTS, effect_table
from core_modelling.evaluation.explanation.permutation import (
    PERMUTATION_COLUMNS,
    permutation_unavailable,
)
from core_modelling.evaluation.views import explain as views
from core_modelling.evaluation.views import importance
from core_modelling.reporting.blocks import not_available
from core_modelling.reporting.explain_charts import ROW_CAP, pdp_ice_chart
from core_modelling.reporting.html import paragraph
from core_modelling.run_artifacts import DROP_REFIT_COLUMNS, TRAIN_SAMPLE, TRAINING_DROP_REFIT
from core_modelling.statistics.distributions import range_label

EDGES = np.array([1.0, 2.0, 3.0])  # numeric `a`'s buckets: < 1, [1, 2), [2, 3), ≥ 3
VIEWS = [importance.importance_view, views.beeswarm_view, views.effects_view, views.waterfalls_view,
         views.effects_all_view, views.pdp_ice_view]  # fmt: skip


def _sample(rows: int, seed: int) -> pd.DataFrame:
    """A sample in Evaluation's `contributions` shape for numeric `a` (every ninth null) and
    categorical `b`, with `base_value`, `score`, the three waterfall rows marked and every row
    `sampled` but the highest, a waterfall row outside the hashed rows."""
    rng = np.random.default_rng(seed)
    a = pd.Series(rng.uniform(0, 4, rows)).mask(np.arange(rows) % 9 == 0)
    b = pd.Series(rng.choice(["x", "y", "z"], rows)).mask(np.arange(rows) % 11 == 0)
    frame = pd.DataFrame({"a": a, "b": b, "a__contribution": rng.normal(0, 1, rows),
                          "b__contribution": rng.normal(0, 0.5, rows),
                          "base_value": -2.0})  # fmt: skip
    frame["score"] = rng.uniform(0, 1, rows)
    frame["waterfall"] = None
    frame.loc[:2, "waterfall"] = ["highest", "cut", "typical"]
    frame["sampled"] = frame["waterfall"].ne("highest")
    return frame


def _group_rows(feature: str, groups: list[str]) -> pd.DataFrame:
    """An EDA group table for `feature`: rows, support, the estimate's interval and the lift
    over a base of 0.1."""
    estimate = np.linspace(0.05, 0.2, len(groups))
    return pd.DataFrame({"feature": feature, "group": groups, "rows": 100, "support": 30.0,
                         "estimate": estimate, "low": estimate * 0.8, "high": estimate * 1.2,
                         "lift": estimate / 0.1, "insufficient": False})  # fmt: skip


def _pdp(feature: str, levels: list[str] | None) -> pd.DataFrame:
    """`partial_dependence` rows of one feature: three grid points (a categorical's `levels`),
    the mean and two ICE rows."""
    rows = []
    for point in range(3):
        value = np.nan if levels else float(point)
        level = levels[point] if levels else None
        rows.append((feature, "pdp", pd.NA, point, value, level, 0.1 * point + 0.2))
        rows += [(feature, "ice", ice, point, value, level, 0.1 * point + ice / 10)
                 for ice in (0, 4)]  # fmt: skip
    columns = ["feature", "curve", "row", "point", "value", "level", "score"]
    return pd.DataFrame(rows, columns=columns).astype({"row": "Int64"})


def _with_families(clusters: pd.DataFrame) -> pd.DataFrame:
    """A loss table: its `cluster` rows, then the same units as `family` rows, as Training and
    Evaluation write them when every family is one feature."""
    family = clusters.assign(level="family", cluster=pd.array([pd.NA] * len(clusters), "Int64"))
    return pd.concat([clusters.assign(level="cluster"), family], ignore_index=True)


def _tables(rows: int = 60, seed: int = 0) -> tuple[dict[str, pd.DataFrame], dict]:
    """Constructed tables and meta for the six views: the sample, Training's sample, the
    feature table, permutation importance, partial dependence and the effects table of `a` and
    `b` from constructed EDA groups."""
    numeric = [range_label(EDGES, 0, 1), range_label(EDGES, 2, 3), "null"]
    permutation = _with_families(pd.DataFrame({
        "cluster": pd.array([1, pd.NA], dtype="Int64"), "members": [["a"], ["b"]], "loss": 0.2,
        "loss_change": [0.02, 0.01], "loss_change_sd": [0.004, 0.012],
        "contribution_share": [0.6, 0.4],
    }))[PERMUTATION_COLUMNS]  # fmt: skip
    # `a` is relied on (shuffled 10% ± 2%) yet replaceable (dropped 0.5% ± 1%); `b` moves the
    # scores without a measurable loss when shuffled (5% ± 6%)
    drop_refit = _with_families(pd.DataFrame({
        "cluster": pd.array([1, pd.NA], dtype="Int64"), "members": [["a"], ["b"]],
        "contribution_share": [0.55, 0.45], "loss": 0.4, "loss_change": [0.002, 0.04],
        "loss_change_sd": [0.004, 0.004], "folds": 5,
    }))[DROP_REFIT_COLUMNS]  # fmt: skip
    sample = _sample(rows, seed)
    effects = effect_table(
        sample, _group_rows("a", numeric), _group_rows("b", ["x", "__other__", "null"]),
        pd.DataFrame({"feature": "a", "position": [0, 1, 2], "edge": EDGES}),
        pd.Series({"a": "numeric", "b": "categorical"}), ["a", "b"],
    )  # fmt: skip
    tables = {
        "contributions": sample,
        TRAIN_SAMPLE: _sample(rows, seed + 1).drop(columns=["score", "waterfall", "sampled"]),
        "features": pd.DataFrame({"feature": ["a", "b"], "contribution_share": [0.6, 0.4]}),
        "permutation_importance": permutation,
        TRAINING_DROP_REFIT: drop_refit,
        "partial_dependence": pd.concat([_pdp("a", None), _pdp("b", ["x", "y", "z"])]),
        EFFECTS: effects,
    }
    meta = {"choices": {"effect_features": ["a", "b"],
                        "explanation_cut": {"slice": "top 1%", "score": 0.9,
                                            "available": True, "reason": ""},
                        "permutation_rows": 400, "objective": "poisson"},
            "unavailable": {}, "row_loss": None}  # fmt: skip
    return tables, meta


def _figures(blocks: list) -> list[go.Figure]:
    """Every figure among the blocks, subsections included."""
    found = []
    for block in blocks:
        if isinstance(block, tuple):
            found += _figures(block[1])
        elif isinstance(block, go.Figure):
            found.append(block)
    return found


@pytest.mark.parametrize("view", VIEWS, ids=lambda view: view.__name__)
def test_each_view_builds_for_both_tasks(
    view: Callable[..., list], cc_config: UseCaseConfig, regression_cfg: UseCaseConfig
) -> None:
    """Every view returns blocks for a binary and a regression config, each figure with data."""
    tables, meta = _tables()
    for resolved in (cc_config, regression_cfg):
        blocks = view(tables, meta, resolved)
        assert blocks
        assert all(figure.data for figure in _figures(blocks))


def test_pdp_ice_chart_draws_numeric_and_categorical() -> None:
    """A numeric draws one partial dependence line over one ICE trace of both rows' lines, each
    ended by a gap; a categorical draws points on a category axis in grid order."""
    numeric = pdp_ice_chart(_pdp("a", None))
    ice, pdp = numeric.data
    assert pdp.mode == "lines+markers" and list(pdp.x) == [0.0, 1.0, 2.0]
    assert ice.mode == "lines" and np.isnan(np.asarray(ice.y, dtype=float)).sum() == 2
    levels = pdp_ice_chart(_pdp("b", ["x", "y", "z"]))
    assert [trace.mode for trace in levels.data] == ["markers", "markers"]
    assert levels.layout.xaxis.type == "category"
    assert list(levels.layout.xaxis.categoryarray) == ["x", "y", "z"]
    with pytest.raises(ValueError, match="one feature"):
        pdp_ice_chart(pd.concat([_pdp("a", None), _pdp("b", ["x", "y", "z"])]))


def test_beeswarm_is_seeded_and_capped(cc_config: UseCaseConfig) -> None:
    """Above the cap the beeswarm draws `ROW_CAP` rows per feature, the same rows on two calls."""
    tables, meta = _tables(rows=2000)
    first, second = (_figures(views.beeswarm_view(tables, meta, cc_config))[0] for _ in range(2))
    assert sum(len(trace.x) for trace in first.data) == ROW_CAP * 2
    for one, two in zip(first.data, second.data, strict=True):
        np.testing.assert_array_equal(one.x, two.x)


def test_waterfall_labels_read_feature_equals_value(cc_config: UseCaseConfig) -> None:
    """Each of the three waterfalls labels its bars `feature = value`, a missing value `null`."""
    tables, meta = _tables()
    figures = _figures(views.waterfalls_view(tables, meta, cc_config))
    assert len(figures) == 3
    sample = tables["contributions"]
    for figure, (_, row) in zip(figures, sample.iloc[:3].iterrows(), strict=True):
        expected = "null" if pd.isna(row["a"]) else f"{row['a']:.4g}"
        assert f"a = {expected}" in list(figure.layout.yaxis.ticktext)


def test_the_waterfalls_share_one_x_range_length_and_say_how_to_read_the_bars(
    cc_config: UseCaseConfig, regression_cfg: UseCaseConfig
) -> None:
    """Every plot's x range is as long as the others', and the view's first line reads the bars
    on the margin of the task's scale."""
    tables, meta = _tables()
    tables["contributions"].loc[0, "a__contribution"] = 5.0  # one row needs a longer range
    meta["choices"]["objective"] = "log_loss"
    blocks = views.waterfalls_view(tables, meta, cc_config)
    lengths = [fig.layout.xaxis.range[1] - fig.layout.xaxis.range[0] for fig in _figures(blocks)]
    assert lengths == pytest.approx([lengths[0]] * 3)
    assert "log-odds" in blocks[0] and "doubles the odds" in blocks[0]
    assert "probability points" in blocks[0]
    meta["choices"]["objective"] = "poisson"
    log_scale = views.waterfalls_view(tables, meta, regression_cfg)[0]
    assert "doubles the prediction" in log_scale and "poisson" in log_scale
    meta["choices"]["objective"] = "squared_error"
    identity = views.waterfalls_view(tables, meta, regression_cfg)[0]
    assert "adds its size to the prediction" in identity and "doubles" not in identity


def test_the_effect_charts_print_their_bar_numbers_at_one_size_and_name_them(
    cc_config: UseCaseConfig, regression_cfg: UseCaseConfig
) -> None:
    """The bar numbers are 9 points, each panel's x axis says what its number is, and both
    effects views open with the same line."""
    tables, meta = _tables()
    effects = tables[EFFECTS]
    tables[EFFECTS] = effects.assign(against_eda=effects["feature"] == "b",
                                     agreeing_share=0.2, opposing_share=0.5)  # fmt: skip
    for resolved, noun in ((cc_config, "positive rows"),
                           (regression_cfg, "rows with a non-zero target")):  # fmt: skip
        for view in (views.effects_view, views.effects_all_view):
            blocks = view(tables, meta, resolved)
            line = f"EDA's {noun} in the group on its snapshot period"
            assert escape(line) in _texts(blocks)
            for fig in _figures(blocks):
                assert [bar.textfont.size for bar in fig.data] == [9, 9]
                assert "the group's rows in the sample" in fig.layout.xaxis.title.text
                assert f"EDA's {noun} in the group" in fig.layout.xaxis2.title.text


def _texts(blocks: list) -> str:
    """Every paragraph among the blocks, as one text."""
    return " ".join(block for block in blocks if isinstance(block, str))


def _loss_traces(blocks: list) -> list[str]:
    """The trace names of the importance view's loss chart (its second figure)."""
    return [trace.name for trace in _figures(blocks)[1].data]


def _styled(blocks: list) -> list[str]:
    """Every table among the blocks, as HTML."""
    return [block.to_html() for block in blocks if isinstance(block, Styler)]


def test_the_importance_view_names_the_measurable_clusters(cc_config: UseCaseConfig) -> None:
    """With both loss rises, the chart draws two markers per cluster; the paragraph names `b`,
    measurable when dropped and refitted, as one the others cannot replace and not again as one
    without a measurable loss when shuffled, and never names `a`, measurable only when
    shuffled; the table shows each rise as a share of its own loss. The chart is per feature;
    with every family one feature there is no family chart, one line says so."""
    tables, meta = _tables()
    blocks = importance.importance_view(tables, meta, cc_config)
    assert len(_loss_traces(blocks)) == 2 and len(_figures(blocks)) == 2
    assert _figures(blocks)[1].layout.title.text == "Loss when a feature is shuffled or dropped"
    text = _texts(blocks)
    assert "permutation sample of 400 seeded test rows" in text
    assert "over Training&#x27;s 5 folds, its 2 largest features" in text
    assert "The others cannot replace: b." in text
    assert "No measurable loss when shuffled" not in text
    assert "replaceable" not in text and "not available" not in text
    assert blocks[-1] == paragraph(importance.FAMILIES_ALONE)
    (html,) = _styled(blocks)
    assert "10.0% ± 2.0%" in html and "0.5% ± 1.0%" in html and "members" not in html


def test_a_family_of_two_gets_its_own_chart_and_members_table(cc_config: UseCaseConfig) -> None:
    """With `c` beside `a` and `b`, the family of `a` and `c` is one row named `a + 1` in a
    second chart titled per family, under a paragraph that counts it, with a table that always
    lists the members; the feature chart keeps its three rows."""
    tables, meta = _tables()
    for name in ("contributions", TRAIN_SAMPLE):
        tables[name] = tables[name].assign(c=1.0, c__contribution=0.1)
    tables["features"] = pd.DataFrame({"feature": ["a", "b", "c"],
                                       "contribution_share": [0.5, 0.3, 0.2]})  # fmt: skip
    for name in ("permutation_importance", TRAINING_DROP_REFIT):
        clusters = tables[name].loc[lambda table: table["level"] == "cluster"]
        clusters = pd.concat([clusters, clusters.iloc[[1]].assign(members=[["c"]])])
        families = clusters.iloc[:2].assign(level="family", members=[["a", "c"], ["b"]],
                                            cluster=pd.array([pd.NA] * 2, "Int64"))  # fmt: skip
        tables[name] = pd.concat([clusters, families], ignore_index=True)
    blocks = importance.importance_view(tables, meta, cc_config)
    feature_chart, family_chart = _figures(blocks)[1:]
    assert len(feature_chart.data[0].y) == 3
    assert family_chart.layout.title.text == "Loss when a family of features is shuffled or dropped"
    assert list(family_chart.data[0].y) == ["a + 1", "b"]
    assert "Families of two or more among those Training refitted: 1, holding 2 of the 3" in (
        _texts(blocks)
    )
    family_html = _styled(blocks)[-1]
    assert ">family<" in family_html and "a, c" in family_html and ">b<" in family_html
    assert importance.FAMILIES_ALONE not in _texts(blocks)


def test_the_importance_view_without_permutation_draws_drop_and_refit_alone(
    cc_config: UseCaseConfig,
) -> None:
    """When `meta["unavailable"]` names permutation importance, a line gives Evaluation's bare
    reason once and the chart draws dropped and refitted alone; no measurable sentence needs
    the shuffled rise."""
    tables, meta = _tables()
    tables["permutation_importance"] = pd.DataFrame(columns=PERMUTATION_COLUMNS)
    reason = permutation_unavailable(pd.DataFrame({"target": [0, 0, 0]}), cc_config, "binary")
    meta["unavailable"] = {"permutation_importance": reason}
    blocks = importance.importance_view(tables, meta, cc_config)
    assert paragraph(f"Shuffled: not available: {reason}.") in blocks
    assert _loss_traces(blocks) == ["dropped and refitted (train, out of fold)"]
    assert "The others cannot replace: b." in _texts(blocks)
    assert "when shuffled" not in _texts(blocks)


def test_the_importance_view_with_one_cluster_has_no_drop_and_refit(
    cc_config: UseCaseConfig,
) -> None:
    """An empty drop and refit table reads "not available: the model has one feature cluster"
    once, with no family line, and the chart draws shuffled alone; with neither rise there is
    no loss chart."""
    tables, meta = _tables()
    tables[TRAINING_DROP_REFIT] = tables[TRAINING_DROP_REFIT].iloc[:0]
    tables["permutation_importance"] = tables["permutation_importance"].iloc[:2]
    blocks = importance.importance_view(tables, meta, cc_config)
    expected = "Dropped and refitted: not available: the model has one feature cluster."
    assert paragraph(expected) in blocks and importance.FAMILIES_ALONE not in _texts(blocks)
    assert _loss_traces(blocks) == ["shuffled (test)"]
    assert "cannot replace" not in _texts(blocks)
    meta["unavailable"] = {"permutation_importance": "one target value"}
    blocks = importance.importance_view(tables, meta, cc_config)
    assert paragraph("Shuffled: not available: one target value.") in blocks
    assert len(_figures(blocks)) == 1  # the importance bar alone


def test_a_zero_base_loss_makes_its_kind_not_available(cc_config: UseCaseConfig) -> None:
    """A permutation sample on which the model's loss is zero leaves no share: shuffled reads
    not available and is not drawn."""
    tables, meta = _tables()
    tables["permutation_importance"] = tables["permutation_importance"].assign(loss=0.0)
    blocks = importance.importance_view(tables, meta, cc_config)
    reason = "the model's loss on the permutation sample is zero"
    assert paragraph(f"Shuffled: not available: {reason}.") in blocks
    assert _loss_traces(blocks) == ["dropped and refitted (train, out of fold)"]


def test_a_list_of_names_stops_at_five() -> None:
    """A sentence names five clusters, then counts the rest."""
    names = pd.Series([f"f{i}" for i in range(7)])
    assert importance._named(names) == "f0, f1, f2, f3, f4 and 2 more"
    assert importance._named(names.iloc[:2]) == "f0, f1"


def test_a_cluster_is_named_by_its_largest_member(cc_config: UseCaseConfig) -> None:
    """A cluster of two is one row named by its largest member "+ 1", with a members column; a
    family holding every final feature has no row, and one line says so."""
    tables, meta = _tables()
    for name in ("permutation_importance", TRAINING_DROP_REFIT):
        table = tables[name]
        tables[name] = table.iloc[:1].assign(members=[["b", "a"]])
    blocks = importance.importance_view(tables, meta, cc_config)
    (html,) = _styled(blocks)
    assert "a + 1" in html and "b, a" in html
    assert blocks[-1] == paragraph(importance.ONE_FAMILY)


def test_the_effects_view_draws_only_the_features_against_eda(cc_config: UseCaseConfig) -> None:
    """None against EDA: one line counting the features compared; one against: its section
    alone, headed by its agreement, while every effect feature stays in view 15."""
    tables, meta = _tables()
    effects = tables[EFFECTS].assign(agreeing_share=0.8, opposing_share=0.1, against_eda=False)
    tables[EFFECTS] = effects.assign(
        agreeing_share=np.where(effects["feature"] == "a", np.nan, 0.8),
        opposing_share=np.where(effects["feature"] == "a", np.nan, 0.1),
    )
    (line,) = views.effects_view(tables, meta, cc_config)
    assert line == paragraph(
        "None of the 1 effect features compared runs against EDA's lift; 1 could not be compared."
    )
    b = effects["feature"] == "b"
    tables[EFFECTS] = effects.assign(
        agreeing_share=np.where(b, 0.2, 0.8), opposing_share=np.where(b, 0.5, 0.1), against_eda=b
    )
    blocks = views.effects_view(tables, meta, cc_config)
    assert [block[0] for block in blocks if isinstance(block, tuple)] == [
        "b: agrees with EDA on 20% of the sample's rows, opposes on 50%"
    ]
    every = views.effects_all_view(tables, meta, cc_config)
    assert len([block for block in every if isinstance(block, tuple)]) == 2


def test_the_partial_dependence_shows_the_features_it_left_out(cc_config: UseCaseConfig) -> None:
    """An effect feature null on every sample row is absent from the table: the view says so in
    one line and draws the others."""
    tables, meta = _tables()
    pdp = tables["partial_dependence"]
    tables["partial_dependence"] = pdp.loc[pdp["feature"] != "a"]
    meta["unavailable"] = {"partial_dependence": "null on every sample row: a"}
    blocks = views.pdp_ice_view(tables, meta, cc_config)
    assert not_available("null on every sample row: a") in blocks
    assert len(_figures(blocks)) == 1


def test_the_statistics_read_the_sampled_rows_only(cc_config: UseCaseConfig) -> None:
    """The importance and the beeswarm count the 59 sampled rows, never the highest-score row
    picked by hand; the waterfalls still draw it."""
    tables, meta = _tables()
    blocks = importance.importance_view(tables, meta, cc_config)
    assert any("Test: the 59 rows" in block for block in blocks if isinstance(block, str))
    beeswarm = views.beeswarm_view(tables, meta, cc_config)
    assert any("of the explanation sample&#x27;s 59 test rows" in block for block in beeswarm
               if isinstance(block, str))  # fmt: skip
    assert len(_figures(views.waterfalls_view(tables, meta, cc_config))) == 3
