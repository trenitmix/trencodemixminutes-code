"""Design and interval functions of the packet estimator (estimates_v4.py uses them).

Sampling unit: the packet (one record). A packet of stratum h has inclusion probability
pi = pi_panel * n_h / N_h, where pi_panel is the panel sample's probability (main 200/3500,
negatives 1; results/panel/sample_full_v1.json) and n_h counts the labelled packets of h. Every
share is a ratio estimator sum(w * numerator) / sum(w * denominator) over packets, w = 1 / pi.
Intervals: a two-phase Rao-Wu bootstrap (rao_wu), and Wilson on Kish's effective n for a share
of records with few events (is_rare, wilson_neff). Planted check items never enter an estimate.
"""

from __future__ import annotations

import math
import random
from pathlib import Path

from trenitmix.core.files import read_json

MANIFEST = "results/annotation/packets_v1.json"
PANEL_SAMPLE = "results/panel/sample_full_v1.json"
PAGE = "data/annotation/packets_v1/page"
B, SEED = 2000, 15
SECTIONS = ("summary", "decisions", "actions", "follow_ups", "open_questions", "risks")
CONSTRAINED = ("neg/decisions_only", "neg/discussion_only")
RARE_MIN = 10  # Wilson below this many events or non-events


def load_packets(root: Path, planted_file: str) -> dict[str, dict]:
    """Packets as the annotator saw them, minus the planted check items listed in the plant
    file the page was built with (the packet files do not mark them)."""
    planted = {x["key"]: (x["section"], x["at"]) for x in read_json(root / planted_file)["items"]}
    out = {}
    for f in sorted((root / PAGE / "packets").glob("*.json")):
        for p in read_json(f):
            out[p["key"]] = p
    for p in read_json(root / PAGE / "pilot.json"):
        out[p["key"]] = p
    for k, p in out.items():
        if k in planted:
            p["items"] = drop_planted(p["items"], *planted[k])
    return out


def drop_planted(items: list[dict], sec: str, at: int) -> list[dict]:
    """The page shows the planted item at position `at` of its section and numbers that
    section's ids in shown order; drop it and give the real items back their minutes ids (the
    shown order without the planted item)."""
    out, n, shown = [], 0, 0
    for it in items:
        if it["section"] != sec:
            out.append(it)
            continue
        if shown != at:
            out.append({**it, "id": f"{sec}/{n}"})
            n += 1
        shown += 1
    return out


def load_labels(path: Path, packets: dict[str, dict]) -> dict[str, dict]:
    """Finished labels by packet key; a label whose transcript hash differs, or a second file
    with the same key, is an error."""
    out = {}
    for f in sorted(path.glob("*.json")):
        rec = read_json(f)
        if rec.get("status") != "done":
            continue
        if rec["transcript_sha256"] != packets[rec["key"]]["transcript_sha256"]:
            raise SystemExit(f"{f.name}: transcript_sha256 does not match the packet")
        if rec["key"] in out:
            raise SystemExit(f"{f.name}: two labels for packet {rec['key']}")
        out[rec["key"]] = rec
    return out


def frame(root: Path, packets: dict[str, dict]) -> tuple[list[dict], dict, dict]:
    """Queue rows 1..total with their packet key, the strata, and pi_panel per source."""
    man = read_json(root / MANIFEST)
    key_of = {p["seed_id"]: k for k, p in packets.items() if not k.startswith("p")}
    # a queue row the page was not built for has no packet and no label: key None (deviation
    # 2026-11-28: the human page lacks rows 121-150)
    rows = [
        {**e, "key": key_of.get(e["seed_id"])} for e in man["queue"] if e["pos"] <= man["total"]
    ]
    ps = read_json(root / PANEL_SAMPLE)["strata"]
    pi_panel = {
        "panel": ps["main"]["inclusion_probability"],
        "neg": ps["negatives"]["inclusion_probability"],
    }
    return rows, man["strata"], pi_panel


def select(rows: list[dict], labels: dict) -> list[dict]:
    """The labelled queue records: every one is used (gaps are closed by reassignment before
    estimation)."""
    return [r for r in rows if r["key"] in labels]


def weights(rows: list[dict], strata: dict, pi_panel: dict) -> dict[str, float]:
    n = {}
    for r in rows:
        n[r["stratum"]] = n.get(r["stratum"], 0) + 1
    return {
        r["key"]: strata[r["stratum"]]["N"] / n[r["stratum"]] / pi_panel[r["stratum"].split("/")[0]]
        for r in rows
    }


