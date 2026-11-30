"""Draw the human labelling packets and their queue.

    python analysis/annotation/select_packets.py

Frame: every full_v1 record that passes D1 (the 3 records whose minutes did not parse fail D1
too), minus the prototype record (PROTOTYPE) and the pilot records.
Strata:
  neg/<profile>              negatives, per outcome profile (target NEG each)
  panel/d1pass/pm<0|1>       main records of the panel sample, by "has a possibly-missed row"
                             in the panel routing (PANEL over the two panel strata, allocate())
Queue: each stratum's whole frame is shuffled with SEED; the queue then takes, at every
position k, the stratum furthest behind its target share (k * target_h / total - taken_h; ties
by stratum name) among the strata with records left. Every prefix holds each stratum within one
record of its share, the first `total` positions hold exactly the targets, and later positions
are reserve in the same shares.
Roles, drawn with SEED among the first `total` positions:
  language   LANGUAGE panel packets become "full"; round(DEV_SHARE * LANGUAGE) of them are "dev"
  overlap    OVERLAP packets outside the dev split get a second annotator (role "overlap")
Pilot: PILOT main records outside every stratum (not in the panel sample) that pass D1: the
pilot becomes the training packet, so its minutes must be valid.
Writes results/annotation/packets_v1.json.
"""

from __future__ import annotations

import hashlib
import json
import random
from collections import defaultdict
from pathlib import Path

from trenitmix.core.files import ROOT, read_json, read_jsonl

NAME = "packets_v1"
SEED = 15
CORPUS = "data/corpus/full_v1.jsonl"
MINUTES = "data/raw/minutes_v2_full_v1/minutes_v2.jsonl"  # every record, not the panel subset
CHECKS = "data/raw/minutes_v2_full_v1/checks.jsonl"
PANEL_SAMPLE = "results/panel/sample_full_v1.json"
HUMAN_SAMPLE = "results/panel/human_sample_panel_v1.json"  # names the routing file
PROTOTYPE = "24c838263bb4c410e9d7ba50add66c99b20500df"  # used in the page prototype
NEG = 25
PANEL = 140
LANGUAGE = 45
DEV_SHARE = 1 / 3
OVERLAP = 40
PILOT = 5
FLOOR = 5


def facts(root: Path) -> list[dict]:
    """One row per corpus record with what the strata need; stops on a record it cannot place."""
    hs = read_json(root / HUMAN_SAMPLE)
    panel = set(read_json(root / PANEL_SAMPLE)["seed_ids"])
    minutes = {r["seed_id"]: r for r in read_jsonl(root / MINUTES)}
    checks = {r["seed_id"]: r["checks"] for r in read_jsonl(root / CHECKS)}
    missed = {
        r["seed_id"]
        for r in read_jsonl(root / hs["routing"])
        if r["combination"] == hs["combination"] and r["kind"] == "missed"
    }
    rows = []
    for c in read_jsonl(root / CORPUS):
        sid = c["seed_id"]
        if sid not in minutes or sid not in checks:
            raise SystemExit(f"no minutes or checks for {sid}")
        m = minutes[sid]
        if c["source"] == "negatives" and not m["profile"]:
            raise SystemExit(f"negative without a profile: {sid}")
        rows.append(
            {
                "seed_id": sid,
                "source": c["source"],
                "profile": m["profile"],
                "d1_fail": bool(checks[sid]["D1"]),
                "possibly_missed": sid in missed,
                "in_panel": sid in panel,
            }
        )
    return rows


def stratum(r: dict) -> str | None:
    if r["d1_fail"]:  # D1 failures leave the frame
        return None
    if r["source"] == "negatives":
        return f"neg/{r['profile']}"
    if r["in_panel"]:
        return f"panel/d1pass/pm{int(r['possibly_missed'])}"
    return None  # main outside the panel sample: no stratum


