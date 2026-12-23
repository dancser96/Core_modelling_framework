"""From findings to the review (docs/components/feature_checks.md "Flags act: the hold-out").

`replay.open_flags` gives the flags still open: this run's flag findings that no `keep` in the audit
log settles, on features not excluded (D-134). From that map `proposed_decisions` builds the review:
one row per open flag finding with the two `record_decision` calls a person copies, each taking any
subset of the finding's features, the verb left to them (an exclude's evidence names the finding, as
a keep's `findings` does); `held_summary` lists the held features, for Training excluded features
without a final decision, each with the statistic behind each open flag. A `keep` in the audit log
names findings by their full name (`CLAUDE.md` §2): a finding renamed later opens again on the
features kept under the old name.
"""

import json

import pandas as pd

from core_modelling.config.audit_log import REASON_PLACEHOLDER
from core_modelling.feature_checks.findings import FINDINGS

REVIEW_COLUMNS = [
    "finding", "step", "features", "values", "threshold", "text", "keep_call", "exclude_call",
]  # fmt: skip
HELD_COLUMNS = [
    "feature", "kind", "findings", "flag_values", "concordance_window", "missing_share_window",
]  # fmt: skip


def _literal(value: str | list[str]) -> str:
    """A string or a list of strings as Python source: JSON's double-quoted form is valid Python
    for both, so a name holding a quote or a backslash stays copyable."""
    return json.dumps(value, ensure_ascii=False)


def _review_row(raised: pd.DataFrame, finding: str, features: list[str]) -> dict:
    """One open flag finding's review row; `raised` holds this run's findings rows of it."""
    value_of = dict(zip(raised["feature"], raised["value"], strict=True))
    head = "record_decision(CONFIG"
    listed, why = _literal(features), _literal(REASON_PLACEHOLDER)
    tail = ", env_path=ENVIRONMENT)"
    return {
        "finding": finding,
        "step": finding.split(".")[0],
        "features": features,
        "values": [float(value_of[f]) for f in features],
        "threshold": raised["threshold"].iloc[0],
        "text": FINDINGS[finding]["text"],
        "keep_call": f"{head}, keep={listed}, findings={_literal([finding])}, reason={why}{tail}",
        "exclude_call": f"{head}, exclude={listed}, reason={why}, "
        f"evidence={_literal([f'feature_checks: {finding}'])}{tail}",
    }


def proposed_decisions(findings: pd.DataFrame, open_flags: dict[str, list[str]]) -> pd.DataFrame:
    """The review view (`tables/proposed_decisions`, `REVIEW_COLUMNS`): one row per open flag
    finding, in table order, with its features (sorted), the value of each, the threshold, the
    finding's text and the `keep` and `exclude` calls to copy, each listing every feature for the
    person to split between them (the exclude's evidence naming the finding), `CONFIG` and
    `ENVIRONMENT` being the names notebook 03's setup cell defines. A feature with two open
    flags is in both rows, and keeping it in one settles only that finding; each keep call names
    a finding open on every listed feature, so the writer accepts it.

    `open_flags` is `replay.open_flags`' map, feature → its open findings.
    """
    features_of: dict[str, list[str]] = {}
    for feature, names in sorted(open_flags.items()):
        for name in names:
            features_of.setdefault(name, []).append(feature)
    rows = [
        _review_row(findings.loc[findings["finding"] == name], name, features_of[name])
        for name in FINDINGS
        if name in features_of
    ]
    return pd.DataFrame(rows, columns=REVIEW_COLUMNS).astype({"threshold": float})


def _flag_values(findings: pd.DataFrame, feature: str, names: list[str]) -> dict[str, float]:
    """Per open flag of `feature`, its `measure` → the value that raised it."""
    rows = findings.loc[findings["feature"] == feature]
    value_of = dict(zip(rows["finding"], rows["value"], strict=True))
    return {FINDINGS[name]["measure"]: float(value_of[name]) for name in names}


def held_summary(
    ledger: pd.DataFrame, open_flags: dict[str, list[str]], findings: pd.DataFrame
) -> pd.DataFrame:
    """One row per held feature (`open_flags`' keys, so no excluded one), sorted, as
    `HELD_COLUMNS`: its kind, its open flags, `flag_values` (per open flag in `open_flags`'
    order, its `measure` → the value in `findings`) and the window's concordance and missing
    share from the ledger."""
    held = ledger.loc[ledger["feature"].isin(list(open_flags))]
    values = [_flag_values(findings, f, open_flags[f]) for f in held["feature"]]
    held = held.assign(findings=held["feature"].map(open_flags), flag_values=values)
    held = held[HELD_COLUMNS]
    return held.sort_values("feature", ignore_index=True)
