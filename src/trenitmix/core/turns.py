"""Parse a transcript into turns and classify every speaker tag.

The transcript prompt (generate/prompts/transcript.txt, rule 1) asks for one line per turn,
"[NAME-ROLE]: text". A non-blank line is:
  strict    exactly that: "[" NAME "-" ROLE "]: " text, no space around NAME or ROLE
  loose     a tag the codemix parser still reads (trenitmix.codemix.transcript.TAG): markdown
            around it, no colon, spaces inside ("[Elif- Customer Success]")
  untagged  no tag at all (a continuation line, a stage direction, a heading)
A tag without a hyphen has a name or a role only: "nameless" when it is one of the card's roles
("[CTO]:"), "chorus" otherwise ("[Hepsi]:"). The NAME-ROLE order is decided per transcript by
majority vote against the card's roles: "reversed" when more tags start with a declared role
("[PM - Melis]") than end with one. Nothing is rejected; the parse only counts.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from trenitmix.codemix.transcript import TAG


@dataclass(frozen=True)
class Turn:
    name: str  # "" for a hyphen-less tag
    role: str  # the hyphen-less tag's text goes here
    text: str
    tag: str  # strict, loose, nameless or chorus


@dataclass
class Parsed:
    turns: list[Turn]
    untagged: int  # non-blank lines without a tag
    nameless: int  # hyphen-less tags that are a declared role
    chorus: int  # other hyphen-less tags
    reversed: bool


def norm(role: str) -> str:
    """Case-folded, letters and digits only: "Vendor PM", "VendorPM", "vendor-pm" are one."""
    return re.sub(r"[\W_]+", "", role.casefold())


def parse(transcript: str, declared: list[str]) -> Parsed:
    declared_n = {norm(r) for r in declared}
    tags: list[tuple[str, str, str, bool]] = []  # (head, tail, text, strict); tail "" if none
    untagged = 0
    for line in transcript.splitlines():
        if not line.strip():
            continue
        m = TAG.match(line)
        if not m or not m.group(2).strip():
            untagged += not m
            continue
        raw = m.group(1)
        head, sep, tail = raw.partition("-")
        strict = (
            bool(sep)
            and line.startswith(f"[{raw}]: ")
            and head == head.strip() != ""
            and tail == tail.strip() != ""
        )
        tags.append((head.strip(), tail.strip() if sep else "", m.group(2).strip(), strict))
    head_role = sum(norm(h) in declared_n for h, t, _, _ in tags if t)
    tail_role = sum(norm(t) in declared_n for h, t, _, _ in tags if t)
    rev = head_role > tail_role
    turns = []
    for head, tail, text, strict in tags:
        if not tail:
            turns.append(Turn("", head, text, "nameless" if norm(head) in declared_n else "chorus"))
        else:
            name, role = (tail, head) if rev else (head, tail)
            turns.append(Turn(name, role, text, "strict" if strict else "loose"))
    kinds = [t.tag for t in turns]
    return Parsed(turns, untagged, kinds.count("nameless"), kinds.count("chorus"), rev)


def numbered(transcript: str, declared: list[str]) -> dict:
    """The transcript as numbered turns, the input of the minutes v2 call and of the panel:
    parse()'s turns numbered from 1, each with its tag kind. name is None when the tag has no
    name. Untagged lines are not turns: their text is in no turn and only counted in flags."""
    p = parse(transcript, declared)
    turns = [
        {"turn": i, "name": t.name or None, "role": t.role, "text": t.text, "tag": t.tag}
        for i, t in enumerate(p.turns, 1)
    ]
    flags = {k: getattr(p, k) for k in ("reversed", "untagged", "nameless", "chorus")}
    return {"turns": turns, "flags": flags}


TURN_KEYS = ("turn", "name", "role", "text")


def turns_json(turns: list[dict]) -> str:
    """The turns as a model sees them: a JSON list, one turn per line, without the tag kind."""
    rows = [json.dumps({k: t[k] for k in TURN_KEYS}, ensure_ascii=False) for t in turns]
    return "[\n" + ",\n".join(rows) + "\n]"
