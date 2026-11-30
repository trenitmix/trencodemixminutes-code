import copy
import json
import sys

import pytest

from trenitmix.core.files import ROOT

sys.path.insert(0, str(ROOT / "analysis" / "baseline"))
sys.path.insert(0, str(ROOT / "analysis" / "corpus"))

import d1_reasons
import table as bt

# shape of data/baseline/full_*/minutes_v2.jsonl rows (trenitmix.generate.minutes_v2)
TURNS = [
    {
        "turn": 1,
        "name": "Deniz",
        "role": "Backend Dev",
        "text": "Başlayalım, release konuşalım.",
        "tag": "strict",
    },
    {
        "turn": 2,
        "name": "Elif",
        "role": "QA",
        "text": "Elif test planını yazsın dedik.",
        "tag": "strict",
    },
    {"turn": 3, "name": "Elif", "role": "QA", "text": "Tamam, yarın yazarım.", "tag": "strict"},
]
MINUTES = {
    "summary": [
        {"text": "Release konuşuldu.", "evidence": [{"turn": 1, "quote": "release konuşalım"}]},
        {"text": "Test planı verildi.", "evidence": [{"turn": 2, "quote": "test planını"}]},
    ],
    "participants": [{"name": "Deniz", "role": "Backend Dev"}, {"name": "Elif", "role": "QA"}],
    "decisions": [],
    "actions": [
        {
            "owner": "Elif",
            "task": "Test planını yazmak",
            "type": "assignment",
            "time": "yarın",
            "evidence": [
                {"turn": 2, "quote": "Elif test planını yazsın"},
                {"turn": 3, "quote": "yarın yazarım"},
            ],
        }
    ],
    "follow_ups": [],
    "open_questions": [],
    "risks": [{"text": "Release gecikebilir", "evidence": [{"turn": 1, "quote": "release"}]}],
}


def row(sid, minutes=MINUTES, profile=None, content="{...}"):
    return {
        "seed_id": sid,
        "source": "main",
        "profile": profile,
        "turns": TURNS,
        "content": content,
        "minutes": copy.deepcopy(minutes),
    }


def test_rouge_l_is_lcs_f1_on_folded_tokens():
    assert bt.rouge_l("a b c d", "a b c d") == 1.0
    assert bt.rouge_l("x y", "a b") == 0.0
    # LCS("a b c d", "a c d e") = 3; P = 3/4, R = 3/4
    assert bt.rouge_l("a b c d", "a c d e") == 0.75
    # LCS 2 of 2 candidate tokens, 4 reference tokens: P 1, R 0.5, F 2/3
    assert abs(bt.rouge_l("a c", "a b c d") - 2 / 3) < 1e-12
    assert bt.rouge_l("İSTANBUL", "istanbul") == 1.0


def test_rouge_l_matches_the_reference_package_on_plain_tokens():
    # referee: rouge-score 0.1.2 (Google), rouge_scorer.RougeScorer(["rougeL"]) on the same
    # lower-case ASCII strings gave these F-measures (run once, not a project dependency)
    cases = {
        ("the cat sat on the mat", "the cat lay on a mat"): 0.6666666666666666,
        ("deploy the fix tomorrow", "tomorrow we deploy the fix"): 0.6666666666666666,
        ("a b c", "c b a"): 0.3333333333333333,
    }
    for (c, r), f in cases.items():
        assert abs(bt.rouge_l(c, r) - f) < 1e-9


def test_item_text_uses_task_for_actions_and_text_elsewhere():
    assert bt.item_text(MINUTES) == (
        "Release konuşuldu. Test planı verildi. Test planını yazmak Release gecikebilir"
    )


def test_latest_keeps_a_retry_answer_over_an_earlier_error():
    err = {**row("a"), "minutes": None}
    assert bt.latest([err, row("a")])["a"]["minutes"] is not None
    assert bt.latest([row("a"), err])["a"]["minutes"] is not None


