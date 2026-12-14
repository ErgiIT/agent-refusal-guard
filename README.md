# agent-refusal-guard

A small piece of code taken out of an Albanian-language AI phone agent I built and run
in production. One of its lines makes outbound sales calls: live since 25 November 2026,
hundreds of calls a day. The real stack is LiveKit Agents,
streaming speech-to-text, Gemini Live for the replies (Claude Haiku 4.5 with
text-to-speech takes over if Gemini fails) and a SIP trunk.

This is an extracted sample, not the full system. The detector is the production code;
everything around it (telephony, STT, TTS, the LLM) is replaced by a small interface and
a fake, so it runs offline.

## The bug

On a live call the caller said *"Jo, faleminderit. S'më intereson"* ("No thanks, I'm not
interested"). The speech-to-text dropped the negation and the agent got *"Jo, faleminderit.
Jam interesuar"*: "No thanks. I'm interested." It took the second half at face value and
asked when to call back. In my own test call the same afternoon, *"S'jam i interesuar"*
came through as *"S'kam interesuar"* and got the sales pitch; when I said it again, the
agent said it hadn't heard me.

I found it from the per-turn logs (every caller line as the STT heard it, next to the
agent's reply) and the call recording: the "s'" was clearly on the recording and missing
from the transcript. Nothing errored. The transcript looked fine, it just meant the
opposite.

## Why a prompt fix wasn't enough

First I added rules to the system prompt: any "interes" after a "jo", "nuk" or "s'" is a
refusal, and so on. I replayed the three failing turns against the model, 5 tries each:
**2/5, 4/5 and 0/5**. Pitching someone who just said no, even one time in five, isn't
acceptable on a sales line.

So the code decides instead. `refusal_note()` reads the caller's turn as heard, and when
it says no, the turn carries a system note telling the model to say the goodbye and call
`end_call`. With the note the same three turns went **5/5** each.

It is deliberately narrow, because ending a call on someone who is interested is worse
than one more turn:

- it fires only when *every* "interes" in the turn is negated, or after "jo, faleminderit";
  a mixed "Kam interes. Nuk kam interes." is left to the model, which asks again;
- it stays silent when the caller asks for more (WhatsApp, a call later, "por" = "but");
- a day later two more shapes from live calls went in: a busy no that ends in "thanks"
  is a goodbye (not the call-back question), and "I'm done with filtered water" is a no.

The failing turns became permanent checks: the detector's cases are in the smoke suite
that runs before every deploy (about 740 deterministic checks now), and the whole turns
are replay cases that run against the model after every prompt change.

## What's here

```
src/refusal_guard/
  detector.py   refusal_note(): the production detector and the two system notes
  model.py      ChatModel protocol and Reply: where Claude plugs in
  fakes.py      LiteralModel: a deterministic stand-in that reproduces the failure
  cases.py      replay cases (refusals + controls that must not end the call)
  replay.py     the harness: N tries per case, a case passes only at N/N
tests/          pytest: the detector alone, and prompt-only vs. detector replays
```

The caller lines in the cases and tests are made up; they keep the same garbles as the
real ones. The fake model takes the caller's words literally unless the turn carries the
note, which is what the real model did on these turns, so "prompt only" fails 0/5 here
every time. The 2/5, 4/5, 0/5 numbers above are from the real model.

## Run it

Python 3.11+.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
ruff check .

python -m refusal_guard.replay                # with the detector: all cases 5/5
python -m refusal_guard.replay --prompt-only  # the prompt rule alone: refusal cases 0/5
```

## License

MIT, Ergi Aliko.
