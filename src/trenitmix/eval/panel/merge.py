"""The three judges' answers per minutes item, and the commitments the minutes may have missed.

    python -m trenitmix.eval.panel.merge OUT --minutes FILE --panel DIR DIR DIR

For every record whose minutes pass D1: one row per evidenced minutes item with each judge's
vote (None for a missing or malformed vote), and one row per task-type commitment of a judge's
blind answer whose turns no minutes item cites (a possible miss; one row per set of turns).
Every row names the three judges ("combination"). Writes OUT/routing.jsonl; never overwrites.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from trenitmix.core.files import read_json, read_jsonl, rel, write_once
from trenitmix.core.minutes_v2 import items, schema_problems
from trenitmix.eval.panel.parse import TASK


def missed(blind: dict, m: dict) -> list[dict]:
    cited = {e["turn"] for _, it in items(m) for e in it["evidence"]}
    return [c for c in blind["commitments"] if c["type"] in TASK and not cited & set(c["turns"])]


def load_panel(d: Path) -> dict:
    answers = {(r["call"], r["seed_id"]): r.get("parsed") for r in read_jsonl(d / "panel.jsonl")}
    return {"name": d.name, "minutes": read_json(d / "run.json").get("minutes"), "answers": answers}


def merge(records: list[dict], panel: list[dict]) -> list[dict]:
    names = [p["name"] for p in panel]
    combination = "+".join(names)
    rows = []
    for r in records:
        sid, m = r["seed_id"], r["minutes"]
        verifies = [p["answers"].get(("verify", sid)) for p in panel]
        for iid, _ in items(m):
            votes = [None if vs is None else vs.get(iid) for vs in verifies]
            row = {"seed_id": sid, "kind": "item", "id": iid, "votes": dict(zip(names, votes))}
            rows.append({"combination": combination, **row})
        seen = set()
        for name, p in zip(names, panel):
            b = p["answers"].get(("blind", sid))
            for c in missed(b, m) if b is not None else []:
                turns = tuple(sorted(c["turns"]))
                if turns not in seen:
                    seen.add(turns)
                    row = {"seed_id": sid, "kind": "missed", "id": None, "votes": {name: c}}
                    rows.append({"combination": combination, **row})
    return rows


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("--minutes", type=Path, required=True)
    ap.add_argument("--panel", type=Path, nargs=3, required=True)
    args = ap.parse_args(argv)
    records = [r for r in read_jsonl(args.minutes) if not schema_problems(r["minutes"])]
    panels = [load_panel(d) for d in args.panel]
    # Item ids are positional ("actions/0"): votes cast on other minutes would attach to other
    # items without any error.
    other = [p["name"] for p in panels if p["minutes"] != rel(args.minutes)]
    if other:
        raise SystemExit(
            f"panel runs on other minutes than {rel(args.minutes)}: {', '.join(other)}"
        )
    rows = merge(records, panels)
    write_once(args.out / "routing.jsonl", rows)
    print(f"{len(rows)} rows: {sum(r['kind'] == 'missed' for r in rows)} possible misses")


if __name__ == "__main__":
    main()
