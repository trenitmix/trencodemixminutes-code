import json
from pathlib import Path

import pytest

from trenitmix.core.llm_config import load
from trenitmix.generate import minutes_v2 as M

EX = json.loads(
    (Path(__file__).parents[1] / "core" / "golden" / "minutes_v2_example.json").read_text("utf-8")
)
SUPPORTED = [
    "frequency_penalty", "include_reasoning", "logit_bias", "max_tokens", "min_p",
    "presence_penalty", "reasoning", "reasoning_effort", "repetition_penalty",
    "response_format", "seed", "stop", "structured_outputs", "temperature", "tool_choice",
    "tools", "top_k", "top_p",
]  # fmt: skip


class Fake:
    """The catalog and the chat completions endpoint; every answer is the same text."""

    base_url = "https://fake/api/v1"

    def __init__(self, answer):
        self.answer = answer
        self.posted = []

    def get(self, path, action):
        model = load(M.CONFIG)["model"]
        if path == "/models":
            entry = {"id": model.rsplit("-", 1)[0], "canonical_slug": model}
            return {"data": [{**entry, "supported_parameters": SUPPORTED}]}
        return {
            "data": {"endpoints": [{"tag": "deepinfra/fp8", "supported_parameters": SUPPORTED}]}
        }

    def post(self, path, body, action):
        self.posted.append((action, body))
        return {
            "id": "g",
            "model": "m",
            "provider": "DeepInfra",
            "choices": [{"finish_reason": "stop", "message": {"content": self.answer}}],
            "usage": {"completion_tokens": 900, "cost": 0.001},
        }


@pytest.fixture
def corpus(tmp_path):
    seed = {"roles": EX["roles"]}
    rows = [
        {"seed_id": "a", "source": "main", "seed": seed, "transcript": EX["transcript"]},
        {
            "seed_id": "b",
            "source": "negatives",
            "seed": {**seed, "outcome_profile": "discussion_only"},
            "transcript": EX["transcript"],
        },
    ]
    p = tmp_path / "corpus.jsonl"
    p.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), "utf-8")
    ids = tmp_path / "ids.txt"
    ids.write_text("b\na\n", "utf-8")
    return p, ids


def records(out):
    rows = [json.loads(x) for x in (out / "minutes_v2.jsonl").read_text("utf-8").splitlines()]
    return sorted(rows, key=lambda r: r["seed_id"])


def test_sends_numbered_turns_and_parses_the_answer(tmp_path, monkeypatch, corpus):
    fake = Fake("```json\n" + json.dumps(EX["minutes"], ensure_ascii=False) + "\n```")
    monkeypatch.setattr(M, "client", lambda cfg: fake)
    out = tmp_path / "out"
    M.main([str(out), "--corpus", str(corpus[0]), "--ids", str(corpus[1])])
    cfg = load(M.CONFIG)
    action, body = fake.posted[0]
    assert action == "direct_minutes_v2"
    assert body["model"] == cfg["model"] and body["provider"] == cfg["provider"]
    assert {k: body[k] for k in cfg["calls"]["minutes_v2"]} == cfg["calls"]["minutes_v2"]
    first = json.loads(body["messages"][1]["content"])[0]
    assert set(first) == {"turn", "name", "role", "text"}
    assert (first["turn"], first["name"], first["role"]) == (1, "Deniz", "Backend Dev")
    r = records(out)
    assert [(x["seed_id"], x["source"], x["profile"]) for x in r] == [
        ("a", "main", None),
        ("b", "negatives", "discussion_only"),
    ]
    assert r[0]["minutes"] == EX["minutes"] and r[0]["turns"][0]["tag"] == "strict"
    assert r[0]["turn_flags"]["untagged"] == 0
    run = json.loads((out / "run.json").read_text("utf-8"))
    assert run["ids"] == ["b", "a"]
    assert {"minutes_v2.txt", "tanimlar.txt"} <= set(run["prompts_sha256"])
    summary = json.loads((out / "minutes_v2.summary.json").read_text("utf-8"))
    assert summary["cost_usd"] == pytest.approx(0.002)


