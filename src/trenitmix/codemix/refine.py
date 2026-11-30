"""Measurement-time cleaning of tagger labels for the English-term measures.

The tagger is not changed (M1 keeps its labels); this module only decides which tagger-English
words count as English terms. A word the tagger labels en or mixed falls into one category,
checked in this order:
  filler     en; in en_fillers_ewt.txt (umm, ok, yeah): not a language word
  function   en; in en_function_words_ewt.txt (an, can, the, is): English, but not a content
             word, so it never makes an utterance count as having an English insertion
  acronym    the stem is all capitals, two letters or more (PR'ı, API, SLA): a term, counted
             as one, but kept apart from ne
  ne         capitalised and not sentence-initial (Kafka'ya, PostgreSQL): a name, left out by
             the views unless keep_ne is given
  homograph  the stem is known to wordfreq in Turkish and at least as frequent there as in
             English (ilk, tam, son, sen, internet): the reverse of tagger.frequent_in_english;
             or, given its neighbours, a bare English function word that is Turkish in a fixed
             collocation (COLLOCATIONS: şu an, not aldım, on dakika, can sıkıcı)
  term       anything else the tagger calls en or mixed
Every other label (tr, univ) is kept as it is.

Views (one label per word, as metrics.py expects; a word left out gets the label "out", which
every metric ignores):
  clean    filler and homograph left out; ne left out, or kept with keep_ne
  content  clean, with function words also left out
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from wordfreq import zipf_frequency

from trenitmix.codemix.lexicon import words
from trenitmix.codemix.tagger import _split, tag, words_with_starts

CATEGORIES = ("filler", "function", "acronym", "ne", "homograph", "term")
TR_TAIL = "[a-zçğıöşü]*"
# Turkish collocations of a word that is an English function word, as (previous word, next
# word) patterns; either one decides. Hand-written by the authors; the gold sets were not used
# to write them. On the gold sets every one of the 9 words they catch is Turkish; they miss some
# (bi an, dip not). "her an" is left out: "give her an update" is English. The next word must
# not be English itself (not also, on the).
COLLOCATIONS = {
    "an": (re.compile("şu|bu|o|bir|aynı|son|ilk|hangi"), None),
    "not": (None, re.compile(f"(?:al|ed|et|düş|tut){TR_TAIL}|olarak")),
    "on": (
        re.compile("yüzde|saat"),
        re.compile(
            "(?:bir|iki|üç|dört|beş|altı|yedi|sekiz|dokuz|dakika|saniye|saat|gün|hafta|yıl|"
            f"sene|kişi|kez|defa|bin|milyon){TR_TAIL}"
        ),
    ),
    "can": (None, re.compile(f"(?:sık|yak){TR_TAIL}|alıcı")),
}

Neighbour = tuple[str, str, bool] | None


def collocation(word: str, prev: Neighbour, nxt: Neighbour) -> bool:
    """A bare English function word that is Turkish here (şu an, not aldım, on dakika)."""
    pats = COLLOCATIONS.get(word.lower())
    if pats is None:
        return False
    before, after = pats
    if before and prev and before.fullmatch(prev[0].lower()):
        return True
    return bool(after and nxt and nxt[1] not in ("en", "mixed") and after.fullmatch(nxt[0].lower()))


def category(
    word: str, label: str, sentence_initial: bool, prev: Neighbour = None, nxt: Neighbour = None
) -> str | None:
    """Category of an en/mixed word; None for any other label. prev and nxt, the neighbouring
    (word, label, sentence-initial) triples, are needed only for the collocation rule."""
    if label not in ("en", "mixed"):
        return None
    stem = _split(word)[0]
    low = stem.lower()
    if label == "en" and word.lower() in words("en_fillers_ewt.txt"):
        return "filler"
    if label == "en" and collocation(word, prev, nxt):
        return "homograph"
    if label == "en" and low in words("en_function_words_ewt.txt"):
        return "function"
    if len(stem) >= 2 and stem.isupper():
        return "acronym"
    if word[0].isupper() and not sentence_initial:
        return "ne"
    tr = zipf_frequency(low, "tr")
    if tr > 0 and tr >= zipf_frequency(low, "en"):
        return "homograph"
    return "term"


def triples(text: str) -> list[tuple[str, str, bool]]:
    """(word, tagger label, sentence-initial) for one utterance. The label is exactly
    tagger.tag_utterance's."""
    return [(w, tag(w, ini), ini) for w, ini in words_with_starts(text)]


def loan(word: str) -> bool:
    return _split(word)[0].lower() in words("tr_roots_zemberek.txt")


def view(
    tagged: Iterable[tuple[str, str, bool]],
    name: str,
    keep_ne: bool = False,
    corrections: bool = True,
) -> list[str]:
    """Labels of one utterance, given (word, label, sentence-initial) triples. Filler and
    function are definitions and apply to any labels; homograph and ne correct tagger errors,
    so for human gold labels pass corrections=False."""
    if name not in ("clean", "content"):
        raise ValueError(name)
    drop = {"filler"} | ({"function"} if name == "content" else set())
    if corrections:
        drop |= {"homograph"} if keep_ne else {"homograph", "ne"}
    tagged = list(tagged)
    out = []
    for i, (w, lab, ini) in enumerate(tagged):
        prev = tagged[i - 1] if i else None
        nxt = tagged[i + 1] if i + 1 < len(tagged) else None
        c = category(w, lab, ini, prev, nxt)
        out.append("out" if c in drop else lab)
    return out
