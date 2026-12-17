"""One inference call (inference.md → "How one call flows").

1. Choosing the versions (`choice.py`): the named use cases, each one's version and how it was
   chosen; what can be refused before anything is scored is refused there, every refusal named
   at once.
2. Per use case, inside `open_version`, which verifies the version: the period's eligible
   feature rows, the type conversions, the scores, the checks beside the version's scoring
   reference, the scores table, and the batch published whole. Each warning is printed when it
   is found and kept in the batch's record.
3. A use case that fails is caught so that the others are still published; the call then
   raises, naming every failed one (D-143 (d)).

It reads no use-case config, no run folder and no model input: a version carries its resolved
config, and the environment file names the sources as they are that day.
"""

from datetime import UTC, date, datetime

import pandas as pd
from pydantic import ValidationError
from pyspark.sql import DataFrame, SparkSession

from core_modelling import __version__, transport
from core_modelling.dataset.scoring_rows import build_scoring_rows
from core_modelling.environment import EnvironmentConfig, Source
from core_modelling.inference.batch import (
    BATCH_SCHEMA_VERSION,
    SCORES_SCHEMA_VERSION,
    call_time,
    publish_batch,
    score_columns,
    scores_table,
)
from core_modelling.inference.checks import (
    OUT_OF_SAMPLE,
    compare_with_training,
    convert_types,
    describe_scores,
    encoding_shares,
    period_position,
)
from core_modelling.inference.choice import Call, Chosen, choose_versions, print_choice
from core_modelling.libraries import library_version
from core_modelling.lifecycle.versions import (
    BUNDLE_FOLDER,
    RegisteredVersion,
    open_version,
)
from core_modelling.model.scoring import score_rows

PUBLISHED, FAILED = "published", "failed"
OUTCOME_COLUMNS = ["use_case", "version", "rows", "outcome", "detail", "scoring_batch_id"]
# The version's identities a batch's record repeats, so a score is traced without the version.
IDENTITIES = ("model_hash", "recipe_hash", "feature_signature", "config_hash",
              "data_definition_hash", "resolved_input_hash", "hash_version")  # fmt: skip
LABELS = ("use_case", "domain", "product", "activity", "task")
PHYSICAL = tuple(Source.model_fields)  # a source's physical entry: format, path, table
PRINTED_MOVES = 5  # the largest moves beside training printed per use case; the record has all


def run_inference(
    env: EnvironmentConfig,
    spark: SparkSession,
    period: date,
    entity: str,
    use_cases: list[str] | None = None,
    versions: dict[str, str] | None = None,
    sources: dict[str, dict] | None = None,
    from_batch: str | None = None,
) -> pd.DataFrame:
    """Score registered versions on `period` (a period's last day) for `entity` and publish one
    batch per use case, each under the call's time and its version (`20261217T010203Z-v001`).

    `use_cases` names the use cases to score, refused when None or empty unless `from_batch` is
    given; `versions` maps a use case to the version that scores it, the latest otherwise;
    `sources` replaces a logical source for this call (`{name: {format: table, table: ...}}`);
    `from_batch`, a stored call's time or one of its batch ids, takes the use cases and versions
    of that call instead. Use-case names are read ignoring case, as their folders are. Prints
    what is to be scored and the outcome table and returns it (`OUTCOME_COLUMNS`; `detail` is a
    published batch's folder, or why the use case failed). When a use case failed, the others
    are published and the call raises an `ExceptionGroup` naming every failed one."""
    if type(period) is not date:  # a datetime would name another folder and match no period
        raise TypeError(f"period is a date, a period's last day; got {period!r}")
    score_columns(env)  # a clashing id column is refused before anything is scored
    overrides = _call_sources(sources)
    stored = None if from_batch is None else call_time(from_batch)
    call = Call(period, entity, overrides, stored, datetime.now(UTC))
    chosen = choose_versions(env, spark, call, use_cases, versions)
    print_choice(env, chosen, call)
    outcomes, errors = [], []
    for item in chosen:
        row = {"use_case": item.use_case, "version": item.version}
        row["scoring_batch_id"] = item.batch_id
        try:
            rows, folder = _score_use_case(env, spark, item, call)
        except Exception as error:  # the others are still scored; the call raises at its end
            notes = getattr(error, "__notes__", [])  # e.g. that the batch may be published
            detail = "; ".join([f"{type(error).__name__}: {error}", *notes])
            error.add_note(f"inference of use case {item.use_case} ({item.version})")
            errors.append(error)
            outcomes.append({**row, "rows": None, "outcome": FAILED, "detail": detail})
            print(f"{item.use_case}: failed: {detail}")
        else:
            outcomes.append({**row, "rows": rows, "outcome": PUBLISHED, "detail": folder})
    table = pd.DataFrame(outcomes, columns=OUTCOME_COLUMNS)
    print(f"call {call.time}:\n{table.to_string(index=False)}")
    if errors:
        failed = ", ".join(table.loc[table["outcome"] == FAILED, "use_case"])
        published = ", ".join(table.loc[table["outcome"] == PUBLISHED, "use_case"]) or "none"
        raise ExceptionGroup(
            f"inference of period {period} failed for {failed} (published: {published}; call "
            f"{call.time})",
            errors,
        )
    return table


