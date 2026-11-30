"""Teacher calls for the corpus, in two stages.

    python -m trenitmix.generate.teacher transcript OUT --card FILE:SEED_ID [--card ...]
    python -m trenitmix.generate.teacher transcript OUT --cards FILE [--repeat N]
    python -m trenitmix.generate.teacher has_task OUT
    python -m trenitmix.generate.teacher collect OUT STAGE        (after --batch)

transcript: one transcript request per card. has_task: for every transcript without a
problem, the ground-truth label of a designed negative (trenitmix.generate.ground_truth).

Two modes, the same model, provider and request values:
  direct   (default) requests go one by one to the chat completions endpoint, in parallel
           ([run] concurrency); check() runs against the pinned provider's endpoint entry
           (the model's own entry also lists parameters other providers support).
           --budget-usd caps the spend of the run directory (trenitmix.llm.direct.run_direct).
  --batch  the stage's requests go to the OpenRouter Batch API in one payload, at half price;
           check() runs against the batch catalog entry (catalog_id). collect waits until the
           batch is terminal and writes OUT/<stage>.jsonl. The released corpus was made in
           direct mode.

Nothing is lost and nothing is overwritten:
  OUT/run.json            written once by transcript: the command, configs/llm.toml as text,
                          the catalog entry and endpoints of the model, the sha256 of every
                          prompt file, the cards
  OUT/<stage>.jsonl       one record per request: card, call, messages, every request
                          value, and the parsed answer with its problems
  OUT/<stage>.summary.json  direct: timing environment and cost
  OUT/<stage>.submitted.json  batch: the payload as sent and the API's answer
  OUT/<stage>.batch.json  batch: the terminal batch as received (results inline)
  logs/llm/               every HTTP exchange (trenitmix.llm.openrouter)
A file that already exists is never written again; the command stops instead.
"""

from __future__ import annotations

import argparse
import hashlib
from datetime import UTC, datetime
from pathlib import Path

from trenitmix.core.files import ROOT, command, read_json, read_jsonl, rel, write_once
from trenitmix.core.llm_config import check, load, request_body
from trenitmix.generate.ground_truth import build_verify_messages
from trenitmix.generate.render import PROMPT_DIR, transcript_messages
from trenitmix.llm import batch
from trenitmix.llm.direct import client, direct_catalog, run_direct
from trenitmix.llm.openrouter import Client

CONFIG = ROOT / "configs" / "llm.toml"


def item(cfg: dict, call: str, key: str, messages: list[dict]) -> dict:
    return {"custom_id": f"{call}:{key}", "body": request_body(cfg, call, messages)}


def load_cards(path: str) -> list[dict]:
    """Every card of a seed file, in file order."""
    return [{**cd, "_source": rel(Path(path))} for cd in read_jsonl(Path(path))]


def load_card(spec: str) -> dict:
    path, _, sid = spec.rpartition(":")
    for card in read_jsonl(Path(path)):
        if card["seed_id"] == sid:
            return {**card, "_source": rel(Path(path))}
    raise SystemExit(f"{sid} not in {path}")


def chosen_cards(args) -> list[dict]:
    """--card FILE:SEED_ID and --cards FILE, in that order; a seed_id may occur once only."""
    cards = [load_card(s) for s in args.card or []]
    for f in args.cards or []:
        cards += load_cards(f)
    ids = [cd["seed_id"] for cd in cards]
    if not cards:
        raise SystemExit("transcript needs --card or --cards")
    if len(set(ids)) != len(ids):
        raise SystemExit("a seed_id occurs twice among the chosen cards")
    return cards


def checked_parameters(run: dict) -> list[str]:
    """The supported parameters the transcript stage checked against, in either mode."""
    cat = run["catalog"]
    return (cat.get("checked_against") or cat["entry"])["supported_parameters"]


def new_run(
    out: Path, cfg_path: Path, c: Client, cat: dict, cards: list[dict], mode: str, repeat: int
) -> None:
    run = {
        "created_at": datetime.now(UTC).isoformat(),
        "argv": command(),
        "mode": mode,
        "repeat": repeat,
        "config_path": rel(cfg_path),
        "config_text": cfg_path.read_text(encoding="utf-8"),
        "base_url": c.base_url,
        "catalog": cat,
        "prompts_sha256": {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(PROMPT_DIR.glob("*.txt"))
        },
        "cards": cards,
    }
    write_once(out / "run.json", run)


