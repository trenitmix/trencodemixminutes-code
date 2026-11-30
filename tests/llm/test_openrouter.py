import json

import pytest

from trenitmix.llm import openrouter
from trenitmix.llm.openrouter import batch_payload, env_value, parse_completion, parse_results


def test_payload_puts_requests_last():
    # the API answers 400 when requests is not the last key
    p = batch_payload(
        "/v1/chat/completions", "m", {"only": ["x"]}, [{"custom_id": "a", "body": {}}]
    )
    assert list(p) == ["endpoint", "model", "provider", "completion_window", "requests"]
    assert list(json.loads(json.dumps(p)))[-1] == "requests"
    assert p["completion_window"] == "24h"


def test_payload_rejects_duplicate_custom_ids():
    with pytest.raises(ValueError, match="custom_id"):
        batch_payload(
            "e", "m", {}, [{"custom_id": "a", "body": {}}, {"custom_id": "a", "body": {}}]
        )


def _result(cid, content, completion_tokens=10, finish="stop"):
    return {
        "id": "r",
        "custom_id": cid,
        "response": {
            "status_code": 200,
            "request_id": "q",
            "body": {
                "id": "gen-batch-1",
                "model": "deepseek/deepseek-v4.1-flash",
                "provider": "DeepInfra",
                "choices": [{"finish_reason": finish, "message": {"content": content}}],
                "usage": {"prompt_tokens": 5, "completion_tokens": completion_tokens},
            },
        },
        "error": None,
    }


def test_parse_results_flags_empty_and_cut_outputs():
    batch = {
        "results": [
            _result("ok", "metin"),
            _result("empty", "  "),
            _result("cut", "uzun", completion_tokens=16),
            {"id": "r", "custom_id": "err", "response": None, "error": {"message": "x"}},
        ]
    }
    out = {
        r["custom_id"]: r
        for r in parse_results(batch, {"ok": 16, "empty": 16, "cut": 16, "err": 16})
    }
    assert out["ok"]["content"] == "metin" and out["ok"]["problems"] == []
    assert out["empty"]["problems"] == ["empty_content"]
    # finish_reason is not trusted (providers report a cut differently): it is read off the tokens
    assert out["cut"]["problems"] == ["completion_tokens_at_max_tokens"]
    assert out["err"]["problems"] == ["error"] and out["err"]["content"] is None
    assert out["ok"]["generation_id"] == "gen-batch-1" and out["ok"]["provider"] == "DeepInfra"


def test_parse_results_refuses_an_unfinished_batch():
    with pytest.raises(ValueError, match="results"):
        parse_results({"status": "in_progress", "results": None}, {})


def test_parse_results_refuses_an_unknown_custom_id():
    with pytest.raises(KeyError):
        parse_results({"results": [_result("zzz", "x")]}, {"ok": 16})


def _body(content, completion_tokens=10, finish="stop"):
    return {
        "id": "gen-1",
        "model": "deepseek/deepseek-v4.1-flash",
        "provider": "DeepInfra",
        "choices": [{"finish_reason": finish, "message": {"content": content}}],
        "usage": {"prompt_tokens": 5, "completion_tokens": completion_tokens},
    }


def test_parse_completion_flags_empty_and_cut_outputs():
    ok = parse_completion("ok", _body("metin"), 16)
    assert ok["content"] == "metin" and ok["problems"] == []
    assert ok["generation_id"] == "gen-1" and ok["provider"] == "DeepInfra"
    assert parse_completion("e", _body("  "), 16)["problems"] == ["empty_content"]
    # finish_reason is not trusted: a cut is read off the token count
    cut = parse_completion("c", _body("uzun", completion_tokens=16), 16)
    assert cut["problems"] == ["completion_tokens_at_max_tokens"]


def test_value_from_environment(monkeypatch, tmp_path):
    monkeypatch.setenv("TEACHER_API_KEY", "sk-env")
    assert env_value("TEACHER_API_KEY", tmp_path / ".env") == "sk-env"


def test_value_from_dotenv(monkeypatch, tmp_path):
    monkeypatch.delenv("TEACHER_API_KEY", raising=False)
    env = tmp_path / ".env"
    env.write_text('# yorum\nOTHER=1\nTEACHER_API_KEY="sk-file"\n', encoding="utf-8")
    assert env_value("TEACHER_API_KEY", env) == "sk-file"