def _call_sources(sources: dict[str, dict] | None) -> dict[str, Source]:
    """The call's `sources`, each entry validated as a `Source`; one that is not is refused
    naming it."""
    overrides = {}
    for name, entry in (sources or {}).items():
        try:
            overrides[name] = Source.model_validate(entry)
        except ValidationError as error:
            raise ValueError(
                f"sources[{name!r}] is not a physical source ({{format: table, table: <name>}} "
                f"or {{format: parquet, path: <path>}}): {error}"
            ) from error
    return overrides


def _source_entries(log: dict, version: RegisteredVersion) -> dict[str, dict]:
    """Each feature source as the call read it (the log of `build_scoring_rows`: the physical
    entry and `overridden`), with `as_trained`: whether it is the entry the model was trained
    on, by the version's scoring reference."""
    trained = version.record["scoring_reference"]["sources"]
    entries = {}
    for name, entry in log["sources"].items():
        physical = {key: entry[key] for key in trained[name]}
        entries[name] = {**entry, "as_trained": physical == trained[name]}
    return entries


def _where(entry: dict) -> str:
    """Where a physical entry is read from: its table, else its path."""
    return entry["table"] or entry["path"]


def _source_warnings(entries: dict[str, dict], call: Call) -> list[str]:
    """What is warned about a use case's sources, never refused: one that is not the entry the
    model was trained on, and an override of a source that scoring does not read (the target
    source, the model input)."""
    warnings = []
    for name, entry in entries.items():
        if not entry["as_trained"]:
            how = "named by the call" if entry["overridden"] else "as the environment file has it"
            warnings.append(
                f"source {name} is read from {_where(entry)} ({how}), not where it was trained"
            )
    warnings += [
        f"the call's override of source {name} has no effect here: scoring does not read it"
        for name in call.sources
        if name not in entries
    ]
    return warnings


def _stored_source_warnings(chosen: Chosen, entries: dict[str, dict]) -> list[str]:
    """For a reinference, one warning per feature source whose physical entry differs from the
    one the stored batch read: nothing is reused, the call's `sources` is the only override."""
    if chosen.stored is None:
        return []
    warnings = []
    for name, entry in entries.items():
        then = chosen.stored["sources"][name]
        if [entry[key] for key in PHYSICAL] != [then[key] for key in PHYSICAL]:
            how = ", a call's override" if then["overridden"] else ""
            warnings.append(
                f"source {name} is read from {_where(entry)}; the stored batch read it from "
                f"{_where(then)}{how}, so this batch may not reproduce it"
            )
    return warnings


def _stored_rows_warning(chosen: Chosen, call: Call, rows_scored: int) -> list[str]:
    """For a reinference of the stored batch's own period, a warning when another number of
    rows was scored: the sources changed since."""
    stored = chosen.stored
    if stored is None or stored["period"] != call.period.isoformat():
        return []
    if stored["rows_scored"] == rows_scored:
        return []
    return [
        f"{rows_scored:,} rows were scored and the stored batch scored {stored['rows_scored']:,} "
        "on this period: the sources changed since, so this batch does not reproduce it"
    ]


