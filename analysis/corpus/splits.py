"""Fixed train / dev / test splits of the corpus.

    python analysis/corpus/splits.py

Unit: the topic of the card (component x kind of work), so no topic spans two splits; main records
and negatives are split together. Topics are ordered by sha256(SEED + topic) and dealt to test,
then dev, until each reaches its SHARE of records; the rest is train. Every record of the human
labelling (the first LABELLED records of the queue in results/annotation/packets_v1.json, and the
pilot) is forced into test with its whole topic, so no labelled dialogue's topic is in train.

Leakage check: for every test dialogue, the highest word-trigram Jaccard similarity to any train
dialogue (words as diversity.words: speech only, lower-cased); median and maximum.
Writes results/corpus/splits_full_v1.json; its assignment (seed_id -> split) is the released
split file.
"""

from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter

from trenitmix.core.files import ROOT, read_json, read_jsonl

sys.path.insert(0, str(ROOT / "analysis" / "corpus"))
from diversity import words

CORPUS = "data/corpus/full_v1.jsonl"
MANIFEST = "results/annotation/packets_v1.json"
SEED = "15"
SHARE = {"test": 0.10, "dev": 0.10}
LABELLED = 120  # the queue prefix the annotators label


def topic(r: dict) -> str:
    return f"{r['seed']['component']} || {r['seed']['work_type']}"


def assign(rows: list[dict], forced: set[str]) -> dict[str, str]:
    groups: dict[str, list[str]] = {}
    for r in rows:
        groups.setdefault(topic(r), []).append(r["seed_id"])
    hot = {topic(r) for r in rows if r["seed_id"] in forced}
    order = sorted(groups, key=lambda t: hashlib.sha256((SEED + t).encode()).hexdigest())
    n = len(rows)
    out: dict[str, str] = {}
    size = {"test": 0, "dev": 0}
    for t in sorted(hot, key=order.index):
        for s in groups[t]:
            out[s] = "test"
        size["test"] += len(groups[t])
    for t in order:
        if t in hot:
            continue
        split = "train"
        for k in ("test", "dev"):
            if size[k] + len(groups[t]) / 2 <= SHARE[k] * n:
                split = k
                break
        if split != "train":
            size[split] += len(groups[t])
        for s in groups[t]:
            out[s] = split
    return out


def trigrams(ws: list[str]) -> set[tuple]:
    return {tuple(ws[i : i + 3]) for i in range(len(ws) - 2)}


def cross_max_jaccard(docs: dict, split: dict, src: str, dst: str, tok=str.split) -> dict:
    """For each document of split src, the highest trigram Jaccard to a document of dst."""
    grams = {k: trigrams(tok(v)) for k, v in docs.items()}
    index: dict[tuple, list[str]] = {}
    for k, g in grams.items():
        if split[k] == dst:
            for x in g:
                index.setdefault(x, []).append(k)
    out = {}
    for k, g in grams.items():
        if split[k] != src:
            continue
        shared = Counter(o for x in g for o in index.get(x, ()))
        best = 0.0
        for o, inter in shared.items():
            best = max(best, inter / (len(g) + len(grams[o]) - inter))
        out[k] = best
    return out


def compute(rows: list[dict], manifest: dict) -> dict:
    forced = {e["seed_id"] for e in manifest["queue"][:LABELLED]} | set(manifest["pilot"])
    a = assign(rows, forced)
    texts = {r["seed_id"]: r["transcript"] or "" for r in rows}
    best = sorted(cross_max_jaccard(texts, a, "test", "train", tok=words).values())
    return {
        "seed": SEED,
        "share": SHARE,
        "counts": {
            k: {
                src: sum(1 for r in rows if a[r["seed_id"]] == k and r["source"] == src)
                for src in ("main", "negatives")
            }
            for k in ("train", "dev", "test")
        },
        "jaccard_test_train": {"median": best[len(best) // 2], "max": best[-1]},
        "assignment": dict(sorted(a.items())),
    }


def main() -> None:
    res = compute(read_jsonl(ROOT / CORPUS), read_json(ROOT / MANIFEST))
    out = ROOT / "results" / "corpus" / "splits_full_v1.json"
    out.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "assignment"}, indent=1))


if __name__ == "__main__":
    main()
