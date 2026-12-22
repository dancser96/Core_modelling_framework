"""Choosing the versions of one inference call (inference.md → "How one call flows", step 2):
the use cases it scores, which the call names, each one's version and how it was chosen (the
latest, a named one, a stored batch's), read from the shared root.

Only the chosen version's record has to be readable: the versions are named from the listing,
which shows a record this framework cannot read without failing on it, so another version's
record, damaged or of a newer format, blocks nothing. What can be refused before anything is
scored is refused here, every refusal named in one error. `run.py` scores what was chosen.
"""

import re
from dataclasses import dataclass
from datetime import date, datetime

from pyspark.sql import SparkSession

from core_modelling import __version__
from core_modelling.config.identities import short
from core_modelling.environment import EnvironmentConfig, Source, registered_dir
from core_modelling.inference.batch import TIME_FORMAT, find_batch
from core_modelling.inference.checks import period_position
from core_modelling.lifecycle.versions import STAGING, list_registered, read_record

RUN_NUMBER = re.compile(r"[rR]?\d+")


@dataclass(frozen=True)
class Call:
    """What one call fixes for every use case it scores; `from_batch` is the stored call's time
    (`20261217T010203Z`) and `started` the UTC time the call started."""

    period: date
    sources: dict[str, Source]
    from_batch: str | None
    started: datetime

    @property
    def time(self) -> str:
        """The call's time, which each of its batch ids opens with: `20261217T010203Z`."""
        return f"{self.started:{TIME_FORMAT}}"


@dataclass(frozen=True)
class Chosen:
    """One use case of a call: the version that scores it, how it was chosen (`latest`, `named`
    or `from_batch`), the version's record as the shared root holds it, for a reinference the
    stored batch's record of the use case (None otherwise), and the batch id it is published
    under (the call's time and the version, `20261217T010203Z-v001`)."""

    use_case: str
    version: str
    how: str
    record: dict
    stored: dict | None
    batch_id: str


def choose_versions(
    env: EnvironmentConfig,
    spark: SparkSession,
    call: Call,
    use_cases: list[str] | None,
    versions: dict[str, str] | None,
) -> list[Chosen]:
    """The call's use cases with their versions and records, in the order named. Refused, all
    at once and before anything is scored: what `_chosen_version` refuses, a chosen version
    whose record this framework cannot read, what `_refusals` refuses, and an override of a
    source none of the versions was trained on."""
    wanted = _wanted_versions(env, spark, call.from_batch, use_cases, versions)
    listed = _listed_versions(env, spark, list(wanted))
    chosen, refusals = [], []
    for use_case, (asked, how, stored) in wanted.items():
        version, refusal = _chosen_version(env, use_case, asked, listed[use_case])
        if version is None:
            refusals.append(refusal)
            continue
        try:  # only the chosen record is read: another version's blocks nothing
            record = read_record(env, spark, use_case, version)
        except (ValueError, FileNotFoundError) as error:
            refusals.append(f"{use_case} {version}: {error}")
            continue
        item = Chosen(use_case, version, how, record, stored, f"{call.time}-{version}")
        refusals += [f"{use_case} {version}: {reason}" for reason in _refusals(item, env)]
        chosen.append(item)
    refusals += _unknown_overrides(chosen, call)
    if refusals:
        raise ValueError("nothing was scored:\n- " + "\n- ".join(refusals))
    return chosen


def _wanted_versions(
    env: EnvironmentConfig,
    spark: SparkSession,
    from_batch: str | None,
    use_cases: list[str] | None,
    versions: dict[str, str] | None,
) -> dict[str, tuple[object, str, dict | None]]:
    """Per use case of the call, its name lower-cased as its folder is: the version asked for
    (None: the latest; not checked here), how it was chosen and the stored batch's record of the
    use case (None unless `from_batch`). The use cases are the stored call's, else the named
    ones, each with its version of `versions` when named there; a call that names none is
    refused."""
    if use_cases is not None:
        use_cases = _lower_once(use_cases, "`use_cases`")
    _lower_once(list(versions or {}), "`versions`")
    asked = {name.lower(): version for name, version in (versions or {}).items()}
    if from_batch is not None:
        if use_cases is not None or asked:
            raise ValueError(
                "from_batch takes the use cases and their versions from the stored batch: "
                "name neither `use_cases` nor `versions` beside it"
            )
        stored = find_batch(env, spark, from_batch)
        return {name: (record["model_version"], "from_batch", record)
                for name, record in stored.items()}  # fmt: skip
    if not use_cases:
        raise ValueError(
            f"`use_cases` is {use_cases!r}: name the use cases to score, or give `from_batch` "
            "to score a stored batch's"
        )
    unnamed = sorted(set(asked) - set(use_cases))
    if unnamed:
        raise ValueError(f"`versions` names {unnamed}, which the call does not score: {use_cases}")
    return {name: (asked[name], "named", None) if name in asked else (None, "latest", None)
            for name in use_cases}  # fmt: skip


