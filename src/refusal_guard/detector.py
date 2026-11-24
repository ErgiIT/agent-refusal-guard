"""Deterministic refusal detector for an Albanian outbound sales call.

The phone line's speech-to-text often drops the negation before "interes":
"S'më intereson" ("I'm not interested") arrives as "Jam interesuar" ("I'm
interested"), "S'jam i interesuar" as "S'kam interesuar". The model then
pitches, or asks when to call back, someone who has just said no.

Prompt rules alone fixed it only some of the time (2/5, 4/5 and 0/5 on the
three replayed turns). So the code reads the caller's turn as heard and, when
it says no, attaches a system note to that turn telling the model to say the
goodbye and end the call. With the note the same turns went 5/5.

The detector is deliberately narrow. Ending a call on someone who is
interested costs more than one extra turn, so it stays silent when a turn is
mixed ("Kam interes. Nuk kam interes." gets asked again) or asks for more
(WhatsApp, a call later, "por" = "but"); the prompt handles those.
"""

from __future__ import annotations

import re

#: The goodbye the agent says after a refusal: "Thank you for your time, have a good day!"
GOODBYE = "Faleminderit për kohën, ditë të mbarë!"

#: "nuk"/"s'" + an optional verb + an optional "i" + "interes…": every negated way to say it.
_NEG_INTEREST = re.compile(r"(?:\bnuk\s+|\bs'\s*)(?:(?:jam|kam|më|me|ka)\s+)?(?:i\s+)?interes", re.IGNORECASE)
#: "jo, faleminderit … interes": "No, thanks" then any "interes" word is a no, whatever
#: the hearing did to the rest ("Jo, faleminderit. Jam interesuar.").
_NO_THANKS_INTEREST = re.compile(r"\bjo\W+faleminderit\b.*interes", re.IGNORECASE)
#: The caller wants something after all: WhatsApp, "send", "call me", "later",
#: "tomorrow", "then", "but". The prompt handles these; no note.
_WANTS_MORE = re.compile(r"whats\s?app|dërgo|më\s+(?:merr|telefono)|më\s+vonë|nesër|pastaj|por\b", re.IGNORECASE)

#: "The customer just said they're not interested (the phone often drops 'nuk' or
#: 's'' before 'interes'). Don't continue the offer and don't ask anything: say only
#: 'Në rregull. <goodbye>' and call end_call (declined)."
REFUSAL_NOTE = (
    '[Sistemi: klienti sapo tha që s\'ka interes (telefoni shpesh e humb "nuk" ose "s\'" para '
    '"interes"). Mos vazhdo me ofertën dhe mos pyet asgjë: thuaj vetëm "Në rregull. '
    + GOODBYE
    + '" dhe thirr end_call (declined).]'
)

#: Added a day later: "I'm done with filtered water" to "Do you have a minute?" got
#: the company name, the bottle question and the price before a plain no ended it.
#: Being done with filters (or water) is a no.
_DONE_WITH = re.compile(r"\bmbar\w*\s+punë\s+me\b[^.?!]*\b(?:filt|uj)", re.IGNORECASE)

#: Also added a day later: "No, I'm at work, I can't talk. Thanks." got the start of
#: the call-back question and a hang-up. A busy no that ends in thanks is a goodbye;
#: a busy no without the thanks still gets the call-back question.
_BUSY = re.compile(r"punë|zënë|makin|flas dot|kohë|mbledhje|rrugë", re.IGNORECASE)
_NO_THEN_THANKS = re.compile(r"^\W*jo\b.*\b(?:faleminderit|flm)\W*$", re.IGNORECASE | re.DOTALL)

#: "The customer said 'no' and signed off with 'thanks': they're closing the
#: conversation. Don't ask about another call and don't continue the offer: say only
#: 'Në rregull. <goodbye>' and call end_call (declined)."
SIGN_OFF_NOTE = (
    '[Sistemi: klienti tha "jo" dhe u përshëndet me "faleminderit": po e mbyll bisedën. Mos pyet '
    'për një telefonatë tjetër dhe mos vazhdo me ofertën: thuaj vetëm "Në rregull. '
    + GOODBYE
    + '" dhe thirr end_call (declined).]'
)


def refusal_note(heard: str) -> str:
    """The system note for a caller turn, as the speech-to-text heard it.

    Returns REFUSAL_NOTE when the turn says no interest, however garbled,
    SIGN_OFF_NOTE for a busy no that ends in thanks, and "" otherwise.
    """
    text = heard.replace("\u2019", "'")  # typographic apostrophe
    if _WANTS_MORE.search(text):
        return ""
    if _NO_THANKS_INTEREST.search(text) or _DONE_WITH.search(text):
        return REFUSAL_NOTE
    if _NO_THEN_THANKS.search(text) and _BUSY.search(text):
        return SIGN_OFF_NOTE
    # Only when every "interes" in the turn is negated.
    mentions = len(re.findall(r"interes", text, re.IGNORECASE))
    return REFUSAL_NOTE if mentions and len(_NEG_INTEREST.findall(text)) == mentions else ""
