"""The released minutes: run environment, cost and content counts.

    python analysis/summary/minutes_v2_stats.py

Reads the run summary (data/raw/minutes_v2_full_v1/minutes_v2.summary.json: base_url,
provider, concurrency, requests, errors, wall time, completion tokens per second, usage.cost as
returned) and the minutes records with their D1 result. Over the records that pass D1: items
per section and the share of records whose action section is empty.
Writes results/summary/minutes_v2_stats.json.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from trenitmix.core.files import ROOT, read_json, read_jsonl
from trenitmix.core.minutes_v2 import EVIDENCED

RUN = "data/raw/minutes_v2_full_v1/minutes_v2.summary.json"
MINUTES = "data/raw/minutes_v2_full_v1/minutes_v2.jsonl"
CHECKS = "data/raw/minutes_v2_full_v1/checks.jsonl"
RUN_KEYS = (
    "base_url",
    "provider",
    "concurrency",
    "requests",
    "errors",
    "wall_s",
    "completion_tokens_per_s",
    "cost_usd",
)


def compute(root: Path) -> dict:
    failed = {r["seed_id"] for r in read_jsonl(root / CHECKS) if r["checks"]["D1"]}
    items: Counter = Counter()
    empty_actions = n = 0
    for r in read_jsonl(root / MINUTES):
        if r["seed_id"] in failed or not isinstance(r.get("minutes"), dict):
            continue
        n += 1
        m = r["minutes"]
        for s in EVIDENCED:  # participants carry no items to count
            items[s] += len(m.get(s) or [])
        empty_actions += not m.get("actions")
    run = read_json(root / RUN)
    return {
        "run": {k: run[k] for k in RUN_KEYS},
        "records_d1_pass": n,
        "items": dict(items),
        "empty_actions_share": empty_actions / n,
    }


def main() -> None:
    res = compute(ROOT)
    out = ROOT / "results" / "summary" / "minutes_v2_stats.json"
    out.write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
