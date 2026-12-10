"""The model results report's importance view, three ways (docs/components/reporting.md "The
model results report", view 8): the contribution share, the loss rise when a unit of features is
shuffled (Evaluation's permutation importance, `explanation/permutation.py`) and when it is
dropped and the fold models refitted (Training's drop and refit, stored among Evaluation's
tables as `TRAINING_DROP_REFIT`).

The loss rises are drawn at the tables' two levels (`LOSS_LEVELS`): per feature (a redundancy
cluster of the ledger, which after Training's cluster rule is mostly one feature), then per
family of associated final features, so a feature that reads as replaceable alone shows
whether its family is. Like every view it reads Evaluation's stored tables, its meta and the
resolved config only, and states this run's numbers; what each kind means is
`summary.how_to_read`'s. Whether a kind or a level is available is decided from the
tables and the meta before anything is drawn (D-035). The two tables are joined by their
units' members, so a unit is one row. Nothing is chosen on these numbers (`CLAUDE.md` §4.4).
"""

import numpy as np
import pandas as pd
from pandas.io.formats.style import Styler

from core_modelling.config import UseCaseConfig
from core_modelling.evaluation.explanation.explain import sampled_rows
from core_modelling.evaluation.explanation.permutation import PERMUTATIONS
from core_modelling.evaluation.views.explain import final_features
from core_modelling.reporting.explain_charts import LOSS_KINDS, importance_bar, importance_losses
from core_modelling.reporting.formats import SHARE
from core_modelling.reporting.html import paragraph, style_table
from core_modelling.run_artifacts import (
    FAMILY_ASSOCIATION,
    TRAIN_SAMPLE,
    TRAINING_DROP_REFIT,
    sample_contributions,
)

IMPORTANCE_TOP = 20  # rows in each loss chart, the largest by contribution share
MEASURABLE_SDS = 2  # a loss rise is measurable when its mean less this many SDs is above zero
NAMED = 5  # unit names a sentence lists before "and N more"
# Each loss rise's table (Evaluation's permutation importance, Training's drop and refit), the
# title its line takes when it is not available, and why it can be not available
LOSS_SOURCES = {"shuffled": "permutation_importance", "dropped": TRAINING_DROP_REFIT}
LOSS_TITLES = {"shuffled": "Shuffled", "dropped": "Dropped and refitted"}
ONE_CLUSTER = "the model has one feature cluster"
ZERO_LOSS = {"shuffled": "the model's loss on the permutation sample is zero",
             "dropped": "the model's out-of-fold loss is zero"}  # fmt: skip
# Per level of the loss tables, the chart's title and what one of its rows is
LEVEL_CHARTS = {"cluster": ("Loss when a feature is shuffled or dropped", "Feature"),
                "family": ("Loss when a family of features is shuffled or dropped",
                           "Family")}  # fmt: skip
FAMILIES_ALONE = ("None of the families Training refitted holds two features (a family: final "
                  f"features associated from {FAMILY_ASSOCIATION} on the train rows), so the "
                  "chart above is also the chart per family.")  # fmt: skip
ONE_FAMILY = (f"Every final feature is associated with the others from {FAMILY_ASSOCIATION} on "
              "the train rows: one family, which leaves no feature to refit "
              "without it.")  # fmt: skip
IMPORTANCE_COLUMNS = ["name", "members", "contribution_share", "shuffled", "shuffled_sd",
                      "dropped", "dropped_sd"]  # fmt: skip


def _members_key(members: list[str]) -> tuple[str, ...]:
    """A unit's members in one order, so Training's and Evaluation's rows of it match."""
    return tuple(sorted(members))


def _cluster_name(members: list[str], shares: pd.Series) -> str:
    """A unit named by its largest member by contribution share, `income + 2` for three."""
    largest = str(shares[list(members)].idxmax())
    return f"{largest} + {len(members) - 1}" if len(members) > 1 else largest


def _of_level(table: pd.DataFrame, level: str) -> pd.DataFrame:
    """A loss table's rows of one `level`."""
    return table.loc[table["level"] == level]


def _loss_reasons(tables: dict[str, pd.DataFrame], meta: dict) -> dict[str, str | None]:
    """Why each loss rise is not available, None where it is: shuffled when `meta["unavailable"]`
    names permutation importance, dropped when Training refitted nothing; either when its base
    loss is zero, which leaves no share. One reason serves both levels."""
    reasons: dict[str, str | None] = {
        "shuffled": meta["unavailable"].get("permutation_importance"),
        "dropped": None if len(tables[TRAINING_DROP_REFIT]) else ONE_CLUSTER,
    }
    for kind, source in LOSS_SOURCES.items():
        if reasons[kind] is None and (tables[source]["loss"] == 0).any():
            reasons[kind] = ZERO_LOSS[kind]
    return reasons


