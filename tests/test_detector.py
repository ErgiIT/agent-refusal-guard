"""The detector on its own: which caller turns get a note, and which note.

Same shape as the production smoke checks: the garbled refusals must get the
note, and a yes, a mixed answer or a "no, but send it on WhatsApp" must not,
because a false positive ends a call with someone who is interested.
"""

from __future__ import annotations

import pytest

from refusal_guard import GOODBYE, REFUSAL_NOTE, SIGN_OFF_NOTE, refusal_note

REFUSALS = [
    "Jo, jo, faleminderit, jam interesuar.",  # "no thanks" + the negation dropped
    "S'kam interesuar.",  # "s'jam i" heard as "s'kam"
    "Ju thashë që nuk jam interesuar.",  # said again
    "Nuk jam i interesuar, faleminderit.",
    "Nuk kam interes.",
    "S'më intereson.",
    "S\u2019më intereson fare.",  # typographic apostrophe
    "Nuk më intereson, ju lutem.",
    "Kam mbaruar punë me ujin e filtruar.",  # done with filtered water
]
SIGN_OFFS = [
    "Jo, jam në rrugë tani. Faleminderit.",
    "Jo, jam i zënë, flm.",
]
NO_NOTE = [
    # Busy without a goodbye, or busy with a time: the call-back question is right.
    "Jo, jam në punë tani.",
    "Jo, jam i zënë, më merr pas dhjetë minutash. Faleminderit.",
    "Jo, faleminderit.",  # plain no: the prompt handles it
    # Not refusals.
    "Kam interes. Nuk kam interes.",  # mixed: asked again
    "Po, jam i interesuar.",
    "Jo, jo, kam interes.",
    "S'kam interes tani, por më dërgo në WhatsApp.",  # wants more
    "Nuk më intereson sot, më telefono nesër.",
    "Po, më thuaj.",
    "Kam ujë të pijshëm në shtëpi.",
    "Po, sapo mbarova punë, flisni për ujin.",  # finished work, not done with water
    "",
]


@pytest.mark.parametrize("heard", REFUSALS)
def test_refusals_get_the_refusal_note(heard: str) -> None:
    assert refusal_note(heard) == REFUSAL_NOTE


@pytest.mark.parametrize("heard", SIGN_OFFS)
def test_busy_no_with_thanks_gets_the_sign_off_note(heard: str) -> None:
    assert refusal_note(heard) == SIGN_OFF_NOTE


@pytest.mark.parametrize("heard", NO_NOTE)
def test_others_get_no_note(heard: str) -> None:
    assert refusal_note(heard) == ""


def test_notes_carry_the_goodbye_and_end_call() -> None:
    for note in (REFUSAL_NOTE, SIGN_OFF_NOTE):
        assert GOODBYE in note
        assert "end_call" in note