def test_answers_take_the_retry_run_over_an_error(tmp_path):
    run, retry = tmp_path / "full_m", tmp_path / "full_m_retry"
    run.mkdir()
    err = {**row("a"), "minutes": None}
    (run / "minutes_v2.jsonl").write_text(json.dumps(err) + "\n" + json.dumps(row("b")) + "\n")
    assert bt.answers(run / "minutes_v2.jsonl")["a"]["minutes"] is None
    retry.mkdir()
    (retry / "minutes_v2.jsonl").write_text(json.dumps(row("a")) + "\n")
    got = bt.answers(run / "minutes_v2.jsonl")
    assert got["a"]["minutes"] is not None and set(got) == {"a", "b"}


def test_majority_needs_two_of_three():
    s, u = {"support": "supported"}, {"support": "unsupported"}
    assert bt.majority([s, s, u], "supported")
    assert not bt.majority([s, u, None], "supported")
    assert bt.majority([u, None, u], "unsupported")


def test_system_row_counts_schema_checks_negatives_and_missing_answers():
    bad = {**MINUTES, "risks": [{"text": "r", "evidence": [{"turn": 9, "quote": "release"}]}]}
    neg = {**MINUTES}
    rows = {
        "a": row("a"),
        "b": row("b", minutes=bad),
        "c": row("c", minutes=neg, profile="decisions_only"),
        "d": {**row("d"), "minutes": None, "content": ""},
        # a negative that may have actions: D8 holds, but it is not one of the action-free ones
        "f": row("f", minutes=neg, profile="decisions_and_actions"),
    }
    r = bt.system_row(rows, ["a", "b", "c", "d", "e", "f"], None)
    assert r["records"] == 6
    assert r["D1"] == 4 / 6  # a, b, c, f follow the schema; d unparsed, e never answered
    assert r["D2"] == 3 / 4  # b cites turn 9
    assert [c for c in bt.CHECKS if c in r] == list(bt.CHECKS)
    assert r["D8_n"] == [0, 1] and r["D8"] == 0.0  # decisions_only with an action
    assert r["per_section"] == {"actions": 1.0, "open_questions": 0.0}
    assert "rouge_l" not in r


def test_system_row_compares_with_the_teacher_on_records_both_pass():
    teacher = bt.system_row({"a": row("a")}, ["a", "b"], None)["_ok"]
    r = bt.system_row({"a": row("a"), "b": row("b")}, ["a", "b"], teacher)
    assert r["rouge_l"] == {"records": 1, "mean": 1.0}


def judges(tmp_path, votes):
    """Three judge directories; votes[j] maps seed_id -> parsed verify answer."""
    dirs = []
    for j, v in enumerate(votes):
        d = tmp_path / f"j{j}"
        d.mkdir()
        lines = [{"call": "verify", "seed_id": s, "parsed": p} for s, p in v.items()]
        lines += [{"call": "blind", "seed_id": s, "parsed": None} for s in v]  # not a vote
        (d / "panel.jsonl").write_text("".join(json.dumps(x) + "\n" for x in lines))
        dirs.append(d)
    return bt.verify_answers(dirs)


def test_panel_shares_count_content_items_only(tmp_path):
    ok = {"a": {**row("a"), "checks": {"D1": []}}, "b": {**row("b"), "checks": {"D1": []}}}
    votes = {"actions/0": {"support": "supported"}, "risks/0": {"support": "unsupported"}}
    votes["summary/0"] = {"support": "unsupported"}  # the summary is not a content item
    ans = judges(tmp_path, [{"a": votes}, {"a": votes}, {"a": {}}])
    # b is outside the judges' sample: left out, not counted as unjudged items
    assert bt.judged(ok, ans) == {"a"}
    counts = bt.panel_counts(ok, ans, {"a"})
    assert counts == {"a": (2, 1, 1)}
    p = bt.panel_shares(ok, counts)
    assert {k: v for k, v in p.items() if k != "supported_ci"} == {
        "records": 1,
        "negatives": 0,
        "items": 2,
        "supported": 0.5,
        "unsupported": 0.5,
    }
    assert p["supported_ci"] == bt.boot_ci(counts)


def test_wilson_matches_the_reference_package():
    # referee: statsmodels 0.14.4 proportion_confint(method="wilson"), run once, not a dependency
    ref = {
        (35, 63): [0.4332, 0.6715],
        (60, 65): [0.8322, 0.9667],
        (0, 10): [0.0, 0.2775],
        (10, 10): [0.7225, 1.0],
    }
    for (k, n), ci in ref.items():
        assert bt.wilson(k, n) == ci
    assert bt.wilson(0, 0) is None


