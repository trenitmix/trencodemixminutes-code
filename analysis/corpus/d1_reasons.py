"""Why corpus records fail the schema check, and quotations not in their turn.

    python analysis/corpus/d1_reasons.py

Over every record of data/raw/minutes_v2_full_v1/minutes_v2.jsonl: D1 failures by their first
schema problem (trenitmix.core.minutes_v2.schema_problems), classified by REASONS; and, over the
records that pass D1, the quotations whose text is not in their turn (D3's whitespace-only rule)
among the quotations whose turn exists.
Writes results/corpus/d1_reasons.json.
"""

from __future__ import annotations

import json
from collections import Counter

from trenitmix.core.files import ROOT, read_jsonl
from trenitmix.core.minutes_v2 import items, schema_problems
from trenitmix.select.checks_v2 import squash

MINUTES = "data/raw/minutes_v2_full_v1/minutes_v2.jsonl"
# D1 failures by their first schema problem: (substrings of the message..., reason)
REASONS = (
    ("not a JSON object", "not JSON"),
    ("follow_ups/", "type must be one of", "follow-up type outside the list"),
    ("summary/", "evidence must be a list", "summary evidence not 1-3 items"),
    ("actions/", "owner must be non-empty", "empty action owner"),
    ("actions/", "type must be one of", "action type outside the list"),
    ("summary: must have", "summary not 2-4 sentences"),
)


def d1_reason(msg: str) -> str:
    for *parts, name in REASONS:
        if all(p in msg for p in parts):
            return name
    return "other"


def reasons(rows: list[dict]) -> dict:
    by: Counter = Counter()
    quotes = miss = 0
    for r in rows:
        problems = schema_problems(r.get("minutes"))
        if problems:
            by[d1_reason(problems[0])] += 1
            continue
        text = {t["turn"]: t["text"] for t in r["turns"]}
        for _, it in items(r["minutes"]):
            for e in it["evidence"]:
                if e["turn"] in text:
                    quotes += 1
                    miss += squash(e["quote"]) not in squash(text[e["turn"]])
    top = max(by.items(), key=lambda x: (x[1], x[0])) if by else None
    return {
        "records": len(rows),
        "fail": sum(by.values()),
        "by_reason": dict(by.most_common()),
        "top": top,
        "quotes": quotes,
        "quote_miss": miss,
    }


def main() -> None:
    r = reasons(read_jsonl(ROOT / MINUTES))
    out = ROOT / "results" / "corpus" / "d1_reasons.json"
    out.write_text(json.dumps(r, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(r, indent=1))


if __name__ == "__main__":
    main()
