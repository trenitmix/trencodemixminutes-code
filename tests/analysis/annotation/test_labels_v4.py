import copy
import json
import sys
from pathlib import Path

import pytest

from trenitmix.core.files import ROOT

sys.path.insert(0, str(ROOT / "analysis" / "annotation"))

import estimates as est
import estimates_v4 as e4
import labels_v4 as lv

# A body as page v4 saves it: one finished record with every kind of answer, on the golden record
# (golden/record.json) of the page.
GOLDEN = json.loads((Path(__file__).parent / "golden" / "page_v4_body.json").read_text("utf-8"))
RECORD = json.loads((Path(__file__).parent / "golden" / "record.json").read_text("utf-8"))


def body(key, who="Ayşe"):
    b = copy.deepcopy(GOLDEN)
    b["key"], b["pos"] = key, int(lv.base_key(key)) if lv.base_key(key).isdigit() else 0
    b["labels"]["annotator"] = who
    return b


def from_db(bodies, annotator="a"):
    """A labels_raw_v1 file: one annotator's finished v4 page bodies by key (the shape the private
    export steps write; a v4 body passes through them unchanged)."""
    return {
        "annotator": annotator,
        "source": "artifact db",
        "packets": {b["key"]: b for b in bodies},
    }


def as_minutes_ids(b, section, at, plant_id):
    """The planted item handed over as the private steps do: the page numbered `section` in shown
    order with the plant at `at`; the plant gets its own id and a flag, the items after it their
    minutes ids."""
    items = b["labels"]["items"]
    shown = sorted((i for i in items if i.startswith(section + "/")), key=lambda i: int(i[-1]))
    moved = {}
    for k, iid in enumerate(shown):
        v = items.pop(iid)
        moved[plant_id if k == at else f"{section}/{k - (k > at)}"] = (
            {**v, "planted": True} if k == at else v
        )
    items.update(moved)
    return b


def test_page_answers_map_to_the_estimators_codes(tmp_path):
    first, second = lv.convert([from_db([body("7")])], {})
    assert second == {}
    r = first["7"]
    assert (r["key"], r["pos"], r["protocol"], r["annotator"], r["status"]) == (
        "7",
        7,
        "v4",
        "a",
        "done",
    )
    assert r["transcript_sha256"] == GOLDEN["transcript_sha256"]
    sup = {i: v["support"] for i, v in r["items"].items()}
    assert [sup[f"summary/{n}"] for n in range(4)] == ["D", "K", "Y", "C"]
    assert sup["decisions/2"] == "C"
    a0 = r["items"]["actions/0"]
    assert a0 == {
        "section": "actions",
        "support": "D",
        "loc": "cited",
        "section_ok": True,
        "section_alt": None,
        "type_ok": False,
        "type_correct": "not_task",  # the page's not_a_commitment
        "owner": "wrong",
        "time": "ok",
        "err": None,
    }
    assert (
        r["items"]["actions/1"]["time"] == "none" and r["items"]["summary/1"]["err"] == "fabricated"
    )
    assert r["items"]["decisions/1"]["section_alt"] == "follow_ups"
    assert r["blind"] == GOLDEN["labels"]["blind"]
    assert r["missing"] == {
        "any": True,
        "spots": [{"turn": 5, "cat": "task"}, {"turn": 9, "cat": "decision"}],
    }
    assert r["naturalness"] == {"conversation": 4, "terms": 3, "accept": 4}
    assert r["planted"] is None


def test_the_second_copy_goes_to_its_own_set_under_the_first_copys_key(tmp_path):
    a = from_db([body("7"), body("8")], "a")
    b = from_db([body("7b", "Ali")], "b")
    first, second = lv.convert([a, b], {})
    assert sorted(first) == ["7", "8"] and sorted(second) == ["7"]
    assert second["7"]["key"] == "7" and second["7"]["annotator"] == "b"
    assert second["7"]["pos"] == 7


def test_two_first_copies_of_one_packet_are_refused(tmp_path):
    a = from_db([body("7")], "a")
    b = from_db([body("7")], "b")
    with pytest.raises(SystemExit, match="7"):
        lv.convert([a, b], {})


def test_language_pilot_and_training_packets_are_not_minutes_labels(tmp_path):
    bodies = [body(k) for k in ("d3", "d3r2", "p24c83826", "t0001")] + [body("9")]
    first, second = lv.convert([from_db(bodies)], {})
    assert list(first) == ["9"] and second == {}