def test_quote_level_counts_quotes_misses_and_case_only_misses():
    m = copy.deepcopy(MINUTES)
    m["risks"][0]["evidence"] = [
        {"turn": 1, "quote": "Release konuşalım."},  # case and edge punctuation only
        {"turn": 1, "quote": "başlayalım,  release"},  # case only, and a doubled space (D3 ignores)
        {"turn": 1, "quote": "release  konuşalım"},  # whitespace only: in the turn for D3
        {"turn": 3, "quote": "TAMAM."},  # case and a full stop the turn has a comma for
        {"turn": 2, "quote": "test planı yazılsın"},  # not in the turn
        {"turn": 9, "quote": "x"},  # no such turn: D2's business, not counted
    ]
    q = bt.quote_level({"a": row("a", minutes=m)})
    # 2 summary + 2 action + 5 risk quotations in existing turns
    assert q == {"quotes": 9, "not_in_turn": 4, "rate": 4 / 9, "case_or_edge_only": 3}


def test_a_record_fails_d1_or_misses_a_judge_and_is_not_judged(tmp_path):
    votes = {"actions/0": {"support": "supported"}, "risks/0": {"support": "supported"}}
    ok = {
        "a": {**row("a"), "checks": {"D1": []}},
        "b": {**row("b"), "source": "negatives", "checks": {"D1": []}},
        "c": {**row("c"), "checks": {"D1": ["not a JSON object"]}},
    }
    ans = judges(tmp_path, [{"a": votes, "b": votes, "c": votes}] * 2 + [{"b": votes, "c": votes}])
    assert bt.judged(ok, ans) == {"b"}
    p = bt.panel_shares(ok, bt.panel_counts(ok, ans, {"b"}))
    assert (p["records"], p["negatives"], p["items"]) == (1, 1, 2)


def test_system_row_reports_the_negatives_count_and_interval():
    rows = {"c": row("c", profile="decisions_only"), "d": row("d", profile="discussion_only")}
    rows["x"] = {**row("x"), "minutes": None, "content": "not json"}  # fails D1: not counted
    r = bt.system_row(rows, ["c", "d", "x"], None)
    assert r["D8_n"] == [0, 2] and r["D8_ci"] == bt.wilson(0, 2)
    assert r["items_per_record"] == 4.0  # 2 summary + 1 action + 1 risk (evidenced items)


def test_d1_reasons_are_those_of_the_corpus_script():
    # topics do not import each other: the copy must agree with analysis/corpus/d1_reasons.py
    assert bt.REASONS == d1_reasons.REASONS
    for msg in ("not a JSON object", "follow_ups/0: type must be one of x", "zzz"):
        assert bt.d1_reason(msg) == d1_reasons.d1_reason(msg)


def test_d1_failures_are_classed_by_their_first_schema_problem():
    assert bt.d1_reason("not a JSON object") == "not JSON"
    msg = "follow_ups/0: type must be one of hedged, unowned, meeting_chore, deferral, scheduling"
    assert bt.d1_reason(msg) == "follow-up type outside the list"
    assert bt.d1_reason("summary/2: evidence must be a list of 1-3 items") == (
        "summary evidence not 1-3 items"
    )
    assert bt.d1_reason("actions/0: owner must be non-empty text") == "empty action owner"
    assert bt.d1_reason("actions/4: type must be one of assignment, self_commitment") == (
        "action type outside the list"
    )
    assert bt.d1_reason("summary: must have 2-4 sentences") == "summary not 2-4 sentences"
    assert bt.d1_reason("follow_ups/1: keys must be evidence, person, text, type") == "other"


def test_system_row_counts_d1_and_its_failure_reasons():
    bad = copy.deepcopy(MINUTES)
    bad["summary"][0]["evidence"] = []
    rows = {
        "a": row("a"),
        "b": row("b", minutes=bad),
        "c": {**row("c"), "minutes": None, "content": "not json"},
    }
    r = bt.system_row(rows, ["a", "b", "c", "d"], None)
    assert r["D1_n"] == [1, 4]
    # d was never answered: no reason of its own, counted as "no answer"
    assert r["D1_reasons"] == {
        "summary evidence not 1-3 items": 1,
        "not JSON": 1,
        "no answer": 1,
    }


