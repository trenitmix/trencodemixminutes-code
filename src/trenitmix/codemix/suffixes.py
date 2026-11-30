"""Turkish suffixes on English stems, written with or without an apostrophe.

A closed grammar of Turkish inflection, after Göksel & Kerslake (2005, Turkish: A
Comprehensive Grammar, ch. 8, Inflectional suffixes): nominal plural, possessive, case, -ki and
copula, and the verbal -lA- with voice, tense-aspect-mood and person. It is not a full analyser.
Suffix vowels may take either harmony class, because an English stem does not follow Turkish
vowel harmony (developer-ların, deploy-lar); d/t and k/ğ alternations are both allowed.

strategy() puts an English content word into one of four integration strategies: bare,
light verb (the next word is a form of et- or yap-: deploy ettim, review yapalım; ol- is left
out, as olarak/olan would be false positives), nominal suffix (deploy'u, deployu) or -lA- verb
(deployladım, deploy'ladım), each suffixed form with or without an apostrophe. A compound
modifier (deploy süreci) is not told apart: it counts as bare.

split() decides a word written without an apostrophe:
  0. A word that is itself English (SCOWL or wordfreq: coffee, again) is no stem + suffix.
  1. If the word or some prefix is a Turkish root (Zemberek's dictionary) and the rest is a
     suffix sequence, the word is Turkish (bankada, kartlar), unless that root is more frequent
     in English than in Turkish (test, sprint: established loans, which the primary convention
     counts as English). The same for a Turkish verb stem (Zemberek's infinitive minus -mAk)
     with verbal suffixes (bitti, gelecek). Roots and stems also count in their softened form
     (kitabı, edelim). A word with no Turkish letter is Turkish too when restoring them gives
     a word wordfreq knows in Turkish and that has such an analysis (gordum -> gördüm, but not
     testleri -> teştleri).
  2. Otherwise, if some prefix of four letters or more is English (SCOWL, or more frequent in
     English by wordfreq) and the rest is a suffix sequence, the word is an English stem with a
     Turkish suffix. When several prefixes qualify, the one most frequent in English wins
     (wordfreq; ties: the longer): http + da, not httpd + a; sand + leri, not sandler + i.
"""

from __future__ import annotations

import itertools
import re
from functools import cache

from wordfreq import zipf_frequency

from trenitmix.codemix.lexicon import words
from trenitmix.codemix.tagger import TR_LETTER, frequent_in_english

V4 = "[ıiuü]"  # i-type suffix vowel, either harmony class
V2 = "[ae]"  # e-type suffix vowel
D = "[dt]"
PL = f"l{V2}r"
POSS = f"(?:{V4}?m(?:{V4}z)?|{V4}?n(?:{V4}z)?|s?{V4}|l{V2}r{V4})"
CASE = f"(?:y?{V4}|y?{V2}|n?{D}{V2}n?|n?{V4}n|y?l{V2}|n{V4}n|n{V2}|n{D}{V2}n?|n{V4}|{D}{V2}k{V4})"
COP = f"(?:{D}{V4}r(?:l{V2}r)?|y?{D}{V4}|y?m{V4}ş)"
NOMINAL = f"(?:{PL})?(?:{POSS})?(?:{CASE})?(?:k[iü](?:n{V4}|n{V2}|l{V2}r)?)?(?:{COP})?"
VOICE = f"(?:n|ş|t|{D}{V4}r)?"
TAM = (
    f"(?:{D}{V4}|m{V4}ş|y?{V2}c{V2}[kğ]|{V4}?yor|m{V2}k|m{V2}(?:s{V4})?|y{V4}p|[ıiuüae]?r|"
    f"m{V2}z|s{V2}|m{V2}l{V4}|y?{V2}b{V4}l|y?{V2}r{V2}k|{D}{V4}[kğ]|y?{V2}n)"
)
PERSON = (
    f"(?:{V4}?m|{V4}?n|{V4}?z|k|n{V4}z|l{V2}r|s{V4}n(?:{V4}z)?|y?{V4}m|y?{V4}z|"
    f"y?{V2}l{V4}m|y?{V4}n{V4}z|y?{V2}y{V4}m)?"
)
# Tense may be absent: the optative and imperative take a person ending directly (edelim).
VERB_TAIL = f"{VOICE}(?:{TAM}(?:{TAM})?)?{PERSON}(?:{NOMINAL})"
NOMINAL_RE = re.compile(NOMINAL)
# -lA- loses its vowel before the progressive: deployla- + -Iyor -> deployluyor.
VERB_RE = re.compile(f"l(?:{V2}{VERB_TAIL}|{V4}yor{PERSON}(?:{NOMINAL}))")
TR_VERB_RE = re.compile(f"(?:{V4}l|{V4}n|{V4}ş|{D}{V4}r)?(?:{TAM}(?:{TAM})?)?{PERSON}(?:{NOMINAL})")
MIN_STEM = 4
ASCII_TR = {"c": "cç", "g": "gğ", "i": "iı", "o": "oö", "s": "sş", "u": "uü"}
MAX_ASCII_SLOTS = 8  # 2**8 spellings at most


