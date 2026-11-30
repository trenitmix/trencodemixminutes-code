"""Pass rates of the deterministic checks D1-D8 that the paper reports.

    python analysis/panel/checks_rates.py

Over data/raw/minutes_v2_full_v1/checks.jsonl (trenitmix.select.checks_v2 per record): D1
(schema) is run on every record, D2-D8 only on the records that pass D1, as checks_v2 runs them.
Reported: D1-D5 over all records, and D8 (a designed negative keeps to its profile) over the
negatives; for each, the records passed, the records run and the share passed.
Writes results/panel/checks_rates_full_v1.json.
"""

from __future__ import annotations

import json

from trenitmix.core.files import ROOT, read_jsonl

CHECKS = "data/raw/minutes_v2_full_v1/checks.jsonl"


def rate(rows: list[dict], check: str) -> dict:
    ran = [r for r in rows if check == "D1" or not r["checks"]["D1"]]
    passed = sum(not r["checks"][check] for r in ran)
    return {"passed": passed, "run": len(ran), "share": passed / len(ran)}


def rates(rows: list[dict]) -> dict:
    neg = [r for r in rows if r["source"] == "negatives"]
    return {
        "all": {c: rate(rows, c) for c in ("D1", "D2", "D3", "D4", "D5")},
        "negatives": {"D8": rate(neg, "D8")},
    }


def main() -> None:
    res = rates(read_jsonl(ROOT / CHECKS))
    out = ROOT / "results" / "panel" / "checks_rates_full_v1.json"
    out.write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