def _lower_once(names: list[str], what: str) -> list[str]:
    """`names` lower-cased, as use-case folders are; a name given more than once, ignoring
    case, is refused naming it (`what` names the argument)."""
    lowered = [name.lower() for name in names]
    twice = sorted({name for name in lowered if lowered.count(name) > 1})
    if twice:
        raise ValueError(f"{what} names {twice} more than once, ignoring case: {list(names)}")
    return lowered


def _listed_versions(
    env: EnvironmentConfig, spark: SparkSession, use_cases: list[str]
) -> dict[str, list[str]]:
    """Per use case its versions in the order of their numbers, from `list_registered`: every
    version folder whether this framework reads its record or not (a staging folder is none),
    so the latest is the highest number whatever its record holds."""
    listed = list_registered(env, spark, use_cases)
    names = {use_case: [] for use_case in use_cases}
    for row in listed.loc[listed["status"] != STAGING].itertuples():
        names[row.use_case].append(row.version)
    return names


def _chosen_version(
    env: EnvironmentConfig, use_case: str, asked: object, names: list[str]
) -> tuple[str | None, str]:
    """The version that scores `use_case` and "": `asked`, or the last of `names` (its version
    folders by number) when None. Else None and why not: a version that is no text, a use case
    with nothing registered, a run number, and a version that is not there."""
    if asked is not None and not isinstance(asked, str):
        return None, f"versions[{use_case!r}] is {asked!r}: name a version as text, e.g. 'v002'"
    if not names:
        folder = registered_dir(env, use_case)
        return None, f"{use_case} has nothing registered under {folder}: is the name right?"
    if asked is not None and RUN_NUMBER.fullmatch(asked):
        return None, (
            f"{use_case}: {asked!r} is a run number; inference scores registered versions "
            "(v001): register the run, then name its version"
        )
    version = names[-1] if asked is None else asked
    if version not in names:
        return None, f"{use_case}: no version {version}; its versions: {names}"
    return version, ""


def _unknown_overrides(chosen: list[Chosen], call: Call) -> list[str]:
    """One refusal per override of the call that names a source none of the chosen versions
    was trained on: a mistyped name would otherwise score the uncorrected table."""
    trained_on = set()
    for item in chosen:
        trained_on |= set(item.record["scoring_reference"]["sources"])
    return [
        f"`sources` names {name}, which none of the versions was trained on: {sorted(trained_on)}"
        for name in sorted(set(call.sources) - trained_on)
    ]


def _refusals(chosen: Chosen, env: EnvironmentConfig) -> list[str]:
    """Why the chosen version cannot score this call: it is another entity's than the
    environment file's, a framework version of another major or minor number registered it
    (patch versions are one), or, for a reinference, another model than the stored batch's now
    sits under its name."""
    record, reasons = chosen.record, []
    if record["entity"] != env.entity:
        reasons.append(
            f"it is entity {record['entity']}'s, the environment file is entity {env.entity}'s"
        )
    registered_with = record["framework_version"]
    if registered_with.split(".")[:2] != __version__.split(".")[:2]:
        reasons.append(
            f"framework {registered_with} registered it and this is {__version__}: a version "
            "is scored by the framework version that registered it (the same major and minor "
            "number)"
        )
    stored = chosen.stored
    if stored is not None and stored["model_hash"] != record["model_hash"]:
        reasons.append(
            f"the stored batch was scored by model {short(stored['model_hash'])} and "
            f"{chosen.version} is now model {short(record['model_hash'])}: the stored batch's "
            "model is gone, so it cannot be reinferred"
        )
    return reasons


def print_choice(env: EnvironmentConfig, chosen: list[Chosen], call: Call) -> None:
    """Print what is to be scored, before anything is: the call with its source overrides, then
    per use case its version, how it was chosen, when it was registered and where the period
    lies for it."""
    origin = f", reinferred from call {call.from_batch}" if call.from_batch else ""
    print(
        f"To score: period {call.period} for {env.entity}, call {call.time}{origin}; Python "
        f"steps on the {env.spark.python_on}"
    )
    for name, source in call.sources.items():
        print(f"- source {name} is read from {source.table or source.path} for this call")
    for item in chosen:
        record = item.record
        print(
            f"- {item.use_case} {item.version} ({item.how}), registered "
            f"{record['registered_at']} by {record['registered_by']}; the period is "
            f"{period_position(call.period, record)} for it"
        )
