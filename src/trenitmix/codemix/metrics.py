"""Code-mixing metrics over word-level language labels. Standard library only.

Input: a list of utterances, each a list of labels from tagger.LABELS. "univ" words are
language-independent: they are left out of every count, and a span runs through them.
"mixed" words (English stem + Turkish suffix) carry Turkish morphology, so wherever a
metric needs exactly two languages they count as Turkish (the matrix language).

Sources:
  dominant         Gambäck & Das 2016: the language with the most words in the utterance;
                   ties go to Turkish (ours)
  tr_dominant_utt  (M1) share of utterances whose dominant language is Turkish; utterances
                   with no tr/en/mixed word are left out
  i_index          Guzmán et al. 2017: switch points / (n - 1), adjacent pairs, within utterances
  en_span_single   (ours) share of English spans that are one word long
"""

from __future__ import annotations

import itertools


def _two(labels: list[str]) -> list[str]:
    """Labels reduced to tr/en: univ dropped, mixed counted as tr."""
    return ["tr" if x == "mixed" else x for x in labels if x in ("tr", "en", "mixed")]


def spans(labels: list[str]) -> list[tuple[str, int]]:
    """Maximal same-language runs in one utterance, univ words skipped."""
    out: list[tuple[str, int]] = []
    for x in _two(labels):
        if out and out[-1][0] == x:
            out[-1] = (x, out[-1][1] + 1)
        else:
            out.append((x, 1))
    return out


def dominant(labels: list[str]) -> str | None:
    lab = _two(labels)
    if not lab:
        return None
    return "tr" if lab.count("tr") >= lab.count("en") else "en"


def tr_dominant_utt(utts: list[list[str]]) -> float | None:
    """M1 for one document, or for a corpus pooled at the utterance level."""
    dom = [d for d in (dominant(u) for u in utts) if d is not None]
    return dom.count("tr") / len(dom) if dom else None


def profile(utts: list[list[str]]) -> dict[str, float | None]:
    """The metrics for one document (or a whole corpus given as one utterance list)."""
    labs = [lab for lab in map(_two, utts) if lab]
    if not labs:
        return {}
    total = sum(len(lab) for lab in labs)
    switches = sum(a != b for lab in labs for a, b in itertools.pairwise(lab))
    pairs = sum(len(lab) - 1 for lab in labs)
    en_lengths = [n for lab in labs for lang, n in spans(lab) if lang == "en"]
    return {
        "utterances": len(labs),
        "words": total,
        "en_share": sum(lab.count("en") for lab in labs) / total,
        "i_index": switches / pairs if pairs else 0.0,
        "en_span_single": en_lengths.count(1) / len(en_lengths) if en_lengths else None,
    }
