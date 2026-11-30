import json
import sys

import pytest

from trenitmix.core.files import ROOT

sys.path.insert(0, str(ROOT / "analysis" / "annotation"))

import select_packets as sp

COMB = "glm-5.3+nemotron-3-ultra+mimo-v2.6-pro"


def minutes_row(sid, source, profile, decisions=(), follow_ups=()):
    # the shape of data/raw/minutes_v2_full_v1/minutes_v2.jsonl (fields the selector reads)
    return {
        "seed_id": sid,
        "source": source,
        "profile": profile,
        "minutes": {
            "summary": [{"text": "x", "evidence": [{"turn": 1, "quote": "x"}]}],
            "participants": [],
            "decisions": [{"text": "d", "type": t, "evidence": []} for t in decisions],
            "actions": [],
            "follow_ups": [{"text": "f", "type": t, "evidence": []} for t in follow_ups],
            "open_questions": [],
            "risks": [],
        },
    }


def checks_row(sid, d1=()):
    # the shape of data/raw/minutes_v2_full_v1/checks.jsonl
    return {
        "seed_id": sid,
        "source": "main",
        "profile": None,
        "checks": {f"D{i}": [] for i in range(1, 9)} | {"D1": list(d1)},
    }


def write_jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def make_root(tmp_path, records, panel, missed=()):
    """records: (seed_id, source, profile, decisions, follow_ups, d1 problems)"""
    write_jsonl(
        tmp_path / "data/corpus/full_v1.jsonl",
        [
            {"seed_id": s, "source": src, "seed": {}, "transcript": "[A-PM]: x"}
            for s, src, *_ in records
        ],
    )
    mpath = "data/raw/minutes_v2_full_v1/minutes_v2.jsonl"
    write_jsonl(tmp_path / mpath, [minutes_row(s, src, p, d, f) for s, src, p, d, f, _ in records])
    # the human sample names the panel-sample minutes file, which holds only the panel records
    ppath = "data/raw/minutes_v2_full_v1/panel_sample.jsonl"
    write_jsonl(
        tmp_path / ppath,
        [minutes_row(s, src, p, d, f) for s, src, p, d, f, _ in records if s in panel],
    )
    write_jsonl(
        tmp_path / "data/raw/minutes_v2_full_v1/checks.jsonl",
        [checks_row(s, d1) for s, *_, d1 in records],
    )
    rpath = "data/raw/panel_full_v1/merge_v2/routing.jsonl"
    write_jsonl(
        tmp_path / rpath,
        [
            {
                "combination": COMB,
                "seed_id": s,
                "kind": "missed",
                "id": "missed/0",
                "route": "human",
            }
            for s in missed
        ]
        # every record has item and absence rows under the same combination, as in the real file
        + [
            {"combination": COMB, "seed_id": s, "kind": k, "id": f"{k}/0", "route": "human"}
            for s, *_ in records
            for k in ("item", "absence")
        ]
        + [
            {
                "combination": "other",
                "seed_id": s,
                "kind": "missed",
                "id": "missed/0",
                "route": "human",
            }
            for s, *_ in records
        ],
    )
    (tmp_path / "results/panel").mkdir(parents=True)
    (tmp_path / "results/panel/sample_full_v1.json").write_text(
        json.dumps({"source": {}, "seed": 1, "strata": {}, "seed_ids": sorted(panel)})
    )
    (tmp_path / "results/panel/human_sample_panel_v1.json").write_text(
        json.dumps(
            {
                "routing": rpath,
                "combination": COMB,
                "minutes": ppath,
                "seed": 1,
                "strata": {},
                "items": {},
            }
        )
    )
    return tmp_path


def test_facts_reads_d1_possibly_missed_and_panel(tmp_path):
    root = make_root(
        tmp_path,
        [
            ("m1", "main", None, ["procedural"], [], ["bad section"]),
            ("m2", "main", None, [], ["unowned"], []),
            ("n1", "negatives", "decisions_only", [], [], []),
        ],
        panel={"m1", "n1"},
        missed={"m2"},
    )
    rows = {r["seed_id"]: r for r in sp.facts(root)}
    assert rows["m1"] == {
        "seed_id": "m1",
        "source": "main",
        "profile": None,
        "d1_fail": True,
        "possibly_missed": False,
        "in_panel": True,
    }
    assert rows["m2"]["possibly_missed"] is True and rows["m2"]["in_panel"] is False
    assert rows["n1"]["profile"] == "decisions_only"


