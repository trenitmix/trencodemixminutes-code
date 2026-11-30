"""One language label per word: tr, en, mixed (English stem + Turkish suffix) or univ.

Rules, applied in order; every word list is a published resource (see data/):
  0. contains a dot (node.js, main.py)              -> en (mixed with a suffix) if English
                                                       by wordfreq, else univ
  1. contains a Turkish-specific letter (çğıöşü)    -> tr, or mixed if the part before an
                                                       apostrophe is an English word, by SCOWL
                                                       or wordfreq as in rule 3 (each part of a
                                                       hyphenated one: follow-up'ı)
  2. Turkish stopword (Can et al. 2008)             -> tr
  3a. English contraction after apostrophe (I'll)   -> en   (Penn Treebank clitics)
  3. English stem + apostrophe + suffix (deploy'u)  -> mixed
  4. English word: SCOWL (>= 3 letters), or more    -> en
     frequent in English than in Turkish (wordfreq, Speer 2022)
  5. capitalised mid-sentence (proper noun) or <= 2 letters -> univ; a sentence starts the
     utterance and after . ! ? … or : (sentence_initial)
  6. otherwise                                      -> tr   (Yirmibeşoğlu & Eryiğit 2018:
                                                       a word in neither lexicon is Turkish)
Words (split_words): text is NFC-normalised; a word starts with a letter and runs on
through letters and digits. A hyphen (also U+2010, U+2011) joins (e-posta, GPT-4); so does
a dot, unless a capital follows (Node.js'e joins, "bitti.Yarın" does not). An apostrophe
starts a suffix of letters (deploy'u). Dashes, slashes, underscores and commas split.
"""

from __future__ import annotations

import re
import unicodedata
from functools import cache

from wordfreq import zipf_frequency

from trenitmix.codemix.lexicon import words

HYPHEN = "-\u2010\u2011"  # hyphen-minus, hyphen, non-breaking hyphen
CAPITAL = "A-ZÀ-ÖØ-ÞĞİŞ"  # Latin-1 and Turkish capitals: a dot before one splits
WORD = re.compile(
    rf"[^\W\d_][^\W_]*(?:[{HYPHEN}][^\W_]+|\.(?![{CAPITAL}])[^\W_]+)*(?:['’][^\W\d_]+)?"
)
HYPHEN_RE = re.compile(f"[{HYPHEN}]")
TR_LETTER = re.compile(r"[çğıöşüÇĞİÖŞÜ]")
SENTENCE_END = re.compile(r"[.!?…:]\s*$")
LABELS = ("tr", "en", "mixed", "univ")


def _split(word: str) -> tuple[str, str]:
    stem, _, suffix = word.replace("’", "'").partition("'")
    return stem, suffix


@cache
def frequent_in_english(word: str) -> bool:
    """English terms missing from SCOWL (frontend, kubernetes): Zipf frequency in English
    above Turkish, wordfreq 3.1.1. Parameter-free; a word unknown to both is not English."""
    return zipf_frequency(word, "en") > zipf_frequency(word, "tr")


def tag(word: str, sentence_initial: bool) -> str:
    en = words("en_words.txt")
    stem, suffix = _split(word)
    # "İ".lower() is "i" + U+0307 (combining dot), which wordfreq knows in no language.
    low, stem_low = word.lower(), stem.lower().replace("\u0307", "")
    if "." in stem:
        if frequent_in_english(stem_low):  # SCOWL has no dotted words
            return "mixed" if suffix else "en"
        return "univ"
    if TR_LETTER.search(word):
        if suffix:
            parts = HYPHEN_RE.split(stem_low)
            return "mixed" if all(p in en or frequent_in_english(p) for p in parts) else "tr"
        return "tr"
    if low in words("tr_stopwords_can2008.txt"):
        return "tr"
    if suffix and suffix.lower() in words("en_contractions.txt"):
        return "en"
    if suffix and (stem_low in en or frequent_in_english(stem_low)):
        return "mixed"
    if (stem_low in en and len(stem) >= 3) or frequent_in_english(stem_low):
        return "en"
    if (word[0].isupper() and not sentence_initial) or len(word) <= 2:
        return "univ"
    return "tr"


def tag_utterance(text: str) -> list[tuple[str, str]]:
    """[(word, label), ...] for one utterance."""
    return [(w, tag(w, ini)) for w, ini in words_with_starts(text)]


def words_with_starts(text: str) -> list[tuple[str, bool]]:
    """(word, sentence-initial) for one utterance: the first word, and any word after
    . ! ? … or : inside it."""
    text = unicodedata.normalize("NFC", text)
    return [
        (m.group(), i == 0 or bool(SENTENCE_END.search(text[: m.start()])))
        for i, m in enumerate(WORD.finditer(text))
    ]


def split_words(text: str) -> list[str]:
    return [w for w, _ in words_with_starts(text)]
