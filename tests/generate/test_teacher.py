import json

import pytest

from trenitmix.generate import teacher as B

SUPPORTED = [
    "frequency_penalty", "include_reasoning", "logit_bias", "max_tokens", "min_p",
    "presence_penalty", "reasoning", "reasoning_effort", "repetition_penalty",
    "response_format", "seed", "stop", "structured_outputs", "temperature", "tool_choice",
    "tools", "top_k", "top_p",
]  # fmt: skip
CARD = {
    "meeting_type": "sprint_planning",
    "company": "ecommerce",
    "tone": "calm",
    "component": "checkout flow",
    "work_type": "flaky tests",
    "roles": ["PM", "QA"],
    "outcome_profile": "discussion_only",
    "seed_id": "neg1",
}
CARD2 = {**CARD, "outcome_profile": "decisions_only", "seed_id": "neg2"}


class FakeClient:
    base_url = "https://fake/api/v1"

    def __init__(self, contents):
        self.contents = contents
        self.posted = []

    def get(self, path, action):
        if path == "/models":
            return {
                "data": [{"id": B.load(B.CONFIG)["catalog_id"], "supported_parameters": SUPPORTED}]
            }
        return {"data": {"endpoints": [{"provider_name": "DeepInfra"}]}}

    def post(self, path, body, action):
        self.posted.append(body)
        return {"id": f"batch_{len(self.posted)}", "status": "validating"}

    def wait(self, batch_id, every):
        reqs = self.posted[int(batch_id.split("_")[1]) - 1]["requests"]
        results = []
        for r in reqs:
            text = self.contents.get(r["custom_id"], "[Ali-PM]: tamam")
            results.append(
                {
                    "id": "x",
                    "custom_id": r["custom_id"],
                    "response": {
                        "status_code": 200,
                        "body": {
                            "id": "gen",
                            "model": "m",
                            "provider": "DeepInfra",
                            "choices": [{"finish_reason": "stop", "message": {"content": text}}],
                            "usage": {"completion_tokens": 3},
                        },
                    },
                    "error": None,
                }
            )
        return {"id": batch_id, "status": "completed", "results": results}


@pytest.fixture
def run(tmp_path, monkeypatch):
    cards = tmp_path / "cards.jsonl"
    cards.write_text("".join(json.dumps(c) + "\n" for c in (CARD, CARD2)), encoding="utf-8")
    fake = FakeClient({"transcript:neg2": "   "})  # neg2's transcript comes back empty
    monkeypatch.setattr(B, "client", lambda cfg: fake)
    out = tmp_path / "probe"
    B.main(
        ["transcript", str(out), "--card", f"{cards}:neg1", "--card", f"{cards}:neg2", "--batch"]
    )
    B.main(["collect", str(out), "transcript", "--every", "0"])
    return out, fake, cards


def test_transcript_stage_keeps_every_piece_of_evidence(run):
    out, fake, _ = run
    meta = json.loads((out / "run.json").read_text("utf-8"))
    assert meta["config_text"] == B.CONFIG.read_text("utf-8")
    assert meta["base_url"] == "https://fake/api/v1"
    assert meta["catalog"]["entry"]["supported_parameters"] == SUPPORTED
    assert "transcript.txt" in meta["prompts_sha256"]
    sub = json.loads((out / "transcript.submitted.json").read_text("utf-8"))
    assert sub["payload"] == fake.posted[0] and sub["answer"]["id"] == "batch_1"
    assert (out / "transcript.batch.json").exists()
    recs = [json.loads(x) for x in (out / "transcript.jsonl").read_text("utf-8").splitlines()]
    assert [r["seed_id"] for r in recs] == ["neg1", "neg2"]
    r = recs[0]
    assert r["params"] == B.load(B.CONFIG)["calls"]["transcript"] and r["mode"] == "batch"
    assert meta["mode"] == "batch" and r["batch_id"] == "batch_1"
    assert "ÇIKTI KISITI" in r["messages"][0]["content"]
    assert r["card"]["outcome_profile"] == "discussion_only" and r["problems"] == []
    assert recs[1]["problems"] == ["empty_content"]


def test_payload_sends_the_central_model_and_provider(run):
    _, fake, _ = run
    cfg = B.load(B.CONFIG)
    p = fake.posted[0]
    # the Batch API takes only these two routing fields
    assert p["model"] == cfg["model"]
    assert p["provider"] == {k: cfg["provider"][k] for k in ("only", "allow_fallbacks")}
    assert list(p)[-1] == "requests"