def _stored_software_warnings(chosen: Chosen, record: dict) -> list[str]:
    """For a reinference, one warning per model library installed in another version than the
    stored batch scored with, and one when this framework's version is not the stored batch's:
    the scores may differ from the stored ones. `record` is the new batch's record."""
    stored = chosen.stored
    if stored is None:
        return []
    then = stored["model_library"]
    warnings = [
        f"{library} {version} is installed and the stored batch scored with {then[library]}, "
        "so this batch may not reproduce it"
        for library, version in record["model_library"].items()
        if version != then[library]
    ]
    if record["framework_version"] != stored["framework_version"]:
        warnings.append(
            f"core_modelling {record['framework_version']} scores and the stored batch was scored "
            f"by {stored['framework_version']}, so this batch may not reproduce it"
        )
    return warnings


def _position_warnings(chosen: Chosen, call: Call) -> list[str]:
    """The warning for a period that is not after the model's validation period; nothing is
    refused on this ground."""
    record = chosen.record
    position = period_position(call.period, record)
    if position == OUT_OF_SAMPLE:
        return []
    window = record["observation_window"]
    return [
        f"period {call.period} is {position} for this model (window {window['first']} to "
        f"{window['last']}, validation period {record['validation_period']}): its scores are "
        "not those of a period the model has never seen"
    ]


def _library_warnings(installed: dict[str, str], saved: dict[str, str]) -> list[str]:
    """One warning per model library installed in another version than the model was saved
    with (`saved`, the bundle's `library_version`)."""
    return [
        f"the model was saved with {library} {saved[library]} and {version} is installed: its "
        "scores may differ from those it gave at training"
        for library, version in installed.items()
        if version != saved[library]
    ]


def _conversion_warning(conversion: dict) -> str:
    """The warning for one type conversion made before scoring."""
    return (
        f"feature {conversion['feature']} arrived as {conversion['from']} and was converted to "
        f"{conversion['to']}, the type it was trained on"
    )


def _warn(chosen: Chosen, record: dict, found: list[str]) -> None:
    """Keep each warning in the batch's record and print it now, so that a use case that fails
    later still shows it."""
    for warning in found:
        record["warnings"].append(warning)
        print(f"{chosen.use_case} {chosen.version}: warning: {warning}")


def _score_use_case(
    env: EnvironmentConfig, spark: SparkSession, chosen: Chosen, call: Call
) -> tuple[int, str]:
    """One use case scored on the call's period and published: the rows scored and the batch's
    folder. Anything that makes a score wrong raises before the batch is published, a version
    whose verified record is not the one the version was chosen on included."""
    with open_version(env, spark, chosen.use_case, chosen.version) as version:
        if version.record != chosen.record:  # the refusals were decided on the chosen record
            raise ValueError(
                f"{chosen.use_case} {chosen.version}: the version's record changed since it "
                "was chosen, so nothing was scored for it; run the call again"
            )
        rows, record, eligible = _read_rows(env, spark, chosen, call, version)
        scored, counts = score_rows(
            env, spark, f"{version.folder}/{BUNDLE_FOLDER}", rows, ["unit_id"]
        )
        scored = scored.persist()  # described, written and counted: scored once
        try:
            record["features"] = encoding_shares(counts)
            _add_scores(record, scored, version.record["task"], eligible)
            _warn(chosen, record, _stored_rows_warning(chosen, call, record["rows_scored"]))
            record["comparisons"] = compare_with_training(record, version.record)
            table = scores_table(scored, version, env, call.started.date())
            folder = publish_batch(
                env, spark, chosen.use_case, call.period, chosen.batch_id, table, record
            )
        finally:
            scored.unpersist()
    _print_outcome(chosen, record, folder)
    return record["rows_scored"], folder


