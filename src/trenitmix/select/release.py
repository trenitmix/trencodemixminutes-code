"""The released corpus: every corpus record with its minutes, paired by seed_id.

    python -m trenitmix.select.release --name full_v1
        [--minutes data/raw/minutes_v2_full_v1]

Input: data/corpus/<name>.jsonl (trenitmix.generate.assemble), and the minutes run directory
(trenitmix.generate.minutes_v2) with its checks.jsonl (trenitmix.select.checks_v2). Fields of a
record: the corpus record's own (seed_id, source, seed, transcript, has_task, problems), then
  minutes     the minutes as the teacher returned them, parsed (None when the answer is not a
              JSON object)
  schema_ok   the minutes pass the schema check D1
Nothing is filtered or corrected: minutes that fail D1 stay as returned, marked by schema_ok.
The corpus, the minutes and the checks must cover the same cards, each once; anything else
stops the command. Records follow the corpus order. Written, never overwritten:
data/release/<name>.jsonl and <name>.summary.json (inputs and outputs with their sha256, and
counts).
"""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

from trenitmix.core.files import ROOT, read_jsonl, rel, write_once

MINUTES = "data/raw/minutes_v2_full_v1"


def one_per_card(records: list[dict], what: str) -> dict[str, dict]:
    ids = [r["seed_id"] for r in records]
    if len(set(ids)) != len(ids):
        raise ValueError(f"{what}: a seed_id occurs more than once")
    return {r["seed_id"]: r for r in records}


def pair(corpus: list[dict], minutes: list[dict], checks: list[dict]) -> list[dict]:
    mins = one_per_card(minutes, "minutes")
    chks = one_per_card(checks, "checks")
    ids = [r["seed_id"] for r in corpus]
    if len(set(ids)) != len(ids):
        raise ValueError("corpus: a seed_id occurs more than once")
    if not set(ids) == set(mins) == set(chks):
        raise ValueError("corpus, minutes and checks cover different cards")
    return [
        {
            **r,
            "minutes": mins[r["seed_id"]]["minutes"],
            "schema_ok": not chks[r["seed_id"]]["checks"]["D1"],
        }
        for r in corpus
    ]


def summary(records: list[dict]) -> dict:
    return {
        "records": len(records),
        "schema_ok": sum(r["schema_ok"] for r in records),
        "minutes_not_json": sum(r["minutes"] is None for r in records),
    }


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--name", required=True)
    ap.add_argument("--minutes", type=Path, default=ROOT / MINUTES)
    args = ap.parse_args(argv)
    inputs = [
        ROOT / "data" / "corpus" / f"{args.name}.jsonl",
        args.minutes / "minutes_v2.jsonl",
        args.minutes / "checks.jsonl",
    ]
    out = ROOT / "data" / "release" / f"{args.name}.jsonl"
    done = ROOT / "data" / "release" / f"{args.name}.summary.json"
    for p in (out, done):
        if p.exists():
            raise SystemExit(f"refusing to overwrite {p}")
    recs = pair(*(read_jsonl(p) for p in inputs))
    write_once(out, recs)
    res = {
        "inputs": {rel(p): sha256(p) for p in inputs},
        "file": rel(out),
        "sha256": sha256(out),
        **summary(recs),
    }
    write_once(done, res)
    print(f"{rel(out)} {summary(recs)}")


if __name__ == "__main__":
    main()
