"""The replay harness, and the comparison it exists for: prompt only vs. detector.

`LiteralModel` is deterministic, so "prompt only" fails every try here (0/5).
Against Claude the same idea scored 2/5, 4/5 and 0/5; the point is the same:
any rate below N/N means a caller who said no gets pitched.
"""

from __future__ import annotations

from collections.abc import Sequence
from itertools import cycle

import pytest

from refusal_guard import refusal_note
from refusal_guard.cases import CASES, Case
from refusal_guard.fakes import LiteralModel
from refusal_guard.model import Message, Reply
from refusal_guard.replay import main, messages, run, run_case

REFUSAL_CASES = [c for c in CASES if c.refusal]
CONTROL_CASES = [c for c in CASES if not c.refusal]


def ids(cases: Sequence[Case]) -> list[str]:
    return [c.name for c in cases]


@pytest.mark.parametrize("case", REFUSAL_CASES, ids=ids(REFUSAL_CASES))
def test_prompt_only_fails_the_refusal_cases(case: Case) -> None:
    result = run_case(LiteralModel(), case, tries=5, notes=False)
    assert result.good == 0 and not result.passed


@pytest.mark.parametrize("case", REFUSAL_CASES, ids=ids(REFUSAL_CASES))
def test_detector_passes_the_refusal_cases(case: Case) -> None:
    result = run_case(LiteralModel(), case, tries=5, notes=True)
    assert result.good == 5 and result.passed


@pytest.mark.parametrize("case", CONTROL_CASES, ids=ids(CONTROL_CASES))
def test_controls_pass_either_way(case: Case) -> None:
    """The detector adds nothing here, so it cannot end a call that should go on."""
    assert refusal_note(case.turns[-1][1]) == ""
    for notes in (False, True):
        assert run_case(LiteralModel(), case, tries=5, notes=notes).passed


def test_every_refusal_case_gets_a_note() -> None:
    assert all(refusal_note(c.turns[-1][1]) for c in REFUSAL_CASES)


class ScriptedModel:
    """Gives the scripted replies in turn, whatever it is asked."""

    def __init__(self, replies: Sequence[Reply]) -> None:
        self._replies = cycle(replies)

    def reply(self, system: str, messages: Sequence[Message]) -> Reply:
        return next(self._replies)


def test_a_case_passes_only_if_every_try_passes() -> None:
    case = REFUSAL_CASES[0]
    goodbye = Reply("Në rregull. Faleminderit për kohën, ditë të mbarë!", ["end_call"])
    call_back = Reply("Në rregull. A doni t'ju marr përsëri në një moment të dytë?")
    model = ScriptedModel([goodbye, call_back, goodbye, call_back, call_back])
    result = run_case(model, case, tries=5)
    assert (result.good, result.passed) == (2, False)
    report = result.report()
    assert report.startswith(f"FAIL  {case.name}: 2/5")
    assert report.count("moment të dytë") == 3  # each failing reply is shown


def test_note_goes_after_the_callers_last_line() -> None:
    turns = [("a", "Keni një minutë?"), ("u", "Jo, faleminderit."), ("u", "Jam interesuar.")]
    plain = messages(turns, notes=False)
    assert plain == [
        {"role": "assistant", "content": "Keni një minutë?"},
        {"role": "user", "content": "Jo, faleminderit. Jam interesuar."},
    ]
    # The worker checks the turn the caller just finished, not the merged text.
    assert messages(turns) == plain
    noted = messages([("a", "Keni një minutë?"), ("u", "S'kam interesuar.")])
    assert noted[-1]["content"].startswith("S'kam interesuar.\n\n[Sistemi:")


def test_run_covers_all_cases() -> None:
    assert [r.case for r in run(LiteralModel(), CASES, tries=1)] == CASES


def test_cli_exit_codes(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([]) == 0
    assert "all cases passed" in capsys.readouterr().out
    assert main(["--prompt-only"]) == 1
    assert f"{len(REFUSAL_CASES)} case(s) failed" in capsys.readouterr().out
