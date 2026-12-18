"""The CLI (D-024): `python -m core_modelling run <config>… [--stages …] [--entity …]` runs the
stages, and `run <config> --stages evaluation --run r007` evaluates a named run; `decide
<config> --entity E --reason R …` appends one decision to the audit log (D-125), e.g. `--keep
F… --findings S…`, or the feature sign-off with `--sign-off --run r007`, `--update-reason N`
rewrites the reason of decision N in place, and `decide <config> --entity E --tidy` cuts the
log down to its entries in force after saving it whole; `runs <config> --entity E` lists the use
case's runs and `show-run <config> --entity E --run r007` shows one (D-139); `register <config>
--entity E --run r007 [--note TEXT]` publishes a signed-off run as the next registered version
and `registered [use_case…]` lists the versions on the shared root; `infer use_case… --period
2026-11-30 --entity E` scores registered versions on one period and publishes a batch per use
case (D-143), and `infer --from-batch 20261217T010203Z …` scores a stored call's use cases
again; `check [--install]` runs the environment check and exits non-zero when a check failed
(D-144); `init <folder> --config NAME [--entity E]` starts a use case's folder. Parsing only;
the logic is `run`, `record_decision`, `update_reason`, `sign_off`, `tidy_log`, `list_runs`,
`show_run`, `register`, `list_registered`, `run_inference`, `check_environment` and
`init_use_case`.
"""

import argparse
import sys
from datetime import date

import yaml

from core_modelling.config import load_config
from core_modelling.config.audit_log import record_decision, update_reason
from core_modelling.config.identities import short
from core_modelling.environment import get_spark_session, load_environment, models_dir
from core_modelling.environment_check import check_environment
from core_modelling.inference import run_inference
from core_modelling.lifecycle import list_registered, register
from core_modelling.run import DEFAULT_STAGES, STAGES, run
from core_modelling.runs import list_runs, show_run, sign_off, tidy_log
from core_modelling.use_case_init import init_use_case

ENV_HELP = "the environment file (else $CORE_MODELLING_ENVIRONMENT)"
# The decision operands `--sign-off`, `--update-reason` and `--tidy` take none of: each is its
# own act.
DECISION_OPERANDS = ("exclude", "include", "keep", "findings", "set", "revert_to", "stage")


def _parse_setting(text: str) -> dict[str, object]:
    """`path=value` as a one-item dict, the value read as YAML (so `300` is an int)."""
    path, sep, value = text.partition("=")
    if not sep or not path:
        raise argparse.ArgumentTypeError(f"--set takes path=value, got {text!r}")
    return {path: yaml.safe_load(value)}


def _add_decide(commands: argparse._SubParsersAction) -> None:
    """The `decide` subcommand: one decision, the sign-off of a run, a decision's reason
    rewritten, or the log tidied."""
    decide = commands.add_parser(
        "decide", help="append one decision to the audit log, or tidy the log (--tidy)"
    )
    decide.add_argument("config", help="the use-case config file")
    decide.add_argument("--entity", required=True)
    decide.add_argument("--reason", help="why; needed by every decide but --tidy")
    decide.add_argument("--exclude", nargs="+", metavar="FEATURE")
    decide.add_argument("--include", nargs="+", metavar="FEATURE")
    decide.add_argument("--keep", nargs="+", metavar="FEATURE")
    decide.add_argument(
        "--findings", nargs="+", metavar="FINDING", help="with --keep: the flags it settles"
    )
    decide.add_argument("--set", type=_parse_setting, metavar="PATH=VALUE")
    decide.add_argument("--revert-to", type=int, metavar="SEQ", help="0: the config as written")
    decide.add_argument(
        "--sign-off", action="store_true", help="sign off the final feature list of --run"
    )
    decide.add_argument("--run", metavar="RUN", help="with --sign-off: the run, e.g. r007")
    decide.add_argument(
        "--update-reason", type=int, metavar="N", help="rewrite the reason of entry N in place"
    )
    decide.add_argument(
        "--tidy", action="store_true",
        help="keep only the entries in force, each with its number, after saving the whole log",
    )  # fmt: skip
    decide.add_argument("--evidence", nargs="*", default=(), metavar="TEXT")
    decide.add_argument("--stage")
    decide.add_argument("--env", help=ENV_HELP)


def _add_init(commands: argparse._SubParsersAction) -> None:
    """The `init` subcommand: a new use case's folder, from the clone."""
    init = commands.add_parser("init", help="copy the guided notebooks and the config template")
    init.add_argument("folder", help="the use case's folder (created when absent)")
    init.add_argument("--config", required=True, help="the config's name: <folder>/<config>.yml")
    init.add_argument("--entity", help="the entity set in the config and the notebooks")


