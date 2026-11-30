import json

import pytest

from trenitmix.generate import assemble as asm


def card(sid, profile=None):
    c = {"meeting_type": "retro", "roles": ["CTO", "QA"], "seed_id": sid}
    if profile:
        c["outcome_profile"] = profile
    return c


def tr(sid, text, source, profile=None, problems=()):
    # the shape of data/raw/full_v1/transcript.jsonl (metadata keys left out)
    c = {**card(sid, profile), "_source": source}
    return {
        "stage": "transcript",
        "call": "transcript",
        "seed_id": sid,
        "card": c,
        "content": text,
        "problems": list(problems),
    }


def lab(sid, text, call="has_task"):
    return {"stage": "has_task", "call": call, "seed_id": sid, "content": text, "problems": []}


MAIN = [card("a"), card("b")]
NEG = [card("n", "decisions_only")]


def run_records():
    # completion order, not seed order
    trs = [
        tr("n", "[Ali-CTO]: n", "data/seeds/seeds_negatives.jsonl", "decisions_only"),
        tr("b", "", "data/seeds/seeds.jsonl", problems=["empty_content"]),
        tr("a", "[Ali-CTO]: a", "data/seeds/seeds.jsonl"),
    ]
    labs = [lab("a", "EVET"), lab("n", "HAYIR"), lab("a", "other calls are ignored", "judge")]
    return trs, labs


def test_seed_order_fields_and_source():
    trs, labs = run_records()
    out = asm.assemble([MAIN, NEG], trs, labs)
    assert [r["seed_id"] for r in out] == ["a", "b", "n"]
    assert [r["source"] for r in out] == ["main", "main", "negatives"]
    a, b, n = out
    assert set(a) == {"seed_id", "source", "seed", "transcript", "has_task", "problems"}
    assert a["seed"] == card("a") and "_source" not in n["seed"]
    assert n["seed"]["outcome_profile"] == "decisions_only"
    assert a["transcript"] == "[Ali-CTO]: a"
    assert a["has_task"] == "EVET" and n["has_task"] == "HAYIR"
    # nothing filtered or corrected: the empty transcript stays, a missing label is None
    assert b["transcript"] == "" and b["problems"] == ["empty_content"] and b["has_task"] is None
    assert asm.summary(out) == {
        "records": 3,
        "empty_transcript": 1,
        "with_problems": 1,
        "without_has_task": 1,
    }


def test_run_must_match_the_seeds():
    trs, labs = run_records()
    with pytest.raises(ValueError, match="without transcript"):
        asm.assemble([MAIN, NEG, [card("z")]], trs, labs)
    with pytest.raises(ValueError, match="extra"):
        asm.assemble([MAIN], trs, labs)
    with pytest.raises(ValueError, match="more than once"):
        asm.assemble([MAIN, NEG], [*trs, trs[0]], labs)
    with pytest.raises(ValueError, match="more than once"):
        asm.assemble([MAIN, NEG], trs, [*labs, labs[0]])
    with pytest.raises(ValueError, match="more than once"):
        asm.assemble([MAIN, MAIN + NEG], trs, labs)
    changed = [dict(t) for t in trs]
    changed[2] = {**changed[2], "card": {**changed[2]["card"], "roles": ["CTO"]}}
    with pytest.raises(ValueError, match="differs"):
        asm.assemble([MAIN, NEG], changed, labs)


def test_main_writes_the_corpus_and_its_summary_once(tmp_path, monkeypatch):
    trs, labs = run_records()
    run, seeds = tmp_path / "run", tmp_path / "seeds"
    for d, files in ((run, {"transcript": trs, "has_task": labs}), (seeds, {"m": MAIN, "n": NEG})):
        d.mkdir()
        for name, rows in files.items():
            text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
            (d / f"{name}.jsonl").write_text(text, "utf-8")
    monkeypatch.setattr(asm, "ROOT", tmp_path)
    argv = [str(run), "--name", "c", "--seeds", str(seeds / "m.jsonl"), str(seeds / "n.jsonl")]
    asm.main(argv)
    corpus = tmp_path / "data" / "corpus"
    rows = [json.loads(x) for x in (corpus / "c.jsonl").read_text("utf-8").splitlines()]
    assert [r["seed_id"] for r in rows] == ["a", "b", "n"]
    assert (corpus / "c_main.jsonl").exists() and (corpus / "c_negatives.jsonl").exists()
    s = json.loads((corpus / "c.summary.json").read_text("utf-8"))
    assert s["files"][str(corpus / "c.jsonl")]["records"] == 3
    with pytest.raises(SystemExit, match="overwrite"):
        asm.main(argv)
    # any existing output stops the command before a file is written: no half corpus
    (corpus / "d.summary.json").write_text("{}", "utf-8")
    with pytest.raises(SystemExit, match="overwrite"):
        asm.main([*argv[:2], "d", *argv[3:]])
    assert not (corpus / "d.jsonl").exists()