def test_facts_stops_on_a_record_without_minutes(tmp_path):
    root = make_root(tmp_path, [("m1", "main", None, [], [], [])], panel=set())
    write_jsonl(root / "data/raw/minutes_v2_full_v1/minutes_v2.jsonl", [])
    with pytest.raises(SystemExit, match="m1"):
        sp.facts(root)


def test_facts_stops_on_a_negative_without_profile(tmp_path):
    root = make_root(tmp_path, [("n1", "negatives", None, [], [], [])], panel={"n1"})
    with pytest.raises(SystemExit, match="n1"):
        sp.facts(root)


def row(sid, source="main", profile=None, d1=False, pm=False, panel=False):
    return {
        "seed_id": sid,
        "source": source,
        "profile": profile,
        "d1_fail": d1,
        "possibly_missed": pm,
        "in_panel": panel,
    }


@pytest.mark.parametrize(
    "r, want",
    [
        (row("n", "negatives", "discussion_only", panel=True), "neg/discussion_only"),
        (row("a", panel=True), "panel/d1pass/pm0"),
        (row("b", panel=True, pm=True), "panel/d1pass/pm1"),
        (row("c", panel=True, d1=True), None),  # D1 failures are out of the frame
        # no rare-type strata: main records outside the panel sample are outside every stratum
        (row("d"), None),
    ],
)
def test_stratum(r, want):
    assert sp.stratum(r) == want


import random


def test_allocate_reproduces_the_draft_split():
    # values from the scratchpad draft (sample_design/select_packets.py), moved unchanged
    sizes = {"panel/d1pass/pm0": 147, "panel/d1pass/pm1": 33, "panel/d1fail/pm0": 18}
    assert sp.allocate(sizes, 140) == {
        "panel/d1pass/pm0": 102,
        "panel/d1pass/pm1": 24,
        "panel/d1fail/pm0": 14,
    }
    assert sp.allocate({"a": 3, "b": 4}, 10) == {"a": 3, "b": 4}


def test_targets_cap_at_the_stratum_size_and_skip_empty_strata():
    sizes = {
        "neg/discussion_only": 217,
        "neg/decisions_only": 20,
        "panel/d1pass/pm0": 147,
    }
    want = sp.targets(sizes)
    assert want["neg/discussion_only"] == 25 and want["neg/decisions_only"] == 20
    assert want["panel/d1pass/pm0"] == 140
    assert set(want) == set(sizes)  # negatives and panel only


REAL = {
    "panel/d1pass/pm0": 102,
    "panel/d1pass/pm1": 24,
    "panel/d1fail/pm0": 14,
    "boost/decisions:procedural": 26,
    "boost/follow_ups:self_commitment": 19,
    "boost/follow_ups:unowned": 9,
    "neg/decisions_and_actions": 25,
    "neg/decisions_only": 25,
    "neg/discussion_only": 25,
}
SIZES = {
    "panel/d1pass/pm0": 147,
    "panel/d1pass/pm1": 33,
    "panel/d1fail/pm0": 18,
    "boost/decisions:procedural": 205,
    "boost/follow_ups:self_commitment": 127,
    "boost/follow_ups:unowned": 324,
    "neg/decisions_and_actions": 179,
    "neg/decisions_only": 204,
    "neg/discussion_only": 217,
}


def members():
    return {h: [f"{h}#{i:03d}" for i in range(n)] for h, n in SIZES.items()}


def test_every_prefix_stays_within_one_record_of_the_target_shares():
    q = sp.queue(members(), REAL, random.Random(15))
    total = sum(REAL.values())
    taken = dict.fromkeys(REAL, 0)
    for k, (h, _) in enumerate(q[:total], 1):
        taken[h] += 1
        assert all(abs(taken[g] - k * REAL[g] / total) < 1 for g in REAL), (k, taken)
    assert taken == REAL  # the first `total` positions hold exactly the targets