def test_panel_counts_per_record_and_a_record_bootstrap_interval(tmp_path):
    # referee (run once, not a dependency): scipy 1.14.1 stats.bootstrap, paired, percentile,
    # 20000 resamples on the real 144 paired records gave [0.962, 0.982] / [0.970, 0.989] /
    # [0.891, 0.929]; boot_ci gives [0.962, 0.982] / [0.970, 0.989] / [0.892, 0.929]
    ok = {s: {**row(s), "checks": {"D1": []}} for s in ("a", "b")}
    sup = {"actions/0": {"support": "supported"}, "risks/0": {"support": "supported"}}
    mix = {"actions/0": {"support": "supported"}, "risks/0": {"support": "unsupported"}}
    ans = judges(tmp_path, [{"a": sup, "b": mix}] * 3)
    c = bt.panel_counts(ok, ans, {"a", "b"})
    assert c == {"a": (2, 2, 0), "b": (2, 1, 1)}
    assert bt.panel_counts(ok, ans, {"b"}) == {"b": (2, 1, 1)}
    lo, hi = bt.boot_ci(c, b=400, seed=5)
    assert lo == 0.5 and hi == 1.0  # replicates: {a,a}=1, {b,b}=.5, mixed=.75
    assert bt.boot_ci(c, b=400, seed=5) == (lo, hi)  # fixed by its seed
    assert bt.boot_ci({"a": (2, 2, 0), "x": (4, 4, 0)}, b=50, seed=1) == (1.0, 1.0)
    # percentile ends, not the replicate range: 20 records with share 0 or 1 (sd about 0.11)
    many = {f"r{i}": (1, i % 2, 0) for i in range(20)}
    lo, hi = bt.boot_ci(many, b=2000, seed=3)
    assert 0.25 <= lo < 0.5 < hi <= 0.75


def test_run_settings_come_from_the_configs_and_must_agree(tmp_path):
    base, panel = tmp_path / "baseline", tmp_path / "panel"
    base.mkdir()
    panel.mkdir()
    call = "[calls.minutes_v2]\ntemperature = {t}\nmax_tokens = {m}\n{r}\n"
    (base / "gemma-4-31b.toml").write_text(call.format(t=0.3, m=8192, r=""))
    gpt = call.format(t=0.3, m=16384, r='reasoning = { enabled = true, effort = "high" }')
    (base / "gpt-oss-120b.toml").write_text(gpt)
    for j in bt.JUDGES:
        (panel / f"{j}.toml").write_text("[calls.verify]\ntemperature = 0.0\n")
    s = bt.run_settings(base, panel)
    assert s == {
        "temperature": 0.3,
        "gptoss_max_tokens": 16384,
        "gptoss_effort": "high",
        "panel_temperature": 0.0,
    }
    (base / "gemma-4-31b.toml").write_text(call.format(t=0.7, m=8192, r=""))
    with pytest.raises(SystemExit):
        bt.run_settings(base, panel)
    (base / "gemma-4-31b.toml").write_text(call.format(t=0.3, m=8192, r=""))
    (panel / "glm-5.3.toml").write_text("[calls.verify]\ntemperature = 0.2\n")
    with pytest.raises(SystemExit):
        bt.run_settings(base, panel)


def test_run_facts_count_retries_unparsed_answers_and_cuts(tmp_path):
    run, retry = tmp_path / "full_m", tmp_path / "full_m_retry"
    run.mkdir()
    retry.mkdir()
    ok = {
        **row("a"),
        "finish_reason": "stop",
        "usage": {"completion_tokens": 10},
        "params": {"max_tokens": 100},
    }
    err = {**row("b"), "minutes": None, "content": None, "finish_reason": None}
    cut = {
        **row("c"),
        "minutes": None,
        "content": "",
        "finish_reason": "stop",
        "usage": {"completion_tokens": 100},
        "params": {"max_tokens": 100},
    }
    junk = {**ok, "seed_id": "d", "minutes": None, "content": "{not json"}
    long = {**ok, "seed_id": "e", "finish_reason": "length"}
    lines = [ok, err, cut, junk, long]
    (run / "minutes_v2.jsonl").write_text("\n".join(json.dumps(x) for x in lines) + "\n")
    fixed = {**ok, "seed_id": "b"}
    (retry / "minutes_v2.jsonl").write_text(json.dumps(fixed) + "\n")
    f = bt.run_facts(run / "minutes_v2.jsonl", ["a", "b", "c", "d", "e"])
    assert f == {"retried": 1, "not_json": 1, "truncated": 2}