def is_suffixes(rest: str) -> str | None:
    """ "noun" when rest is nominal suffixes, "verb" when it is -lA- with verbal suffixes;
    None otherwise. Nominal first: -lAr is a plural before it is an aorist (deploylar), -lA an
    instrumental before an imperative. An empty rest is no suffix."""
    if not rest:
        return None
    if NOMINAL_RE.fullmatch(rest):
        return "noun"
    if VERB_RE.fullmatch(rest):
        return "verb"
    return None


SOFT = {"p": "b", "ç": "c", "t": "d", "k": "ğ"}


def softened(stems: frozenset[str]) -> frozenset[str]:
    """The stems plus their forms before a vowel: a final p, ç, t, k turns into b, c, d, ğ
    (kitap -> kitabı, et- -> edelim)."""
    return stems | {x[:-1] + SOFT[x[-1]] for x in stems if x and x[-1] in SOFT}


@cache
def noun_roots() -> frozenset[str]:
    return softened(words("tr_roots_zemberek.txt"))


@cache
def verb_stems() -> frozenset[str]:
    """Turkish verb stems: Zemberek lists verbs by their infinitive (bitmek -> bit)."""
    roots = words("tr_roots_zemberek.txt")
    return softened(frozenset(r[:-3] for r in roots if r.endswith(("mek", "mak"))))


def english(stem: str) -> bool:
    return stem in words("en_words.txt") or frequent_in_english(stem)


def turkish(w: str) -> bool:
    """A Turkish root or verb stem (softened forms included) with Turkish suffixes."""
    if w in noun_roots() and not frequent_in_english(w):
        return True
    for i in range(len(w) - 1, 1, -1):
        stem, rest = w[:i], w[i:]
        if stem in noun_roots() and not frequent_in_english(stem) and is_suffixes(rest):
            return True
        if stem in verb_stems() and TR_VERB_RE.fullmatch(rest):
            return True
    return False


def ascii_spellings(w: str) -> list[str]:
    """The word with Turkish letters restored where ASCII may stand for them (gordum ->
    gördüm); at most 2**MAX_ASCII_SLOTS spellings."""
    slots = [i for i, ch in enumerate(w) if ch in ASCII_TR]
    if not slots or len(slots) > MAX_ASCII_SLOTS:
        return []
    out = []
    for choice in itertools.product(*(ASCII_TR[w[i]] for i in slots)):
        chars = list(w)
        for i, ch in zip(slots, choice, strict=True):
            chars[i] = ch
        cand = "".join(chars)
        if cand != w:
            out.append(cand)
    return out


@cache
def split(word: str) -> tuple[str, str, str] | None:
    """(English stem, suffixes, "noun" | "verb") for a word written without an apostrophe,
    or None when it is not an English stem with Turkish suffixes."""
    w = word.lower()
    if "'" in w or "’" in w:
        return None
    if english(w) or turkish(w):
        return None
    if not TR_LETTER.search(w) and any(
        zipf_frequency(c, "tr") > 0 and turkish(c) for c in ascii_spellings(w)
    ):
        return None
    found = []
    for i in range(len(w) - 1, MIN_STEM - 1, -1):
        stem, rest = w[:i], w[i:]
        kind = is_suffixes(rest)
        if kind and english(stem):
            found.append((zipf_frequency(stem, "en"), len(stem), stem, rest, kind))
    if not found:
        return None
    _, _, stem, rest, kind = max(found)
    return stem, rest, kind


LIGHT_VERB = re.compile(
    f"(?:et|ed|yap)(?:{V4}l)?(?:{TAM}(?:{TAM})?{PERSON}(?:{NOMINAL})|y?{V2}l{V4}m|y?{V2}y{V4}m|"
    f"{V4}n(?:{V4}z)?)?"
)
STRATEGIES = ("bare", "light_verb", "suffix", "lA")


def light_verb(word: str) -> bool:
    """A form of et- or yap- with a verbal ending, or the bare imperative (et, yap). A noun
    such as yapı or etki has no verbal ending and is not one."""
    return bool(LIGHT_VERB.fullmatch(word.lower()))


def strategy(word: str, label: str, next_word: str | None) -> tuple[str, bool] | None:
    """(strategy, written with an apostrophe) of one word, given its label in the content view
    (en, mixed, or tr for a word split() may claim); None when it is no English content word."""
    suffix = word.replace("’", "'").partition("'")[2]
    if label == "mixed" and suffix:
        kind = is_suffixes(suffix.lower())
        return ("lA" if kind == "verb" else "suffix"), True
    if label == "en":
        return ("light_verb" if next_word and light_verb(next_word) else "bare"), False
    if label == "tr":
        s = split(word)
        if s:
            return ("lA" if s[2] == "verb" else "suffix"), False
    return None