def test_queue_holds_every_record_once_and_continues_with_reserve():
    m = members()
    q = sp.queue(m, REAL, random.Random(15))
    assert sorted(s for _, s in q) == sorted(s for v in m.values() for s in v)
    assert all(s.startswith(h + "#") for h, s in q)  # a record stays in its own stratum
    reserve = [h for h, _ in q[sum(REAL.values()) :]]
    assert reserve.count("panel/d1fail/pm0") == 4  # 18 records, 14 of them before the reserve


def test_queue_order_within_a_stratum_is_seeded_and_ignores_input_order():
    m = members()
    a = sp.queue(m, REAL, random.Random(15))
    b = sp.queue({h: list(reversed(v)) for h, v in m.items()}, REAL, random.Random(15))
    c = sp.queue(m, REAL, random.Random(16))
    assert a == b and a != c


def test_queue_does_not_depend_on_the_order_of_the_targets():
    m = members()
    a = sp.queue(m, REAL, random.Random(15))
    b = sp.queue(m, dict(reversed(REAL.items())), random.Random(15))
    assert a == b


def frame_rows():
    rows = []
    for h, n in SIZES.items():
        for i in range(n):
            sid = f"{h}#{i:03d}"
            if h.startswith("neg/"):
                rows.append(row(sid, "negatives", h[4:], panel=True))
            elif h.startswith("panel/"):
                rows.append(row(sid, panel=True, d1="d1fail" in h, pm=h.endswith("pm1")))
            else:  # former rare-type strata: now plain main records outside the panel
                rows.append(row(sid))
    rows += [row(f"plain#{i:03d}") for i in range(30)]  # main, outside every stratum
    rows.append(row(sp.PROTOTYPE, panel=True))
    return rows


def test_build_roles_are_drawn_only_before_the_reserve():
    out = sp.build(frame_rows(), 15)
    q = out["queue"]
    head, reserve = q[: out["total"]], q[out["total"] :]
    assert out["total"] == 215 and not any(x["reserve"] for x in head)
    assert all(x["reserve"] for x in reserve)
    full = [x for x in head if x["packet"] == "full"]
    assert len(full) == 45 and all(x["stratum"].startswith("panel/") for x in full)
    assert sum(x["language_split"] == "dev" for x in full) == 15
    assert all("language_split" not in x for x in q if x["packet"] != "full")
    assert sum(x["role"] == "overlap" for x in head) == 40
    assert all(x["role"] == "single" and x["packet"] != "full" for x in reserve)
    assert all(x["packet"] == "negative_light" for x in q if x["stratum"].startswith("neg/"))
    assert [x["pos"] for x in q] == list(range(1, len(q) + 1))


def test_build_excludes_prototype_and_pilot_from_the_queue():
    out = sp.build(frame_rows(), 15)
    ids = {x["seed_id"] for x in out["queue"]}
    assert sp.PROTOTYPE not in ids and out["excluded"][sp.PROTOTYPE] == "prototype"
    assert len(out["pilot"]) == 5
    assert not [p for p in out["pilot"] if p.startswith(("panel/", "neg/"))]
    assert all(out["excluded"][p] == "pilot" for p in out["pilot"]) and not ids & set(out["pilot"])
    assert out["strata"]["panel/d1pass/pm0"] == {"N": 147, "target": 114}
    assert not [h for h in out["strata"] if "d1fail" in h or h.startswith("boost/")]


def test_build_is_deterministic_and_seed_dependent():
    a = json.dumps(sp.build(frame_rows(), 15), sort_keys=True)
    b = json.dumps(sp.build(list(reversed(frame_rows())), 15), sort_keys=True)
    c = json.dumps(sp.build(frame_rows(), 16), sort_keys=True)
    assert a == b and a != c


