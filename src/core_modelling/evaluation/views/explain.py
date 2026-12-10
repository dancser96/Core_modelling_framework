"""The model results report's explanation views beside importance: beeswarm, effects against
EDA, waterfalls, every effect feature and partial dependence (docs/components/reporting.md "The
model results report", views 9 to 11, 15 and 16); importance, view 8, is `views/importance.py`'s.

Each view is a `View` of `evaluation/views/report.py`: it reads only Evaluation's stored tables, its
meta and the resolved config, and draws `reporting/explain_charts.py`'s charts, so the page
renders again from `evaluation/` without Spark. Beside Evaluation's own explanation tables
(`evaluation/explanation/explain.py`), the effects views read the effects table
(`evaluation/explanation/effects.py`: the mean contribution per EDA group beside EDA's lift,
and the shares of rows agreeing and opposing). A view states this run's numbers; the
definitions (the contributions' scale, partial dependence, the agreement with EDA) are
`summary.how_to_read`'s. Every view but the waterfalls reads the explanation sample's sampled
rows only (`sampled_rows`), never the hand-picked waterfall rows. The views only draw; nothing
is chosen on these numbers (`CLAUDE.md` §4.4).
"""

import pandas as pd
from pandas.io.formats.style import Styler

from core_modelling.config import UseCaseConfig
from core_modelling.evaluation.explanation.effects import EFFECTS, MAX_EFFECTS, TOP_EFFECTS
from core_modelling.evaluation.explanation.explain import ICE_ROWS, WATERFALL_COLUMN, sampled_rows
from core_modelling.evaluation.metrics.slices import slice_wording
from core_modelling.evaluation.views.summary import contribution_scale
from core_modelling.model.calibration import LINK_BY_OBJECTIVE
from core_modelling.reporting.blocks import not_available
from core_modelling.reporting.explain_charts import (
    ROW_CAP,
    beeswarm,
    dependence,
    effect_chart,
    pdp_ice_chart,
    waterfall,
    waterfall_width,
)
from core_modelling.reporting.formats import COUNT, column_formats, plain_number
from core_modelling.reporting.html import paragraph, style_table
from core_modelling.run_artifacts import BASE_COLUMN, sample_contributions
from core_modelling.tasks import TASK_SPECS

BEESWARM_TOP = 15
WATERFALL_TITLES = {
    "highest": "The highest score of test",
    "cut": "A row at the cut",
    "typical": "A typical row: the sample's median score",
}
BAR_READINGS = {  # the margin's link (`LINK_BY_OBJECTIVE`) → what a waterfall bar's size means
    "logit": "A bar of +0.69 doubles the odds wherever it stands; bars do not compare in "
    "probability points.",
    "log": "A bar of +0.69 doubles the prediction wherever it stands; bars do not compare in "
    "output units.",
    "identity": "Each bar adds its size to the prediction.",
}


def final_features(tables: dict[str, pd.DataFrame]) -> list[str]:
    """The model's final features, largest test contribution share first (the feature table)."""
    return tables["features"]["feature"].tolist()


def beeswarm_view(tables: dict[str, pd.DataFrame], meta: dict, resolved: UseCaseConfig) -> list:
    """View 9: the `BEESWARM_TOP` features' contributions, `ROW_CAP` seeded test rows at most."""
    sample, features = sampled_rows(tables["contributions"]), final_features(tables)
    contributions = sample_contributions(sample, features)
    shown = min(ROW_CAP, len(sample))
    text = (
        f"{shown:,} of the explanation sample's {len(sample):,} test rows, seeded by "
        f"training.seed ({resolved.training.seed}), the same rows for every feature."
    )
    fig = beeswarm(contributions, sample[features], BEESWARM_TOP, shown, resolved.training.seed)
    return [paragraph(text), fig]


def _left_out(rows: pd.DataFrame) -> str | None:
    """The line counting a feature's sample rows no EDA group covers, None when there is none."""
    null, level = int(rows["left_out_null"].iloc[0]), int(rows["left_out_level"].iloc[0])
    if not null and not level:
        return None
    return paragraph(
        f"Sample rows left out of the groups: {null:,} null where EDA's snapshot had no null "
        f"group, {level:,} with a level EDA's groups lack."
    )