def transcript_items(cfg: dict, cards: list[dict], repeat: int = 1) -> list[dict]:
    """One request per card; with repeat > 1, that many identical requests per card, keyed
    SEED_ID#k (used to measure whether identical requests give identical outputs)."""
    card_view = [{k: v for k, v in cd.items() if k != "_source"} for cd in cards]
    keys = (
        [(cd, cd["seed_id"]) for cd in card_view]
        if repeat == 1
        else [(cd, f"{cd['seed_id']}#{k}") for cd in card_view for k in range(repeat)]
    )
    return [item(cfg, "transcript", key, transcript_messages(cd)) for cd, key in keys]


def has_task_items(cfg: dict, out: Path) -> list[dict]:
    """For every transcript without a problem, the has_task request."""
    records = [r for r in read_jsonl(out / "transcript.jsonl") if not r["problems"]]
    return [
        item(cfg, "has_task", r["custom_id"].partition(":")[2], build_verify_messages(r["content"]))
        for r in records
    ]


def record(stage: str, mode: str, model: str, provider: dict, cards: dict, body, res) -> dict:
    """One record of OUT/<stage>.jsonl: the request as sent and the parsed answer."""
    call, _, key = res["custom_id"].partition(":")
    sid, _, k = key.partition("#")
    return {
        "stage": stage,
        "call": call,
        "seed_id": sid,
        "repeat": int(k) if k else None,
        "card": cards.get(sid),
        "mode": mode,
        "model_requested": model,
        "provider_requested": provider,
        "messages": body["messages"],
        "params": {k2: v for k2, v in body.items() if k2 != "messages"},
        **res,
    }


def run_stage(args) -> None:
    cfg = load(args.config)
    out = Path(args.out)
    mode = "batch" if args.batch else "direct"
    if args.batch and args.budget_usd is not None:
        raise SystemExit("--budget-usd caps direct mode only")
    c = client(cfg)
    if args.cmd == "transcript":
        cards = chosen_cards(args)
        cat = batch.batch_catalog(c, cfg) if args.batch else direct_catalog(c, cfg)
        new_run(out, args.config, c, cat, cards, mode, args.repeat)
        items = transcript_items(cfg, cards, args.repeat)
    else:
        run = read_json(out / "run.json")
        if run["mode"] != mode:
            raise SystemExit(f"the transcripts were sent {run['mode']}; has_task must be too")
        check(cfg, checked_parameters(run))
        items = has_task_items(cfg, out)
    if args.batch:
        batch.submit(c, cfg, out, args.cmd, items)
        return
    by_id = {cd["seed_id"]: cd for cd in read_json(out / "run.json")["cards"]}
    run_direct(
        c,
        cfg,
        items,
        out,
        args.cmd,
        args.budget_usd,
        lambda body, res: record(args.cmd, mode, cfg["model"], cfg["provider"], by_id, body, res),
    )


def collect(args) -> None:
    """Wait until the stage's batch is terminal, then write OUT/<stage>.jsonl."""
    cfg = load(args.config)
    out = Path(args.out)
    payload, got = batch.collect(client(cfg), out, args.stage, args.every)
    by_id = {cd["seed_id"]: cd for cd in read_json(out / "run.json")["cards"]}
    model, provider = payload["model"], payload["provider"]
    records = [record(args.stage, "batch", model, provider, by_id, b, r) for b, r in got]
    write_once(out / f"{args.stage}.jsonl", records)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "--config", type=Path, default=CONFIG, help="LLM configuration (default configs/llm.toml)"
    )
    sp = ap.add_subparsers(dest="cmd", required=True)
    t = sp.add_parser("transcript")
    t.add_argument("out")
    t.add_argument("--card", action="append", help="FILE:SEED_ID")
    t.add_argument("--cards", action="append", help="FILE: every card of a seed file")
    t.add_argument("--repeat", type=int, default=1, help="identical requests per card")
    h = sp.add_parser("has_task")
    h.add_argument("out")
    for p in (t, h):
        p.add_argument("--batch", action="store_true", help="send through the Batch API")
        p.add_argument("--budget-usd", type=float, help="spending cap of the run directory")
    co = sp.add_parser("collect")
    co.add_argument("out")
    co.add_argument("stage", choices=("transcript", "has_task"))
    co.add_argument("--every", type=int, default=60, help="seconds between polls")
    args = ap.parse_args(argv)
    if args.cmd == "collect":
        collect(args)
    else:
        run_stage(args)


if __name__ == "__main__":
    main()
