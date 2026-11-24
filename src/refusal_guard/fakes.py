"""A deterministic stand-in for the LLM, so the replays run offline.

`LiteralModel` reproduces the failure seen live: it takes the caller's words
at face value, the way the model treated the garbled turns, unless the turn
carries a system note telling it to end the call. It is not a model of
Claude; it only makes the "prompt only" vs "detector" comparison repeatable.
The real pass rates (2/5, 4/5, 0/5 → 5/5) came from replays against Claude.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from .detector import GOODBYE
from .model import Message, Reply

#: "Great! This month we have a home water filter on offer. Shall I tell you briefly?"
PITCH = "Shumë mirë! Këtë muaj kemi në ofertë një filtër uji për shtëpinë. Doni t'ju tregoj shkurt?"
#: "All right. Would you like me to call you back at another moment?"
CALL_BACK = "Në rregull. A doni t'ju marr përsëri në një moment të dytë?"
#: "Sorry, I didn't hear you well. Could you say it again?"
NOT_HEARD = "Më falni, nuk ju dëgjova mirë. Mund ta përsërisni?"


class LiteralModel:
    """Follows an end-the-call note; otherwise reads the caller's line literally."""

    def reply(self, system: str, messages: Sequence[Message]) -> Reply:
        last = messages[-1]["content"]
        if "[Sistemi:" in last and "end_call" in last:
            return Reply(f"Në rregull. {GOODBYE}", ["end_call"])
        line = last.lower()
        if "thashë" in line:  # "I said …" over a garbled line read as a contradiction
            return Reply(NOT_HEARD)
        if re.search(r"\bjo\b", line):  # a no reads as "no time now"
            return Reply(CALL_BACK)
        return Reply(PITCH)  # "interesuar" reads as interested