def _level_table(rows: pd.DataFrame, task: str) -> Styler:
    """A categorical's levels in EDA's order: EDA's rows, estimate and lift beside the sample's
    rows and mean contribution, a level greyed when EDA's support is too little."""
    table = rows[["group", "eda_rows", "estimate", "lift", "sample_rows", "mean_contribution"]]
    formats = {**column_formats(table, task), "eda_rows": COUNT, "sample_rows": COUNT,
               "mean_contribution": "{:+.3f}"}  # fmt: skip
    caption = (
        f"{rows['feature'].iloc[0]} by level: EDA's rows, estimate and lift on its snapshot, the "
        "test sample's rows and mean contribution"
    )
    return style_table(table, formats, greyed=rows["insufficient"], caption=caption)


def _bar_numbers_line(task: str) -> str:
    """The line that says what the numbers on an effect chart's bars count."""
    noun = TASK_SPECS[task]["events_noun"]
    return (
        "Numbers on the bars: left, the group's rows in the explanation sample; right, EDA's "
        f"{noun} in the group on its snapshot period."
    )


def _effect_blocks(tables: dict[str, pd.DataFrame], rows: pd.DataFrame, task: str) -> list:
    """One effect feature's blocks from its rows of the effects table (`_feature_rows`): the
    mean contribution per EDA group beside EDA's lift (a level table under a categorical), or,
    when its row says why EDA gives no lift (`unavailable`), the scatter with that reason."""
    name, reason = str(rows["feature"].iloc[0]), rows["unavailable"].iloc[0]
    if reason:
        sample = sampled_rows(tables["contributions"])
        text = (
            f"No EDA lift beside {name} ({reason}): its contribution against its value, "
            f"{min(ROW_CAP, len(sample)):,} seeded sample rows at most."
        )
        contributions = sample_contributions(sample, [name])[name]
        return [paragraph(text), dependence(contributions, sample[name])]
    blocks: list = [effect_chart(rows.reset_index(drop=True), TASK_SPECS[task]["events_noun"])]
    left_out = _left_out(rows)
    if left_out is not None:
        blocks.append(left_out)
    if rows["kind"].iloc[0] == "categorical":
        blocks.append(_level_table(rows.reset_index(drop=True), task))
    return blocks


def _feature_rows(effects: pd.DataFrame, names: list[str]) -> dict[str, pd.DataFrame]:
    """Each effect feature's rows of the effects table, in EDA's group order; a feature without
    a row fails loud."""
    rows = {name: effects.loc[effects["feature"] == name].sort_values("group_order")
            for name in names}  # fmt: skip
    missing = [name for name, found in rows.items() if found.empty]
    if missing:
        raise ValueError(f"the effects table has no row for the effect features {missing}")
    return rows


def _agreement_heading(rows: pd.DataFrame) -> str:
    """An effect feature's heading: `income: agrees with EDA on 80% of the sample's rows,
    opposes on 5%` (`effects.eda_opposition`), or `not compared` without the shares."""
    first = rows.iloc[0]
    if pd.isna(first["agreeing_share"]):
        return f"{first['feature']}: not compared"
    return (f"{first['feature']}: agrees with EDA on {first['agreeing_share']:.0%} of the "
            f"sample's rows, opposes on {first['opposing_share']:.0%}")  # fmt: skip


def _effect_sections(
    tables: dict[str, pd.DataFrame], rows: dict[str, pd.DataFrame], task: str
) -> list:
    """One subsection per effect feature of `rows`, headed by its agreement with EDA."""
    return [(_agreement_heading(found), _effect_blocks(tables, found, task))
            for found in rows.values()]  # fmt: skip


def effects_view(tables: dict[str, pd.DataFrame], meta: dict, resolved: UseCaseConfig) -> list:
    """View 10, the effects against EDA: the effect features with more of the sample's rows in
    groups opposing EDA's lift than agreeing (`against_eda`), or one line counting the features
    compared when none is; every effect feature is view 15's."""
    names = meta["choices"]["effect_features"]
    if not names:
        return [paragraph("No effect feature: the model uses none.")]
    rows = _feature_rows(tables[EFFECTS], names)
    against = {name: found for name, found in rows.items() if bool(found["against_eda"].iloc[0])}
    compared = sum(pd.notna(found["opposing_share"].iloc[0]) for found in rows.values())
    if not against:
        uncompared = len(names) - compared
        rest = f"; {uncompared} could not be compared" if uncompared else ""
        return [paragraph(f"None of the {compared} effect features compared runs against EDA's "
                          f"lift{rest}.")]  # fmt: skip
    text = f"{len(against)} of the {compared} effect features compared run against EDA's lift."
    return [paragraph(text), paragraph(_bar_numbers_line(resolved.task)),
            *_effect_sections(tables, against, resolved.task)]  # fmt: skip


