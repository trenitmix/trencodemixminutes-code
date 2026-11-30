"""M1, Turkish-dominant utterance share: share of utterances whose dominant language (by word
count, Gambäck & Das 2016) is Turkish. "Matrix language" in Myers-Scotton's sense is not
claimed: that needs a test of the finite verb.

    python analysis/codemix/m1.py
    python analysis/codemix/m1.py data/corpus/full_v1.jsonl --name full_v1

Without a corpus, the two gold sets, a gold sentence as the utterance: M1 with gold labels and
with the tagger, and Cohen's kappa of the dominant language, gold vs tagger, on the sentences
where both have a language word. With a corpus, one utterance per "[NAME-ROLE]:" line, with
the speakers' names and roles removed from the text (transcript.mask): M1 pooled over all
utterances with a 95% percentile bootstrap interval over transcripts, and the lowest M1 of a
single transcript.
Writes results/codemix/m1_reference.json or results/codemix/m1_<name>.json.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

from trenitmix.codemix.metrics import dominant, tr_dominant_utt
from trenitmix.codemix.tagger import tag_utterance
from trenitmix.codemix.transcript import utterances
from trenitmix.core.files import ROOT, read_jsonl

sys.path.insert(0, str(ROOT / "analysis" / "codemix"))
import gold

B, SEED = 1000, 0
# written next to each interval, so a reader of the results sees how it was made
CI = {"level": 0.95, "resamples": B, "seed": SEED, "unit": "transcript"}


def ci95(docs: list, stat) -> list[float] | None:
    """Percentile bootstrap over documents: resample documents, recompute stat(docs)."""
    rng = random.Random(SEED)
    stats = (stat([docs[rng.randrange(len(docs))] for _ in docs]) for _ in range(B))
    vals = sorted(v for v in stats if v is not None)  # a resample of empty documents has none
    if not vals:
        return None
    return [vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals)) - 1]]


def pooled(docs: list[list[list[str]]]) -> list[list[str]]:
    return [u for d in docs for u in d]


def kappa(a: list[str], b: list[str]) -> float:
    n = len(a)
    po = sum(x == y for x, y in zip(a, b, strict=True)) / n
    pe = sum((a.count(c) / n) * (b.count(c) / n) for c in set(a) | set(b))
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


def reference() -> dict:
    res = {}
    for name, docs, has_mixed in gold.sets():
        g, t = (
            pooled(
                [[[lab for _, lab, _ in u] for u in gold.triples(d, has_mixed, src)] for d in docs]
            )
            for src in ("gold", "tagger")
        )
        pairs = [(dominant(x), dominant(y)) for x, y in zip(g, t, strict=True)]
        pairs = [(x, y) for x, y in pairs if x and y]
        res[name] = {
            "gold": tr_dominant_utt(g),
            "tagger": tr_dominant_utt(t),
            "kappa": kappa([x for x, _ in pairs], [y for _, y in pairs]),
        }
    return res


def corpus(path: Path) -> dict:
    docs = [
        [[lab for _, lab in tag_utterance(u)] for u in utterances(r["transcript"] or "", True)]
        for r in read_jsonl(path)
    ]
    return {
        "m1": tr_dominant_utt(pooled(docs)),
        "m1_ci95": ci95(docs, lambda ds: tr_dominant_utt(pooled(ds))),
        "ci": CI,
        "min_transcript_m1": min(v for v in map(tr_dominant_utt, docs) if v is not None),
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
        out = ROOT / "results" / "codemix" / f"m1_{args.name}.json"
    else:
        res = reference()
        out = ROOT / "results" / "codemix" / "m1_reference.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(res, indent=1))
    print(f"-> {out.relative_to(ROOT).as_posix()}")


if __name__ == "__main__":
    main()
