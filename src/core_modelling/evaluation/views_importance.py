"""The model results report's importance view, three ways (docs/components/reporting.md "The
model results report", view 8): the contribution share, the loss rise when a redundancy cluster
is shuffled (Evaluation's permutation importance, `evaluation/permutation.py`) and when it is
dropped and the fold models refitted (Training's drop and refit, stored among Evaluation's
tables as `TRAINING_DROP_REFIT`).

Like every view it reads Evaluation's stored tables, its meta and the resolved config only, and
states this run's numbers; what each kind means is `views_summary.how_to_read`'s. Whether a kind
is available is decided from the tables and the meta before anything is drawn (D-035). The two
tables are joined by their clusters' members, so a cluster is one row. Nothing is chosen on
these numbers (`CLAUDE.md` §4.4).
"""

import numpy as np
import pandas as pd
from pandas.io.formats.style import Styler

from core_modelling.config import UseCaseConfig
from core_modelling.evaluation.explain import sampled_rows
from core_modelling.evaluation.permutation import PERMUTATIONS
from core_modelling.evaluation.views_explain import final_features
from core_modelling.reporting.explain_charts import LOSS_KINDS, importance_bar, importance_losses
from core_modelling.reporting.formats import SHARE
from core_modelling.reporting.html import paragraph, style_table
from core_modelling.run_artifacts import TRAIN_SAMPLE, TRAINING_DROP_REFIT, sample_contributions

IMPORTANCE_TOP = 20  # clusters in the loss chart, the largest by contribution share
MEASURABLE_SDS = 2  # a loss rise is measurable when its mean less this many SDs is above zero
NAMED = 5  # cluster names a sentence lists before "and N more"
# Each loss rise's table (Evaluation's permutation importance, Training's drop and refit), the
# title its line takes when it is not available, and why it can be not available
LOSS_SOURCES = {"shuffled": "permutation_importance", "dropped": TRAINING_DROP_REFIT}
LOSS_TITLES = {"shuffled": "Shuffled", "dropped": "Dropped and refitted"}
ONE_CLUSTER = "the model has one feature cluster"
ZERO_LOSS = {"shuffled": "the model's loss on the permutation sample is zero",
             "dropped": "the model's out-of-fold loss is zero"}  # fmt: skip
IMPORTANCE_COLUMNS = ["name", "members", "contribution_share", "shuffled", "shuffled_sd",
                      "dropped", "dropped_sd"]  # fmt: skip


def _members_key(members: list[str]) -> tuple[str, ...]:
    """A cluster's members in one order, so Training's and Evaluation's rows of it match."""
    return tuple(sorted(members))


def _cluster_name(members: list[str], shares: pd.Series) -> str:
    """A cluster named by its largest member by contribution share, `income + 2` for three."""
    largest = str(shares[list(members)].idxmax())
    return f"{largest} + {len(members) - 1}" if len(members) > 1 else largest


def _loss_reasons(tables: dict[str, pd.DataFrame], meta: dict) -> dict[str, str | None]:
    """Why each loss rise is not available, None where it is: shuffled when `meta["unavailable"]`
    names permutation importance, dropped when Training refitted nothing; either when its base
    loss is zero, which leaves no share."""
    reasons: dict[str, str | None] = {
        "shuffled": meta["unavailable"].get("permutation_importance"),
        "dropped": None if len(tables[TRAINING_DROP_REFIT]) else ONE_CLUSTER,
    }
    for kind, source in LOSS_SOURCES.items():
        if reasons[kind] is None and (tables[source]["loss"] == 0).any():
            reasons[kind] = ZERO_LOSS[kind]
    return reasons


def _loss_shares(table: pd.DataFrame, kind: str) -> pd.DataFrame:
    """One kind's loss rise per cluster as a share of its own base loss: `key` (the sorted
    members), `members`, `<kind>` and `<kind>_sd`."""
    loss = table["loss"]
    return pd.DataFrame({
        "key": table["members"].map(_members_key), "members": table["members"].map(list),
        kind: table["loss_change"] / loss, f"{kind}_sd": table["loss_change_sd"] / loss,
    })  # fmt: skip


