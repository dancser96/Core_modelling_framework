"""Who is in: the eligibility steps applied to the panel, and the candidate columns (D-129, §4.9).

`apply_eligibility` runs the two ordered lists on every period alike, the `analysis` steps then
the `modelling` steps: a `define` adds a boolean column later steps reuse, an analysis filter
drops its rows, a modelling filter tags them (a 0/1 column named after the step) and `eligible`
marks the rows every modelling filter passes. A condition may reference the sources' columns
and earlier define names only: the keys, the target, the split and another filter's tag never
select the population, since eligibility SQL is a leakage surface outside the screens.
`check_patterns_match` refuses a candidate pattern that matches no column as read, and
`resolve_candidates` turns the patterns into the candidate list, minus the keys, the helper
columns, the lineage and the step names (docs/components/dataset.md).
"""

import re
from difflib import get_close_matches
from fnmatch import fnmatchcase

from pyspark.errors import AnalysisException
from pyspark.sql import Column, DataFrame
from pyspark.sql import functions as F
from pyspark.sql.types import BooleanType, DoubleType, FloatType

from core_modelling.config import UseCaseConfig
from core_modelling.config.schema import Eligibility, EligibilityStep
from core_modelling.periods import Period, label_by_period
from core_modelling.sources import HELPER_COLUMNS, KEYS

# SQL a condition may not contain: a comment (it could hide a call from the screen), a star in a
# call (expands over every column, the target included), a subquery (reads the catalog, not the
# panel), a window function (looks across rows), a function whose value depends on the run, not
# the row (the population would differ between the model input's build and a later run, §4.9),
# and a date literal relative to today (`date'today'`). Screened with backticks removed.
NON_DETERMINISTIC = (
    "rand", "randn", "random", "shuffle", "uuid", "current_date", "current_timestamp", "curdate",
    "now", "localtimestamp", "monotonically_increasing_id", "spark_partition_id",
    "input_file_name", "input_file_block_start", "input_file_block_length", "current_user",
    "user", "current_timezone", "current_database", "current_schema", "current_catalog",
    "reflect", "java_method",
)  # fmt: skip
UNSAFE_SQL = {
    r"/\*|--": "a comment, and comments are not allowed in a condition",
    r"[(,]\s*\*": "a star",
    r"\bselect\b": "a subquery",
    r"\bover\s*\(": "a window",
    rf"\b({'|'.join(NON_DETERMINISTIC)})\s*\(": "a non-deterministic function",
    # Spark 3.5 also resolves these two without parentheses (its literal functions)
    r"\b(current_date|current_timestamp)\b": "a non-deterministic function",
    r"\bunix_timestamp\s*\(\s*\)": "a non-deterministic function",  # no argument: the time now
    # Spark also reads a zone after the word (`'today UTC'`, `'tomorrow+01:00'`)
    r"""['"]\s*(now|today|yesterday|tomorrow)\b""": "a date relative to today",
}
# Spark resolves these without parentheses too, but a column of the name first
BARE_USER = r"\b(current_user|user)\b"