def test_has_task_stage_skips_problem_transcripts(run):
    out, fake, _ = run
    B.main(["has_task", str(out), "--batch"])
    ids = [r["custom_id"] for r in fake.posted[1]["requests"]]
    assert ids == ["has_task:neg1"]
    body = fake.posted[1]["requests"][0]["body"]
    assert body["messages"][1]["content"] == "[Ali-PM]: tamam"
    assert body["max_tokens"] == B.load(B.CONFIG)["calls"]["has_task"]["max_tokens"]
    B.main(["collect", str(out), "has_task", "--every", "0"])
    recs = [json.loads(x) for x in (out / "has_task.jsonl").read_text("utf-8").splitlines()]
    assert [(r["call"], r["seed_id"]) for r in recs] == [("has_task", "neg1")]


def test_a_batch_that_did_not_complete_writes_no_records(tmp_path, monkeypatch):
    cards = tmp_path / "cards.jsonl"
    cards.write_text(json.dumps(CARD) + "\n", encoding="utf-8")
    fake = FakeClient({})
    fake.wait = lambda batch_id, every: {"id": batch_id, "status": "expired", "results": None}
    monkeypatch.setattr(B, "client", lambda cfg: fake)
    out = tmp_path / "x"
    B.main(["transcript", str(out), "--card", f"{cards}:neg1", "--batch"])
    with pytest.raises(SystemExit, match="expired"):
        B.main(["collect", str(out), "transcript", "--every", "0"])
    assert (out / "transcript.batch.json").exists() and not (out / "transcript.jsonl").exists()


def test_has_task_keeps_the_mode_of_the_transcripts(run, direct):
    for out, flag in ((run[0], []), (direct[0], ["--batch"])):
        with pytest.raises(SystemExit, match="has_task must be too"):
            B.main(["has_task", str(out), *flag])
        assert not (out / "has_task.jsonl").exists()


def test_batch_takes_no_budget(run):
    out, _, _ = run
    with pytest.raises(SystemExit, match="direct mode only"):
        B.main(["has_task", str(out), "--batch", "--budget-usd", "1"])


def test_nothing_is_overwritten(run):
    out, _, cards = run
    with pytest.raises(SystemExit, match="overwrite"):
        B.main(["transcript", str(out), "--card", f"{cards}:neg1", "--batch"])
    with pytest.raises(SystemExit, match="overwrite"):
        B.main(["collect", str(out), "transcript"])


def test_an_unknown_card_fails(tmp_path, monkeypatch, run):
    _, _, cards = run
    with pytest.raises(SystemExit, match="zzz"):
        B.main(["transcript", str(tmp_path / "o2"), "--card", f"{cards}:zzz", "--batch"])


def test_a_catalog_with_an_unaccounted_parameter_stops_before_submitting(tmp_path, monkeypatch):
    from trenitmix.core.llm_config import ConfigError

    cards = tmp_path / "cards.jsonl"
    cards.write_text(json.dumps(CARD) + "\n", encoding="utf-8")
    fake = FakeClient({})
    real_get = fake.get

    def get(path, action):
        out = real_get(path, action)
        if path == "/models":
            out["data"][0]["supported_parameters"] = [*SUPPORTED, "web_search_options"]
        return out

    fake.get = get
    monkeypatch.setattr(B, "client", lambda cfg: fake)
    with pytest.raises(ConfigError, match="web_search_options"):
        B.main(["transcript", str(tmp_path / "o"), "--card", f"{cards}:neg1", "--batch"])
    assert fake.posted == [] and not (tmp_path / "o" / "run.json").exists()


# Markers of the two negative cards' transcript prompts (outcome_line.*.txt).
NEG1 = "KARAR YOK, GÖREV YOK"
NEG2 = "KARAR VAR, GÖREV YOK"


def marker(body):
    text = body["messages"][0]["content"]
    if body.get("max_tokens") != B.load(B.CONFIG)["calls"]["transcript"]["max_tokens"]:
        return None
    return NEG1 if NEG1 in text else NEG2 if NEG2 in text else None


