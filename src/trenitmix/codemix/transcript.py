"""Split a transcript into utterances: the text after each "[NAME-ROLE]:" tag."""

from __future__ import annotations

import re

# Same anchoring as the generation-time gates: optional markdown before the tag, colon optional.
TAG = re.compile(r"^[\s>*_-]*\[([^\]\n]{1,60})\][*_]*:?\s*(.*)$")


def speakers(transcript: str) -> list[str]:
    """Names and roles from the "[NAME-ROLE]" tags, e.g. "Can-Vendor PM" -> "Can", "Vendor PM"."""
    tags = [m.group(1) for m in map(TAG.match, transcript.splitlines()) if m]
    out = {p.strip() for t in tags for p in t.split("-", 1) if p.strip()}
    return sorted(out, key=len, reverse=True)


def mask(text: str, phrases: list[str]) -> str:
    """Drop each whole-word occurrence of a phrase, with any suffix after an apostrophe
    (Can'a, Vendor PM'e); case-insensitive. "backend servisi" stays when the role is
    "Backend Dev": a role is removed only as its full phrase."""
    if not phrases:
        return text
    alt = "|".join(re.escape(p) for p in phrases)
    pat = rf"(?<![^\W\d_])(?:{alt})(?:['’][^\W\d_]+)?(?![^\W\d_])"
    return re.sub(pat, " ", text, flags=re.IGNORECASE)


def turns(transcript: str, mask_speakers: bool = False) -> list[tuple[str, str]]:
    """(role, text) per utterance; the role is the tag's part after the first hyphen, as the
    teacher wrote it ("Can-Vendor PM" -> "Vendor PM"). With mask_speakers, the speakers' names
    and roles are removed from the text, so a person called Can or a role such as "Vendor PM"
    is not counted as English."""
    phrases = speakers(transcript) if mask_speakers else []
    return [
        (m.group(1).split("-", 1)[-1].strip(), mask(m.group(2).strip(), phrases))
        for m in map(TAG.match, transcript.splitlines())
        if m and m.group(2).strip()
    ]


def utterances(transcript: str, mask_speakers: bool = False) -> list[str]:
    """The texts of turns()."""
    return [text for _, text in turns(transcript, mask_speakers)]