def apply_eligibility(
    panel: DataFrame, eligibility: Eligibility, spec: Period
) -> tuple[DataFrame, list[dict]]:
    """The panel, lazily, after the analysis steps then the modelling steps, applied to every
    period alike: a define adds its column for later steps (dropped at the end), an analysis
    filter drops its rows, a modelling filter tags them 0/1 under its name; `eligible` is 1 where
    every tag is. The log has one entry per filter (`step: eligibility`, the step's `name` and
    `kind`) with its counts per period (keyed by the spec's label, one collected count per
    filter): `rows`, `null_condition` (counted as not passing), `rows_out` (the rows every filter
    up to it passes) and, for a modelling filter, `tagged_1` (the rows it alone tags 1). A
    NaN in a float or double column is read as a null first, in the panel returned too."""
    floats = [f.name for f in panel.schema if isinstance(f.dataType, FloatType | DoubleType)]
    # Spark orders NaN above every number, so a missing balance would pass `balance > 1000`
    panel = panel.withColumns({name: F.nanvl(name, F.lit(None)) for name in floats})
    allowed = [c for c in panel.columns if c not in KEYS and c not in HELPER_COLUMNS]
    defines, log = [], []
    eligible = F.lit(True)  # every modelling filter so far passes
    steps = [(step, "analysis") for step in eligibility.analysis]
    steps += [(step, "modelling") for step in eligibility.modelling]
    for step, kind in steps:
        # ignoring case, as Spark matches names: `Income` would replace the column `income`
        taken = {name.lower() for name in (*panel.columns, *KEYS, *HELPER_COLUMNS)}
        if step.name.lower() in taken:
            raise ValueError(
                f"eligibility step {step.name!r} is named like a column of the panel or one the "
                f"dataset adds ({', '.join(HELPER_COLUMNS)})"
            )
        condition = _condition(panel, step, allowed)
        if step.define is not None:
            panel = panel.withColumn(step.name, condition)
            defines.append(step.name)
            allowed.append(step.name)
            continue
        passes = F.coalesce(condition, F.lit(False))  # a null condition counts as false
        rows, passing, nulls, rows_out = _rows_per_period(panel, condition, eligible, spec)
        entry = {"step": "eligibility", "name": step.name, "kind": kind}
        entry.update(reason=step.reason, rows=rows, null_condition=nulls, rows_out=rows_out)
        total, kept, unknown = sum(rows.values()), sum(passing.values()), sum(nulls.values())
        if kind == "analysis":
            panel = panel.where(passes)
            log.append(entry)
            print(f"eligibility {step.name} (analysis): {total:,} → {kept:,} rows "
                  f"({unknown:,} with a null condition, dropped); {step.reason}")  # fmt: skip
        else:
            panel = panel.withColumn(step.name, passes.cast("int"))
            eligible = eligible & (F.col(step.name) == 1)
            log.append({**entry, "tagged_1": passing})
            print(f"eligibility {step.name} (modelling): {kept:,} of {total:,} rows tagged 1 "
                  f"({unknown:,} with a null condition, tagged 0), the rest stay for EDA; "
                  f"{step.reason}")  # fmt: skip
    return panel.withColumn("eligible", eligible.cast("int")).drop(*defines), log


def _condition(panel: DataFrame, step: EligibilityStep, allowed: list[str]) -> Column:
    """The step's SQL as a boolean Column, resolved against the allowed columns only, so a
    reference to the keys, the target, the split or another filter's tag fails naming the step."""
    sql = step.define if step.define is not None else step.filter
    _check_plain_sql(step.name, sql, allowed)
    try:
        probe = panel.select(*allowed).select(F.expr(sql).alias(step.name)).schema
    except AnalysisException as exc:
        raise ValueError(
            f"eligibility step {step.name!r}: {sql!r} may reference the sources' columns and "
            "earlier define names only, never the keys, the target, the split, `eligible` or "
            "another filter's tag (a source column named like one of these is read as "
            f"`source_<name>`); Spark says: {exc}"
        ) from exc
    column_type = probe[step.name].dataType
    if not isinstance(column_type, BooleanType):
        raise TypeError(
            f"eligibility step {step.name!r}: {sql!r} is {column_type.simpleString()}, not a "
            "boolean condition"
        )
    return F.expr(sql)


def _check_plain_sql(name: str, sql: str, allowed: list[str]) -> None:
    """Refuse a condition holding any of `UNSAFE_SQL`, screened with backticks removed, or a bare
    `current_user` or `user` that no allowed column is named (ignoring case, as Spark resolves)."""
    screened = sql.replace("`", "")
    found = [what for pattern, what in UNSAFE_SQL.items() if re.search(pattern, screened, re.I)]
    columns = {column.lower() for column in allowed}
    bare = re.findall(BARE_USER, screened, flags=re.IGNORECASE)
    if any(word.lower() not in columns for word in bare):
        found.append("a non-deterministic function")
    if found:
        raise ValueError(
            f"eligibility step {name!r}: {sql!r} holds {found[0]}; a condition is a plain "
            "expression over the row's own columns"
        )


