"""English share and insertion or alternation: is the English inserted single terms
(Muysken 2000 insertion) or English clauses and whole English turns (alternation)?

    python analysis/codemix/m2c.py
    python analysis/codemix/m2c.py data/corpus/full_v1.jsonl --name full_v1

Measures, all on the clean view of trenitmix.codemix.refine (fillers, Turkish homographs and
names left out), utterances pooled:
  en_share         share of English words
  en_span_single   share of English spans of length 1
  i_index          switch points per adjacent word pair, within utterances (Guzmán et al. 2017)
  function_share   share of English words that are English function words
  en_dominant_utt  share of utterances whose dominant language is English
Without a corpus, the two gold sets with gold labels (fillers left out, as for the tagger,
because that is a definition; no homograph or name correction) and with the tagger, a gold
sentence as the utterance. With a corpus, one utterance per "[NAME-ROLE]:" line, speakers'
names and roles masked as for M1. No threshold is chosen here.
Writes results/codemix/m2c_reference.json or results/codemix/m2c_<name>.json.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from trenitmix.codemix.metrics import dominant, profile
from trenitmix.codemix.refine import category, triples, view
from trenitmix.codemix.transcript import utterances
from trenitmix.core.files import ROOT, read_jsonl

sys.path.insert(0, str(ROOT / "analysis" / "codemix"))
import gold


def measures(utts: list[list[tuple[str, str, bool]]], corrections: bool = True) -> dict:
    """utts: (word, label, sentence-initial) per word, one list per utterance."""
    clean = [view(t, "clean", corrections=corrections) for t in utts]
    en = [
        w for t, c in zip(utts, clean, strict=True) for w, v in zip(t, c, strict=True) if v == "en"
    ]
    p = profile(clean)
    dom = [d for d in map(dominant, clean) if d is not None]
    return {
        "en_share": p.get("en_share"),
        "en_span_single": p.get("en_span_single"),
        "i_index": p.get("i_index"),
        "function_share": sum(category(*w) == "function" for w in en) / len(en) if en else None,
        "en_dominant_utt": dom.count("en") / len(dom) if dom else None,
    }


def reference() -> dict:
    return {
        name: {
            src: measures(
                [u for d in docs for u in gold.triples(d, has_mixed, src)], src == "tagger"
            )
            for src in ("gold", "tagger")
        }
        for name, docs, has_mixed in gold.sets()
    }


def corpus(path: Path) -> dict:
    return measures(
        [triples(u) for r in read_jsonl(path) for u in utterances(r["transcript"] or "", True)]
    )


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("corpus", type=Path, nargs="?")
    ap.add_argument("--name")
    args = ap.parse_args(argv)
    if args.corpus and not args.name:
        ap.error("--name is required with a corpus")
    if args.corpus:
        res = {"source": args.corpus.as_posix(), **corpus(args.corpus)}
        out = ROOT / "results" / "codemix" / f"m2c_{args.name}.json"
    else:
        res = reference()
        out = ROOT / "results" / "codemix" / "m2c_reference.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(res, indent=1))
    print(f"-> {out.relative_to(ROOT).as_posix()}")


if __name__ == "__main__":
    main()