def _add_register(commands: argparse._SubParsersAction) -> None:
    """The `register` and `registered` subcommands: a signed-off run published as a version,
    and the registered versions listed."""
    publish = commands.add_parser("register", help="publish a signed-off run as a version")
    publish.add_argument("config", help="the use-case config file")
    publish.add_argument("--entity", required=True)
    publish.add_argument("--run", required=True, metavar="RUN", help="e.g. r007")
    publish.add_argument("--note", help="one line of text the version's record keeps")
    publish.add_argument("--env", help=ENV_HELP)
    listing = commands.add_parser("registered", help="list the versions on the shared root")
    listing.add_argument(
        "use_case", nargs="*", help="the use cases to list (default: every one on the shared root)"
    )
    listing.add_argument("--env", help=ENV_HELP)


def _parse_pair(text: str) -> tuple[str, str]:
    """`name=value` as its two parts, e.g. a use case and its version."""
    name, sep, value = text.partition("=")
    if not sep or not name or not value:
        raise argparse.ArgumentTypeError(f"expected name=value, got {text!r}")
    return name, value


def _add_infer(commands: argparse._SubParsersAction) -> None:
    """The `infer` subcommand: registered versions scored on one period."""
    infer = commands.add_parser("infer", help="score registered versions on one period")
    infer.add_argument(
        "use_case", nargs="*", help="the use cases to score (none with --from-batch)"
    )
    infer.add_argument(
        "--period", required=True, type=date.fromisoformat, metavar="YYYY-MM-DD",
        help="the period's last day",
    )  # fmt: skip
    infer.add_argument("--entity", required=True)
    infer.add_argument(
        "--version", action="append", default=[], type=_parse_pair, metavar="USE_CASE=VERSION",
        help="the version that scores a use case, e.g. v002 (default: its latest); repeatable",
    )  # fmt: skip
    infer.add_argument(
        "--source", action="append", default=[], type=_parse_pair, metavar="NAME=TABLE",
        help="read a logical source from another table for this call; repeatable",
    )  # fmt: skip
    infer.add_argument(
        "--from-batch", metavar="BATCH",
        help="score a stored call's use cases and versions again: its time or one of its batch ids",
    )  # fmt: skip
    infer.add_argument("--env", help=ENV_HELP)


def _build_parser() -> argparse.ArgumentParser:
    """The parser: the subcommands `run`, `decide`, `runs`, `show-run`, `register`,
    `registered`, `infer`, `check` and `init`."""
    parser = argparse.ArgumentParser(prog="python -m core_modelling")
    commands = parser.add_subparsers(dest="command", required=True)
    runner = commands.add_parser("run", help="run the stages of a use case")
    runner.add_argument("config", nargs="+", help="the use-case config file(s)")
    runner.add_argument(
        "--stages", nargs="+", choices=list(STAGES), help=f"default: {' '.join(DEFAULT_STAGES)}"
    )
    runner.add_argument("--entity", help="default: every entity the config lists")
    runner.add_argument(
        "--run", metavar="RUN", help="with --stages evaluation: e.g. r007 (default: the latest)"
    )
    runner.add_argument("--env", help=ENV_HELP)
    _add_decide(commands)
    runs = commands.add_parser("runs", help="list the runs of a use case")
    show = commands.add_parser("show-run", help="show one run's record")
    for command in (runs, show):
        command.add_argument("config", help="the use-case config file")
        command.add_argument("--entity", required=True)
        command.add_argument("--env", help=ENV_HELP)
    show.add_argument("--run", required=True, metavar="RUN", help="e.g. r007")
    _add_register(commands)
    _add_infer(commands)
    check = commands.add_parser("check", help="check the workspace against the environment file")
    check.add_argument(
        "--install", action="store_true",
        help="try to install a pinned library version that differs",
    )  # fmt: skip
    check.add_argument("--env", help=ENV_HELP)
    _add_init(commands)
    return parser


def _check_decide(parser: argparse.ArgumentParser, args: argparse.Namespace) -> None:
    """Refuse `--tidy` with any other decide option (it records no entry), a decide without
    `--reason` otherwise, `--sign-off` without `--run`, `--run` without `--sign-off`, and
    `--sign-off` or `--update-reason` with a decision's operands, evidence or the other."""
    if args.tidy:
        given = [*DECISION_OPERANDS, "reason", "run", "update_reason"]
        extra = [f"--{name.replace('_', '-')}" for name in given if getattr(args, name) is not None]
        extra += ["--sign-off"] if args.sign_off else []
        extra += ["--evidence"] if args.evidence else []
        if extra:
            parser.error(f"decide --tidy records no entry; it takes no {extra}")
        return
    if args.reason is None:
        parser.error("decide needs --reason: why the decision is made")
    if not args.sign_off and args.run is not None:
        parser.error("decide: --run goes with --sign-off only")
    if args.sign_off and args.run is None:
        parser.error("decide --sign-off needs --run, e.g. --run r007")
    if args.sign_off:
        flag, what = "--sign-off", "a sign-off"
    elif args.update_reason is not None:
        flag, what = "--update-reason", "a reason update"
    else:
        return
    extra = [f"--{name.replace('_', '-')}" for name in DECISION_OPERANDS
             if getattr(args, name) is not None]  # fmt: skip
    extra += ["--evidence"] if args.evidence else []
    extra += ["--update-reason"] if args.sign_off and args.update_reason is not None else []
    if extra:
        parser.error(f"decide {flag} records {what} alone; it takes no {extra}")