def test_missing_key_fails_without_echoing_anything(monkeypatch, tmp_path):
    monkeypatch.delenv("TEACHER_API_KEY", raising=False)
    env = tmp_path / ".env"
    env.write_text("OTHER=sk-secret\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="TEACHER_API_KEY") as e:
        env_value("TEACHER_API_KEY", env)
    assert "sk-secret" not in str(e.value)


def test_every_exchange_is_logged_without_the_key(monkeypatch, tmp_path):
    class Resp:
        status = 200

        def read(self):
            return b'{"id": "gen-1", "choices": []}'

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    seen = {}

    def fake_urlopen(req, timeout):
        seen["auth"] = req.get_header("Authorization")
        return Resp()

    monkeypatch.setattr(openrouter.urllib.request, "urlopen", fake_urlopen)
    client = openrouter.Client("https://x/api/v1", "sk-secret", tmp_path)
    out = client.post("/chat/completions", {"a": 1}, action="transcript")
    assert out == {"id": "gen-1", "choices": []}
    assert seen["auth"] == "Bearer sk-secret"
    logs = list(tmp_path.rglob("*.json"))
    assert len(logs) == 1
    text = logs[0].read_text(encoding="utf-8")
    assert "sk-secret" not in text
    log = json.loads(text)
    assert log["request"]["body"] == {"a": 1} and log["response"]["status"] == 200
    assert log["response"]["text"] == '{"id": "gen-1", "choices": []}'


class _Resp:
    def __init__(self, status, body):
        self.status, self.body = status, body

    def read(self):
        return self.body.encode()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _client(monkeypatch, tmp_path, answers, max_retries=4):
    """answers: a list of (status, body) or an exception, consumed one per attempt."""
    import io
    import urllib.error

    def fake_urlopen(req, timeout):
        a = answers.pop(0)
        if isinstance(a, Exception):
            raise a
        status, body = a
        if status >= 400:
            raise urllib.error.HTTPError(req.full_url, status, "x", {}, io.BytesIO(body.encode()))
        return _Resp(status, body)

    monkeypatch.setattr(openrouter.urllib.request, "urlopen", fake_urlopen)
    c = openrouter.Client("https://x/api/v1", "k", tmp_path, max_retries=max_retries)
    waits = []
    c._sleep = waits.append
    return c, waits


def test_retryable_statuses_are_retried_and_every_attempt_is_logged(monkeypatch, tmp_path):
    import urllib.error

    answers = [(429, "slow"), (503, "down"), urllib.error.URLError("reset"), (200, '{"ok": 1}')]
    c, waits = _client(monkeypatch, tmp_path, answers)
    assert c.post("/chat/completions", {"a": 1}, action="direct_x") == {"ok": 1}
    logs = [json.loads(p.read_text()) for p in tmp_path.rglob("*.json")]
    logs.sort(key=lambda r: r["attempt"])
    assert [r["attempt"] for r in logs] == [0, 1, 2, 3]
    assert [r["response"]["status"] for r in logs] == [429, 503, None, 200]
    assert all(isinstance(r["latency_ms"], int) for r in logs)
    assert len(waits) == 3 and all(0 < w <= 30 for w in waits)
    assert waits[0] < 2 <= waits[1]  # exponential: 1+jitter, then 2+jitter


def test_a_client_error_is_not_retried(monkeypatch, tmp_path):
    c, waits = _client(monkeypatch, tmp_path, [(400, "bad"), (200, "{}")])
    with pytest.raises(RuntimeError, match="HTTP 400"):
        c.post("/chat/completions", {}, action="direct_x")
    assert waits == [] and len(list(tmp_path.rglob("*.json"))) == 1


def test_retries_stop_at_the_limit(monkeypatch, tmp_path):
    c, waits = _client(monkeypatch, tmp_path, [(429, "a")] * 3, max_retries=2)
    with pytest.raises(RuntimeError, match="HTTP 429"):
        c.post("/chat/completions", {}, action="direct_x")
    assert len(waits) == 2 and len(list(tmp_path.rglob("*.json"))) == 3


def test_parallel_log_names_do_not_collide(monkeypatch, tmp_path):
    from datetime import datetime as real_dt

    class Frozen(real_dt):
        @classmethod
        def now(cls, tz=None):
            return real_dt(2026, 10, 15, 12, 0, 0, tzinfo=tz)

    monkeypatch.setattr(openrouter, "datetime", Frozen)
    c, _ = _client(monkeypatch, tmp_path, [(200, "{}"), (200, "{}")])
    c.post("/chat/completions", {}, action="direct_x")
    c.post("/chat/completions", {}, action="direct_x")
    assert len(list(tmp_path.rglob("*.json"))) == 2


def test_the_wait_is_capped(monkeypatch, tmp_path):
    c, waits = _client(monkeypatch, tmp_path, [(429, "a")] * 3 + [(200, "{}")])
    c.retry_initial_s, c.retry_max_s = 10.0, 3.0
    c.post("/chat/completions", {}, action="direct_x")
    assert waits == [3.0, 3.0, 3.0]


def test_wait_outlasts_the_404_of_a_batch_just_created(monkeypatch, tmp_path):
    answers = [
        (404, "not found"),
        (404, "not found"),
        (200, '{"status": "in_progress"}'),
        (200, '{"status": "completed", "results": []}'),
    ]
    c, waits = _client(monkeypatch, tmp_path, answers)
    assert c.wait("b1", every=7)["status"] == "completed"
    assert waits == [7, 7, 7] and answers == []


def test_wait_stops_on_a_404_once_the_batch_was_seen(monkeypatch, tmp_path):
    answers = [(200, '{"status": "in_progress"}'), (404, "gone")]
    c, _ = _client(monkeypatch, tmp_path, answers)
    with pytest.raises(openrouter.HTTPError, match="404") as e:
        c.wait("b1", every=0)
    assert e.value.status == 404


def test_wait_stops_on_a_404_that_lasts_too_long_or_another_error(monkeypatch, tmp_path):
    c, _ = _client(monkeypatch, tmp_path, [(404, "not found")])
    with pytest.raises(openrouter.HTTPError, match="404"):
        c.wait("b1", every=0, unseen_s=-1)
    c, _ = _client(monkeypatch, tmp_path, [(401, "no key")])
    with pytest.raises(openrouter.HTTPError, match="401"):
        c.wait("b1", every=0)
