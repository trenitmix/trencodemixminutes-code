"""Second-reader agreement on word language in the language set

    python analysis/codemix/reader_agreement.py --name human

The five dialogues of the language set read twice (#dil2; lang_gold.split_seeds "dil2"): the
first reader's labels (--first, lang_labels.py --out) against the second reader's (--second,
lang_labels.py --second-out), on the dialogues both labelled. Words are the tagger's words and a
word's label is mapped as for the tagger's scoring (lang_gold.turn_triples: tr, en, mixed, univ),
so this is the ceiling the tagger's agreement is read against. Raw agreement, Cohen's kappa over
the four labels and a 95 % percentile bootstrap over dialogues (lang_gold's B and seed). Without
a second reader the result is null.
Writes results/codemix/reader_agreement_<name>.json.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from trenitmix.core.files import ROOT

sys.path.insert(0, str(ROOT / "analysis" / "codemix"))

import lang_gold as pg

FIRST = "data/annotation/packets_v1/lang_labels"
SECOND = "data/annotation/packets_v1/lang_labels_r2"


def paired(first: Path, second: Path) -> list[str]:
    if not first.is_dir() or not second.is_dir():
        return []
    a = {f.stem for f in first.glob("*.json")}
    b = {f.stem for f in second.glob("*.json")}
    return sorted(a & b, key=int)


def _pairs(d1: list, d2: list) -> list[tuple[str, str]]:
    return [
        (x[1], y[1]) for u1, u2 in zip(d1, d2, strict=True) for x, y in zip(u1, u2, strict=True)
    ]


def agreement(docs1: list, docs2: list) -> dict:
    """docs: per dialogue, per turn, the gold triples (word, label, sentence-initial)."""
    per_doc = [_pairs(a, b) for a, b in zip(docs1, docs2, strict=True)]
    pairs = [p for d in per_doc for p in d]

    def kap(idx: list[int]) -> float | None:
        return pg.kappa([p for i in idx for p in per_doc[i]])

    return {
        "documents": len(per_doc),
        "words": len(pairs),
        "agreement": sum(a == b for a, b in pairs) / len(pairs) if pairs else None,
        "kappa": pg.kappa(pairs),
        "kappa_ci95": pg._pct(pg._boot(len(per_doc), kap)),
    }


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--first", type=Path, default=Path(FIRST))
    ap.add_argument("--second", type=Path, default=Path(SECOND))
    ap.add_argument("--name", required=True)
    a = ap.parse_args(argv)
    first = a.first if a.first.is_absolute() else ROOT / a.first
    second = a.second if a.second.is_absolute() else ROOT / a.second
    keys = paired(first, second)
    res = None
    if keys:
        g1, _, k1 = pg.documents(ROOT, first, "dil2")
        g2, _, k2 = pg.documents(ROOT, second, "dil2")
        d1 = {k: d for k, d in zip(k1, g1) if k in keys}
        d2 = {k: d for k, d in zip(k2, g2) if k in keys}
        both = sorted(set(d1) & set(d2), key=int)
        if both:
            res = agreement([d1[k] for k in both], [d2[k] for k in both]) | {"packets": both}
    out = ROOT / "results" / "codemix" / f"reader_agreement_{a.name}"
    body = {"first": a.first.as_posix(), "second": a.second.as_posix(), "result": res}
    out.with_suffix(".json").write_text(json.dumps(body, indent=1) + "\n", encoding="utf-8")
    print("pending: no second reader" if res is None else f"{res['words']} words -> {out}.json")


if __name__ == "__main__":
    main()