def test_main_writes_the_table_over_the_test_split(tmp_path, monkeypatch):
    def jsonl(path, rows):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), "utf-8")

    split = tmp_path / bt.SPLITS
    split.parent.mkdir(parents=True)
    assignment = {"a": "test", "c": "test", "e": "test", "b": "train", "d": "dev"}
    split.write_text(json.dumps({"assignment": assignment}))
    for k, p in bt.SYSTEMS.items():
        rs = [row("a"), row("b"), row("c", profile="decisions_only"), row("d")]
        if k == "Gemma":  # c fails D1 for Gemma: the paired panel rows leave c out for all
            rs[2] = {**rs[2], "minutes": None, "content": "not json"}
        if k == "Gptoss":  # a cut answer, counted in the run facts
            rs.append({**row("e"), "minutes": None, "content": "", "finish_reason": "length"})
        jsonl(tmp_path / p, rs)
        votes = {"actions/0": {"support": "supported"}, "risks/0": {"support": "unsupported"}}
        for j in bt.JUDGES:
            d = tmp_path / bt.PANEL[k].format(judge=j)
            jsonl(
                d / "panel.jsonl",
                [{"call": "verify", "seed_id": s, "parsed": votes} for s in "abc"],
            )
    gemma = tmp_path / bt.SYSTEMS["Gemma"]  # one re-sent error
    jsonl(gemma.parent.with_name(gemma.parent.name + "_retry") / gemma.name, [row("b")])
    call = '[calls.minutes_v2]\ntemperature = 0.3\nmax_tokens = 16384\nreasoning = {{ effort = "{e}" }}\n'
    for c in bt.CONFIGS.values():
        (tmp_path / "configs/baseline").mkdir(parents=True, exist_ok=True)
        (tmp_path / f"configs/baseline/{c}.toml").write_text(call.format(e="medium"))
    for j in bt.JUDGES:
        (tmp_path / "configs/panel").mkdir(parents=True, exist_ok=True)
        (tmp_path / f"configs/panel/{j}.toml").write_text("[calls.verify]\ntemperature = 0.0\n")
    (tmp_path / "results/baseline").mkdir(parents=True)
    monkeypatch.setattr(bt, "ROOT", tmp_path)
    bt.main()
    text = (tmp_path / "results/baseline/table.json").read_text(encoding="utf-8")
    res = json.loads(text)
    assert text == json.dumps(res, indent=2) + "\n"
    assert list(res) == ["Teacher", "Gemma", "Gptoss", "_run"]
    assert res["Teacher"]["records"] == 3  # a, c and e: b is in train, d in dev
    assert res["Teacher"]["D8_n"] == [0, 1]  # c: decisions_only with an action
    assert "rouge_l" not in res["Teacher"]
    assert res["Gemma"]["rouge_l"] == {"records": 1, "mean": 1.0}  # a: c fails D1 for Gemma
    assert all(res[k]["panel"]["records"] == 1 for k in bt.SYSTEMS)  # a only
    assert res["Gptoss"]["panel"]["supported"] == 0.5
    assert res["_run"] == {
        "temperature": 0.3,
        "gptoss_max_tokens": 16384,
        "gptoss_effort": "medium",
        "panel_temperature": 0.0,
        "gemma_retried": 1,
        "gptoss_not_json": 0,
        "truncated": 1,
    }


def test_inputs_are_the_released_runs():
    assert bt.SPLITS == "results/corpus/splits_full_v1.json"
    assert bt.SYSTEMS["Teacher"] == "data/raw/minutes_v2_full_v1/minutes_v2.jsonl"
    assert set(bt.CONFIGS.values()) == {p.stem for p in (ROOT / "configs/baseline").glob("*.toml")}
    assert all((ROOT / "configs/panel" / f"{j}.toml").exists() for j in bt.JUDGES)
    assert (bt.BOOT_B, bt.BOOT_SEED) == (2000, 20261019)
