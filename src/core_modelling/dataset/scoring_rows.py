"""The rows a period is scored on: one registered version's eligible feature rows at one period,
read from the sources as the environment file names them that day (docs/components/inference.md
→ "The rows scored").

Inference never reads the stored model input. `build_scoring_rows` joins the version's feature
sources and applies its eligibility through the panel's own functions
(`panel.join_feature_sources`, `panel.apply_read_side`, `eligibility.apply_eligibility`), never
a second implementation, so a unit's feature values at a period are the ones Training and
Evaluation read for it (§4.9): the keys renamed, `unit_id` as text, the period at its last day,
the read side's drops and renames, the same steps in the same order. It joins no target, checks
no window and assigns no split: the target source is read only where it is a feature source,
and then at the period, never over its forward window (§4.1). A call's `sources` replaces a
logical source's physical entry for that call alone. Refused, naming the source or the step: a
feature source with no row at the period, duplicate keys in a source (`read_keyed_source`), a
joined source matching no spine row at the period, and a period with no eligible row.
"""

from datetime import date

from pydantic import ValidationError
from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

from core_modelling.config import UseCaseConfig
from core_modelling.dataset.eligibility import apply_eligibility, modelling_tags
from core_modelling.dataset.panel import (
    JoinedSource,
    apply_read_side,
    check_sources_matched,
    join_feature_sources,
    read_side_target,
)
from core_modelling.environment import EnvironmentConfig, Source, find_source
from core_modelling.periods import Period, period_spec
from core_modelling.sources import KEYS, feature_source_names


def build_scoring_rows(
    resolved: UseCaseConfig,
    entity: str,
    env: EnvironmentConfig,
    spark: SparkSession,
    period: date,
    sources: dict | None = None,
) -> tuple[DataFrame, dict]:
    """The eligible rows of `period` (a period's last day) for the version whose resolved config
    is `resolved`, as a lazy Spark frame: one row per spine row of the period that passes every
    eligibility filter, with `unit_id, period` and then every feature-source column as read
    (after the read side's drops and renames; no tag, no `eligible`, no target, no split).
    `sources` maps a logical name to the physical entry this call reads instead, e.g.
    `{"format": "table", "table": <name>}`.

    The log, a plain dict:
    - `sources`: per feature source, in order, its physical entry as read (`Source`'s fields),
      `overridden`, whether `sources` named it, and its read log's `period_tag` and `id_type`;
    - `rows`: per feature source the rows it gives the period: the spine's rows, a joined
      source's matched rows (the join log's `rows` and `matched`);
    - `matched_share`: per joined feature source its matched share of the spine's rows, the
      formula of the registration record's `scoring_reference.matched_share` over this one
      period, where the reference's is over every period of the panel;
    - `eligibility`: the filters in order, each `{name, kind, rows_in, rows_out}`; rows out are
      cumulative, passing every filter up to it, whereas the eligibility log's tag counts
      (`tagged_1`) count each modelling filter alone;
    - `eligible_rows`: the rows of the period every filter passes (all the spine's rows of the
      period when no filter is declared)."""
    spec = _check_entity_and_period(resolved, entity, period)
    overrides = sources or {}
    read_env = _environment_for_call(env, entity, overrides)
    panel, joined = join_feature_sources(resolved, entity, read_env, spark)
    _check_period_held(joined, period, spec)
    panel = panel.where(F.col("period") == period)
    rows, matched_share = _join_counts(panel, joined)
    panel = panel.drop(*[source.marker for source in joined if source.marker])
    features = feature_source_names(resolved, entity)
    # the read side's target fields as the panel's meta records them, so the drops are the same
    targets = {resolved.use_case: read_side_target(resolved, entity)}
    panel, _, read, _ = apply_read_side(panel, targets, resolved.use_case, features)
    panel, eligibility_log = apply_eligibility(panel, resolved.data.eligibility, spec)
    steps = _eligibility_steps(panel, eligibility_log, modelling_tags(resolved))
    _check_eligible_rows(steps, period, spec)
    log = {
        "sources": _sources_log(read_env, entity, joined, overrides),
        "rows": rows,
        "matched_share": matched_share,
        "eligibility": steps,
        "eligible_rows": steps[-1]["rows_out"] if steps else rows[joined[0].log["source"]],
    }
    columns = [*KEYS, *(column for column in read if column not in KEYS)]
    return panel.where(F.col("eligible") == 1).select(*columns), log


def _check_entity_and_period(resolved: UseCaseConfig, entity: str, period: date) -> Period:
    """The config's period spec, once the config lists `entity` and `period` is a period's last
    day as a `datetime.date` (the form the framework holds a period in), else the error names
    the right value or type."""
    if entity not in resolved.entities:
        raise ValueError(
            f"unknown entity {entity!r}: the version's config has {sorted(resolved.entities)}"
        )
    if type(period) is not date:  # a datetime passes the last-day check, then matches no period
        raise TypeError(
            f"period must be a datetime.date, not {type(period).__name__} ({period!r}): a "
            "period is held as its last day's date"
        )
    spec = period_spec(resolved)
    if spec.end(period) != period:
        raise ValueError(
            f"period {period} is not the last day of its {resolved.time.period} (a period is "
            f"held as its last day): pass {spec.end(period)}"
        )
    return spec


