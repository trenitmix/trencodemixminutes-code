import json
from pathlib import Path

import pytest

from trenitmix.core.turns import numbered
from trenitmix.eval.panel import run as R
from trenitmix.eval.panel.render import blind_messages, verify_messages

EX = json.loads(
    (Path(__file__).parents[2] / "core" / "golden" / "minutes_v2_example.json").read_text("utf-8")
)
TURNS = numbered(EX["transcript"], EX["roles"])["turns"]
PANEL_TOML = """
base_url_env = "TEACHER_BASE_URL"
api_key_env = "TEACHER_API_KEY"
endpoint = "/v1/chat/completions"
model = "acme/judge-1"

[provider]
only = ["acme"]
allow_fallbacks = false
require_parameters = true
quantizations = ["bf16"]
data_collection = "allow"

[run]
concurrency = 4
max_retries = 0
retry_initial_s = 1.0
retry_max_s = 1.0
timeout_s = 60

[not_sent]

[calls.blind]
temperature = 0.0
max_tokens = 8192
seed = 42

[calls.verify]
temperature = 0.0
max_tokens = 8192
seed = 42
"""
SUPPORTED = ["temperature", "max_tokens", "seed"]
BLIND = {"commitments": [], "decisions": []}
BLIND_TEXT = json.dumps(BLIND)


class Judge:
    base_url = "https://fake/api/v1"

    def __init__(self, blind_text=BLIND_TEXT):
        self.posted = []
        self.blind_text = blind_text

    def get(self, path, action):
        if path == "/models":
            return {"data": [{"id": "acme/judge-1", "supported_parameters": SUPPORTED}]}
        return {"data": {"endpoints": [{"tag": "acme", "supported_parameters": SUPPORTED}]}}

    def post(self, path, body, action):
        self.posted.append((action, body))
        if action == "direct_blind":
            text = self.blind_text
        else:
            user = body["messages"][1]["content"]
            ids = [v["id"] for v in json.loads(user.partition("TUTANAK MADDELERİ:\n")[2])]
            text = json.dumps(
                {
                    "items": [
                        {"id": i, "support": "supported", "elsewhere": [], "type_ok": None}
                        for i in ids
                    ]
                }
            )
        return {
            "id": "g",
            "model": "acme/judge-1",
            "provider": "Acme",
            "choices": [{"finish_reason": "stop", "message": {"content": text}}],
            "usage": {"completion_tokens": 50, "cost": 0.0005},
        }


@pytest.fixture
def setup(tmp_path, monkeypatch):
    cfg = tmp_path / "judge.toml"
    cfg.write_text(PANEL_TOML, "utf-8")
    good = {"seed_id": "s1", "turns": TURNS, "minutes": EX["minutes"]}
    bad = {"seed_id": "s2", "turns": TURNS, "minutes": None}
    m = tmp_path / "minutes_v2.jsonl"
    m.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in (good, bad)), "utf-8")
    judge = Judge()
    monkeypatch.setattr(R, "client", lambda c: judge)
    return cfg, m, judge


def test_two_calls_per_valid_record(tmp_path, setup):
    cfg, m, judge = setup
    out = tmp_path / "p"
    R.main([str(out), "--config", str(cfg), "--minutes", str(m)])
    assert sorted(a for a, _ in judge.posted) == ["direct_blind", "direct_verify"]
    for _, body in judge.posted:
        assert body["model"] == "acme/judge-1" and body["temperature"] == 0.0
    sent = dict(judge.posted)
    # the blind call must not see the minutes
    assert sent["direct_blind"]["messages"] == blind_messages(TURNS)
    assert sent["direct_verify"]["messages"] == verify_messages(TURNS, EX["minutes"])
    rows = {
        r["call"]: r for r in map(json.loads, (out / "panel.jsonl").read_text("utf-8").splitlines())
    }
    assert rows["blind"]["parsed"] == BLIND and rows["blind"]["parse_problems"] == []
    assert len(rows["verify"]["parsed"]) == 6 and rows["verify"]["parse_problems"] == []
    assert "messages" not in rows["blind"]["params"]
    run = json.loads((out / "run.json").read_text("utf-8"))
    assert run["model"] == "acme/judge-1" and run["seed_ids"] == ["s1"]
    assert run["config_text"] == PANEL_TOML
    assert {"blind.txt", "verify.txt", "tanimlar.txt"} <= set(run["prompts_sha256"])
    assert json.loads((out / "panel.summary.json").read_text("utf-8"))["cost_usd"] == pytest.approx(
        0.001
    )


def test_an_answer_off_schema_is_recorded_with_its_problems(tmp_path, setup, monkeypatch):
    cfg, m, _ = setup
    judge = Judge(blind_text="Toplantıda görev yok.")
    monkeypatch.setattr(R, "client", lambda c: judge)
    out = tmp_path / "p"
    R.main([str(out), "--config", str(cfg), "--minutes", str(m), "--calls", "blind"])
    (row,) = [json.loads(x) for x in (out / "panel.jsonl").read_text("utf-8").splitlines()]
    assert row["parsed"] is None and row["parse_problems"] == ["not a JSON object"]


def test_verify_only_sends_no_blind_call(tmp_path, setup):
    # baseline scoring needs only the verification call
    cfg, m, judge = setup
    out = tmp_path / "p"
    R.main([str(out), "--config", str(cfg), "--minutes", str(m), "--calls", "verify"])
    assert [a for a, _ in judge.posted] == ["direct_verify"]
    rows = [json.loads(x) for x in (out / "panel.jsonl").read_text("utf-8").splitlines()]
    assert [r["call"] for r in rows] == ["verify"] and rows[0]["parse_problems"] == []
    assert json.loads((out / "run.json").read_text("utf-8"))["calls"] == ["verify"]


def test_cli_rejects_an_unknown_call():
    with pytest.raises(SystemExit):
        R.parse_args(["out", "--config", "c", "--minutes", "m", "--calls", "judge"])


def test_cli_default_calls_are_both():
    assert tuple(R.parse_args(["out", "--config", "c", "--minutes", "m"]).calls) == R.CALLS
