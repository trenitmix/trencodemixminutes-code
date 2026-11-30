"""OpenRouter: the catalog, single chat completions and the Batch API
(https://openrouter.ai/docs/batch-quickstart).

Every HTTP exchange is written to logs/llm/ before anything reads it: the request body, the
status and the response text as received (the key is never written). An answer can therefore
always be parsed again from the log.

Batch API facts this module relies on (docs, 2026-10-15): POST /batches takes endpoint,
model, provider, completion_window and requests, and answers 400 unless requests is the last
key; results come inline in GET /batches/:id once the status is completed; exactly one of
response and error is set per result.
"""

from __future__ import annotations

import json
import os
import random
import time
import urllib.error
import urllib.request
import uuid
from datetime import UTC, datetime
from pathlib import Path

TERMINAL = ("completed", "failed", "expired", "cancelled")
RETRYABLE = (408, 429)  # and every 5xx, and a transport error (status None)


class HTTPError(RuntimeError):
    """A non-2xx answer after the client's retries; status is None for a transport error."""

    def __init__(self, status: int | None, message: str) -> None:
        super().__init__(message)
        self.status = status


def env_value(name: str, dotenv: Path) -> str:
    """A variable from the environment, else from a NAME=value line of the repo's .env.
    The value is never printed: a missing variable fails with its name only."""
    if os.environ.get(name):
        return os.environ[name]
    if dotenv.exists():
        for line in dotenv.read_text(encoding="utf-8").splitlines():
            key, sep, value = line.strip().partition("=")
            if sep and key.strip() == name:
                return value.strip().strip('"').strip("'")
    raise SystemExit(f"{name} is not set (environment or {dotenv.name})")


class Client:
    """Retries: 408, 429, 5xx and transport errors are retried up to max_retries more times,
    with an exponential wait and jitter; any other status fails at once. Every attempt is
    logged on its own."""

    def __init__(
        self,
        base_url: str,
        key: str,
        log_dir: Path,
        max_retries: int = 0,
        retry_initial_s: float = 1.0,
        retry_max_s: float = 30.0,
        timeout_s: float = 120,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self._key = key
        self.log_dir = log_dir
        self.max_retries = max_retries
        self.retry_initial_s = retry_initial_s
        self.retry_max_s = retry_max_s
        self.timeout_s = timeout_s
        self._sleep = time.sleep

    def _log(self, action, method, path, body, status, text, attempt: int, latency_ms: int) -> Path:
        """One file per attempt; the random suffix keeps parallel calls apart."""
        now = datetime.now(UTC)
        d = self.log_dir / now.strftime("%Y-%m-%d")
        d.mkdir(parents=True, exist_ok=True)
        f = d / f"{now.strftime('%H%M%S%f')}_{action}_{uuid.uuid4().hex[:8]}.json"
        record = {
            "at": now.isoformat(),
            "action": action,
            "attempt": attempt,
            "latency_ms": latency_ms,
            "request": {"method": method, "url": self.base_url + path, "body": body},
            "response": {"status": status, "text": text},
        }
        f.write_text(json.dumps(record, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        return f

    def _once(self, method: str, path: str, data) -> tuple[int | None, str]:
        req = urllib.request.Request(self.base_url + path, data=data, method=method)
        req.add_header("Authorization", f"Bearer {self._key}")
        req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
                return resp.status, resp.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode("utf-8", "replace")
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            return None, repr(e)

    def _call(self, method: str, path: str, body, action: str):
        data = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
        for attempt in range(self.max_retries + 1):
            t0 = time.monotonic()
            status, text = self._once(method, path, data)
            latency_ms = round((time.monotonic() - t0) * 1000)
            self._log(action, method, path, body, status, text, attempt, latency_ms)
            if status is not None and 200 <= status < 300:
                return json.loads(text)
            retryable = status is None or status in RETRYABLE or status >= 500
            if not retryable or attempt == self.max_retries:
                raise HTTPError(status, f"{action}: HTTP {status}: {text[:500]}")
            wait = self.retry_initial_s * 2**attempt + random.uniform(0, self.retry_initial_s)
            self._sleep(min(self.retry_max_s, wait))
        raise AssertionError("unreachable")

    def get(self, path: str, action: str):
        return self._call("GET", path, None, action)

    def post(self, path: str, body: dict, action: str):
        return self._call("POST", path, body, action)

    def wait(self, batch_id: str, every: int = 60, unseen_s: float = 300) -> dict:
        """Poll until the batch is terminal; every poll is logged. A batch just created can
        answer 404 for a few seconds (seen: 404 one second after creation, 200 fifteen seconds
        after): until it has been seen once, 404 is waited out for up to unseen_s seconds."""
        seen, start = False, time.monotonic()
        while True:
            try:
                b = self.get(f"/batches/{batch_id}", action="get_batch")
            except HTTPError as e:
                if e.status != 404 or seen or time.monotonic() - start > unseen_s:
                    raise
            else:
                seen = True
                if b.get("status") in TERMINAL:
                    return b
            self._sleep(every)


def batch_payload(endpoint: str, model: str, provider: dict, requests: list[dict]) -> dict:
    ids = [r["custom_id"] for r in requests]
    if len(set(ids)) != len(ids):
        raise ValueError("custom_id must be unique within a batch")
    # Insertion order is the JSON order: requests last.
    return {
        "endpoint": endpoint,
        "model": model,
        "provider": provider,
        "completion_window": "24h",
        "requests": requests,
    }


def parse_completion(custom_id: str, body: dict, cap: int) -> dict:
    """The record of one chat completion answer. problems lists what makes the output
    unusable: empty_content, completion_tokens_at_max_tokens (finish_reason is not trusted: not
    every provider reports a cut the same way). cap is the max_tokens the request carried."""
    choice = body["choices"][0]
    usage = body.get("usage") or {}
    content = choice["message"].get("content")
    rec = {
        "custom_id": custom_id,
        "problems": [],
        "generation_id": body.get("id"),
        "model": body.get("model"),
        "provider": body.get("provider"),
        "finish_reason": choice.get("finish_reason"),
        "native_finish_reason": choice.get("native_finish_reason"),
        "reasoning": choice["message"].get("reasoning"),
        "usage": usage,
        "content": content,
    }
    if not (content or "").strip():
        rec["problems"].append("empty_content")
    if usage.get("completion_tokens", 0) >= cap:
        rec["problems"].append("completion_tokens_at_max_tokens")
    return rec


def parse_results(batch: dict, max_tokens: dict[str, int]) -> list[dict]:
    """One record per batch result (see parse_completion); a result with an error gets the
    problem error. max_tokens maps every custom_id of the batch to the cap its request
    carried."""
    if batch.get("results") is None:
        raise ValueError(f"batch has no results yet (status {batch.get('status')})")
    out = []
    for r in batch["results"]:
        cid = r["custom_id"]
        if r.get("error") or not r.get("response"):
            out.append(
                {
                    "custom_id": cid,
                    "result_id": r.get("id"),
                    "problems": ["error"],
                    "content": None,
                    "error": r.get("error"),
                }
            )
            continue
        rec = parse_completion(cid, r["response"]["body"], max_tokens[cid])
        rec.update(
            result_id=r.get("id"),
            status_code=r["response"].get("status_code"),
            request_id=r["response"].get("request_id"),
        )
        out.append(rec)
    return out