def _loss_shares(table: pd.DataFrame, kind: str) -> pd.DataFrame:
    """One kind's loss rise per unit as a share of its own base loss: `key` (the sorted
    members), `members`, `<kind>` and `<kind>_sd`."""
    loss = table["loss"]
    return pd.DataFrame({
        "key": table["members"].map(_members_key), "members": table["members"].map(list),
        kind: table["loss_change"] / loss, f"{kind}_sd": table["loss_change_sd"] / loss,
    })  # fmt: skip


def _importance_rows(
    tables: dict[str, pd.DataFrame], reasons: dict[str, str | None], level: str
) -> pd.DataFrame:
    """A loss chart's rows: one per unit of `level` of the available kinds (`reasons` None),
    the `IMPORTANCE_TOP` largest by test contribution share (the feature table's, summed over
    the members): `IMPORTANCE_COLUMNS`, NaN where a unit has no rise of a kind. A unit
    Training refitted that permutation importance does not hold fails loud: both read the
    same units. Empty when neither kind is available."""
    frames = [_loss_shares(_of_level(tables[LOSS_SOURCES[kind]], level), kind)
              for kind in LOSS_KINDS if reasons[kind] is None]  # fmt: skip
    if not frames:
        return pd.DataFrame(columns=IMPORTANCE_COLUMNS)
    rows, *rest = frames
    for other in rest:
        unknown = sorted(set(other["key"]) - set(rows["key"]))
        if unknown:
            raise ValueError(f"Training refitted the {level} units {unknown}, which permutation "
                             "importance does not hold")  # fmt: skip
        rows = rows.merge(other.drop(columns="members"), on="key", how="left")
    for kind in LOSS_KINDS:
        if kind not in rows:
            rows[kind], rows[f"{kind}_sd"] = np.nan, np.nan
    shares = tables["features"].set_index("feature")["contribution_share"]
    rows["contribution_share"] = [float(shares[members].sum()) for members in rows["members"]]
    rows["name"] = [_cluster_name(members, shares) for members in rows["members"]]
    rows = rows.sort_values("contribution_share", ascending=False, kind="stable")
    return rows.head(IMPORTANCE_TOP)[IMPORTANCE_COLUMNS].reset_index(drop=True)


def _measurable(rows: pd.DataFrame, kind: str) -> pd.Series:
    """Whether a unit's loss rise of `kind` is measurable: its mean less `MEASURABLE_SDS`
    standard deviations is above zero; False where it has none."""
    return (rows[kind] - MEASURABLE_SDS * rows[f"{kind}_sd"]) > 0


def _named(names: pd.Series) -> str:
    """Unit names as a list, the first `NAMED` then `and N more`."""
    shown = ", ".join(names.iloc[:NAMED])
    return f"{shown} and {len(names) - NAMED} more" if len(names) > NAMED else shown


def _rise_texts(rows: pd.DataFrame, kind: str, missing: str) -> list[str]:
    """A kind's loss rise per unit as `1.2% ± 0.3%`, `missing` where the unit has none."""
    return [missing if pd.isna(mean) else f"{mean:.1%} ± {sd:.1%}"
            for mean, sd in zip(rows[kind], rows[f"{kind}_sd"], strict=True)]  # fmt: skip


def _importance_table(rows: pd.DataFrame, reasons: dict[str, str | None], level: str) -> Styler:
    """A loss chart's rows as a table, first column named for the level's unit; a `members`
    column on the family level always (it says what each family holds), on the feature level
    only when a cluster has several."""
    unit = LEVEL_CHARTS[level][1].lower()
    not_refitted = "not refitted" if reasons["dropped"] is None else ""
    table = pd.DataFrame({
        unit: rows["name"], "contribution_share": rows["contribution_share"],
        "shuffled": _rise_texts(rows, "shuffled", ""),
        "dropped_and_refitted": _rise_texts(rows, "dropped", not_refitted),
    })  # fmt: skip
    if level == "family" or (rows["members"].map(len) > 1).any():
        table["members"] = rows["members"].map(", ".join)
    caption = f"Per {unit}, largest contribution share first; a loss rise ± one standard deviation"
    return style_table(table, {"contribution_share": SHARE}, caption=caption)


