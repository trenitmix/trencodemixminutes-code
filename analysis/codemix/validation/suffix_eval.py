"""Evaluate suffixes.split on TurEngMix, where m5.py applies it: tokens without an apostrophe
that the tagger labels tr. TurEngMix marks mixed words (W18 does not), so a split() hit is
right when the gold label is mixed.

    python analysis/codemix/validation/suffix_eval.py

counts: tokens per gold label (gold_<label>), split() hits per gold label (hit_gold_<label>),
and for the hits on a word that is not gold mixed, how many have a stem more frequent in English
than in Turkish (tagger.frequent_in_english; hit_gold_<label>_loanstem). recall and precision of the hits; precision once
more with the loan-stem hits left out.
Writes results/codemix/validation/suffix_eval.json.
"""

import json
import sys
from collections import Counter

from trenitmix.codemix.suffixes import split
from trenitmix.codemix.tagger import frequent_in_english, split_words, tag
from trenitmix.core.files import ROOT

sys.path.insert(0, str(ROOT / "analysis" / "codemix"))
import gold


def main() -> None:
    c = Counter()
    for d in gold.turengmix():
        for t in (t for s in gold.sentences(d) for t in s):
            p = split_words(t.word)
            if len(p) != 1 or "'" in t.word or "’" in t.word or tag(p[0], t.initial) != "tr":
                continue
            key = f"gold_{gold.gold_label(t, True)}"
            c[key] += 1
            if r := split(p[0]):
                c[f"hit_{key}"] += 1
                if key != "gold_mixed":
                    c[f"hit_{key}_loanstem"] += frequent_in_english(r[0])
    tp = c["hit_gold_mixed"]
    hits = sum(v for k, v in c.items() if k.startswith("hit_") and not k.endswith("_loanstem"))
    loan = sum(v for k, v in c.items() if k.endswith("_loanstem"))
    res = {
        "turengmix": {
            "counts": dict(sorted(c.items())),
            "recall": tp / c["gold_mixed"],
            "precision": tp / hits,
            "precision_without_loan_stems": tp / (hits - loan),
        }
    }
    out = ROOT / "results" / "codemix" / "validation" / "suffix_eval.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(res, indent=1))
    print(f"-> {out.relative_to(ROOT).as_posix()}")


if __name__ == "__main__":
    main()