class DirectClient:
    """The chat completions endpoint. contents maps a transcript prompt marker (NEG1, NEG2) to
    the answer text, so the answer does not depend on the order of parallel requests;
    "FAIL" makes that request fail."""

    base_url = "https://fake/api/v1"

    def __init__(self, contents, endpoint_params=SUPPORTED):
        self.contents = contents
        self.endpoint_params = endpoint_params
        self.posted = []

    def get(self, path, action):
        model = B.load(B.CONFIG)["model"]
        if path == "/models":
            # As in the catalog: the entry's id is the alias, the pinned dated id is its
            # canonical_slug. The entry lists more than the pinned provider supports.
            alias = model.rsplit("-", 1)[0]
            entry = {"id": alias, "canonical_slug": model}
            return {"data": [{**entry, "supported_parameters": [*SUPPORTED, "web_search_options"]}]}
        return {
            "data": {
                "endpoints": [
                    {
                        "tag": "other/fp4",
                        "supported_parameters": [*SUPPORTED, "web_search_options"],
                    },
                    {"tag": "deepinfra/fp8", "supported_parameters": self.endpoint_params},
                ]
            }
        }

    def post(self, path, body, action):
        assert path == "/chat/completions"
        self.posted.append((action, body))
        text = self.contents.get(marker(body), "[Ali-PM]: tamam")
        if text == "FAIL":
            raise RuntimeError("HTTP 429")
        return {
            "id": f"gen{len(self.posted)}",
            "model": "m",
            "provider": "DeepInfra",
            "choices": [{"finish_reason": "stop", "message": {"content": text}}],
            "usage": {"completion_tokens": 3, "cost": 0.0001},
        }


@pytest.fixture
def direct(tmp_path, monkeypatch):
    cards = tmp_path / "cards.jsonl"
    cards.write_text("".join(json.dumps(c) + "\n" for c in (CARD, CARD2)), encoding="utf-8")
    fake = DirectClient({NEG2: "   "})  # neg2's transcript comes back empty
    monkeypatch.setattr(B, "client", lambda cfg: fake)
    out = tmp_path / "direct"
    B.main(["transcript", str(out), "--card", f"{cards}:neg1", "--card", f"{cards}:neg2"])
    return out, fake, cards


def recs(path):
    """Records in arrival order would vary with parallel requests: sorted by custom_id."""
    out = [json.loads(x) for x in path.read_text("utf-8").splitlines()]
    return sorted(out, key=lambda r: r["custom_id"])


def test_sends_the_central_values_and_checks_the_providers_endpoint(direct):
    out, fake, _ = direct
    cfg = B.load(B.CONFIG)
    meta = json.loads((out / "run.json").read_text("utf-8"))
    assert meta["mode"] == "direct"
    assert meta["catalog"]["checked_against"]["tag"] == "deepinfra/fp8"
    action, body = fake.posted[0]
    assert action == "direct_transcript"
    assert body["model"] == cfg["model"] and body["provider"] == cfg["provider"]
    assert {k: body[k] for k in cfg["calls"]["transcript"]} == cfg["calls"]["transcript"]
    r = recs(out / "transcript.jsonl")
    assert [x["seed_id"] for x in r] == ["neg1", "neg2"]
    assert r[0]["mode"] == "direct" and r[0]["usage"]["cost"] == 0.0001
    assert r[0]["params"]["model"] == cfg["model"] and r[0]["problems"] == []
    assert r[1]["problems"] == ["empty_content"]


def test_has_task_skips_problem_transcripts(direct):
    out, fake, _ = direct
    B.main(["has_task", str(out)])
    assert [a for a, _ in fake.posted[2:]] == ["direct_has_task"]
    r = recs(out / "has_task.jsonl")
    assert [(x["call"], x["seed_id"]) for x in r] == [("has_task", "neg1")]
    assert r[0]["params"]["max_tokens"] == B.load(B.CONFIG)["calls"]["has_task"]["max_tokens"]


def test_records_a_failed_request_and_goes_on(tmp_path, monkeypatch):
    cards = tmp_path / "cards.jsonl"
    cards.write_text("".join(json.dumps(c) + "\n" for c in (CARD, CARD2)), encoding="utf-8")
    fake = DirectClient({NEG1: "FAIL"})
    monkeypatch.setattr(B, "client", lambda cfg: fake)
    out = tmp_path / "d"
    B.main(["transcript", str(out), "--card", f"{cards}:neg1", "--card", f"{cards}:neg2"])
    r = recs(out / "transcript.jsonl")
    assert r[0]["problems"] == ["error"] and "429" in r[0]["error"]
    assert r[1]["problems"] == [] and len(fake.posted) == 2