def _importance_rows(
    tables: dict[str, pd.DataFrame], reasons: dict[str, str | None]
) -> pd.DataFrame:
    """The loss chart's rows: one per redundancy cluster of the available kinds (`reasons`
    None), the `IMPORTANCE_TOP` largest by test contribution share (the feature table's,
    summed over the members): `IMPORTANCE_COLUMNS`, NaN where a cluster has no rise of a kind.
    A cluster Training refitted that permutation importance does not hold fails loud: both
    read the same clusters. Empty when neither kind is available."""
    frames = [_loss_shares(tables[LOSS_SOURCES[kind]], kind) for kind in LOSS_KINDS
              if reasons[kind] is None]  # fmt: skip
    if not frames:
        return pd.DataFrame(columns=IMPORTANCE_COLUMNS)
    rows, *rest = frames
    for other in rest:
        unknown = sorted(set(other["key"]) - set(rows["key"]))
        if unknown:
            raise ValueError(f"Training refitted the clusters {unknown}, which permutation "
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
    """Whether a cluster's loss rise of `kind` is measurable: its mean less `MEASURABLE_SDS`
    standard deviations is above zero; False where it has none."""
    return (rows[kind] - MEASURABLE_SDS * rows[f"{kind}_sd"]) > 0


def _named(names: pd.Series) -> str:
    """Cluster names as a list, the first `NAMED` then `and N more`."""
    shown = ", ".join(names.iloc[:NAMED])
    return f"{shown} and {len(names) - NAMED} more" if len(names) > NAMED else shown


def _rise_texts(rows: pd.DataFrame, kind: str, missing: str) -> list[str]:
    """A kind's loss rise per cluster as `1.2% ± 0.3%`, `missing` where the cluster has none."""
    return [missing if pd.isna(mean) else f"{mean:.1%} ± {sd:.1%}"
            for mean, sd in zip(rows[kind], rows[f"{kind}_sd"], strict=True)]  # fmt: skip


def _importance_table(rows: pd.DataFrame, reasons: dict[str, str | None]) -> Styler:
    """The loss chart's rows as a table, a `members` column only when a cluster has several."""
    not_refitted = "not refitted" if reasons["dropped"] is None else ""
    table = pd.DataFrame({
        "feature": rows["name"], "contribution_share": rows["contribution_share"],
        "shuffled": _rise_texts(rows, "shuffled", ""),
        "dropped_and_refitted": _rise_texts(rows, "dropped", not_refitted),
    })  # fmt: skip
    if (rows["members"].map(len) > 1).any():
        table["members"] = rows["members"].map(", ".join)
    caption = "Per cluster, largest contribution share first; a loss rise ± one standard deviation"
    return style_table(table, {"contribution_share": SHARE}, caption=caption)


def _importance_text(
    tables: dict[str, pd.DataFrame], meta: dict, resolved: UseCaseConfig, rows: pd.DataFrame,
    reasons: dict[str, str | None],
) -> str:  # fmt: skip
    """This run's loss rises in three sentences at most: on which rows and folds each available
    kind was measured, the clusters with a measurable rise when dropped and refitted (the
    others cannot replace them) and, of the rest, those without a measurable loss when
    shuffled, each sentence only when there are any."""
    drop, said = tables[TRAINING_DROP_REFIT], []
    rows_shuffled, metric = meta["choices"]["permutation_rows"], resolved.decision.metric
    if reasons["shuffled"] is None:
        said.append(f"shuffled on the permutation sample of {rows_shuffled:,} seeded test rows, "
                    f"{PERMUTATIONS} permutations per cluster, in the loss {metric}")  # fmt: skip
    if reasons["dropped"] is None:
        said.append(f"dropped and refitted over Training's {int(drop['folds'].iloc[0])} folds, "
                    f"its {len(drop)} largest clusters by out-of-fold contribution "
                    "share")  # fmt: skip
    joined = "; ".join(said)
    sentences = [f"{joined[:1].upper()}{joined[1:]}."] if said else []
    needed = _measurable(rows, "dropped")
    if needed.any():
        sentences.append(f"The others cannot replace: {_named(rows.loc[needed, 'name'])}.")
    silent = rows.loc[rows["shuffled"].notna() & ~_measurable(rows, "shuffled") & ~needed]
    if len(silent):
        sentences.append(f"No measurable loss when shuffled: {_named(silent['name'])}.")
    return paragraph(" ".join(sentences))


def importance_view(tables: dict[str, pd.DataFrame], meta: dict, resolved: UseCaseConfig) -> list:
    """View 8, importance three ways: each final feature's contribution share, test beside
    train out of fold; then per redundancy cluster the loss rise when shuffled and when dropped
    and refitted, each a share of its own base loss, with a line for a kind not available."""
    features = final_features(tables)
    test = sample_contributions(sampled_rows(tables["contributions"]), features)
    train = sample_contributions(tables[TRAIN_SAMPLE], features)
    text = (
        f"Test: the {len(test):,} rows of Evaluation's explanation sample. Train, out of fold: "
        f"Training's explanation sample, {len(train):,} train rows."
    )
    blocks = [paragraph(text), importance_bar(test, compare=train)]
    reasons = _loss_reasons(tables, meta)
    rows = _importance_rows(tables, reasons)
    blocks.append(_importance_text(tables, meta, resolved, rows, reasons))
    blocks += [paragraph(f"{LOSS_TITLES[kind]}: not available: {reason}.")
               for kind, reason in reasons.items() if reason]  # fmt: skip
    if len(rows):
        blocks += [importance_losses(rows), _importance_table(rows, reasons)]
    return blocks
