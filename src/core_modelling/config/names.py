"""The column names a person types, checked when they are entered.

The schema knows no column names, so a misspelt name in `features.kinds` or `strata.variables`
would otherwise pass the config load and the audit log and fail only when the frames are built,
naming neither the entry nor the way back. `known_columns` gives the candidate columns of a data
definition without a Spark job, once something has read them: the saved model input's sidecar,
else the feature ledger EDA wrote. `check_names` refuses every name-carrying field's unknown names
in one error, each with the closest known names. The audit log runs it when a `set` on such a
field is recorded (`audit_log._set_fields`) and its feature entries read `known_columns` too; each
stage from EDA on runs it (`check_known_names`) right after resolving the config, before its first
Spark job.
EDA alone skips the ledger: it is the list EDA exists to refresh, so a column the sources gained
since, or a ledger of an older format, would otherwise stop the run that renews it. The late
checks in `dataset/frames.py` and `kinds.py`, `eda/run.py` and Training's gate stay as the last
line.
"""

import difflib
from fnmatch import fnmatchcase

from core_modelling.config.identities import data_definition_hash
from core_modelling.config.replay import NAME_FIX
from core_modelling.config.schema import UseCaseConfig, column_baselines
from core_modelling.dataset.model_input import saved_candidates
from core_modelling.environment import EnvironmentConfig, feature_dir
from core_modelling.ledger import missing_analysis, read_ledger

CLOSEST = 3  # the known names shown per unknown one
# The fields whose columns EDA must read: a candidate of an unsupported type is refused there.
SUPPORTED_ONLY = ("strata.variables", "eda.key_features.include")


def known_columns(
    cfg: UseCaseConfig, env: EnvironmentConfig, use_ledger: bool = True
) -> dict[str, bool] | None:
    """The candidate columns of the config's data definition, each → whether it is supported,
    read without a Spark job: the saved model input's (`saved_candidates`, its sidecar read
    through the session's transport; it holds no kinds, so every one counts as supported), else,
    with `use_ledger` and once EDA has run on this data definition, the feature ledger's rows but
    the lineage, with its `unsupported` mark; None before either exists. EDA passes
    `use_ledger=False`: the ledger is the previous EDA run's.

    Both give the candidates as the frames resolve them. What the late checks add stays with
    them: a kind (`features.order` on a categorical), a modelling tag, a wide numeric among the
    strata, and an unsupported column the sidecar cannot tell."""
    saved = saved_candidates(cfg, env)
    if saved is not None:
        return dict.fromkeys(saved, True)
    if not use_ledger or "eda" in missing_analysis(cfg, env):
        return None
    ledger = read_ledger(feature_dir(env, cfg), data_definition_hash(cfg))
    rows = ledger.loc[~ledger["lineage"]]
    return dict(zip(rows["feature"], ~rows["unsupported"], strict=True))


def unchecked_reason(cfg: UseCaseConfig) -> str:
    """Why `known_columns` is None, for the line a caller prints."""
    name = cfg.data.model_input
    saved = f"model input {name!r} is not saved yet"
    source = "the config names no model input" if name is None else saved
    return f"{source} and EDA has not run on this data definition"


def named_columns(resolved: UseCaseConfig) -> dict[str, list[str]]:
    """Each field that names columns → the names it holds: the keys of `features.kinds`,
    `features.order` and `training.monotone`, the lists `strata.variables`,
    `eda.key_features.include` and `training.selection.protect`, and the columns of
    `decision.baselines` (`column_baselines`)."""
    return {
        "features.kinds": list(resolved.features.kinds),
        "features.order": list(resolved.features.order),
        "strata.variables": list(resolved.strata.variables),
        "eda.key_features.include": list(resolved.eda.key_features.include),
        "training.monotone": list(resolved.training.monotone),
        "training.selection.protect": list(resolved.training.selection.protect),
        "decision.baselines": list(column_baselines(resolved).values()),
    }


def describe_unknown(unknown: list[str], columns: list[str]) -> str:
    """The unknown names, each with up to `CLOSEST` known names like it (`difflib`), e.g.
    `'brnch_code' (closest: 'branch_code')`."""
    parts = []
    for name in unknown:
        close = difflib.get_close_matches(name, columns, n=CLOSEST)
        hint = f"closest: {', '.join(map(repr, close))}" if close else "no close name"
        parts.append(f"{name!r} ({hint})")
    return ", ".join(parts)


def _left_out_by_patterns(resolved: UseCaseConfig, name: str) -> bool:
    """Whether `features.candidates` leaves the column `name` out: no include pattern matches it,
    or an exclude pattern does."""
    patterns = resolved.features.candidates
    included = any(fnmatchcase(name, pattern) for pattern in patterns.include)
    return not included or any(fnmatchcase(name, pattern) for pattern in patterns.exclude)


def check_names(resolved: UseCaseConfig, known: dict[str, bool]) -> None:
    """Refuse every name of `named_columns` that is no candidate of `known` (`known_columns`),
    or for `SUPPORTED_ONLY` no supported one, in one error: a line per field with its unknown
    names and the closest known ones, then how a name is corrected (`NAME_FIX`). A baseline
    column the candidate patterns leave out passes: it needs to be no candidate, and `known`
    cannot tell whether the sources have it, which the panel does (`_check_named_features`)."""
    candidates = list(known)
    supported = [name for name, is_supported in known.items() if is_supported]
    lines = []
    for field, names in named_columns(resolved).items():
        columns = supported if field in SUPPORTED_ONLY else candidates
        unknown = [name for name in names if name not in columns]
        if field == "decision.baselines":
            unknown = [name for name in unknown if not _left_out_by_patterns(resolved, name)]
        if unknown:
            scope = " (supported candidates only)" if field in SUPPORTED_ONLY else ""
            lines.append(f"  {field}{scope}: {describe_unknown(unknown, columns)}")
    if lines:
        raise ValueError(
            "names that are no candidate column of this data definition:\n"
            + "\n".join(lines)
            + f"\n{NAME_FIX}"
        )


def check_known_names(
    resolved: UseCaseConfig, env: EnvironmentConfig, use_ledger: bool = True
) -> None:
    """A stage's check right after it resolves the config: `check_names` against
    `known_columns` (EDA's without the ledger), skipped while they are None (the late checks
    then catch a wrong name)."""
    known = known_columns(resolved, env, use_ledger)
    if known is not None:
        check_names(resolved, known)
