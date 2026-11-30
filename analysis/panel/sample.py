"""Draw the records the panel judges.

    python analysis/panel/sample.py

From data/raw/minutes_v2_full_v1/minutes_v2.jsonl, two strata:
  negatives  every designed negative (inclusion probability 1)
  main       N_MAIN main-corpus records, a simple random draw (random.Random(SEED) over the
             sorted seed_ids), inclusion probability N_MAIN / population
The probabilities are known and above zero, as the stratified estimates need.
Writes the chosen records (negatives in file order, then the draw in sorted order) to
data/raw/minutes_v2_full_v1/panel_sample.jsonl (never overwritten), and
results/panel/sample_full_v1.json: the seed, the strata and the chosen seed_ids.
"""

from __future__ import annotations

import json
import random

from trenitmix.core.files import ROOT, read_jsonl, write_once

MINUTES = "data/raw/minutes_v2_full_v1/minutes_v2.jsonl"
OUT = "data/raw/minutes_v2_full_v1/panel_sample.jsonl"
SEED = 20261016
N_MAIN = 200


def sample(records: list[dict], n_main: int, seed: int) -> tuple[list, dict]:
    neg = [r for r in records if r["source"] == "negatives"]
    main = sorted((r for r in records if r["source"] == "main"), key=lambda r: r["seed_id"])
    drawn = sorted(random.Random(seed).sample(main, n_main), key=lambda r: r["seed_id"])
    chosen = neg + drawn
    return chosen, {
        "source": MINUTES,
        "seed": seed,
        "strata": {
            "negatives": {
                "population": len(neg),
                "sampled": len(neg),
                "inclusion_probability": 1.0,
            },
            "main": {
                "population": len(main),
                "sampled": n_main,
                "inclusion_probability": n_main / len(main),
            },
        },
        "seed_ids": [r["seed_id"] for r in chosen],
    }


def main() -> None:
    chosen, res = sample(read_jsonl(ROOT / MINUTES), N_MAIN, SEED)
    write_once(ROOT / OUT, chosen)
    out = ROOT / "results" / "panel" / "sample_full_v1.json"
    out.write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(res["strata"]), "->", OUT)


if __name__ == "__main__":
    main()