def test_stops_when_the_providers_endpoint_has_an_unaccounted_parameter(tmp_path, monkeypatch):
    from trenitmix.core.llm_config import ConfigError

    cards = tmp_path / "cards.jsonl"
    cards.write_text(json.dumps(CARD) + "\n", encoding="utf-8")
    fake = DirectClient({}, endpoint_params=[*SUPPORTED, "parallel_tool_calls"])
    monkeypatch.setattr(B, "client", lambda cfg: fake)
    with pytest.raises(ConfigError, match="parallel_tool_calls"):
        B.main(["transcript", str(tmp_path / "o"), "--card", f"{cards}:neg1"])
    assert fake.posted == [] and not (tmp_path / "o" / "run.json").exists()


def test_never_overwrites(direct):
    out, _, cards = direct
    with pytest.raises(SystemExit, match="overwrite"):
        B.main(["transcript", str(out), "--card", f"{cards}:neg1"])
    B.main(["has_task", str(out)])
    with pytest.raises(SystemExit, match="overwrite"):
        B.main(["has_task", str(out)])


def test_has_task_rechecks_the_recorded_endpoint(direct):
    from trenitmix.core.llm_config import ConfigError

    out, fake, _ = direct
    run = out / "run.json"
    meta = json.loads(run.read_text("utf-8"))
    meta["catalog"]["checked_against"]["supported_parameters"].append("parallel_tool_calls")
    run.write_text(json.dumps(meta), encoding="utf-8")
    with pytest.raises(ConfigError, match="parallel_tool_calls"):
        B.main(["has_task", str(out)])
    assert len(fake.posted) == 2 and not (out / "has_task.jsonl").exists()


def test_writes_a_summary_with_its_environment(direct):
    out, _, _ = direct
    s = json.loads((out / "transcript.summary.json").read_text("utf-8"))
    cfg = B.load(B.CONFIG)
    assert s["base_url"] == "https://fake/api/v1" and s["provider"] == cfg["provider"]
    assert s["concurrency"] == cfg["run"]["concurrency"]
    assert s["requests"] == 2 and s["errors"] == 0
    assert s["completion_tokens"] == 6 and s["cost_usd"] == 0.0002
    assert s["wall_s"] >= 0 and s["completion_tokens_per_s"] is not None


def test_repeat_sends_identical_requests_keyed_by_repeat(tmp_path, monkeypatch):
    cards = tmp_path / "cards.jsonl"
    cards.write_text(json.dumps(CARD) + "\n", encoding="utf-8")
    fake = DirectClient({})
    monkeypatch.setattr(B, "client", lambda cfg: fake)
    out = tmp_path / "rep"
    B.main(["transcript", str(out), "--card", f"{cards}:neg1", "--repeat", "3"])
    r = recs(out / "transcript.jsonl")
    assert [x["custom_id"] for x in r] == [f"transcript:neg1#{k}" for k in range(3)]
    assert [x["repeat"] for x in r] == [0, 1, 2] and {x["seed_id"] for x in r} == {"neg1"}
    assert r[0]["card"]["seed_id"] == "neg1"
    bodies = [b for _, b in fake.posted]
    assert bodies[0] == bodies[1] == bodies[2]
    assert json.loads((out / "run.json").read_text("utf-8"))["repeat"] == 3


def test_uses_the_given_config_and_records_it(tmp_path, monkeypatch):
    cards = tmp_path / "cards.jsonl"
    cards.write_text(json.dumps(CARD) + "\n", encoding="utf-8")
    text = B.CONFIG.read_text("utf-8").replace("temperature = 0.7", "temperature = 0.0")
    alt = tmp_path / "llm_t0.toml"
    alt.write_text(text, encoding="utf-8")
    fake = DirectClient({})
    monkeypatch.setattr(B, "client", lambda cfg: fake)
    out = tmp_path / "t0"
    B.main(["--config", str(alt), "transcript", str(out), "--card", f"{cards}:neg1"])
    assert fake.posted[0][1]["temperature"] == 0.0
    assert json.loads((out / "run.json").read_text("utf-8"))["config_text"] == text


def test_runs_requests_in_parallel(tmp_path, monkeypatch):
    import threading

    cards = tmp_path / "cards.jsonl"
    cards.write_text(json.dumps(CARD) + "\n", encoding="utf-8")
    barrier = threading.Barrier(4, timeout=5)

    class Waiting(DirectClient):
        def post(self, path, body, action):
            barrier.wait()  # passes only when 4 requests are in flight at once
            return super().post(path, body, action)

    fake = Waiting({})
    monkeypatch.setattr(B, "client", lambda cfg: fake)
    B.main(["transcript", str(tmp_path / "p"), "--card", f"{cards}:neg1", "--repeat", "4"])
    assert len(fake.posted) == 4


