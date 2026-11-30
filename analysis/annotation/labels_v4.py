"""Page v4 bodies -> the per-packet label files estimates_v4.py reads.

    python analysis/annotation/labels_v4.py data/annotation/labels_raw_v1/labels_e*.json \\
        --out data/annotation/labels_v4 --second-out data/annotation/labels_v4_second

Input: data/annotation/labels_raw_v1/labels_e<n>.json, one file per annotator (pseudonyms e1-e4;
how they were made: data/annotation/labels_raw_v1/README.md): finished v4 page bodies, the planted
item flagged and given its own id, the others their minutes ids. Output: one JSON per packet, in
the label schema of docs/annotation/README.md.

  page body (labels.*)                       label file
  support supported/partial/unsupported      D / K / Y
  support cannot_judge ("?")                 C: counts as not supported wherever the estimator
                                             asks for D (content precision, in-section) or D/K;
                                             never as made up (Y) or as a caught plant (K/Y)
  type_correct not_a_commitment              not_task (the estimator's lenient reading)
  loc, section_ok, section_alt, type_ok,     as saved
  owner, time, err, blind, missing,
  naturalness
  complete                                   dropped (every finished body is complete)
  the flagged planted item                   leaves "items"; becomes "planted" with its
                                             planted_v2 entry and the mapped answer

Keys: "<pos>" is a first copy, "<pos>b" the second copy of a shared packet (written under
"<pos>" to the second directory). Language packets (d<pos>, d<pos>r2), the pilot (p...) and
training packets (t...) carry no minutes labels for the estimates and are left out. Two first (or
second) copies of one packet, an unknown answer, a body of another protocol or a flagged plant
without its planted entry stop the script.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

PROTOCOL = "v4"
SUPPORT = {"supported": "D", "partial": "K", "unsupported": "Y", "cannot_judge": "C"}
TYPE_CORRECT = {"assignment": "assignment", "self_commitment": "self_commitment"}
TYPE_CORRECT["not_a_commitment"] = "not_task"
FIELDS = ("section", "loc", "section_ok", "section_alt", "type_ok", "owner", "time", "err")


def base_key(key: str) -> str:
    """The first copy's key: "12b" (second copy of a shared packet) -> "12"; pilot and training
    keys ("p04b25e6a", "t...") are kept even when their hex ends in b."""
    return key[:-1] if key.endswith("b") and key[:-1].isdigit() else key


def item(key: str, iid: str, v: dict) -> dict:
    if v["support"] not in SUPPORT:
        raise SystemExit(f"{key} {iid}: unknown support answer {v['support']!r}")
    tc = v.get("type_correct")
    if tc is not None and tc not in TYPE_CORRECT:
        raise SystemExit(f"{key} {iid}: unknown type answer {tc!r}")
    out = {f: v.get(f) for f in FIELDS}
    out["support"] = SUPPORT[v["support"]]
    out["type_correct"] = None if tc is None else TYPE_CORRECT[tc]
    return {k: out[k] for k in ("section", "support", *FIELDS[1:5], "type_correct", *FIELDS[5:])}


def record(key: str, b: dict, annotator: str, planted: dict) -> dict:
    lab = b["labels"]
    if lab.get("protocol") != PROTOCOL or b.get("protocol", PROTOCOL) != PROTOCOL:
        raise SystemExit(f"{key}: protocol {lab.get('protocol')!r}, not {PROTOCOL}")
    base = base_key(key)
    items, plant = {}, None
    for iid, v in lab["items"].items():
        if v.get("planted"):
            pl = planted.get(base)
            if pl is None or pl["id"] != iid:
                raise SystemExit(f"{key} {iid}: flagged as a plant but not in the planted file")
            plant = {k: pl[k] for k in ("id", "kind", "section", "field", "from", "to")}
            plant["answer"] = item(key, iid, v)
            continue
        items[iid] = item(key, iid, v)
    return {
        "key": base,
        "pos": int(base),
        "seed_id": b["seed_id"],
        "annotator": annotator,
        "protocol": PROTOCOL,
        "page_version": b.get("page_version"),
        "transcript_sha256": b["transcript_sha256"],
        "status": b["status"],
        "blind": lab["blind"],
        "items": items,
        "missing": lab["missing"],
        "naturalness": lab["naturalness"],
        "planted": plant,
    }


def convert(files: list[dict], planted: dict) -> tuple[dict, dict]:
    """files: labels_from_db outputs; planted: packet key -> planted_v2 entry."""
    first: dict[str, dict] = {}
    second: dict[str, dict] = {}
    for f in files:
        for key, b in f["packets"].items():
            base = base_key(key)
            if not base.isdigit():
                continue
            into = second if key != base else first
            if base in into:
                raise SystemExit(f"{key}: two {'second' if into is second else 'first'} copies")
            into[base] = record(key, b, f["annotator"], planted)
    return first, second


def write(recs: dict, out: Path) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.json"):
        old.unlink()
    for k, r in recs.items():
        (out / f"{k}.json").write_text(
            json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
        )
    return out


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("labels", type=Path, nargs="+")
    ap.add_argument("--planted", type=Path, default=Path("results/annotation/planted_v2.json"))
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--second-out", type=Path, required=True)
    a = ap.parse_args(argv)
    planted = {p["key"]: p for p in json.loads(a.planted.read_text(encoding="utf-8"))["items"]}
    files = [json.loads(p.read_text(encoding="utf-8")) for p in a.labels]
    first, second = convert(files, planted)
    write(first, a.out)
    write(second, a.second_out)
    print(f"{len(first)} -> {a.out}, {len(second)} -> {a.second_out}")


if __name__ == "__main__":
    main()