def _read_rows(
    env: EnvironmentConfig,
    spark: SparkSession,
    chosen: Chosen,
    call: Call,
    version: RegisteredVersion,
) -> tuple[DataFrame, dict, int]:
    """The period's rows to score (`unit_id` and the model's final features, each in the type
    it was trained on), the batch's record so far with its warnings printed, and the eligible
    rows counted when the sources were read."""
    overrides = {name: source.model_dump() for name, source in call.sources.items()}
    rows, log = build_scoring_rows(
        version.resolved, call.entity, env, spark, call.period, overrides or None
    )
    record = _batch_record(env, spark, chosen, call, version, log)
    saved = version.bundle.content["library_version"]
    sources = record["sources"]
    _warn(chosen, record, _position_warnings(chosen, call))
    _warn(chosen, record, _source_warnings(sources, call))
    _warn(chosen, record, _stored_source_warnings(chosen, sources))
    _warn(chosen, record, _library_warnings(record["model_library"], saved))
    _warn(chosen, record, _stored_software_warnings(chosen, record))
    features = version.bundle.features
    missing = [name for name in features if name not in rows.columns]
    if missing:
        raise ValueError(f"the period's rows lack the model's final features {missing}")
    rows, conversions = convert_types(rows.select("unit_id", *features), version.bundle.encoder)
    record["conversions"] = conversions
    _warn(chosen, record, [_conversion_warning(item) for item in conversions])
    return rows, record, log["eligible_rows"]


def _add_scores(record: dict, scored: DataFrame, task: str, eligible: int) -> None:
    """Add the scores' description and `rows_scored` to the batch's record; rows scored that
    are not the `eligible` rows counted when the sources were read refuse the batch."""
    record["score"] = describe_scores(scored, task)
    record["rows_scored"] = record["score"].pop("rows")
    if record["rows_scored"] != eligible:
        raise ValueError(
            f"{record['rows_scored']:,} rows were scored and {eligible:,} were eligible when "
            "the sources were counted: a source changed during the call, so nothing is "
            "published; run it again"
        )


def _batch_record(
    env: EnvironmentConfig,
    spark: SparkSession,
    chosen: Chosen,
    call: Call,
    version: RegisteredVersion,
    log: dict,
) -> dict:
    """The batch's record (`_batch.json`, inference.md) as far as it is known when the rows are
    read: the call, what scored, the version's identities, the sources, the join and the
    eligibility, with no warning yet. The caller adds the warnings and the measures; the
    publication adds `rows_read_back` and `finished_at`."""
    registered = version.record
    libraries = version.bundle.content["library_version"]
    return {
        "batch_schema_version": BATCH_SCHEMA_VERSION,
        "scores_schema_version": SCORES_SCHEMA_VERSION,
        "scoring_batch_id": chosen.batch_id,
        "started_at": call.started.isoformat(timespec="seconds"),
        "scored_by": transport.current_user(spark),
        "framework_version": __version__,
        "spark_version": spark.version,
        "python_on": env.spark.python_on,
        "model_library": {library: library_version(library) for library in libraries},
        "entity": call.entity,
        "period": call.period.isoformat(),
        "from_batch": call.from_batch,
        **{name: registered[name] for name in LABELS},
        "model_version": version.version,
        "version_chosen": chosen.how,
        **{name: registered[name] for name in IDENTITIES},
        "registered_with": registered["framework_version"],
        "period_position": period_position(call.period, registered),
        "sources": _source_entries(log, version),
        "matched_share": log["matched_share"],
        "eligibility": log["eligibility"],
        "id_column": env.scores.id_column,
        "warnings": [],
    }


def _print_outcome(chosen: Chosen, record: dict, folder: str) -> None:
    """Print one published use case: the rows and the mean score, and the largest moves beside
    training (the record holds every comparison; its warnings were printed when found)."""
    score = record["score"]
    print(
        f"{chosen.use_case} {chosen.version}: {record['rows_scored']:,} rows scored, mean "
        f"score {score['mean']:.4g} (min {score['min']:.4g}, max {score['max']:.4g}); "
        f"published to {folder}"
    )
    for move in record["comparisons"][:PRINTED_MOVES]:
        name = f" {move['name']}" if move["name"] else ""
        print(
            f"  {move['measure']}{name}: {_shown(move['batch'])} here, "
            f"{_shown(move['training'])} in training"
        )


def _shown(value: float | list[float]) -> str:
    """A compared value as printed: a number to four significant digits, a range as two."""
    if isinstance(value, list):
        return " to ".join(f"{bound:.4g}" for bound in value)
    return f"{value:.4g}"