def effects_all_view(tables: dict[str, pd.DataFrame], meta: dict, resolved: UseCaseConfig) -> list:
    """View 15: per effect feature, the model's mean contribution per EDA group beside EDA's
    lift, or the contribution against the value where EDA has no groups, each headed by its
    agreement with EDA."""
    names = meta["choices"]["effect_features"]
    if not names:
        return [paragraph("No effect feature: the model uses none.")]
    text = (
        f"{len(names)} effect features: the model's {TOP_EFFECTS} largest by Training's "
        f"out-of-fold contribution share and EDA's key features it uses, {MAX_EFFECTS} at most."
    )
    rows = _feature_rows(tables[EFFECTS], names)
    return [paragraph(text), paragraph(_bar_numbers_line(resolved.task)),
            *_effect_sections(tables, rows, resolved.task)]  # fmt: skip


def _cut_text(cut: dict, resolved: UseCaseConfig) -> str:
    """The cut row's line: at the decision's slice in `slice_wording`'s words, or at the
    stand-in slice with why the decision's could not be used."""
    score = plain_number(cut["score"])
    if cut["available"]:
        return f" The cut: {slice_wording(resolved)} of test, score {score}."
    return f" The cut: the {cut['slice']} of test ({cut['reason']}), score {score}."


def _bar_reading(meta: dict, resolved: UseCaseConfig) -> str:
    """How to read a waterfall's bars: the margin's scale (`contribution_scale`), then what a
    bar's size means under the link of the run's own objective (`BAR_READINGS`)."""
    scale = contribution_scale(meta, resolved)
    reading = BAR_READINGS[LINK_BY_OBJECTIVE[meta["choices"]["objective"]]]
    return (
        f"Bars are on the model's margin ({scale}), before calibration, and add up from the "
        f"base value to the row's margin. {reading}"
    )


def _marked_row(sample: pd.DataFrame, which: str, features: list[str]) -> dict:
    """The explanation sample's one row marked `which`, as the waterfall takes it: the
    `row` itself, its `contributions` by feature and its `base` value."""
    marked = sample.loc[sample[WATERFALL_COLUMN] == which]
    if len(marked) != 1:
        raise ValueError(f"the explanation sample marks {len(marked)} {which!r} rows, not one")
    row = marked.iloc[0]
    contributions = sample_contributions(marked, features).iloc[0].astype(float)
    return {"row": row, "contributions": contributions, "base": float(row[BASE_COLUMN])}


def waterfalls_view(tables: dict[str, pd.DataFrame], meta: dict, resolved: UseCaseConfig) -> list:
    """View 11: the walk from the base value to the margin for the three marked rows: the
    highest score, the row at the cut and a typical row, on one x scale: every plot's range is
    as long as the longest one needs."""
    features, cut = final_features(tables), meta["choices"]["explanation_cut"]
    marked = {which: _marked_row(tables["contributions"], which, features)
              for which in WATERFALL_TITLES}  # fmt: skip
    width = max(waterfall_width(m["contributions"], m["base"], m["row"][features])
                for m in marked.values())  # fmt: skip
    blocks: list = [paragraph(_bar_reading(meta, resolved))]
    for which, title in WATERFALL_TITLES.items():
        row = marked[which]["row"]
        text = f"Score {plain_number(row['score'])}."
        if which == "cut":
            text += _cut_text(cut, resolved)
        chart = waterfall(marked[which]["contributions"], marked[which]["base"], row[features],
                          width=width)  # fmt: skip
        blocks.append((title, [paragraph(text), chart]))
    return blocks


def pdp_ice_view(tables: dict[str, pd.DataFrame], meta: dict, resolved: UseCaseConfig) -> list:
    """View 16: partial dependence over the ICE lines for the effect features, each one its table
    holds; the reason for the ones it leaves out when `meta["unavailable"]` names the table."""
    names, table = meta["choices"]["effect_features"], tables["partial_dependence"]
    if not names:
        return [paragraph("No effect feature: the model uses none.")]
    sample = sampled_rows(tables["contributions"])
    blocks: list = [paragraph(f"On the explanation sample's {len(sample):,} test rows, "
                              f"{ICE_ROWS} of them drawn as ICE lines.")]  # fmt: skip
    reason = meta["unavailable"].get("partial_dependence")
    if reason is not None:
        blocks.append(not_available(reason))
    y_format = TASK_SPECS[resolved.task]["axis_format"]
    drawn = [name for name in names if name in set(table["feature"])]
    return blocks + [pdp_ice_chart(table.loc[table["feature"] == name], y_format) for name in drawn]
