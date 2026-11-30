"""Did this meeting really assign work? The label of a designed negative.

The label is NOT the card's outcome_profile: a card asks for no task, but the teacher does
not always comply. A label taken from the card would score against a design document rather
than against the data.

A separate call, not the judge: it asks one closed question about the transcript alone,
never sees the minutes, and returns one word.

Three-valued on purpose: yes / no / unreadable. Folding "unreadable" into either side would
count a record we failed to measure as one we measured.
"""

from __future__ import annotations

import re
from pathlib import Path

VERIFY_SYSTEM = (Path(__file__).parent / "prompts" / "has_task.txt").read_text(encoding="utf-8")

# Two separate Turkish traps, and only one of them bites here.
#   `str.lower()` is NOT Turkish-aware: "BAĞLIDIR".lower() is "bağlidir", so a
#   casefold-then-compare would silently miss the dotless i.
#   `re.IGNORECASE`, measured, DOES match across ı / i / İ / I, so HAYIR, hayir,
#   Hayır and HAYİR all hit the same pattern without a character class. A class
#   was written here first; the mutant that removed it survived, and checking
#   why showed the mutant was equivalent rather than the test weak.
# The word boundaries are load-bearing though: a bare substring matches inside
# "hayırseverlik" and "hayırlı işler", which are ordinary Turkish words and would
# turn an unreadable answer into a confident "no".
_YES_RE = re.compile(r"\bevet\b", re.IGNORECASE)
_NO_RE = re.compile(r"\bhayır\b", re.IGNORECASE)


def parse_verdict(text: str) -> bool | None:
    """True (a task was assigned), False (none), or None when unreadable.

    None is a real outcome, not a fallback: a record whose label could not be
    read has to be excluded from the 2x2 rather than assigned to a side.
    """
    if not text:
        return None
    yes = bool(_YES_RE.search(text))
    no = bool(_NO_RE.search(text))
    if yes == no:  # both or neither -- not an answer
        return None
    return yes


def build_verify_messages(transcript: str) -> list[dict]:
    return [
        {"role": "system", "content": VERIFY_SYSTEM},
        {"role": "user", "content": transcript},
    ]
