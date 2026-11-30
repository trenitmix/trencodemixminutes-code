"""Minutes for corpus records: the teacher writes JSON with evidence from the numbered
transcript.

    python -m trenitmix.generate.minutes_v2 OUT --corpus data/corpus/full_v1.jsonl \
        --ids FILE [--budget-usd X | --batch] [--config configs/llm.toml]
    python -m trenitmix.generate.minutes_v2 OUT --collect        (after --batch)

FILE has one seed_id per line. The transcripts are not regenerated: each is numbered
(trenitmix.core.turns.numbered) and sent with prompts/minutes_v2.txt, in either of
trenitmix.generate.teacher's modes: direct (the default; the released minutes were made this
way) or --batch, whose results --collect writes once the batch is terminal. Written:
  OUT/run.json                 the command, the mode, the configuration text, the catalog
                               entry checked, the sha256 of the prompt files, the corpus path
                               and the ids
  OUT/minutes_v2.jsonl         one record per request, with the numbered turns and the parsed
                               minutes (None when the answer is not a JSON object)
  OUT/minutes_v2.summary.json  direct: timing environment and cost (llm.direct.run_direct)
  OUT/minutes_v2.submitted.json, OUT/minutes_v2.batch.json  batch (trenitmix.llm.batch)
Nothing is overwritten.
"""

from __future__ import annotations

import argparse
import hashlib
from datetime import UTC, datetime
from pathlib import Path

from trenitmix.core.definitions import PATH as DEFINITIONS_PATH
from trenitmix.core.files import ROOT, command, read_json, read_jsonl, rel, write_once
from trenitmix.core.llm_config import load, request_body
from trenitmix.core.minutes_v2 import parse_json
from trenitmix.core.turns import numbered
from trenitmix.generate.render import PROMPT_DIR, minutes_v2_messages
from trenitmix.llm import batch
from trenitmix.llm.direct import client, direct_catalog, run_direct

CONFIG = ROOT / "configs" / "llm.toml"
CALL = "minutes_v2"


def chosen(corpus: Path, ids: list[str]) -> list[dict]:
    if len(set(ids)) != len(ids):
        raise SystemExit("a seed_id occurs twice in the id file")
    want = set(ids)
    found = {r["seed_id"]: r for r in read_jsonl(corpus) if r["seed_id"] in want}
    missing = [i for i in ids if i not in found]
    if missing:
        raise SystemExit(f"not in {corpus}: {', '.join(missing)}")
    return [found[i] for i in ids]


def prepare(cfg: dict, corpus: Path, ids: list[str]) -> tuple[dict, list[dict]]:
    """Per seed_id the corpus record and its numbered turns, and one request per id."""
    prepared, items = {}, []
    for r in chosen(corpus, ids):
        nt = numbered(r["transcript"], r["seed"]["roles"])
        prepared[r["seed_id"]] = (r, nt)
        body = request_body(cfg, CALL, minutes_v2_messages(nt["turns"]))
        items.append({"custom_id": f"{CALL}:{r['seed_id']}", "body": body})
    return prepared, items


def record(mode: str, model: str, provider: dict, prepared: dict, body: dict, res: dict) -> dict:
    sid = res["custom_id"].partition(":")[2]
    r, nt = prepared[sid]
    return {
        "stage": CALL,
        "call": CALL,
        "seed_id": sid,
        "source": r["source"],
        "profile": r["seed"].get("outcome_profile"),
        "turns": nt["turns"],
        "turn_flags": nt["flags"],
        "mode": mode,
        "model_requested": model,
        "provider_requested": provider,
        "messages": body["messages"],
        "params": {k: v for k, v in body.items() if k != "messages"},
        **res,
        "minutes": parse_json(res.get("content")),
    }


def collect(args, cfg: dict) -> None:
    run = read_json(args.out / "run.json")
    prepared, items = prepare(cfg, ROOT / run["corpus"], run["ids"])
    sent = read_json(args.out / f"{CALL}.submitted.json")["payload"]["requests"]
    if items != sent:
        raise SystemExit(f"{run['corpus']} no longer gives the requests that were sent")
    payload, got = batch.collect(client(cfg), args.out, CALL, args.every)
    model, provider = payload["model"], payload["provider"]
    records = [record("batch", model, provider, prepared, b, r) for b, r in got]
    write_once(args.out / f"{CALL}.jsonl", records)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("--corpus", type=Path)
    ap.add_argument("--ids", type=Path)
    ap.add_argument("--budget-usd", type=float)
    ap.add_argument("--batch", action="store_true", help="send through the Batch API")
    ap.add_argument("--collect", action="store_true", help="write the results of --batch")
    ap.add_argument("--every", type=int, default=60, help="seconds between polls (--collect)")
    ap.add_argument("--config", type=Path, default=CONFIG)
    args = ap.parse_args(argv)
    cfg = load(args.config)
    if args.collect:
        collect(args, cfg)
        return
    if args.corpus is None or args.ids is None:
        raise SystemExit("--corpus and --ids are needed to send")
    if args.batch and args.budget_usd is not None:
        raise SystemExit("--budget-usd caps direct mode only")
    mode = "batch" if args.batch else "direct"
    ids = [x.strip() for x in args.ids.read_text(encoding="utf-8").splitlines() if x.strip()]
    prepared, items = prepare(cfg, args.corpus, ids)
    c = client(cfg)
    cat = batch.batch_catalog(c, cfg) if args.batch else direct_catalog(c, cfg)
    prompts = [PROMPT_DIR / "minutes_v2.txt", DEFINITIONS_PATH]
    write_once(
        args.out / "run.json",
        {
            "created_at": datetime.now(UTC).isoformat(),
            "argv": command(),
            "mode": mode,
            "config_path": rel(args.config),
            "config_text": args.config.read_text(encoding="utf-8"),
            "base_url": c.base_url,
            "catalog": cat,
            "prompts_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in prompts},
            "corpus": rel(args.corpus),
            "ids": ids,
        },
    )
    if args.batch:
        batch.submit(c, cfg, args.out, CALL, items)
        return
    run_direct(
        c,
        cfg,
        items,
        args.out,
        CALL,
        args.budget_usd,
        lambda body, res: record("direct", cfg["model"], cfg["provider"], prepared, body, res),
    )


if __name__ == "__main__":
    main()