def test_an_unparsable_answer_is_kept(tmp_path, monkeypatch, corpus):
    monkeypatch.setattr(M, "client", lambda cfg: Fake("Tutanak: hazır değil."))
    out = tmp_path / "out"
    M.main([str(out), "--corpus", str(corpus[0]), "--ids", str(corpus[1])])
    r = records(out)
    assert all(x["minutes"] is None for x in r)
    assert r[0]["content"] == "Tutanak: hazır değil."


def test_an_unknown_seed_id_stops_before_any_call(tmp_path, monkeypatch, corpus):
    ids = tmp_path / "bad.txt"
    ids.write_text("zzz\n", "utf-8")
    fake = Fake("{}")
    monkeypatch.setattr(M, "client", lambda cfg: fake)
    with pytest.raises(SystemExit):
        M.main([str(tmp_path / "o"), "--corpus", str(corpus[0]), "--ids", str(ids)])
    assert fake.posted == []


class FakeBatch(Fake):
    """The batch catalog entry and the Batch API; every result is the same text."""

    def get(self, path, action):
        if path == "/models":
            return {
                "data": [{"id": load(M.CONFIG)["catalog_id"], "supported_parameters": SUPPORTED}]
            }
        return {"data": {"endpoints": []}}

    def post(self, path, body, action):
        assert path == "/batches"
        self.posted.append((action, body))
        return {"id": "batch_1", "status": "validating"}

    def wait(self, batch_id, every):
        body = {
            "id": "g",
            "model": "m",
            "provider": "DeepInfra",
            "choices": [{"finish_reason": "stop", "message": {"content": self.answer}}],
            "usage": {"completion_tokens": 900},
        }
        reqs = self.posted[0][1]["requests"]
        results = [
            {"id": "x", "custom_id": r["custom_id"], "response": {"body": body}, "error": None}
            for r in reqs
        ]
        return {"id": batch_id, "status": "completed", "results": results}


def test_batch_sends_one_payload_and_collect_writes_the_records(tmp_path, monkeypatch, corpus):
    fake = FakeBatch(json.dumps(EX["minutes"], ensure_ascii=False))
    monkeypatch.setattr(M, "client", lambda cfg: fake)
    out = tmp_path / "out"
    M.main([str(out), "--corpus", str(corpus[0]), "--ids", str(corpus[1]), "--batch"])
    action, payload = fake.posted[0]
    assert action == "create_batch_minutes_v2" and len(payload["requests"]) == 2
    assert not (out / "minutes_v2.jsonl").exists()
    assert json.loads((out / "run.json").read_text("utf-8"))["mode"] == "batch"
    M.main([str(out), "--collect", "--every", "0"])
    r = records(out)
    assert [(x["seed_id"], x["mode"], x["batch_id"]) for x in r] == [
        ("a", "batch", "batch_1"),
        ("b", "batch", "batch_1"),
    ]
    assert r[0]["minutes"] == EX["minutes"] and r[0]["turns"][0]["name"] == "Deniz"
    assert r[1]["profile"] == "discussion_only"


def test_collect_stops_when_the_corpus_changed_since_sending(tmp_path, monkeypatch, corpus):
    fake = FakeBatch(json.dumps(EX["minutes"], ensure_ascii=False))
    monkeypatch.setattr(M, "client", lambda cfg: fake)
    out = tmp_path / "out"
    M.main([str(out), "--corpus", str(corpus[0]), "--ids", str(corpus[1]), "--batch"])
    text = corpus[0].read_text("utf-8").replace("Arkadaşlar", "Ekip")
    assert text != corpus[0].read_text("utf-8")
    corpus[0].write_text(text, "utf-8")
    with pytest.raises(SystemExit, match="no longer gives the requests"):
        M.main([str(out), "--collect", "--every", "0"])
    assert not (out / "minutes_v2.batch.json").exists()


def test_batch_takes_no_budget(tmp_path, monkeypatch, corpus):
    monkeypatch.setattr(M, "client", lambda cfg: FakeBatch("{}"))
    with pytest.raises(SystemExit, match="direct mode only"):
        M.main([str(tmp_path / "o"), "--corpus", str(corpus[0]), "--ids", str(corpus[1])]
               + ["--batch", "--budget-usd", "1"])  # fmt: skip
