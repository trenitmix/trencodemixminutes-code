"""Deterministic checks D1-D8 of a minutes v2 record.

    python -m trenitmix.select.checks_v2 IN.jsonl OUT.jsonl

D1  the JSON follows the schema (trenitmix.core.minutes_v2.schema_problems)
D2  every evidence turn exists in the transcript
D3  every quote is in its turn's text (whitespace differences ignored)
D4  an action's owner speaks one of its evidence turns or is named in one
D5  an assignment's evidence has a turn spoken by someone other than the owner (where the
    work is given). The owner's reply is not required: an unopposed assignment counts as
    accepted; whether the owner objected later is the panel's.
D6  a non-null time appears in one of the action's quotes
D7  the participants' names are the speakers' names; a nameless tag ("[CTO]:") is matched
    by role; chorus tags ("[Hepsi]:") are not participants. Roles of named speakers are not
    compared.
D8  designed negatives: discussion_only has no decisions and no actions, decisions_only has
    no actions. This is the teacher's own statement, not a measurement of the dialogue.
These check form and where a quote sits, not whether the evidence supports the item.
Names are compared after Turkish case folding (İ -> i, I -> ı).
IN is the minutes_v2.jsonl of trenitmix.generate.minutes_v2; OUT has one line per record:
seed_id, source, profile, checks, and the Markdown when D1 passes. OUT is never overwritten.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from trenitmix.core.minutes_v2 import items, schema_problems, to_markdown

CHECKS = ("D1", "D2", "D3", "D4", "D5", "D6", "D7", "D8")


def fold(s: str) -> str:
    """Lower case, Turkish dotted/dotless I kept apart."""
    return s.replace("İ", "i").replace("I", "ı").lower().strip()


def squash(s: str) -> str:
    return " ".join(s.split())


def _named(owner: str, text: str) -> bool:
    return re.search(rf"(?<!\w){re.escape(owner)}(?!\w)", fold(text)) is not None


def _actions(m: dict, by_turn: dict) -> tuple[list[str], list[str], list[str]]:
    d4, d5, d6 = [], [], []
    for i, a in enumerate(m["actions"]):
        iid = f"actions/{i}"
        ts = [by_turn[e["turn"]] for e in a["evidence"] if e["turn"] in by_turn]
        owner = fold(a["owner"])
        speaks = any(t["name"] and fold(t["name"]) == owner for t in ts)
        if not (speaks or any(_named(owner, t["text"]) for t in ts)):
            d4.append(f"{iid}: owner {a['owner']} neither speaks nor is named in its evidence")
        given = any(fold(t["name"] or "") != owner for t in ts)
        if a["type"] == "assignment" and not given:
            d5.append(f"{iid}: an assignment's evidence needs the turn where the work is given")
        t = a["time"]
        if t is not None and not any(
            fold(squash(t)) in fold(squash(e["quote"])) for e in a["evidence"]
        ):
            d6.append(f"{iid}: time {t!r} is in none of its quotes")
    return d4, d5, d6


def _participants(m: dict, turns: list[dict]) -> list[str]:
    want = {fold(t["name"]) for t in turns if t["name"]}
    got = {fold(p["name"]) for p in m["participants"] if p["name"]}
    want_roles = {fold(t["role"]) for t in turns if t["tag"] == "nameless"}
    got_roles = {fold(p["role"]) for p in m["participants"] if not p["name"]}
    return (
        [f"missing speaker {n}" for n in sorted(want - got)]
        + [f"not a speaker {n}" for n in sorted(got - want)]
        + [f"missing nameless speaker {r}" for r in sorted(want_roles - got_roles)]
        + [f"not a nameless speaker {r}" for r in sorted(got_roles - want_roles)]
    )


def _negative(m: dict, profile: str | None) -> list[str]:
    out = []
    if profile == "discussion_only" and m["decisions"]:
        out.append("discussion_only: decisions not empty")
    if profile in ("discussion_only", "decisions_only") and m["actions"]:
        out.append(f"{profile}: actions not empty")
    return out


def run(m, turns: list[dict], profile: str | None) -> dict[str, list[str] | None]:
    d1 = schema_problems(m)
    if d1:
        return {"D1": d1, **{k: None for k in CHECKS[1:]}}
    by_turn = {t["turn"]: t for t in turns}
    ev = [(iid, e) for iid, it in items(m) for e in it["evidence"]]
    d2 = [
        f"{iid}: turn {e['turn']} is not in the transcript"
        for iid, e in ev
        if e["turn"] not in by_turn
    ]
    d3 = [
        f"{iid}: quote is not in turn {e['turn']}"
        for iid, e in ev
        if e["turn"] in by_turn and squash(e["quote"]) not in squash(by_turn[e["turn"]]["text"])
    ]
    d4, d5, d6 = _actions(m, by_turn)
    return {
        "D1": [],
        "D2": d2,
        "D3": d3,
        "D4": d4,
        "D5": d5,
        "D6": d6,
        "D7": _participants(m, turns),
        "D8": _negative(m, profile),
    }


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("inp", type=Path)
    ap.add_argument("out", type=Path)
    args = ap.parse_args(argv)
    if args.out.exists():
        raise SystemExit(f"refusing to overwrite {args.out}")
    rows = []
    for line in args.inp.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        checks = run(r["minutes"], r["turns"], r["profile"])
        md = to_markdown(r["minutes"]) if not checks["D1"] else None
        rows.append(
            {
                "seed_id": r["seed_id"],
                "source": r["source"],
                "profile": r["profile"],
                "checks": checks,
                "markdown": md,
            }
        )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    for k in CHECKS:
        ran = [r for r in rows if r["checks"][k] is not None]
        ok = sum(not r["checks"][k] for r in ran)
        print(f"{k}: {ok}/{len(ran)} passed ({len(rows) - len(ran)} not run)")


if __name__ == "__main__":
    main()
