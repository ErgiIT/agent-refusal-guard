"""Replay saved failing turns against a model, N tries each, and report a pass rate.

One good answer proves little, so each case is asked several times and passes
only if every try passes. In production this runs against Claude after every
prompt change; here the default model is the offline `LiteralModel`.

    python -m refusal_guard.replay                 # with the detector's notes
    python -m refusal_guard.replay --prompt-only   # the prompt rule alone
    python -m refusal_guard.replay said-again -n 10
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from dataclasses import dataclass

from .cases import CASES, PROMPT, A, Case
from .detector import refusal_note
from .fakes import LiteralModel
from .model import ChatModel, Message, Reply


def messages(turns: Sequence[tuple[str, str]], notes: bool = True) -> list[Message]:
    """The conversation as the model sees it on the caller's turn.

    Consecutive lines from one side are merged. With `notes`, the detector's
    note goes after the caller's last line, as the worker adds it to the turn.
    """
    out: list[Message] = []
    for who, text in turns:
        role = "assistant" if who == A else "user"
        if out and out[-1]["role"] == role:
            out[-1]["content"] += " " + text
        else:
            out.append({"role": role, "content": text})
    if notes and out and out[-1]["role"] == "user" and (note := refusal_note(turns[-1][1])):
        out[-1]["content"] += "\n\n" + note
    return out


@dataclass
class Result:
    case: Case
    replies: list[Reply]

    @property
    def good(self) -> int:
        return sum(self.case.ok(r) for r in self.replies)

    @property
    def passed(self) -> bool:
        return self.good == len(self.replies)

    def report(self) -> str:
        c = self.case
        lines = [f"{'PASS' if self.passed else 'FAIL'}  {c.name}: {self.good}/{len(self.replies)} {c.want}  ({c.why})"]
        lines += [f"        {r.text[:150]!r} {r.tools}" for r in self.replies if not c.ok(r)]
        return "\n".join(lines)


def run_case(model: ChatModel, case: Case, tries: int = 5, notes: bool = True) -> Result:
    convo = messages(case.turns, notes)
    return Result(case, [model.reply(PROMPT, convo) for _ in range(tries)])


def run(model: ChatModel, cases: Sequence[Case], tries: int = 5, notes: bool = True) -> list[Result]:
    return [run_case(model, case, tries, notes) for case in cases]


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("only", nargs="*", help="case names (default: all)")
    ap.add_argument("-n", type=int, default=5, help="tries per case")
    ap.add_argument("--prompt-only", action="store_true", help="no detector notes, the prompt rule alone")
    args = ap.parse_args(argv)
    cases = [c for c in CASES if not args.only or c.name in args.only]
    results = run(LiteralModel(), cases, args.n, notes=not args.prompt_only)
    for result in results:
        print(result.report())
    failed = sum(not r.passed for r in results)
    print("all cases passed" if not failed else f"{failed} case(s) failed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
