"""Sending requests one by one to the chat completions endpoint (direct mode), shared by
the stages that call a model: trenitmix.generate (teacher) and trenitmix.eval (panel).

Nothing is overwritten: a file that exists stops the command.
"""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime
from pathlib import Path

from trenitmix.core.files import ROOT, read_json, write_once
from trenitmix.core.llm_config import check
from trenitmix.llm.openrouter import Client, env_value, parse_completion


def client(cfg: dict) -> Client:
    dotenv = ROOT / ".env"
    run = cfg["run"]
    return Client(
        env_value(cfg["base_url_env"], dotenv),
        env_value(cfg["api_key_env"], dotenv),
        ROOT / "logs" / "llm",
        max_retries=run["max_retries"],
        retry_initial_s=run["retry_initial_s"],
        retry_max_s=run["retry_max_s"],
        timeout_s=run["timeout_s"],
    )


def direct_catalog(c: Client, cfg: dict) -> dict:
    """The model's catalog entry, its endpoints, and the endpoint of the pinned provider,
    whose supported_parameters check() runs against."""
    models = c.get("/models", action="catalog")["data"]
    # A dated model id is the catalog entry's canonical_slug; the entry's id is the alias.
    entry = next((m for m in models if cfg["model"] in (m["id"], m.get("canonical_slug"))), None)
    if entry is None:
        raise SystemExit(f"{cfg['model']} is not in the catalog")
    endpoints = c.get(f"/models/{cfg['model']}/endpoints", action="catalog_endpoints")
    # "only" names a provider ("deepinfra") or one endpoint tag ("deepinfra/fp4"); a provider
    # with two endpoints (e.g. a "/flex" one added later) must be pinned by tag.
    (slug,) = cfg["provider"]["only"]
    tags = [e.get("tag", "") for e in endpoints["data"]["endpoints"]]
    mine = [
        e
        for e, t in zip(endpoints["data"]["endpoints"], tags)
        if t == slug or ("/" not in slug and t.split("/")[0] == slug)
    ]
    if len(mine) != 1:
        raise SystemExit(f"{len(mine)} endpoints of provider {slug} for {cfg['model']}")
    check(cfg, mine[0]["supported_parameters"])
    return {"entry": entry, "endpoints": endpoints, "checked_against": mine[0]}


class Budget:
    """The spend of a run directory, shared by the sending threads: a request is sent only
    while the spend is under the limit, so the limit is overshot by at most the requests in
    flight. limit None: no limit."""

    def __init__(self, limit: float | None, spent: float) -> None:
        self.limit = limit
        self.spent = spent
        self._lock = threading.Lock()

    def allows(self) -> bool:
        with self._lock:
            return self.limit is None or self.spent < self.limit

    def add(self, cost: float) -> None:
        with self._lock:
            self.spent += cost


def send(c: Client, cfg: dict, it: dict, budget: Budget) -> dict:
    """One direct request; a failure (after the client's retries) becomes a record with the
    problem error, so one bad request never stops the stage. Not sent when the budget is
    spent: {"skipped": True}."""
    if not budget.allows():
        return {"skipped": True}
    body = {"model": cfg["model"], "provider": cfg["provider"], **it["body"]}
    call = it["custom_id"].partition(":")[0]
    t0 = time.monotonic()
    try:
        answer = c.post(cfg["endpoint"].removeprefix("/v1"), body, action=f"direct_{call}")
        res = parse_completion(it["custom_id"], answer, body["max_tokens"])
    except RuntimeError as e:
        res = {"custom_id": it["custom_id"], "problems": ["error"], "content": None}
        res["error"] = str(e)
    res["wall_ms"] = round((time.monotonic() - t0) * 1000)
    budget.add((res.get("usage") or {}).get("cost", 0.0))
    return {"body": body, "res": res}


def run_direct(
    c: Client,
    cfg: dict,
    items: list[dict],
    out: Path,
    stage: str,
    budget_usd: float | None,
    record: Callable[[dict, dict], dict],
) -> dict:
    """Send items in parallel ([run] concurrency); each record (record(body, res)) is written
    as soon as it arrives. OUT/<stage>.summary.json records the environment of the timing:
    base_url, concurrency, wall clock, completion tokens and their rate.

    budget_usd caps the spend of the whole run directory: the cost_usd of its earlier
    summaries plus this stage's usage.cost. A stage does not start when the cap is already
    reached; once it is reached during a stage, requests not yet sent are not sent (those in
    flight finish and are recorded) and the summary says how many."""
    path = out / f"{stage}.jsonl"
    if path.exists():
        raise SystemExit(f"refusing to overwrite {path}")
    prior = sum(read_json(p)["cost_usd"] for p in sorted(out.glob("*.summary.json")))
    if budget_usd is not None and prior >= budget_usd:
        raise SystemExit(f"budget {budget_usd} USD already spent ({prior:.4f} USD) in {out}")
    workers = cfg["run"]["concurrency"]
    started = datetime.now(UTC)
    t0 = time.monotonic()
    tokens = errors = 0
    cost = 0.0
    skipped = 0
    shared = Budget(budget_usd, prior)
    out.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as f, ThreadPoolExecutor(workers) as pool:
        futures = [pool.submit(send, c, cfg, it, shared) for it in items]
        for fut in as_completed(futures):
            got = fut.result()
            if got.get("skipped"):
                skipped += 1
                continue
            rec = record(got["body"], got["res"])
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            f.flush()
            usage = rec.get("usage") or {}
            tokens += usage.get("completion_tokens", 0)
            cost += usage.get("cost", 0.0)
            errors += "error" in rec["problems"]
            print(f"  {rec['custom_id']}: problems={rec['problems']} wall_ms={rec['wall_ms']}")
    wall = time.monotonic() - t0
    if skipped:
        print(f"budget {budget_usd} USD reached: {skipped} requests not sent")
    summary = {
        "stage": stage,
        "started_at": started.isoformat(),
        "base_url": c.base_url,
        "provider": cfg["provider"],
        "concurrency": workers,
        "requests": len(items),
        "errors": errors,
        "wall_s": round(wall, 3),
        "completion_tokens": tokens,
        "completion_tokens_per_s": round(tokens / wall, 3) if wall else None,
        "cost_usd": round(cost, 8),
        "budget_usd": budget_usd,
        "prior_cost_usd": round(prior, 8),
        "stopped_by_budget": skipped > 0,
        "sent": len(items) - skipped,
        "not_sent": skipped,
    }
    write_once(out / f"{stage}.summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False))
    return summary