def test_the_real_client_takes_the_run_values(monkeypatch):
    monkeypatch.setenv("TEACHER_BASE_URL", "https://x/api/v1")
    monkeypatch.setenv("TEACHER_API_KEY", "k")
    cfg = B.load(B.CONFIG)
    c = B.client(cfg)
    run = cfg["run"]
    assert (c.max_retries, c.retry_initial_s, c.retry_max_s, c.timeout_s) == (
        run["max_retries"],
        run["retry_initial_s"],
        run["retry_max_s"],
        run["timeout_s"],
    )


def test_takes_every_card_of_a_file_and_refuses_duplicates(tmp_path, monkeypatch):
    cards = tmp_path / "cards.jsonl"
    cards.write_text("".join(json.dumps(c) + "\n" for c in (CARD, CARD2)), encoding="utf-8")
    fake = DirectClient({})
    monkeypatch.setattr(B, "client", lambda cfg: fake)
    out = tmp_path / "all"
    B.main(["transcript", str(out), "--cards", str(cards)])
    assert [r["seed_id"] for r in recs(out / "transcript.jsonl")] == ["neg1", "neg2"]
    with pytest.raises(SystemExit, match="twice"):
        B.main(
            ["transcript", str(tmp_path / "dup"), "--cards", str(cards)]
            + ["--card", f"{cards}:neg1"]
        )
    with pytest.raises(SystemExit, match="--cards"):
        B.main(["transcript", str(tmp_path / "none")])


def one_worker_config(tmp_path):
    text = B.CONFIG.read_text("utf-8").replace("concurrency = 128", "concurrency = 1")
    assert "concurrency = 1\n" in text
    alt = tmp_path / "llm_c1.toml"
    alt.write_text(text, encoding="utf-8")
    return alt


def test_the_budget_stops_sending_and_is_recorded(tmp_path, monkeypatch):
    cards = tmp_path / "cards.jsonl"
    cards.write_text(json.dumps(CARD) + "\n", encoding="utf-8")
    fake = DirectClient({})  # every answer costs 0.0001 USD
    monkeypatch.setattr(B, "client", lambda cfg: fake)
    out = tmp_path / "b"
    cfg = one_worker_config(tmp_path)
    B.main(
        ["--config", str(cfg), "transcript", str(out), "--card", f"{cards}:neg1"]
        + ["--repeat", "8", "--budget-usd", "0.00015"]
    )
    s = json.loads((out / "transcript.summary.json").read_text("utf-8"))
    n = len(recs(out / "transcript.jsonl"))
    assert s["stopped_by_budget"] is True and s["budget_usd"] == 0.00015
    # one worker: the 3rd request sees 0.0002 >= 0.00015 spent and is not sent
    assert n == 2 and s["sent"] == 2 and s["not_sent"] == 6
    assert len(fake.posted) == n
    # the next stage sees the spend and does not start
    with pytest.raises(SystemExit, match="budget"):
        B.main(["--config", str(cfg), "has_task", str(out), "--budget-usd", "0.00015"])
    assert not (out / "has_task.jsonl").exists()


def test_without_a_budget_nothing_is_cancelled(direct):
    out, _, _ = direct
    s = json.loads((out / "transcript.summary.json").read_text("utf-8"))
    assert s["budget_usd"] is None and s["stopped_by_budget"] is False
    assert s["sent"] == 2 and s["not_sent"] == 0 and s["prior_cost_usd"] == 0


def test_the_budget_starts_from_the_earlier_stages_spend(tmp_path, monkeypatch):
    cards = tmp_path / "cards.jsonl"
    cards.write_text(json.dumps(CARD) + "\n", encoding="utf-8")
    fake = DirectClient({})  # every answer costs 0.0001 USD
    monkeypatch.setattr(B, "client", lambda cfg: fake)
    out = tmp_path / "p"
    cfg = one_worker_config(tmp_path)
    B.main(
        ["--config", str(cfg), "transcript", str(out), "--card", f"{cards}:neg1"]
        + ["--repeat", "2"]
    )  # 0.0002 spent, no budget
    B.main(["--config", str(cfg), "has_task", str(out), "--budget-usd", "0.00025"])
    s = json.loads((out / "has_task.summary.json").read_text("utf-8"))
    # 2 requests; 0.0002 before, sends while < 0.00025: one sent (0.0003), one not
    assert s["prior_cost_usd"] == 0.0002 and s["sent"] == 1 and s["not_sent"] == 1