def _rows_per_period(
    panel: DataFrame, condition: Column, eligible: Column, spec: Period
) -> tuple[dict, ...]:
    """Four counts per period (keyed by the spec's label) from one aggregate: the panel's rows,
    the rows passing the condition, the rows whose condition is null, and the rows passing it
    that are `eligible` so far."""
    counts = panel.groupBy("period").agg(
        F.count(F.lit(1)).alias("rows"),
        F.count(F.when(condition, True)).alias("passing"),
        F.count(F.when(condition.isNull(), True)).alias("nulls"),
        F.count(F.when(eligible & condition, True)).alias("rows_out"),
    )
    collected = counts.orderBy("period").collect()
    fields = ("rows", "passing", "nulls", "rows_out")
    return tuple(label_by_period(collected, field, spec) for field in fields)


def modelling_tags(cfg: UseCaseConfig) -> list[str]:
    """The tag columns the panel carries: one per modelling filter, named after the step."""
    return [step.name for step in cfg.data.eligibility.modelling if step.filter is not None]


def step_names(cfg: UseCaseConfig) -> list[str]:
    """Every eligibility step's name, both lists (tags and defines)."""
    eligibility = cfg.data.eligibility
    return [step.name for step in (*eligibility.analysis, *eligibility.modelling)]


def _unmatched_patterns(columns: list[str], patterns: list[str], field: str) -> list[str]:
    """One line per pattern of `field` that matches no column, with the closest column names."""
    lines = []
    for pattern in patterns:
        if any(fnmatchcase(column, pattern) for column in columns):
            continue
        close = get_close_matches(pattern.strip("*?[]"), columns, n=3, cutoff=0.6)
        hint = f" (closest: {', '.join(repr(name) for name in close)})" if close else ""
        lines.append(f"features.candidates.{field}: {pattern!r} matches no column{hint}")
    return lines


def check_patterns_match(columns: list[str], cfg: UseCaseConfig) -> None:
    """Refuse every include / exclude pattern that matches no column of `columns`, in one error.
    A skipped pattern would silently leave a column (say a forward-looking one) a candidate.
    `columns` are the source's columns as read, before the read side drops and renames any:
    a pattern may name another use case's target or an upstream label, which are gone after."""
    patterns = cfg.features.candidates
    lines = [
        *_unmatched_patterns(columns, patterns.include, "include"),
        *_unmatched_patterns(columns, patterns.exclude, "exclude"),
    ]
    if lines:
        raise ValueError(
            "a candidate pattern matches no column (matching is case-sensitive):\n  "
            + "\n  ".join(lines)
        )


def resolve_candidates(columns: list[str], cfg: UseCaseConfig, lineage: list[str]) -> list[str]:
    """The columns matching an include pattern and no exclude pattern, minus the keys, the
    helper columns, the lineage (T12; matched ignoring case, as Spark matches names, so a
    lineage entry `cc_limit` excludes the column `CC_Limit`) and the eligibility steps' names
    (tags and defines)."""
    patterns = cfg.features.candidates
    reserved = {*KEYS, *HELPER_COLUMNS, *lineage, *step_names(cfg)}
    lineage_names = {name.lower() for name in lineage}
    candidates = [
        column
        for column in columns
        if column not in reserved
        and column.lower() not in lineage_names
        and any(fnmatchcase(column, pattern) for pattern in patterns.include)
        and not any(fnmatchcase(column, pattern) for pattern in patterns.exclude)
    ]
    if not candidates:
        raise ValueError(
            f"no candidate column: features.candidates {patterns.model_dump()} matches none of "
            f"{sorted(set(columns) - reserved)}; never candidates: the keys, {HELPER_COLUMNS}, "
            f"the lineage {lineage} and the eligibility steps' names"
        )
    return candidates
