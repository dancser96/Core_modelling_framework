"""The CLI parser (`__main__.py`): `decide --update-reason` takes a reason alone, a repeated list
option adds up, `infer` names its use cases, and `check` and `init` take their options and start
without the model libraries. No Spark session is started."""

import subprocess
import sys
from pathlib import Path

import pytest

from core_modelling.__main__ import _build_parser, main

DECIDE = ["decide", "use_case.yml", "--reason", "a leak"]


def test_update_reason_is_refused_beside_an_operation_or_a_sign_off(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """`--update-reason` beside a decision's operand or `--sign-off` stops at the parser, naming
    what it takes none of."""
    for extra, named in ((["--keep", "age"], "--keep"), (["--sign-off", "--run", "r001"], "")):
        with pytest.raises(SystemExit):
            main([*DECIDE, "--update-reason", "1", *extra])
        error = capsys.readouterr().err
        assert "alone; it takes no" in error and named in error


def test_check_and_init_parse_their_options() -> None:
    """`check --install` and `init --entity` are parsed; both default to off."""
    parser = _build_parser()
    assert parser.parse_args(["check", "--install"]).install is True
    assert parser.parse_args(["check"]).install is False
    init = ["init", "folder", "--config", "cc_acquisition"]
    assert parser.parse_args([*init, "--entity", "entity_b"]).entity == "entity_b"
    assert parser.parse_args(init).entity is None


def test_infer_naming_no_use_case_is_refused_before_a_session(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """`infer` with no use case and no `--from-batch` stops at the parser."""
    with pytest.raises(SystemExit):
        main(["infer", "--period", "2026-11-30"])
    assert "name the use cases to score" in capsys.readouterr().err


def test_a_decision_needs_a_reason(capsys: pytest.CaptureFixture[str]) -> None:
    """A decision without `--reason` stops at the parser, before the config is read."""
    with pytest.raises(SystemExit):
        main(["decide", "use_case.yml", "--exclude", "age"])
    assert "the following arguments are required: --reason" in capsys.readouterr().err


def test_a_repeated_list_option_adds_up_and_a_second_set_is_refused(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """`--exclude a --exclude b` names both; an entry holds one setting, so a second `--set` stops
    at the parser."""
    args = _build_parser().parse_args([*DECIDE, "--exclude", "a", "b", "--exclude", "c"])
    assert args.exclude == ["a", "b", "c"]
    args = _build_parser().parse_args([*DECIDE, "--evidence", "a", "--evidence", "b"])
    assert args.evidence == ["a", "b"]
    with pytest.raises(SystemExit):
        main([*DECIDE, "--set", "a=1", "--set", "b=2"])
    assert "--set takes one setting" in capsys.readouterr().err


def test_copy_from_takes_no_reason_and_no_operand(capsys: pytest.CaptureFixture[str]) -> None:
    """`--copy-from` keeps each decision's own reason, so it takes none, nor an operand."""
    with pytest.raises(SystemExit):
        main([*DECIDE, "--copy-from", "0123456789ab", "--keep", "age"])
    error = capsys.readouterr().err
    assert "it takes no" in error and "--reason" in error and "--keep" in error


def test_check_and_init_start_without_the_model_libraries(tmp_path: Path) -> None:
    """With no model library importable the command line still imports, parses and runs `init`,
    so `check` can report the missing one."""
    code = (
        "import sys\n"
        "for name in ('flaml', 'lightgbm', 'xgboost', 'catboost', 'shap', 'sklearn', 'scipy'):\n"
        "    sys.modules[name] = None\n"
        "from core_modelling.__main__ import main\n"
        "main(sys.argv[1:])"
    )
    command = [sys.executable, "-c", code, "init", str(tmp_path / "uc"), "--config", "my_case"]
    subprocess.run(command, check=True, capture_output=True)
    assert (tmp_path / "uc" / "my_case.yml").is_file()
