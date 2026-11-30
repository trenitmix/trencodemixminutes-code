"""How English terms join Turkish: the integration strategy of each term, with suffixes found
whether or not they are written with an apostrophe.

    python analysis/codemix/m5.py
    python analysis/codemix/m5.py data/corpus/full_v1.jsonl --name full_v1

Every English content word (content view of trenitmix.codemix.refine: fillers, function
words, Turkish homographs and names left out) except acronyms (all-capital stems: PR'ı, API)
gets one strategy (suffixes.strategy): bare, light verb (et-/yap- next: deploy ettim),
nominal suffix (deploy'u, deployu) or -lA- verb (deployladım). A word the tagger calls tr
counts when suffixes.split() finds an English stem with Turkish suffixes (deployu, toollar).
Measures:
  inflected        share of terms with a suffix or -lA-
  inflected_or_lv  inflected, or bare with a light verb
  apostrophe       share of inflected terms written with an apostrophe
Gold labels: a gold-mixed word without an apostrophe is a suffix or -lA- by suffixes.split(),
else a suffix; W18 has no mixed label (its annotators tag deploy'u as English), so there a
gold-English word is inflected when it has an apostrophe or split() finds a suffix. A
compound modifier (deploy süreci) is not told apart: it is bare. With a corpus, inflected has
a 95% percentile bootstrap interval over transcripts.
Writes results/codemix/m5_reference.json or results/codemix/m5_<name>.json.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from trenitmix.codemix.refine import category, triples, view
from trenitmix.codemix.suffixes import is_suffixes, light_verb, split, strategy
from trenitmix.codemix.tagger import _split
from trenitmix.codemix.transcript import utterances
from trenitmix.core.files import ROOT, read_jsonl

sys.path.insert(0, str(ROOT / "analysis" / "codemix"))
import gold
from m1 import CI, ci95


def word_strategy(words: list[str], labels: list[str], i: int, source: str):
    """strategy() for the tagger; for gold labels: mixed by apostrophe or split(), never a
    claim on a gold-Turkish word."""
    w, lab = words[i], labels[i]
    nxt = words[i + 1] if i + 1 < len(words) else None
    if source == "tagger":
        return strategy(w, lab, nxt)
    if source == "w18" and lab == "en" and ("'" in w or "’" in w or split(w)):
        lab = "mixed"
    if lab == "mixed":
        suffix = w.replace("’", "'").partition("'")[2]
        if suffix:
            return ("lA" if is_suffixes(suffix.lower()) == "verb" else "suffix"), True
        s = split(w)
        return ("lA" if s and s[2] == "verb" else "suffix"), False
    if lab == "en":
        return ("light_verb" if nxt and light_verb(nxt) else "bare"), False
    return None


def doc_counts(doc: list[list[tuple]], source: str = "tagger") -> Counter:
    """(strategy, apostrophe) -> number of terms in one document. source: "tagger", or the
    gold set's name for gold labels."""
    c: Counter = Counter()
    for t in doc:
        labels = view(t, "content", corrections=source == "tagger")
        words = [w for w, _, _ in t]
        for i, ((w, lab, ini), vlab) in enumerate(zip(t, labels, strict=True)):
            if vlab == "out":
                continue
            st = word_strategy(words, labels, i, source)
            if st is None:
                continue
            stem = split(w)[0] if source == "tagger" and vlab == "tr" else _split(w)[0]
            if category(w, lab, ini) != "acronym" and not (len(stem) >= 2 and stem.isupper()):
                c[st] += 1
    return c


def scalars(c: Counter) -> dict:
    n = Counter()
    for (s, _), k in c.items():
        n[s] += k
    total = sum(n.values())
    inflected = n["suffix"] + n["lA"]
    return {
        "inflected": inflected / total if total else None,
        "inflected_or_lv": (inflected + n["light_verb"]) / total if total else None,
        "apostrophe": (c[("suffix", True)] + c[("lA", True)]) / inflected if inflected else None,
    }


def reference() -> dict:
    res = {}
    for name, docs, has_mixed in gold.sets():
        g = sum((doc_counts(gold.triples(d, has_mixed, "gold"), name) for d in docs), Counter())
        t = sum((doc_counts(gold.triples(d, has_mixed, "tagger")) for d in docs), Counter())
        res[name] = {"gold": scalars(g), "tagger": scalars(t)}
    return res


def corpus(path: Path) -> dict:
    docs = [
        doc_counts([triples(u) for u in utterances(r["transcript"] or "", True)])
        for r in read_jsonl(path)
    ]
    return {
        **scalars(sum(docs, Counter())),
        "inflected_ci95": ci95(docs, lambda ds: scalars(sum(ds, Counter()))["inflected"]),
        "ci": CI,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("corpus", type=Path, nargs="?")
    ap.add_argument("--name")
    args = ap.parse_args(argv)
    if args.corpus and not args.name:
        ap.error("--name is required with a corpus")
    if args.corpus:
        res = {"source": args.corpus.as_posix(), **corpus(args.corpus)}
        out = ROOT / "results" / "codemix" / f"m5_{args.name}.json"
    else:
        res = reference()
        out = ROOT / "results" / "codemix" / "m5_reference.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(res, indent=1))
    print(f"-> {out.relative_to(ROOT).as_posix()}")


if __name__ == "__main__":
    main()
