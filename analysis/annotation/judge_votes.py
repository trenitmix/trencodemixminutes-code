"""The judges' item votes on the labelled records: the part of the panel routing the estimator reads.

    python analysis/annotation/judge_votes.py

Reads results/panel/human_sample_panel_v1.json (the routing file of the panel run and the judge
combination) and results/annotation/packets_v1.json (the queue). Writes
results/annotation/judge_votes_v1.jsonl: the routing file's item rows of that combination on the
first LIMIT queue records, unchanged and in file order. The routing file itself (every record the
judges read) is not released.
"""

from __future__ import annotations

import json

from trenitmix.core.files import ROOT, read_json, read_jsonl

HUMAN_SAMPLE = "results/panel/human_sample_panel_v1.json"
MANIFEST = "results/annotation/packets_v1.json"
LIMIT = 120  # the labelled queue prefix (estimates_v4.LIMIT)
OUT = "results/annotation/judge_votes_v1.jsonl"


def votes(hs: dict, manifest: dict, rows: list[dict], limit: int = LIMIT) -> list[dict]:
    seeds = {e["seed_id"] for e in manifest["queue"] if e["pos"] <= limit}
    return [
        r
        for r in rows
        if r["combination"] == hs["combination"] and r["kind"] == "item" and r["seed_id"] in seeds
    ]


def main() -> None:
    hs = read_json(ROOT / HUMAN_SAMPLE)
    rows = votes(hs, read_json(ROOT / MANIFEST), read_jsonl(ROOT / hs["routing"]))
    text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    (ROOT / OUT).write_text(text, encoding="utf-8")
    print(f"{len(rows)} rows -> {OUT}")


if __name__ == "__main__":
    main()