def test_facts_keeps_a_record_whose_minutes_did_not_parse(tmp_path):
    # 3 real records have "minutes": null; they fail D1, so facts reads them and they leave the frame
    root = make_root(tmp_path, [("m1", "main", None, [], [], ["no json"])], panel={"m1"})
    p = root / "data/raw/minutes_v2_full_v1/minutes_v2.jsonl"
    write_jsonl(p, [minutes_row("m1", "main", None) | {"minutes": None}])
    (r,) = sp.facts(root)
    assert r["d1_fail"] is True
    assert sp.stratum(r) is None  # D1 failed: out of the frame


def test_overlap_packets_stay_in_the_test_split():
    # shared packets stay in the test set, so tagger tuning never sees them
    q = sp.build(frame_rows(), 15)["queue"]
    assert not [x for x in q if x["role"] == "overlap" and x.get("language_split") == "dev"]
    assert sum(x["role"] == "overlap" for x in q) == 40


def test_d1_failures_are_outside_every_stratum():
    # every record that fails D1 leaves the frame
    assert sp.stratum(row("a", panel=True, d1=True, pm=True)) is None
    assert sp.stratum(row("b", "negatives", "decisions_only", d1=True, panel=True)) is None
    assert sp.stratum(row("c", d1=True, panel=True, pm=False)) is None


def test_pilot_records_pass_d1_and_have_minutes():
    # the pilot becomes the training packet: its minutes must be valid
    rows = frame_rows() + [row(f"bad#{i:03d}", d1=True) for i in range(500)]
    out = sp.build(rows, 15)
    assert len(out["pilot"]) == 5 and not [p for p in out["pilot"] if p.startswith("bad#")]


def test_the_prototype_is_never_drawn_as_pilot():
    # the pilot pool is the prototype (main, outside the panel) and exactly PILOT other records
    rows = [r for r in frame_rows() if r["in_panel"] and r["seed_id"] != sp.PROTOTYPE]
    rows += [row(sp.PROTOTYPE)] + [row(f"plain#{i}") for i in range(sp.PILOT)]
    out = sp.build(rows, 15)
    assert out["pilot"] == sorted(f"plain#{i}" for i in range(sp.PILOT))
    assert out["excluded"][sp.PROTOTYPE] == "prototype"


def test_main_records_its_inputs_and_writes_the_manifest(tmp_path, monkeypatch):
    records = [(f"m{i:02d}", "main", None, [], [], []) for i in range(12)]
    records += [(f"n{i:02d}", "negatives", "decisions_only", [], [], []) for i in range(3)]
    root = make_root(tmp_path, records, panel={s for s, *_ in records[:8]} | {"n00", "n01", "n02"})
    (root / "results/annotation").mkdir(parents=True)
    monkeypatch.setattr(sp, "ROOT", root)
    monkeypatch.setattr(sp, "PILOT", 2)
    monkeypatch.setattr(sp, "LANGUAGE", 3)
    monkeypatch.setattr(sp, "OVERLAP", 2)
    sp.main()
    text = (root / "results/annotation/packets_v1.json").read_text(encoding="utf-8")
    out = json.loads(text)
    assert list(out["inputs"]) == [
        "data/corpus/full_v1.jsonl",
        "data/raw/minutes_v2_full_v1/minutes_v2.jsonl",
        "data/raw/minutes_v2_full_v1/checks.jsonl",
        "data/raw/panel_full_v1/merge_v2/routing.jsonl",
        "results/panel/sample_full_v1.json",
        "results/panel/human_sample_panel_v1.json",
    ]
    assert out["inputs"]["results/panel/sample_full_v1.json"] == sp.sha256(
        root / "results/panel/sample_full_v1.json"
    )
    assert text == json.dumps(out, indent=1, ensure_ascii=False) + "\n"
    assert list(out)[:2] == ["name", "inputs"] and out["seed"] == sp.SEED


def test_the_seed_is_that_of_the_released_manifest():
    released = json.loads((ROOT / "results/annotation/packets_v1.json").read_text(encoding="utf-8"))
    assert (released["name"], released["seed"]) == (sp.NAME, sp.SEED)
    assert released["total"] == 3 * sp.NEG + sp.PANEL
