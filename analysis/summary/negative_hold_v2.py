"""Designed negatives: does the card's profile hold by the minutes and the teacher's task label?

    python analysis/summary/negative_hold_v2.py

A negative card (source "negatives") holds its profile by the minutes
(data/raw/minutes_v2_full_v1/minutes_v2.jsonl) when:
  discussion_only        no action item and no decision
  decisions_only         no action item
  decisions_and_actions  at least one action item (the control)
and by both when the teacher's has_task label (data/corpus/full_v1.jsonl) also gives the outcome
the profile asks for (a task only for decisions_and_actions). Records failing D1
(checks.jsonl) or without minutes are left out: the population of the human evaluation.
Writes results/summary/negative_hold_v2.json.
"""

from __future__ import annotations

import json
from pathlib import Path

from trenitmix.core.files import ROOT, read_jsonl
from trenitmix.generate.ground_truth import parse_verdict

MINUTES = "data/raw/minutes_v2_full_v1/minutes_v2.jsonl"
CHECKS = "data/raw/minutes_v2_full_v1/checks.jsonl"
CORPUS = "data/corpus/full_v1.jsonl"
PROFILES = ("discussion_only", "decisions_only", "decisions_and_actions")


def holds_minutes(profile: str, minutes: dict) -> bool:
    acts, decs = bool(minutes.get("actions")), bool(minutes.get("decisions"))
    if profile == "discussion_only":
        return not acts and not decs
    if profile == "decisions_only":
        return not acts
    return acts


def holds_label(profile: str, label: str | None) -> bool:
    """The label read as generate.ground_truth reads it; an unreadable one holds no profile."""
    return parse_verdict(label or "") == (profile == "decisions_and_actions")  # None: neither


def compute(root: Path) -> dict:
    failed = {r["seed_id"] for r in read_jsonl(root / CHECKS) if r["checks"]["D1"]}
    labels = {r["seed_id"]: r.get("has_task") for r in read_jsonl(root / CORPUS)}
    minutes = [r for r in read_jsonl(root / MINUTES) if r.get("source") == "negatives"]
    out = {}
    for p in PROFILES:
        cards = [r for r in minutes if r.get("profile") == p]
        kept = [
            r for r in cards if r["seed_id"] not in failed and isinstance(r.get("minutes"), dict)
        ]
        held = sum(
            holds_minutes(p, r["minutes"]) and holds_label(p, labels.get(r["seed_id"]))
            for r in kept
        )
        out[p] = {
            "cards": len(cards),
            "d1_pass": len(kept),
            "held": held,
            "share": held / len(kept),
        }
    return out


def main() -> None:
    res = compute(ROOT)
    out = ROOT / "results" / "summary" / "negative_hold_v2.json"
    out.write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
