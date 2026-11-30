"""Corpus statistics: dialogue length, speakers and minutes items per record.

    python analysis/corpus/stats.py

Per record of data/raw/minutes_v2_full_v1/minutes_v2.jsonl (every record, main and negatives;
the turns are the numbered dialogue the minutes were written from): turns, distinct speakers
(name and role: a nameless tag such as "[CTO]:" has no name), words (tagger.split_words over
the turn texts, speaker tags not counted), and the number of items per minutes section but the
summary. A record whose minutes did not parse has no item counts.
Groups: main records and negatives; per group mean, median and range.
Writes results/corpus/stats_full_v1.json.
"""

from __future__ import annotations

import json
import statistics
from pathlib import Path

from trenitmix.codemix.tagger import split_words
from trenitmix.core.files import ROOT, read_jsonl
from trenitmix.core.minutes_v2 import EVIDENCED

MINUTES = "data/raw/minutes_v2_full_v1/minutes_v2.jsonl"
COUNTED = tuple(s for s in EVIDENCED if s != "summary")  # the summary is one paragraph


def features(row: dict) -> dict:
    turns = row["turns"]
    out = {
        "turns": len(turns),
        "speakers": len({(t["name"], t["role"]) for t in turns}),
        "words": sum(len(split_words(t["text"])) for t in turns),
    }
    m = row.get("minutes")
    for s in COUNTED:
        out[s] = len(m.get(s) or []) if isinstance(m, dict) else None
    return out


def summarise(xs: list[float]) -> dict:
    return {
        "mean": sum(xs) / len(xs),
        "median": statistics.median(xs),
        "min": min(xs),
        "max": max(xs),
    }


def compute(root: Path) -> dict:
    rows = read_jsonl(root / MINUTES)
    res = {}
    for g, rs in (
        ("main", [r for r in rows if r["source"] == "main"]),
        ("negatives", [r for r in rows if r["source"] != "main"]),
    ):
        fs = [features(r) for r in rs]
        res[g] = {"records": len(rs)}
        for k in ("turns", "speakers", "words", *COUNTED):
            xs = [f[k] for f in fs if f[k] is not None]
            res[g][k] = summarise(xs) if xs else None
    return res


def main() -> None:
    res = compute(ROOT)
    out = ROOT / "results" / "corpus" / "stats_full_v1.json"
    out.write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
