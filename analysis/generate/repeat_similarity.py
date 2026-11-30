"""Determinism of identical teacher requests (probe, 2026-10-15).

    python analysis/generate/repeat_similarity.py data/probe/det_t0/transcript.jsonl --name t0

Input: the records of `trenitmix.generate.teacher transcript OUT --cards FILE --repeat N` (N
identical requests per card). Per card:
  distinct      how many different outputs the N identical requests gave (1 = all identical)
  within        mean word-trigram Jaccard similarity over pairs of repeats of the card
Over all cards: n_cards, requests (repeats without a problem), distinct_outputs (summed over
cards), temperature (the cards' one temperature; None if they differ), within_mean, within_min
and within_max (over the cards' within values).
Writes results/generate/repeat_similarity_<name>.json.
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from itertools import combinations
from pathlib import Path

from trenitmix.core.files import ROOT, read_jsonl


def trigrams(text: str) -> set[tuple[str, str, str]]:
    w = text.lower().split()
    return set(zip(w, w[1:], w[2:], strict=False))


def jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a | b else 1.0


def mean(xs: list[float]) -> float | None:
    return sum(xs) / len(xs) if xs else None


def summarise(records: list[dict]) -> dict:
    by_card: dict[str, list[dict]] = defaultdict(list)
    for r in records:
        if not r["problems"]:
            by_card[r["seed_id"]].append(r)
    cards = {}
    for sid, rs in sorted(by_card.items()):
        rs.sort(key=lambda r: r["repeat"])
        texts = [r["content"] for r in rs]
        grams = [trigrams(t) for t in texts]
        cards[sid] = {
            "repeats": len(rs),
            "distinct": len(set(texts)),
            "within": mean([jaccard(a, b) for a, b in combinations(grams, 2)]),
            "temperature": rs[0]["params"]["temperature"],
        }
    within = [c["within"] for c in cards.values() if c["within"] is not None]
    temps = {c["temperature"] for c in cards.values()}
    return {
        "cards": cards,
        "n_cards": len(cards),
        "requests": sum(c["repeats"] for c in cards.values()),
        "distinct_outputs": sum(c["distinct"] for c in cards.values()),
        "temperature": temps.pop() if len(temps) == 1 else None,
        "problems": sum(1 for r in records if r["problems"]),
        "all_identical_cards": sum(1 for c in cards.values() if c["distinct"] == 1),
        "within_mean": mean(within),
        "within_min": min(within, default=None),
        "within_max": max(within, default=None),
    }


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("records", type=Path)
    ap.add_argument("--name", required=True)
    args = ap.parse_args(argv)
    res = {"source": args.records.as_posix(), **summarise(read_jsonl(args.records))}
    out = ROOT / "results" / "generate" / f"repeat_similarity_{args.name}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for sid, c in res["cards"].items():
        print(
            f"{sid[:8]} T={c['temperature']} distinct={c['distinct']}/{c['repeats']} "
            f"within={c['within']:.3f}"
        )
    print(
        f"identical cards={res['all_identical_cards']}/{len(res['cards'])} "
        f"within={res['within_mean']:.3f} -> {out}"
    )


if __name__ == "__main__":
    main()
