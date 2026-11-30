import json
import random
import sys

import pytest

from trenitmix.core.files import ROOT

sys.path.insert(0, str(ROOT / "analysis" / "panel"))

import sample as sp


def rec(sid, source):
    # shape of data/raw/minutes_v2_full_v1/minutes_v2.jsonl rows, fields read here
    profile = "discussion_only" if source == "negatives" else None
    return {"seed_id": sid, "source": source, "profile": profile}


RECORDS = [rec(f"m{i:02d}", "main") for i in range(10)[::-1]] + [
    rec("n2", "negatives"),
    rec("n1", "negatives"),
]


def test_every_negative_and_a_sorted_draw_of_main():
    chosen, res = sp.sample(RECORDS, n_main=3, seed=1)
    main = sorted(f"m{i:02d}" for i in range(10))
    drawn = sorted(random.Random(1).sample(main, 3))
    assert res["seed_ids"] == ["n2", "n1", *drawn]  # negatives in file order
    assert [r["seed_id"] for r in chosen] == res["seed_ids"]
    assert list(res) == ["source", "seed", "strata", "seed_ids"]
    assert type(res["strata"]["negatives"]["inclusion_probability"]) is float
    assert res["strata"] == {
        "negatives": {"population": 2, "sampled": 2, "inclusion_probability": 1.0},
        "main": {"population": 10, "sampled": 3, "inclusion_probability": 0.3},
    }
    assert (res["seed"], res["source"]) == (1, sp.MINUTES)


def test_the_draw_does_not_depend_on_file_order():
    a = sp.sample(RECORDS, n_main=3, seed=1)[1]["seed_ids"]
    b = sp.sample(RECORDS[::-1], n_main=3, seed=1)[1]["seed_ids"]
    assert a[2:] == b[2:]


def test_main_writes_the_records_once_and_the_draw(tmp_path, monkeypatch):
    # a full record passes through as it is, Turkish text unescaped
    recs = [{**r, "turns": [{"turn": 1, "text": "Başlayalım."}]} for r in RECORDS]
    path = tmp_path / sp.MINUTES
    path.parent.mkdir(parents=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in recs), encoding="utf-8")
    (tmp_path / "results/panel").mkdir(parents=True)
    monkeypatch.setattr(sp, "ROOT", tmp_path)
    monkeypatch.setattr(sp, "N_MAIN", 3)
    chosen, res = sp.sample(recs, 3, sp.SEED)
    sp.main()
    out = (tmp_path / sp.OUT).read_text(encoding="utf-8")
    assert out == "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in chosen)
    assert "Başlayalım." in out
    text = (tmp_path / "results/panel/sample_full_v1.json").read_text(encoding="utf-8")
    assert text == json.dumps(res, indent=1) + "\n"
    with pytest.raises(SystemExit):  # the records are never overwritten
        sp.main()


def test_constants_are_those_of_the_released_draw():
    released = json.loads((ROOT / "results/panel/sample_full_v1.json").read_text(encoding="utf-8"))
    assert (released["source"], released["seed"]) == (sp.MINUTES, sp.SEED)
    assert released["strata"]["main"]["sampled"] == sp.N_MAIN
    assert sp.OUT == "data/raw/minutes_v2_full_v1/panel_sample.jsonl"
