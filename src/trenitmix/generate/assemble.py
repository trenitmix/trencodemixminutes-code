"""Assemble a teacher run into the corpus: one record per card, in seed-file order.

    python -m trenitmix.generate.assemble data/raw/full_v1 --name full_v1
        [--seeds data/seeds/seeds.jsonl data/seeds/seeds_negatives.jsonl]

Input: a run directory of trenitmix.generate.teacher (transcript.jsonl and has_task.jsonl,
in either mode) and the seed files the run was made from. The run's own order is completion
order; the corpus follows the seed files. Fields of a record:
  seed_id, source      the seed file the card comes from ("main" for the first file,
                       "negatives" for the second, else "seeds<i>")
  seed                 the card (the run's copy, its "_source" key dropped)
  transcript           the transcript's content
  has_task             the label's content (None when the transcript had a problem)
  problems             the transcript's problems, as the run wrote them
Nothing is filtered or corrected: an empty transcript or a malformed tag stays as it is, so
the measures see the corpus as generated. The run must match the seed files exactly: every
card once, the same card; anything else stops the command. Written, never overwritten:
data/corpus/<name>.jsonl, <name>_main.jsonl, <name>_negatives.jsonl and <name>.summary.json
(counts and sha256 of the three files).
"""

from __future__ import annotations

import argparse
import hashlib
from collections import Counter
from pathlib import Path

from trenitmix.core.files import ROOT, read_jsonl, rel, write_once

SEEDS = ("data/seeds/seeds.jsonl", "data/seeds/seeds_negatives.jsonl")
SOURCES = ("main", "negatives")


def one_per_card(records: list[dict], what: str) -> dict[str, dict]:
    count = Counter(r["seed_id"] for r in records)
    dup = sorted(k for k, n in count.items() if n > 1)
    if dup:
        raise ValueError(f"{what}: {len(dup)} seed_id more than once, e.g. {dup[0]}")
    return {r["seed_id"]: r for r in records}


def assemble(
    seed_files: list[list[dict]], transcripts: list[dict], labels: list[dict]
) -> list[dict]:
    trs = one_per_card(transcripts, "transcript")
    labs = one_per_card([r for r in labels if r["call"] == "has_task"], "has_task")
    cards = [(i, c) for i, f in enumerate(seed_files) for c in f]
    ids = [c["seed_id"] for _, c in cards]
    if len(set(ids)) != len(ids):
        raise ValueError("seed files: a seed_id occurs more than once")
    if set(ids) != set(trs):
        missing, extra = set(ids) - set(trs), set(trs) - set(ids)
        raise ValueError(
            f"run vs seeds: {len(missing)} cards without transcript, {len(extra)} extra"
        )
    out = []
    for i, seed in cards:
        sid = seed["seed_id"]
        t = trs[sid]
        card = {k: v for k, v in t["card"].items() if k != "_source"}
        if card != seed:
            raise ValueError(f"{sid}: the run's card differs from the seed file")
        out.append(
            {
                "seed_id": sid,
                "source": SOURCES[i] if i < len(SOURCES) else f"seeds{i}",
                "seed": card,
                "transcript": t["content"],
                "has_task": labs[sid]["content"] if sid in labs else None,
                "problems": t.get("problems") or [],
            }
        )
    return out


def summary(records: list[dict]) -> dict:
    return {
        "records": len(records),
        "empty_transcript": sum(not (r["transcript"] or "").strip() for r in records),
        "with_problems": sum(bool(r["problems"]) for r in records),
        "without_has_task": sum(r["has_task"] is None for r in records),
    }


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("run", type=Path)
    ap.add_argument("--name", required=True)
    ap.add_argument("--seeds", nargs="+", type=Path, default=[ROOT / s for s in SEEDS])
    args = ap.parse_args(argv)
    recs = assemble(
        [read_jsonl(s) for s in args.seeds],
        read_jsonl(args.run / "transcript.jsonl"),
        read_jsonl(args.run / "has_task.jsonl"),
    )
    parts = {args.name: recs}
    for src in sorted({r["source"] for r in recs}):
        parts[f"{args.name}_{src}"] = [r for r in recs if r["source"] == src]
    corpus = ROOT / "data" / "corpus"
    paths = [corpus / f"{n}.jsonl" for n in parts] + [corpus / f"{args.name}.summary.json"]
    for p in paths:
        if p.exists():
            raise SystemExit(f"refusing to overwrite {p}")
    res = {"run": rel(args.run), "seeds": [rel(s) for s in args.seeds], "files": {}}
    for name, rs in parts.items():
        path = corpus / f"{name}.jsonl"
        write_once(path, rs)
        sha = hashlib.sha256(path.read_bytes()).hexdigest()
        res["files"][rel(path)] = {**summary(rs), "sha256": sha}
        print(f"{rel(path):36} {summary(rs)}")
    write_once(corpus / f"{args.name}.summary.json", res)


if __name__ == "__main__":
    main()
