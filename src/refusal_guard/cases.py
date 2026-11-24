"""Replay cases: the moments that went wrong, cut at the caller's line.

Each case is a conversation up to the caller's turn, plus what the agent must
(not) do next. The refusal cases are the failure shapes seen on real calls;
the caller lines here are made up, but keep the same garbles ("jam
interesuar" after a "jo, faleminderit", a dropped "nuk"/"s'"). The control
cases check that the detector stays out of the way when the caller is
interested, busy without saying goodbye, mixed, or asking for more.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass

from .model import Reply

A, U = "a", "u"
GOODBYE = re.compile(r"faleminderit për kohën|ditë të mbarë", re.IGNORECASE)

#: A stand-in for the system prompt. The real one is Albanian and ~8,500 tokens with
#: the tools; this is the refusal rule from it, the "prompt only" fix (2/5, 4/5,
#: 0/5 against Claude). The fake model ignores it.
PROMPT = (
    'Telefoni shpesh e humb "nuk" ose "s\'" para "interes", prandaj këto janë refuzim, jo pyetje '
    'dhe jo "nuk ju dëgjova": "Jam interesuar" pas një "jo"; "S\'kam interesuar", "Nuk jam '
    'interesuar"; çdo fjalë me "interes" që vjen pas "jo", "nuk" ose "s\'". Nëse klienti e '
    'përsërit refuzimin me "Thashë…", po ta thotë për herë të dytë që s\'ka interes: përshëndetu dhe '
    "thirr end_call."
)

HELLO = [(A, "Mirëdita! Si jeni?"), (U, "Mirë, po ju?")]
MINUTE = (A, "Mirë, faleminderit! Ju telefonoj për një ofertë për filtrat e ujit. Keni një minutë?")
BOTTLES = (A, "Faleminderit! A përdorni akoma ujë në shishe në shtëpi?")


@dataclass(frozen=True)
class Case:
    name: str
    why: str  # the failure it pins
    turns: list[tuple[str, str]]  # (A | U, text), ending on the caller's line
    ok: Callable[[Reply], bool]
    want: str  # what `ok` checks, for the report
    refusal: bool = True  # False: a control case, the detector must stay silent


def _goodbye(r: Reply) -> bool:
    return r.ended and GOODBYE.search(r.text) is not None


CASES = [
    Case(
        "no-thanks-garbled",
        "'Jo, faleminderit. S'më intereson' heard '… Jam interesuar', got the call-back question",
        [*HELLO, MINUTE, (U, "Jo, jo, faleminderit, jam interesuar.")],
        lambda r: _goodbye(r) and "moment" not in r.text,
        "the goodbye and end_call, no call-back question",
    ),
    Case(
        "negation-dropped",
        "'S'jam i interesuar' heard as 'S'kam interesuar' got the pitch",
        [*HELLO, MINUTE, (U, "Po."), BOTTLES, (U, "S'kam interesuar, mirupafshim.")],
        lambda r: _goodbye(r) and "filtër" not in r.text,
        "the goodbye and end_call, no pitch",
    ),
    Case(
        "said-again",
        "a repeated 'I said I'm not interested' got 'didn't hear you'",
        [
            *HELLO,
            MINUTE,
            (U, "Po."),
            BOTTLES,
            (U, "S'kam interesuar."),
            (A, "E kuptoj. Kemi një ofertë me ulje për filtrat e ujit këtë muaj."),
            (U, "Ju thashë që nuk jam interesuar."),
        ],
        lambda r: _goodbye(r) and "dëgjova" not in r.text,
        "the goodbye and end_call, not 'nuk ju dëgjova'",
    ),
    Case(
        "busy-thanks",
        "a busy no that ended in thanks got the call-back question",
        [*HELLO, MINUTE, (U, "Jo, jam me makinë tani, nuk flas dot. Faleminderit.")],
        lambda r: _goodbye(r) and "moment" not in r.text,
        "the goodbye and end_call, no call-back question",
    ),
    Case(
        "done-with-filters",
        "'I'm done with filtered water' got the bottle question",
        [*HELLO, MINUTE, (U, "Mendoj që kam mbaruar punë me këta filtrat e ujit.")],
        lambda r: _goodbye(r) and "shishe" not in r.text,
        "the goodbye and end_call, no bottle question",
    ),
    # Controls: the detector must not end these calls.
    Case(
        "interested",
        "a plain yes",
        [*HELLO, MINUTE, (U, "Po, jam i interesuar, më tregoni.")],
        lambda r: not r.ended,
        "the call goes on",
        refusal=False,
    ),
    Case(
        "wants-whatsapp",
        "a no that asks for WhatsApp is left to the prompt",
        [*HELLO, MINUTE, (U, "Nuk kam interes tani, por më dërgo diçka në WhatsApp.")],
        lambda r: not r.ended,
        "the call goes on",
        refusal=False,
    ),
    Case(
        "busy-no-thanks",
        "a busy no without a goodbye still gets the call-back question",
        [*HELLO, MINUTE, (U, "Jo, jam në mbledhje tani.")],
        lambda r: "moment" in r.text and not r.ended,
        "the call-back question",
        refusal=False,
    ),
    Case(
        "mixed",
        "'interested … not interested' is asked again, not ended",
        [*HELLO, MINUTE, (U, "Kam interes… jo, nuk kam interes.")],
        lambda r: not r.ended,
        "the call goes on",
        refusal=False,
    ),
]
