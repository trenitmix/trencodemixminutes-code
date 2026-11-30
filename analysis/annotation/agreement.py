"""Agreement statistics of the annotation estimator, and the judges' votes on the labelled items.

kappa and ac1 compare two annotators' answers (estimates_v4.agreement); panel_rows and
majority give the judges' majority vote per item (estimates_v4.judges), read from the judges'
votes on the labelled records (VOTES, written by judge_votes.py from the panel routing).
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from trenitmix.core.files import read_json, read_jsonl

HUMAN_SAMPLE = "results/panel/human_sample_panel_v1.json"
VOTES = "results/annotation/judge_votes_v1.jsonl"
CLASSES = ("supported", "partial", "unsupported")
MODELS = ("glm-5.3", "nemotron-3-ultra", "mimo-v2.6-pro")


def kappa(a: list, b: list) -> float | None:
    n = len(a)
    if not n:
        return None
    po = sum(x == y for x, y in zip(a, b, strict=True)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[c] * cb[c] for c in set(ca) | set(cb)) / n / n
    return (po - pe) / (1 - pe) if pe < 1 else None  # one class for both raters: 0/0


def ac1(a: list, b: list, classes: tuple) -> float | None:
    """Gwet's AC1 for two raters: pe = sum_q pi_q (1 - pi_q) / (Q - 1), Q from the scale."""
    n = len(a)
    if not n:
        return None
    po = sum(x == y for x, y in zip(a, b, strict=True)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(((ca[c] + cb[c]) / (2 * n)) * (1 - (ca[c] + cb[c]) / (2 * n)) for c in classes)
    pe /= len(classes) - 1  # at most 1 / Q < 1
    return (po - pe) / (1 - pe)


def majority(votes: list[str | None]) -> str | None:
    """The answer of at least two of the votes; None without one."""
    c = Counter(v for v in votes if v)
    if not c:
        return None
    top, n = c.most_common(1)[0]
    return top if n >= 2 else None


def panel_rows(root: Path) -> dict[tuple[str, str], dict]:
    """The judges' item rows of the panel combination, by (seed_id, item id)."""
    hs = read_json(root / HUMAN_SAMPLE)
    return {
        (r["seed_id"], r["id"]): r
        for r in read_jsonl(root / VOTES)
        if r["combination"] == hs["combination"] and r["kind"] == "item"
    }