def _environment_for_call(env: EnvironmentConfig, entity: str, sources: dict) -> EnvironmentConfig:
    """`env` with each of `sources` (`{logical name: physical entry}`) in place of the
    environment file's entry for `entity`, for this call alone: an entry is validated as a
    `Source`, and a logical name the file lacks for `entity` is refused naming the known ones
    (`find_source`)."""
    if not sources:
        return env
    replaced = {}
    for name, entry in sources.items():
        find_source(env, entity, name)  # an unknown entity or name fails naming the known ones
        try:
            replaced[name] = Source.model_validate(entry)
        except ValidationError as error:
            raise ValueError(
                f"sources[{name!r}] is not a physical source ({{format: table, table: <name>}} "
                f"or {{format: parquet, path: <path>}}): {error}"
            ) from error
    entries = {**env.sources[entity], **replaced}
    return env.model_copy(update={"sources": {**env.sources, entity: entries}})


def _check_period_held(joined: list[JoinedSource], period: date, spec: Period) -> None:
    """Every feature source holds `period` (its read log's periods), else every one that lacks
    it is named: a joined source without the period leaves its columns null on every row, which
    gives scores that look valid and are not."""
    lacking = [source.log["source"] for source in joined if period not in source.log["periods"]]
    if lacking:
        raise ValueError(
            f"the feature sources {lacking} have no row at {spec.label(period)}: their columns "
            "would be null on every row (the spine's: no row to score); load the period "
            "upstream, or name a table that holds it in `sources`"
        )


def _join_counts(
    panel: DataFrame, joined: list[JoinedSource]
) -> tuple[dict[str, int], dict[str, float]]:
    """From one aggregate over the joined rows of the period (one row per spine row, before
    eligibility): per feature source the rows it gives them (the spine's rows, a joined
    source's matched ones) and per joined source its matched share of the spine's rows, as
    the panel's join log defines it. A joined source that matched no spine row fails loud, as
    in the panel (`check_sources_matched`)."""
    markers = [source.marker for source in joined if source.marker]
    matched = [F.count(marker).alias(marker) for marker in markers]  # null where unmatched
    totals = panel.agg(F.count(F.lit(1)).alias("rows"), *matched).first()
    check_sources_matched(joined, totals)
    rows, shares = {joined[0].log["source"]: totals["rows"]}, {}
    for source in joined[1:]:
        name = source.log["source"]
        rows[name] = totals[source.marker]
        shares[name] = totals[source.marker] / totals["rows"]
    return rows, shares


def _sources_log(
    env: EnvironmentConfig, entity: str, joined: list[JoinedSource], overrides: dict
) -> dict[str, dict]:
    """Per feature source, in the join's order: its physical entry as read (`Source`'s fields),
    `overridden` (whether the call's `sources` named it) and its read log's `period_tag` and
    `id_type`."""
    entries = {}
    for source in joined:
        name = source.log["source"]
        entries[name] = {
            **find_source(env, entity, name).model_dump(mode="json"),
            "overridden": name in overrides,
            "period_tag": source.log["period_tag"],
            "id_type": source.log["id_type"],
        }
    return entries


def _eligibility_steps(panel: DataFrame, log: list[dict], tags: list[str]) -> list[dict]:
    """The eligibility filters in order, each `{name, kind, rows_in, rows_out}` at the period:
    an analysis filter's counts from its log entry (`apply_eligibility`); the modelling
    filters' from one aggregate over the rows the analysis filters kept. Rows out here are
    cumulative, each step's passing every filter up to it, whereas the eligibility log's tag
    counts (`tagged_1`) count each modelling filter alone."""
    steps = []
    for entry in log:
        if entry["kind"] == "analysis":
            rows_in, rows_out = sum(entry["rows"].values()), sum(entry["rows_out"].values())
            steps.append(
                {
                    "name": entry["name"],
                    "kind": "analysis",
                    "rows_in": rows_in,
                    "rows_out": rows_out,
                }
            )
    if not tags:
        return steps
    passing, counts = F.lit(True), [F.count(F.lit(1)).alias("_0")]
    for index, tag in enumerate(tags, start=1):
        passing = passing & (F.col(tag) == 1)
        counts.append(F.count(F.when(passing, True)).alias(f"_{index}"))
    totals = list(panel.agg(*counts).first())
    rows_in = totals[0]
    for tag, rows_out in zip(tags, totals[1:], strict=True):
        steps.append({"name": tag, "kind": "modelling", "rows_in": rows_in, "rows_out": rows_out})
        rows_in = rows_out
    return steps


def _check_eligible_rows(steps: list[dict], period: date, spec: Period) -> None:
    """Some row of the period passes every eligibility filter, else the first filter that kept
    none is named. Without a filter every spine row is eligible, and the spine holds the period."""
    emptied = next((step for step in steps if step["rows_out"] == 0), None)
    if emptied is not None:
        raise ValueError(
            f"no eligible row at {spec.label(period)}: the eligibility filter "
            f"{emptied['name']!r} ({emptied['kind']}) kept none of its {emptied['rows_in']:,} "
            "rows, so there is nothing to score"
        )
