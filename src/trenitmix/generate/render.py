"""Teacher prompts: the transcript call and the minutes call.

The wording lives in prompts/*.txt; this module only fills the prompts' named $holes.
string.Template rather than str.format, because prompt prose may contain braces; a hole left
unfilled raises instead of rendering.

A card of the designed-negative stratum carries an outcome_profile. discussion_only and
decisions_only fill two holes: a parameter line under the meeting type and a tenth rule
(outcome_line/outcome_rule). Both stand before the closing instruction: a constraint placed
after it was ignored by the teacher.
decisions_and_actions, like a main-corpus card, fills both with nothing, so its prompt is
byte-identical to an unconditioned one.

The minutes prompt has one hole, $tanimlar, filled from trenitmix.core.definitions; its user
turn is the numbered transcript.
"""

from __future__ import annotations

from pathlib import Path
from string import Template

from trenitmix.core.definitions import DEFINITIONS
from trenitmix.core.turns import turns_json

PROMPT_DIR = Path(__file__).parent / "prompts"
TRANSCRIPT = Template((PROMPT_DIR / "transcript.txt").read_text(encoding="utf-8"))
TRANSCRIPT_USER = "Transkripti üret."
CONDITIONED = ("discussion_only", "decisions_only")
# The line is spliced onto the end of the meeting-type line: it starts its own bullet and
# drops the file's trailing newline. The rule owns whole lines and keeps it.
OUTCOME_LINE = {
    p: "\n" + (PROMPT_DIR / f"outcome_line.{p}.txt").read_text(encoding="utf-8").rstrip("\n")
    for p in CONDITIONED
}
OUTCOME_RULE = {
    p: (PROMPT_DIR / f"outcome_rule.{p}.txt").read_text(encoding="utf-8") for p in CONDITIONED
}
UNCONDITIONED = (None, "decisions_and_actions")


def outcome_parts(profile: str | None) -> tuple[str, str]:
    """(parameter line, rule) for a card's outcome_profile; ("", "") when unconditioned.
    An unknown profile raises KeyError rather than silently rendering no constraint."""
    if profile in UNCONDITIONED:
        return "", ""
    return OUTCOME_LINE[profile], OUTCOME_RULE[profile]


def transcript_messages(card: dict) -> list[dict]:
    outcome_line, outcome_rule = outcome_parts(card.get("outcome_profile"))
    system = TRANSCRIPT.substitute(
        meeting_type=card["meeting_type"],
        outcome_line=outcome_line,
        company=card["company"],
        roles=", ".join(card["roles"]),
        tone=card["tone"],
        work_type=card["work_type"],
        component=card["component"],
        outcome_rule=outcome_rule,
    )
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": TRANSCRIPT_USER},
    ]


MINUTES_V2 = Template((PROMPT_DIR / "minutes_v2.txt").read_text(encoding="utf-8")).substitute(
    tanimlar=DEFINITIONS
)


def minutes_v2_messages(turns: list[dict]) -> list[dict]:
    """The minutes call: a fixed brief with the shared definitions, the numbered turns as
    the user turn."""
    return [
        {"role": "system", "content": MINUTES_V2},
        {"role": "user", "content": turns_json(turns)},
    ]