def is_rare(cs: list[dict], num: str, den: str) -> bool:
    """A record-level share (one record = one trial) whose sample has fewer than RARE_MIN
    events or non-events gets the Wilson-on-effective-n interval instead of the bootstrap."""
    if den != "records":
        return False
    ev = sum(c.get(num, 0) for c in cs)
    n = sum(c.get(den, 0) for c in cs)
    return min(ev, n - ev) < RARE_MIN


def wilson_neff(
    units: list[tuple[float, dict]], num: str, den: str, z: float = 1.959964
) -> list[float] | None:
    """Wilson 95 % interval for a weighted share of records (den = 1 per record), with the
    sample size replaced by Kish's effective n = (sum w)^2 / sum w^2."""
    us = [(w, c) for w, c in units if c.get(den, 0)]
    if not us:
        return None
    sw = sum(w for w, _ in us)
    p = sum(w * c.get(num, 0) for w, c in us) / sw
    n = sw * sw / sum(w * w for w, _ in us)
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [max(0.0, centre - half), min(1.0, centre + half)]


def ratio(units: list[tuple[float, dict]], num: str, den: str) -> float | None:
    d = sum(w * c.get(den, 0) for w, c in units)
    return sum(w * c.get(num, 0) for w, c in units) / d if d else None


def rao_wu(
    rows: list[dict], w: dict, counts: dict, specs: list, pi: dict, b: int = B, seed: int = SEED
):
    """Percentile intervals of every (name, domain filter, num, den) in specs; pi is the
    phase-1 inclusion probability per stratum.

    Two-phase design (double sampling for stratification). Strata with pi < 1 (the main
    strata): the phase-1 sample (the panel's equal-probability draw) is re-formed in each
    replicate by a multinomial draw of the phase-1 stratum sizes, and phase 2 is resampled
    within strata with Rao-Wu n_h - 1 draws and no finite-population correction; together these
    approximate sum_h W_h^2 S_h^2 / n_h + (1 / n') sum_h W_h (Y_h - Y)^2. Strata with pi = 1
    (the negatives, phase 1 a census): Rao-Wu with the finite-population correction
    lambda = sqrt(1 - n_h / N_h). A stratum with one labelled record keeps its weight in every
    replicate and so adds no variance (the human labels have at least 14 records per stratum).
    """
    by_h: dict[str, list[str]] = {}
    for r in rows:
        by_h.setdefault(r["stratum"], []).append(r["key"])
    rng = random.Random(seed)
    two_phase = [h for h in by_h if pi[h] < 1]
    # stratum size N_h before phase 2: the frame for a census stratum, the phase-1 (panel) sample
    # size for a two-phase one
    big_n = {h: w[by_h[h][0]] * len(by_h[h]) * pi[h] for h in by_h}
    n1 = {h: round(big_n[h]) for h in two_phase}  # phase-1 stratum sizes
    n1_total = sum(n1.values())
    draws: dict[str, list[float]] = {s[0]: [] for s in specs}
    for _ in range(b):
        bw = {}
        scale = dict.fromkeys(by_h, 1.0)
        if two_phase:
            pick = rng.choices(two_phase, weights=[n1[h] for h in two_phase], k=n1_total)
            for h in two_phase:
                scale[h] = pick.count(h) / n1[h]
        for h, keys in by_h.items():
            n = len(keys)
            if n < 2:
                for k in keys:
                    bw[k] = w[k] * scale[h]
                continue
            mult: dict[str, int] = {}
            for _ in range(n - 1):
                k = keys[rng.randrange(n)]
                mult[k] = mult.get(k, 0) + 1
            lam = 1.0 if h in two_phase else math.sqrt(max(0.0, 1 - n / big_n[h]))
            for k in keys:
                bw[k] = w[k] * scale[h] * (1 - lam + lam * n / (n - 1) * mult.get(k, 0))
        for name, keep, num, den in specs:
            v = ratio([(bw[k], counts[k]) for k in counts if keep(k)], num, den)
            if v is not None:
                draws[name].append(v)
    out = {}
    for name, vals in draws.items():
        vals.sort()
        out[name] = (
            [vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals)) - 1]] if vals else None
        )
    return out