def _measured_text(
    tables: dict[str, pd.DataFrame], meta: dict, resolved: UseCaseConfig,
    reasons: dict[str, str | None],
) -> list[str]:  # fmt: skip
    """On which rows and folds each available kind was measured, one sentence, none when
    neither is available."""
    drop, said = _of_level(tables[TRAINING_DROP_REFIT], "cluster"), []
    rows_shuffled, metric = meta["choices"]["permutation_rows"], resolved.decision.metric
    if reasons["shuffled"] is None:
        said.append(f"shuffled on the permutation sample of {rows_shuffled:,} seeded test rows, "
                    f"{PERMUTATIONS} permutations per feature (the features of one redundancy "
                    f"cluster move together, as one), in the loss {metric}")  # fmt: skip
    if reasons["dropped"] is None:
        said.append(f"dropped and refitted over Training's {int(drop['folds'].iloc[0])} folds, "
                    f"its {len(drop)} largest features by out-of-fold contribution "
                    "share")  # fmt: skip
    joined = "; ".join(said)
    return [f"{joined[:1].upper()}{joined[1:]}."] if said else []


def _verdicts(rows: pd.DataFrame) -> list[str]:
    """The units with a measurable rise when dropped and refitted (the others cannot replace
    them) and, of the rest, those without a measurable loss when shuffled, a sentence each
    only when there are any."""
    sentences = []
    needed = _measurable(rows, "dropped")
    if needed.any():
        sentences.append(f"The others cannot replace: {_named(rows.loc[needed, 'name'])}.")
    silent = rows.loc[rows["shuffled"].notna() & ~_measurable(rows, "shuffled") & ~needed]
    if len(silent):
        sentences.append(f"No measurable loss when shuffled: {_named(silent['name'])}.")
    return sentences


def _family_blocks(
    tables: dict[str, pd.DataFrame], reasons: dict[str, str | None], features: int
) -> list:
    """The family level: what a family is and how many of two or more Training refitted, the
    verdicts, the chart and the table naming each family's members. One line instead when no
    family holds two features or one holds all `features`; nothing when Training refitted
    nothing or neither kind is available, which the lines above say."""
    drop = tables[TRAINING_DROP_REFIT]
    if drop.empty:
        return []
    families = _of_level(drop, "family")["members"]
    if not (families.map(len) > 1).any():
        return [paragraph(ONE_FAMILY if families.empty else FAMILIES_ALONE)]
    rows = _importance_rows(tables, reasons, "family")
    if rows.empty:
        return []
    wide = families.loc[families.map(len) > 1]
    text = (
        "A family is a set of final features whose association on the train rows as trained "
        f"reaches {FAMILY_ASSOCIATION} (average linkage), so its features can stand in for each "
        "other. "
        f"Families of two or more among those Training refitted: {len(wide)}, holding "
        f"{int(wide.map(len).sum())} of the {features} final features."
    )
    return [paragraph(" ".join([text, *_verdicts(rows)])), *_loss_blocks(rows, reasons, "family")]


def _loss_blocks(rows: pd.DataFrame, reasons: dict[str, str | None], level: str) -> list:
    """A level's loss chart and its table, nothing when it has no rows."""
    if rows.empty:
        return []
    return [importance_losses(rows, *LEVEL_CHARTS[level]), _importance_table(rows, reasons, level)]


def importance_view(tables: dict[str, pd.DataFrame], meta: dict, resolved: UseCaseConfig) -> list:
    """View 8, importance three ways: each final feature's contribution share, test beside
    train out of fold; then per feature and per family of features the loss rise when
    shuffled and when dropped and refitted, each a share of its own base loss, with a line for
    a kind not available."""
    features = final_features(tables)
    test = sample_contributions(sampled_rows(tables["contributions"]), features)
    train = sample_contributions(tables[TRAIN_SAMPLE], features)
    text = (
        f"Test: the {len(test):,} rows of Evaluation's explanation sample. Train, out of fold: "
        f"Training's explanation sample, {len(train):,} train rows."
    )
    blocks = [paragraph(text), importance_bar(test, compare=train)]
    reasons = _loss_reasons(tables, meta)
    rows = _importance_rows(tables, reasons, "cluster")
    measured = _measured_text(tables, meta, resolved, reasons)
    blocks.append(paragraph(" ".join([*measured, *_verdicts(rows)])))
    blocks += [paragraph(f"{LOSS_TITLES[kind]}: not available: {reason}.")
               for kind, reason in reasons.items() if reason]  # fmt: skip
    blocks += _loss_blocks(rows, reasons, "cluster")
    return blocks + _family_blocks(tables, reasons, len(features))