def _decide(args: argparse.Namespace) -> None:
    """Record the sign-off or the decision, or rewrite a decision's reason, the entry's number
    printed; or tidy the log, which `tidy_log` prints."""
    if args.tidy:
        tidy_log(load_config(args.config), args.entity, load_environment(args.env))
        return
    if args.update_reason is not None:
        entry = update_reason(
            args.config, args.entity, args.update_reason, args.reason, env_path=args.env
        )
        print(f"entry {entry.seq}: the reason of its {entry.op} by {entry.by.id} is updated")
        return
    if args.sign_off:
        cfg, env = load_config(args.config), load_environment(args.env)
        entry = sign_off(cfg, args.entity, env, args.run, args.reason)
        print(f"signed off {entry.run_id}: {len(entry.features)} features, signature "
              f"{short(entry.signature)}: {', '.join(entry.features)}")  # fmt: skip
        print(f"entry {entry.seq}: sign_off of {entry.run_id} by {entry.by.id}")
        return
    entry = record_decision(
        args.config,
        args.entity,
        exclude=args.exclude,
        include=args.include,
        keep=args.keep,
        findings=args.findings,
        set=args.set,
        revert_to=args.revert_to,
        reason=args.reason,
        evidence=args.evidence,
        stage=args.stage,
        env_path=args.env,
    )
    print(f"entry {entry.seq}: {entry.op} by {entry.by.id}")


def _register(args: argparse.Namespace) -> None:
    """Register the run; `register` prints the version and where it is."""
    cfg, env = load_config(args.config), load_environment(args.env)
    register(cfg, args.entity, env, get_spark_session(env), args.run, args.note)


def _registered(args: argparse.Namespace) -> None:
    """Print the registered versions of the named use cases, or of every one on the shared root."""
    env = load_environment(args.env)
    table = list_registered(env, get_spark_session(env), args.use_case or None)
    asked = f" of {', '.join(args.use_case)}" if args.use_case else ""
    root = env.roots.shared or env.roots.data
    print(
        table.to_string(index=False)
        if len(table)
        else f"no registered versions{asked} under {root}"
    )


def _infer(args: argparse.Namespace) -> None:
    """Score the period; `run_inference` refuses a call that names no use case and no stored
    batch, prints what it chose to score and its outcome table, and raises when a use case
    failed, after the others are published."""
    versions = _pairs_once(args.version, "--version")
    tables = _pairs_once(args.source, "--source")
    env = load_environment(args.env)
    sources = {name: {"format": "table", "table": table} for name, table in tables.items()}
    run_inference(
        env,
        get_spark_session(env),
        args.period,
        args.entity,
        use_cases=args.use_case or None,
        versions=versions or None,
        sources=sources or None,
        from_batch=args.from_batch,
    )


def _pairs_once(pairs: list[tuple[str, str]], option: str) -> dict[str, str]:
    """The `name=value` pairs of the repeatable `option` as a dict; a name given twice, ignoring
    case, is refused naming it, since a dict would keep the last value without a word."""
    names = [name.lower() for name, _ in pairs]
    twice = sorted({name for name in names if names.count(name) > 1})
    if twice:
        raise ValueError(f"{option} names {twice} more than once, ignoring case: give each once")
    return dict(pairs)


def _check(args: argparse.Namespace) -> None:
    """Print the environment check's table in full; exit 1 when any check failed. A session
    that differs from the file, or a `roots.shared` without a scheme on a non-disk default
    file system, stops at `get_spark_session` with its fix named, before any row."""
    env = load_environment(args.env)
    table = check_environment(env, get_spark_session(env), install=args.install)
    print(table.to_string(index=False))  # to_string truncates no column
    if not table["passed"].all():
        sys.exit(1)


def main(argv: list[str] | None = None) -> None:
    """Parse the arguments and run the stages, record the decision, list or show runs, register
    a run or list the versions, score a period, or check the environment."""
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.command == "run":
        out = run(
            args.config, env_path=args.env, stages=args.stages, entity=args.entity, run=args.run
        )
        for entity, stages in out.items():
            print(f"{entity}: ran {', '.join(stages)}")
    elif args.command == "decide":
        _check_decide(parser, args)
        _decide(args)
    elif args.command == "register":
        _register(args)
    elif args.command == "registered":
        _registered(args)
    elif args.command == "infer":
        if not args.use_case and args.from_batch is None:  # refused before a session starts
            parser.error("infer: name the use cases to score, or give --from-batch to score a "
                         "stored batch's")  # fmt: skip
        _infer(args)
    elif args.command == "check":
        _check(args)
    elif args.command == "init":
        for path in init_use_case(args.folder, args.config, args.entity):
            print(f"wrote {path}")
    else:
        cfg, env = load_config(args.config), load_environment(args.env)
        if args.command == "show-run":
            print(show_run(cfg, args.entity, env, args.run))
            return
        table = list_runs(cfg, args.entity, env)
        print(table.to_string(index=False) if len(table) else f"no runs at {models_dir(env, cfg)}")


if __name__ == "__main__":
    main()
