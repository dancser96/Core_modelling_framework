"""The CLI parser (`__main__.py`): `decide --update-reason` takes a reason alone, `infer` names
its use cases, and `check` and `init` take their new options. No Spark session and no file is
read."""

import pytest

from core_modelling.__main__ import _build_parser, main

DECIDE = ["decide", "use_case.yml", "--entity", "entity_a", "--reason", "a leak"]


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
        main(["infer", "--period", "2026-11-30", "--entity", "entity_a"])
    assert "name the use cases to score" in capsys.readouterr().err
