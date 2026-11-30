import hashlib
import json

import pytest

from trenitmix.select import checks_v2
from trenitmix.select import release as rl


def corpus_rec(sid, source="main"):
    # the shape of data/corpus/full_v1.jsonl
    return {
        "seed_id": sid,
        "source": source,
        "seed": {"meeting_type": "retro", "roles": ["CTO", "QA"], "seed_id": sid},
        "transcript": "[Ali-CTO]: Başlayalım.",
        "has_task": "EVET",
        "problems": [],
    }


def minutes_rec(sid, minutes):
    # the shape of data/raw/minutes_v2_full_v1/minutes_v2.jsonl (metadata keys left out)
    return {"stage": "minutes_v2", "call": "minutes_v2", "seed_id": sid, "minutes": minutes}


def check_rec(sid, **bad):
    # the shape of data/raw/minutes_v2_full_v1/checks.jsonl (markdown left out)
    checks = {c: [] for c in checks_v2.CHECKS}
    if bad.get("D1"):
        checks = {"D1": bad["D1"], **{c: None for c in checks_v2.CHECKS[1:]}}
    return {"seed_id": sid, "source": "main", "profile": None, "checks": checks}


GOOD = {"summary": [], "participants": [], "decisions": [], "actions": []}
BAD = {"summary": [], "follow_ups": [{"type": "reminder"}]}


def inputs():
    # seed-file order, which is not seed_id order
    corpus = [corpus_rec("b"), corpus_rec("a"), corpus_rec("n", "negatives")]
    # the minutes run is in completion order, not corpus order
    minutes = [minutes_rec("n", None), minutes_rec("b", BAD), minutes_rec("a", GOOD)]
    checks = [
        check_rec("b", D1=["follow_ups/0: type outside the list"]),
        check_rec("a"),
        check_rec("n", D1=["not a JSON object"]),
    ]
    return corpus, minutes, checks


def test_pair_keeps_the_corpus_order_and_adds_minutes_and_schema_ok():
    out = rl.pair(*inputs())
    assert [r["seed_id"] for r in out] == ["b", "a", "n"]
    assert list(out[1]) == [
        "seed_id",
        "source",
        "seed",
        "transcript",
        "has_task",
        "problems",
        "minutes",
        "schema_ok",
    ]
    assert out[1]["minutes"] == GOOD and out[1]["schema_ok"] is True
    assert out[1]["transcript"] == "[Ali-CTO]: Başlayalım."


def test_minutes_failing_d1_stay_as_returned():
    out = {r["seed_id"]: r for r in rl.pair(*inputs())}
    assert out["b"]["minutes"] == BAD and out["b"]["schema_ok"] is False
    assert out["n"]["minutes"] is None and out["n"]["schema_ok"] is False


@pytest.mark.parametrize("part", [0, 1, 2])
def test_a_card_missing_from_any_input_stops(part):
    ins = list(inputs())
    ins[part] = ins[part][:-1]
    with pytest.raises(ValueError, match="different cards"):
        rl.pair(*ins)


@pytest.mark.parametrize("part", [0, 1, 2])
def test_a_card_twice_in_any_input_stops(part):
    ins = list(inputs())
    ins[part] = ins[part] + ins[part][:1]
    with pytest.raises(ValueError, match="more than once"):
        rl.pair(*ins)


def test_an_empty_object_is_json_not_a_missing_answer():
    recs = rl.pair([corpus_rec("a")], [minutes_rec("a", {})], [check_rec("a", D1=["x"])])
    assert rl.summary(recs) == {"records": 1, "schema_ok": 0, "minutes_not_json": 0}


def write(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), "utf-8")


def test_main_writes_the_release_and_its_summary_once(tmp_path, monkeypatch):
    corpus, minutes, checks = inputs()
    write(tmp_path / "data/corpus/x.jsonl", corpus)
    write(tmp_path / "m/minutes_v2.jsonl", minutes)
    write(tmp_path / "m/checks.jsonl", checks)
    monkeypatch.setattr(rl, "ROOT", tmp_path)
    monkeypatch.setattr(rl, "rel", lambda p: str(p.relative_to(tmp_path)))
    rl.main(["--name", "x", "--minutes", str(tmp_path / "m")])
    out = tmp_path / "data/release/x.jsonl"
    rows = [json.loads(line) for line in out.read_text("utf-8").splitlines()]
    assert rows == rl.pair(corpus, minutes, checks)
    s = json.loads((tmp_path / "data/release/x.summary.json").read_text("utf-8"))
    assert (s["records"], s["schema_ok"], s["minutes_not_json"]) == (3, 1, 1)
    assert s["sha256"] == hashlib.sha256(out.read_bytes()).hexdigest()
    assert list(s["inputs"]) == ["data/corpus/x.jsonl", "m/minutes_v2.jsonl", "m/checks.jsonl"]
    with pytest.raises(SystemExit, match="refusing to overwrite"):
        rl.main(["--name", "x", "--minutes", str(tmp_path / "m")])


def test_an_existing_summary_stops_before_the_release_is_written(tmp_path, monkeypatch):
    corpus, minutes, checks = inputs()
    write(tmp_path / "data/corpus/x.jsonl", corpus)
    write(tmp_path / "m/minutes_v2.jsonl", minutes)
    write(tmp_path / "m/checks.jsonl", checks)
    (tmp_path / "data/release").mkdir(parents=True)
    (tmp_path / "data/release/x.summary.json").write_text("{}", "utf-8")
    monkeypatch.setattr(rl, "ROOT", tmp_path)
    with pytest.raises(SystemExit, match="refusing to overwrite"):
        rl.main(["--name", "x", "--minutes", str(tmp_path / "m")])
    assert not (tmp_path / "data/release/x.jsonl").exists()


def test_the_default_minutes_run_is_the_released_one():
    assert rl.MINUTES == "data/raw/minutes_v2_full_v1"