def allocate(sizes: dict[str, int], n: int, floor: int = FLOOR) -> dict[str, int]:
    """n over the strata: `floor` each (or all of a smaller one), the rest proportional to the
    size left, largest remainders first."""
    if n >= sum(sizes.values()):
        return dict(sizes)
    base = {k: min(floor, s) for k, s in sizes.items()}
    left = n - sum(base.values())
    rest = {k: s - base[k] for k, s in sizes.items()}
    tot = sum(rest.values())
    raw = {k: left * v / tot for k, v in rest.items()}
    out = {k: base[k] + int(raw[k]) for k in sizes}
    for k in sorted(raw, key=lambda k: raw[k] - int(raw[k]), reverse=True)[: n - sum(out.values())]:
        out[k] += 1
    return out


def targets(sizes: dict[str, int]) -> dict[str, int]:
    want = {k: NEG for k in sizes if k.startswith("neg/")}
    want |= allocate({k: n for k, n in sizes.items() if k.startswith("panel/")}, PANEL)
    return {k: min(n, sizes[k]) for k, n in want.items() if sizes.get(k)}


def queue(
    members: dict[str, list[str]], want: dict[str, int], rng: random.Random
) -> list[tuple[str, str]]:
    order = {}
    for h in sorted(want):
        ids = sorted(members[h])
        rng.shuffle(ids)
        order[h] = ids
    total = sum(want.values())
    taken = dict.fromkeys(order, 0)
    out = []
    for k in range(1, sum(len(v) for v in order.values()) + 1):
        left = [h for h in sorted(order) if taken[h] < len(order[h])]
        h = max(left, key=lambda g: k * want[g] / total - taken[g])
        out.append((h, order[h][taken[h]]))
        taken[h] += 1
    return out


def build(rows: list[dict], seed: int) -> dict:
    rng = random.Random(seed)
    rows = sorted(rows, key=lambda r: r["seed_id"])
    outside = [
        r["seed_id"]
        for r in rows
        if r["source"] == "main"
        and stratum(r) is None
        and r["seed_id"] != PROTOTYPE
        and not r["d1_fail"]
    ]
    pilot = sorted(rng.sample(outside, PILOT))
    excluded = {PROTOTYPE: "prototype"} | dict.fromkeys(pilot, "pilot")
    members: dict[str, list[str]] = defaultdict(list)
    for r in rows:
        h = stratum(r)
        if h and r["seed_id"] not in excluded:
            members[h].append(r["seed_id"])
    want = targets({h: len(v) for h, v in members.items()})
    order = queue(members, want, rng)
    total = sum(want.values())
    head = list(range(total))
    panel_head = [i for i in head if order[i][0].startswith("panel/")]
    full = sorted(rng.sample(panel_head, LANGUAGE))
    dev = set(rng.sample(full, round(DEV_SHARE * LANGUAGE)))
    overlap = set(rng.sample([i for i in head if i not in dev], OVERLAP))
    out = []
    for i, (h, sid) in enumerate(order):
        x = {
            "pos": i + 1,
            "seed_id": sid,
            "stratum": h,
            "packet": "negative_light" if h.startswith("neg/") else "content",
            "role": "overlap" if i in overlap else "single",
            "reserve": i >= total,
        }
        if i in full:
            x["packet"] = "full"
            x["language_split"] = "dev" if i in dev else "test"
        out.append(x)
    return {
        "seed": seed,
        "total": total,
        "strata": {h: {"N": len(members[h]), "target": want[h]} for h in sorted(want)},
        "excluded": dict(sorted(excluded.items())),
        "pilot": pilot,
        "queue": out,
    }


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    hs = read_json(ROOT / HUMAN_SAMPLE)
    inputs = [CORPUS, MINUTES, CHECKS, hs["routing"], PANEL_SAMPLE, HUMAN_SAMPLE]
    out = {"name": NAME, "inputs": {p: sha256(ROOT / p) for p in inputs}}
    out |= build(facts(ROOT), SEED)
    path = ROOT / "results" / "annotation" / f"{NAME}.json"
    path.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("total", "strata", "pilot")}, indent=1))


if __name__ == "__main__":
    main()