def test_an_unknown_support_answer_is_refused(tmp_path):
    b = body("7")
    b["labels"]["items"]["risks/0"]["support"] = "maybe"
    with pytest.raises(SystemExit, match="maybe"):
        lv.convert([from_db([b])], {})


def test_a_body_of_another_protocol_is_refused():
    b = body("7")
    b["labels"]["protocol"] = "v3"
    with pytest.raises(SystemExit, match="v3"):
        lv.convert([{"annotator": "a", "packets": {"7": b}}], {})


def test_the_planted_item_leaves_the_items_and_becomes_the_records_plant(tmp_path):
    # planted_v2 shape: the plant shown at position 1 of risks; the page numbered the risks in
    # shown order; the private steps give the minutes ids back and flag the plant
    pl = {
        "key": "7",
        "kind": "content",
        "id": "risks/2",
        "section": "risks",
        "of": "risks/0",
        "field": "text",
        "from": "a",
        "to": "b",
        "item": {"text": "b", "evidence": [{"turn": 3, "quote": "x"}]},
        "at": 1,
    }
    b = body("7")
    b["labels"]["items"]["risks/1"]["support"] = "partial"  # the plant, as shown
    b["labels"]["items"]["risks/1"]["err"] = "fabricated"
    first, _ = lv.convert([from_db([as_minutes_ids(b, "risks", 1, "risks/2")])], {"7": pl})
    r = first["7"]
    assert [i for i in r["items"] if i.startswith("risks")] == ["risks/0", "risks/1"]
    assert r["planted"]["id"] == "risks/2" and r["planted"]["kind"] == "content"
    assert (
        r["planted"]["answer"]["support"] == "K" and r["planted"]["answer"]["err"] == "fabricated"
    )
    # the real items keep the packet's ids once the estimator drops the same plant
    shown = [{**it} for it in RECORD["items"]]
    kept = est.drop_planted(shown, "risks", 1)
    assert sorted(r["items"]) == sorted(it["id"] for it in kept)


def test_a_flagged_plant_without_a_planted_entry_is_refused(tmp_path):
    b = body("7")
    conv = from_db([b])
    conv["packets"]["7"]["labels"]["items"]["risks/2"]["planted"] = True
    with pytest.raises(SystemExit, match="plant"):
        lv.convert([conv], {})
    other = {"key": "7", "id": "risks/0", "kind": "content", "section": "risks"}
    with pytest.raises(SystemExit, match="plant"):  # the entry names another item
        lv.convert([conv], {"7": other})


def test_page_bodies_run_through_the_estimator(tmp_path):
    """End to end: page bodies -> labels_v4 -> estimates_v4."""
    man = {
        "total": 1,
        "strata": {"panel/d1pass/pm0": {"N": 10, "target": 1}},
        "queue": [{"pos": 1, "seed_id": GOLDEN["seed_id"], "stratum": "panel/d1pass/pm0"}],
    }
    (tmp_path / "results/annotation").mkdir(parents=True)
    (tmp_path / "results/panel").mkdir(parents=True)
    (tmp_path / est.MANIFEST).write_text(json.dumps(man))
    ps = {
        "strata": {
            "main": {"inclusion_probability": 0.5},
            "negatives": {"inclusion_probability": 1.0},
        }
    }
    (tmp_path / est.PANEL_SAMPLE).write_text(json.dumps(ps))
    page = tmp_path / est.PAGE
    (page / "packets").mkdir(parents=True)
    pkt = {
        "key": "1",
        "pos": 1,
        "seed_id": GOLDEN["seed_id"],
        "transcript_sha256": GOLDEN["transcript_sha256"],
        "turns": RECORD["turns"],
        "items": RECORD["items"],
    }
    (page / "packets/000.json").write_text(json.dumps([pkt]))
    (page / "pilot.json").write_text("[]")
    (tmp_path / e4.PLANTED).write_text(json.dumps({"items": []}))
    first, second = lv.convert([from_db([body("1")], "a"), from_db([body("1b")], "b")], {})
    d1, d2 = lv.write(first, tmp_path / "first"), lv.write(second, tmp_path / "second")
    res = e4.estimate(tmp_path, d1, d2, b=5, limit=1)
    e = {k: v["value"] for k, v in res["estimates"].items()}
    # 11 structured items; supported in the window: decisions/1, actions/0, follow_ups/0,
    # open_questions/0, risks/0-2. "else", partial, unsupported and cannot-judge count against.
    assert e["main/precision/struct"] == pytest.approx(7 / 11)
    assert res["agreement"]["support"]["n"] == 15 and res["agreement"]["support"]["raw"] == 1.0
