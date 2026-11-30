"""Read the gold sets into one shape: documents of tokens with gold labels.

Token fields: word, initial (first word of its sentence), lang ("tr" | "en" | "other"),
mixed (English stem + Turkish suffix, as the gold set marks it), ne (named entity).
"""

from __future__ import annotations

import csv
from dataclasses import dataclass

from trenitmix.codemix.tagger import split_words, tag
from trenitmix.core.files import ROOT

GOLD = ROOT / "data" / "gold"


@dataclass(frozen=True)
class Tok:
    word: str
    initial: bool
    lang: str
    mixed: bool
    ne: bool


def w18() -> list[list[Tok]]:
    """One token per line "word tag" (t/e); a blank line ends a post. The annotators tag an
    English stem with a Turkish suffix as e, so this set has no separate mixed label."""
    docs, cur = [], []
    for line in (GOLD / "w18/tagged.txt").read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if not parts:
            if cur:
                docs.append(cur)
            cur = []
            continue
        word, t = parts[0], parts[-1]
        if t in ("t", "e"):
            cur.append(Tok(word, not cur, "tr" if t == "t" else "en", False, False))
    if cur:
        docs.append(cur)
    return docs


def turengmix() -> list[list[Tok]]:
    """All 250 posts, in file order. mixed = borrowed_suffix MIXED or lid MIXED; NE tokens keep
    their mixed flag (netflix'in) but carry ne=True."""
    docs: dict[str, list[Tok]] = {}
    with open(GOLD / "turengmix/benchmark.csv", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            mixed = r["borrowed_suffix"] == "MIXED" or r["lid"] == "MIXED"
            lang = {"TR": "tr", "EN": "en"}.get(r["lid"], "other")
            tok = Tok(r["token"], r["tok_id"] == "0", lang, mixed, r["lid"] == "NE")
            docs.setdefault(r["doc_id"], []).append(tok)
    return list(docs.values())


def sentences(doc: list[Tok]) -> list[list[Tok]]:
    """A gold sentence plays the role of an utterance (W18 marks posts only)."""
    out: list[list[Tok]] = []
    for t in doc:
        if t.initial or not out:
            out.append([])
        out[-1].append(t)
    return out


def gold_label(t: Tok, has_mixed: bool) -> str:
    if t.ne or (t.lang == "other" and not t.mixed):
        return "univ"
    if t.mixed and has_mixed:
        return "mixed"
    return t.lang if t.lang in ("tr", "en") else "univ"


def triples(doc: list[Tok], has_mixed: bool, source: str) -> list[list[tuple[str, str, bool]]]:
    """Per gold sentence, (word, label, sentence-initial), as refine.triples gives for an
    utterance. source "gold" or "tagger"; for the tagger, a gold token its tokenizer would
    split (or drop) is left out."""
    out = []
    for s in sentences(doc):
        if source == "gold":
            out.append([(t.word, gold_label(t, has_mixed), t.initial) for t in s])
        else:
            parts = [(t, split_words(t.word)) for t in s]
            out.append([(p[0], tag(p[0], t.initial), t.initial) for t, p in parts if len(p) == 1])
    return out


def sets() -> list[tuple[str, list[list[Tok]], bool]]:
    """(name, documents, whether the set has a mixed label) for both gold sets."""
    return [("w18", w18(), False), ("turengmix", turengmix(), True)]
