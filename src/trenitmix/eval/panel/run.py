"""One panel model's two calls over minutes v2 records.

    python -m trenitmix.eval.panel.run OUT --config configs/panel/NAME.toml \
        --minutes data/raw/minutes_v2_full_v1/panel_sample.jsonl [--budget-usd X] [--calls verify]

For every record whose minutes pass D1: a blind call (the numbered transcript only) and a
verification call (the transcript and the minutes' evidenced items). The configuration has
the shape of configs/llm.toml with calls blind and verify; llm_config.check runs against the
pinned provider's endpoint. Written: OUT/run.json, OUT/panel.jsonl (each answer with its
parsed form and parse problems), OUT/panel.summary.json. Nothing is overwritten.
--calls limits the run to some calls: the zero-shot baselines need only the verification call;
the blind call looks for what the teacher missed.
"""

from __future__ import annotations

import argparse
import hashlib
from datetime import UTC, datetime
from pathlib import Path

from trenitmix.core.definitions import PATH as DEFINITIONS_PATH
from trenitmix.core.files import command, read_jsonl, rel, write_once
from trenitmix.core.llm_config import load, request_body
from trenitmix.core.minutes_v2 import items as minutes_items
from trenitmix.core.minutes_v2 import schema_problems
from trenitmix.eval.panel.parse import parse_blind, parse_verify
from trenitmix.eval.panel.render import PROMPT_DIR, blind_messages, verify_messages
from trenitmix.llm.direct import client, direct_catalog, run_direct

CALLS = ("blind", "verify")


def parse_args(argv=None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("--config", type=Path, required=True)
    ap.add_argument("--minutes", type=Path, required=True)
    ap.add_argument("--budget-usd", type=float)
    ap.add_argument("--calls", nargs="+", choices=CALLS, default=list(CALLS))
    return ap.parse_args(argv)


def requests(recs: list[dict], cfg: dict, calls) -> list[dict]:
    def messages(call: str, r: dict) -> list[dict]:
        if call == "blind":
            return blind_messages(r["turns"])
        return verify_messages(r["turns"], r["minutes"])

    return [
        {"custom_id": f"{call}:{r['seed_id']}", "body": request_body(cfg, call, messages(call, r))}
        for r in recs
        for call in CALLS
        if call in calls
    ]


def main(argv=None) -> None:
    args = parse_args(argv)
    cfg = load(args.config)
    recs = [r for r in read_jsonl(args.minutes) if not schema_problems(r["minutes"])]
    c = client(cfg)
    cat = direct_catalog(c, cfg)
    by_sid = {r["seed_id"]: r for r in recs}
    items = requests(recs, cfg, args.calls)
    prompts = [PROMPT_DIR / "blind.txt", PROMPT_DIR / "verify.txt", DEFINITIONS_PATH]
    write_once(
        args.out / "run.json",
        {
            "created_at": datetime.now(UTC).isoformat(),
            "argv": command(),
            "model": cfg["model"],
            "config_path": rel(args.config),
            "config_text": args.config.read_text(encoding="utf-8"),
            "base_url": c.base_url,
            "catalog": cat,
            "prompts_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in prompts},
            "minutes": rel(args.minutes),
            "seed_ids": list(by_sid),
            "calls": list(args.calls),
        },
    )

    def record(body: dict, res: dict) -> dict:
        call, _, sid = res["custom_id"].partition(":")
        if call == "blind":
            parsed, problems = parse_blind(res.get("content"))
        else:
            ids = [i for i, _ in minutes_items(by_sid[sid]["minutes"])]
            parsed, problems = parse_verify(res.get("content"), ids)
        return {
            "stage": "panel",
            "call": call,
            "seed_id": sid,
            "mode": "direct",
            "model_requested": cfg["model"],
            "provider_requested": cfg["provider"],
            "messages": body["messages"],
            "params": {k: v for k, v in body.items() if k != "messages"},
            **res,
            "parsed": parsed,
            "parse_problems": problems,
        }

    run_direct(c, cfg, items, args.out, "panel", args.budget_usd, record)


if __name__ == "__main__":
    main()
