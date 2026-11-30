"""Design of the human labelling, read from the frozen sample and the page build; no labels.

    python analysis/annotation/design.py

Reads results/annotation/packets_v1.json (frame, strata and queue), the planted check items
results/annotation/planted_v2.json and the page build data/annotation/packets_v1/page/
(assign.json, pilot.json, dil.json, index.html). Writes
results/annotation/design_v1.json:
  frame        records per stratum in the frame (N), and summed over the main (panel/) and the
               negative (neg/) strata
  limit        the labelled queue prefix (LIMIT records)
  sample       records per stratum among the first LIMIT queue records, summed the same way
  overlap      records among them that two annotators label: all, main, negatives
  annotators   number of annotators (assign.json)
  pair_min, pair_max
               fewest and most records any two annotators share
  pilot        records in the pilot (pilot.json)
  lang         records of the language set (dil.json)
  lang_second  of them, the first ones a second reader labels (DIL2 in index.html)
  plants       planted items in the first LIMIT queue records (every one a content plant): all,
               per section (actions, follow_ups), and in records two annotators label (overlap)
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from trenitmix.core.files import ROOT, read_json

MANIFEST = "results/annotation/packets_v1.json"
PLANTED = "results/annotation/planted_v2.json"
PAGE = "data/annotation/packets_v1/page"
LIMIT = 120  # the labelled queue prefix: every annotator's records lie in queue[:LIMIT]
OUT = "results/annotation/design_v1.json"


def by_domain(counts: dict[str, int]) -> dict:
    return {
        "strata": counts,
        "main": sum(n for h, n in counts.items() if h.startswith("panel/")),
        "negatives": sum(n for h, n in counts.items() if h.startswith("neg/")),
    }


def sample(manifest: dict, limit: int = LIMIT) -> dict:
    head = manifest["queue"][:limit]
    counts = {h: sum(e["stratum"] == h for e in head) for h in manifest["strata"]}
    shared = [e for e in head if e["role"] == "overlap"]
    neg = sum(e["stratum"].startswith("neg/") for e in shared)
    return {
        "frame": by_domain({h: s["N"] for h, s in manifest["strata"].items()}),
        "limit": limit,
        "sample": by_domain(counts),
        "overlap": {"all": len(shared), "main": len(shared) - neg, "negatives": neg},
    }


def plants(manifest: dict, planted: dict, limit: int = LIMIT) -> dict:
    head = {str(e["pos"]): e for e in manifest["queue"][:limit]}
    items = [p for p in planted["items"] if p["key"] in head]
    if any(p["kind"] != "content" for p in items):
        raise SystemExit(f"{PLANTED}: a plant of the labelled records is not a content plant")
    return {
        "all": len(items),
        "actions": sum(p["section"] == "actions" for p in items),
        "follow_ups": sum(p["section"] == "follow_ups" for p in items),
        "overlap": sum(head[p["key"]]["role"] == "overlap" for p in items),
    }


def page(path: Path) -> dict:
    assign = json.loads((path / "assign.json").read_text(encoding="utf-8"))
    m = re.search(r"const DIL2 = (\d+);", (path / "index.html").read_text(encoding="utf-8"))
    if not m:
        raise SystemExit(f"{path / 'index.html'}: no DIL2 constant (not a v4 page build)")
    pairs = assign["pairs"].values()
    return {
        "annotators": len(assign["annotators"]),
        "pair_min": min(pairs),
        "pair_max": max(pairs),
        "pilot": len(json.loads((path / "pilot.json").read_text(encoding="utf-8"))),
        "lang": len(json.loads((path / "dil.json").read_text(encoding="utf-8"))),
        "lang_second": int(m.group(1)),
    }


def main() -> None:
    man = read_json(ROOT / MANIFEST)
    res = {
        "inputs": [MANIFEST, PLANTED, PAGE],
        **sample(man),
        **page(ROOT / PAGE),
        "plants": plants(man, read_json(ROOT / PLANTED)),
    }
    out = ROOT / OUT
    out.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(OUT)


if __name__ == "__main__":
    main()
