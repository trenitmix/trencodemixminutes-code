"""Sending a stage through the OpenRouter Batch API and collecting its results, beside the
direct mode of trenitmix.llm.direct: the same model, provider and request values, at half
price, answered within the completion window.

Nothing is overwritten:
  OUT/<stage>.submitted.json  the payload as sent and the API's answer
  OUT/<stage>.batch.json      the terminal batch as received (results inline)
"""

from __future__ import annotations

from pathlib import Path

from trenitmix.core.files import read_json, rel, write_once
from trenitmix.core.llm_config import check
from trenitmix.llm.openrouter import Client, batch_payload, parse_results

# The Batch API accepts only these routing fields (docs, 2026-10-15).
BATCH_ROUTING = ("only", "allow_fallbacks")


def batch_catalog(c: Client, cfg: dict) -> dict:
    """The batch variant's catalog entry and its endpoints, as received; check() runs
    against the entry."""
    models = c.get("/models", action="catalog")["data"]
    entry = next((m for m in models if m["id"] == cfg["catalog_id"]), None)
    if entry is None:
        raise SystemExit(f"{cfg['catalog_id']} is not in the catalog")
    endpoints = c.get(f"/models/{cfg['catalog_id']}/endpoints", action="catalog_endpoints")
    check(cfg, entry["supported_parameters"])
    return {"entry": entry, "endpoints": endpoints}


def submit(c: Client, cfg: dict, out: Path, stage: str, items: list[dict]) -> None:
    sub = out / f"{stage}.submitted.json"
    if sub.exists():
        raise SystemExit(f"refusing to overwrite {sub}")
    provider = {k: cfg["provider"][k] for k in BATCH_ROUTING}
    payload = batch_payload(cfg["endpoint"], cfg["model"], provider, items)
    answer = c.post("/batches", payload, action=f"create_batch_{stage}")
    write_once(sub, {"payload": payload, "answer": answer})
    print(f"{stage}: batch {answer.get('id')} status {answer.get('status')}, {len(items)} requests")


def collect(c: Client, out: Path, stage: str, every: int) -> tuple[dict, list[tuple[dict, dict]]]:
    """Wait until the stage's batch is terminal (or read it, once written), then return the
    payload as sent and (request body, parsed result) per result; each result carries the
    batch id. A batch that did not complete stops here, with no result returned."""
    sub = read_json(out / f"{stage}.submitted.json")
    final = out / f"{stage}.batch.json"
    if final.exists():
        batch = read_json(final)
    else:
        batch = c.wait(sub["answer"]["id"], every=every)
        write_once(final, batch)
    if batch.get("status") != "completed":
        raise SystemExit(f"batch ended {batch.get('status')}: see {rel(final)}")
    sent = {it["custom_id"]: it["body"] for it in sub["payload"]["requests"]}
    caps = {cid: body["max_tokens"] for cid, body in sent.items()}
    got = [
        (sent[res["custom_id"]], {**res, "batch_id": batch.get("id")})
        for res in parse_results(batch, caps)
    ]
    print(
        f"{stage}: {len(got)} results, {len(set(sent) - {r['custom_id'] for _, r in got})} missing"
    )
    return sub["payload"], got
