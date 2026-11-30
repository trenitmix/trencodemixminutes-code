import json
import sys

import pytest

from trenitmix.core.files import ROOT

sys.path.insert(0, str(ROOT / "analysis" / "annotation"))

import agreement as agr
import estimates as est
import estimates_v4 as e4

# shapes follow the page's packet files (data/annotation/packets_v1/page/packets/*.json) and the
# label files the estimator reads (docs/annotation/README.md, "Label schema")


def item(iid, ev, typ=None):
    return {"id": iid, "section": iid.split("/")[0], "type": typ, "text": "x", "evidence": ev}


def lab(
    sup, loc="cited", ok=True, alt=None, type_ok=None, tc=None, owner=None, time=None, err=None
):
    return {
        "section": "",
        "support": sup,
        "loc": loc if sup in ("D", "K") else None,
        "section_ok": ok,
        "section_alt": alt,
        "type_ok": type_ok,
        "type_correct": tc,
        "owner": owner,
        "time": time,
        "err": err,
    }


def record(key, items, task="no", decision="no", todo="no", spots=(), nat=None, planted=None):
    return {
        "key": key,
        "pos": int(key),
        "annotator": "a1",
        "protocol": "v4",
        "status": "done",
        "transcript_sha256": "h" + key,
        "blind": {"task": task, "decision": decision, "todo_broad": todo},
        "items": items,
        "missing": {"any": bool(spots), "spots": [{"turn": t, "cat": c} for t, c in spots]},
        "naturalness": nat,
        "language": None,
        "planted": planted,
    }


PACKET = {
    "key": "1",
    "seed_id": "s1",
    "items": [
        item("summary/0", [1]),
        item("decisions/0", [1], "substantive"),
        item("actions/0", [2], "assignment"),
        item("actions/1", [3], "self_commitment"),
        item("follow_ups/0", [3]),
        item("open_questions/0", [4]),
    ],
}


def test_content_precision_counts_support_in_the_window_only():
    c = e4.packet_counts(
        PACKET,
        record(
            "1",
            {
                "summary/0": lab("D"),
                "decisions/0": lab("D", loc="else"),  # outside the window
                "actions/0": lab("K", type_ok=True),
                "actions/1": lab("D", loc="cited", type_ok=True),
                "follow_ups/0": lab("D", loc="adj"),
                "open_questions/0": lab("Y"),
            },
        ),
    )
    assert c["judged_struct"] == 5 and c["supported_struct"] == 2
    assert c["anywhere_struct"] == 3  # D anywhere, the "else" one included
    assert c["suppart_struct"] == 3  # K inside the window counts here, "else" does not
    assert c["judged_summary"] == 1 and c["supported_summary"] == 1
    assert c["judged_all"] == 6 and c["supported_all"] == 3
    assert c["typed_sup_actions"] == 1  # actions/1; actions/0 is K
    assert "judged_struct" not in e4.packet_counts(PACKET, record("1", {"summary/0": lab("D")}))


def test_in_section_needs_section_and_action_type_and_lenient_takes_grey_pairs():
    items = {
        "summary/0": lab("D", ok=None),
        "decisions/0": lab("D", ok=False, alt="follow_ups"),  # deferral: grey pair
        "actions/0": lab("D", ok=True, type_ok=False, tc="not_task"),
        "actions/1": lab("D", ok=True, type_ok=True),
        "follow_ups/0": lab("D", ok=False, alt="risks"),  # not a grey pair
        "open_questions/0": lab("K", ok=False, alt="follow_ups"),  # not supported
    }
    c = e4.packet_counts(PACKET, record("1", items))
    assert c["placed_struct"] == 1  # actions/1 only
    assert c["placedadj_struct"] == 3  # + the deferred decision, + the not-a-task action
    assert c["typed_sup_actions"] == 2 and c["typeok_sup_actions"] == 1
    assert (c["placedadj_decisions"], c["placedadj_follow_ups"]) == (1, 0)
    items["actions/0"] = lab("D", ok=True, type_ok=True)
    assert e4.packet_counts(PACKET, record("1", items))["typeok_sup_actions"] == 2


def test_an_action_of_the_other_task_type_stays_out_of_the_lenient_reading():
    items = {
        "actions/0": lab("D", ok=True, type_ok=False, tc="self_commitment"),
        "decisions/0": lab("D", ok=True),  # in section: no grey pair needed
    }
    c = e4.packet_counts(PACKET, record("1", items))
    assert (c["placedadj_actions"], c["placed_actions"]) == (0, 0)
    assert (c["placedadj_decisions"], c["placed_decisions"]) == (1, 1)


def test_cannot_judge_is_counted_and_not_supported():
    c = e4.packet_counts(PACKET, record("1", {"decisions/0": lab("C"), "actions/0": lab("D")}))
    assert c["cannot_judge"] == 1 and c["judged_struct"] == 2 and c["supported_struct"] == 1


def test_missing_spots_give_item_recall_and_record_completeness():
    items = {
        "decisions/0": lab("D"),
        "actions/0": lab("D", type_ok=True),
        "actions/1": lab("Y"),
    }
    spots = [(9, "task"), (11, "task"), (12, "decision")]
    c = e4.packet_counts(PACKET, record("1", items, spots=spots))
    assert (c["found_actions"], c["gold_actions"]) == (1, 3)
    assert (c["found_decisions"], c["gold_decisions"]) == (1, 2)
    assert c["missing_record"] == 1 and c["records"] == 1
    c = e4.packet_counts(PACKET, record("1", items))
    assert c["missing_record"] == 0 and c["gold_actions"] == 1


def test_blind_and_negatives_flags():
    items = {
        "decisions/0": lab("Y"),
        "actions/0": lab("D", loc="else", type_ok=True),
        "actions/1": lab("K", type_ok=True),  # partly supported: not invented
    }
    c = e4.packet_counts(PACKET, record("1", items, task="yes", todo="yes"))
    assert (c["has_task"], c["has_decision"], c["todo_yes"]) == (1, 0, 1)
    # a decision or action no turn supports: Y only (support elsewhere is still support)
    assert c["fabricated_record"] == 1
    c = e4.packet_counts(PACKET, record("1", {"follow_ups/0": lab("Y")}, decision="yes"))
    assert (c["fabricated_record"], c["has_decision"], c["todo_yes"]) == (0, 1, 0)
    c = e4.packet_counts(PACKET, record("1", {"actions/0": lab("Y")}))
    assert c["fabricated_record"] == 1


def test_follow_up_counts():
    items = {"follow_ups/0": lab("D"), "actions/0": lab("D")}
    c = e4.packet_counts(PACKET, record("1", items))
    assert (c["fu_record"], c["fu_items"], c["fu_supported"]) == (1, 1, 1)
    c = e4.packet_counts(PACKET, record("1", {"follow_ups/0": lab("D", loc="else")}))
    assert (c["fu_record"], c["fu_items"], c["fu_supported"]) == (1, 1, 0)
    c = e4.packet_counts(PACKET, record("1", {"actions/0": lab("D")}))
    assert (c["fu_record"], c["fu_items"]) == (0, 0)


def test_profile_flags_follow_the_profile():
    p = {"items": [item("decisions/0", [1]), item("follow_ups/0", [2])]}
    r = record("1", {"decisions/0": lab("Y"), "follow_ups/0": lab("D")}, decision="yes")
    f = e4.profile_flags("neg/discussion_only", p, r)
    assert f == {"dialogue": True, "minutes": True, "unsupported": True}
    f = e4.profile_flags("neg/decisions_only", p, r)
    assert f == {"dialogue": False, "minutes": False, "unsupported": False}
    f = e4.profile_flags("neg/decisions_and_actions", p, r)
    assert f == {"dialogue": True, "minutes": True}
    r = record("1", {"decisions/0": lab("D"), "follow_ups/0": lab("D")}, task="yes")
    assert e4.profile_flags("neg/decisions_only", p, r)["dialogue"] is True
    assert e4.profile_flags("neg/decisions_and_actions", p, r)["dialogue"] is False
    assert e4.profile_flags("neg/discussion_only", p, r)["unsupported"] is False
    p = {"items": [item("actions/0", [1])]}
    r = record("1", {"actions/0": lab("Y")})
    assert e4.profile_flags("neg/decisions_only", p, r) == {
        "dialogue": False,
        "minutes": True,
        "unsupported": True,
    }
    assert e4.profile_flags("neg/decisions_and_actions", p, r)["minutes"] is False


def test_naturalness_ratings_of_four_and_five_count_high():
    nat = {"conversation": 4, "terms": 3, "accept": 5}
    c = e4.packet_counts(PACKET, record("1", {}, nat=nat))
    assert (c["nat_rated"], c["conv_hi"], c["terms_hi"]) == (1, 1, 0)
    c = e4.packet_counts(PACKET, record("1", {}, nat={"conversation": 3, "terms": 4}))
    assert (c["conv_hi"], c["terms_hi"]) == (0, 1)
    assert "nat_rated" not in e4.packet_counts(PACKET, record("1", {}))


def test_agreement_pairs_fields_where_both_answered():
    a = record(
        "1",
        {
            "decisions/0": lab("D"),
            "actions/0": lab("K", type_ok=True, owner="ok", time="ok"),
            "summary/0": lab("D", ok=None),
        },
        task="yes",
        decision="yes",
        spots=[(3, "task")],
    )
    b = record(
        "1",
        {
            "decisions/0": lab("D", loc="else"),
            "actions/0": lab("D", type_ok=False, owner=None, time="wrong"),
            "summary/0": lab("D", ok=None),
        },
        task="yes",
        todo="yes",
    )
    pairs = e4.agreement_pairs({"1": a, "2": a}, {"1": b, "3": b})  # 2 and 3: one copy only
    # items in id order: actions/0, decisions/0, summary/0
    assert pairs["support"] == [("K", "D"), ("D", "D"), ("D", "D")]
    assert pairs["support_win"] == [(False, True), (True, False), (True, True)]
    assert pairs["section_ok"] == [(True, True), (True, True)]  # the summary has none
    b["items"]["decisions/0"]["section_ok"] = None  # one copy unanswered: no pair
    assert len(e4.agreement_pairs({"1": a}, {"1": b})["section_ok"]) == 1
    assert pairs["type_ok"] == [(True, False)]
    assert "owner" not in pairs and "time" not in pairs  # labelled, but not estimated
    assert pairs["rec_task"] == [("yes", "yes")]
    assert pairs["rec_decision"] == [("yes", "no")]
    assert pairs["rec_todo"] == [("no", "yes")]
    assert pairs["rec_missing"] == [(True, False)]


def build(tmp_path, labels, total=5):
    man = {
        "total": total,
        "strata": {
            "panel/d1pass/pm0": {"N": 10, "target": 2},
            "neg/discussion_only": {"N": 6, "target": 2},
        },
        "queue": [
            {"pos": 1, "seed_id": "s1", "stratum": "panel/d1pass/pm0"},
            {"pos": 2, "seed_id": "s2", "stratum": "neg/discussion_only"},
            {"pos": 3, "seed_id": "s3", "stratum": "panel/d1pass/pm0"},
            {"pos": 4, "seed_id": "s4", "stratum": "neg/discussion_only"},
            {"pos": 5, "seed_id": "s5", "stratum": "panel/d1pass/pm0"},
        ],
    }
    (tmp_path / "results/annotation").mkdir(parents=True)
    (tmp_path / "results/panel").mkdir(parents=True)
    (tmp_path / est.MANIFEST).write_text(json.dumps(man))
    (tmp_path / est.PANEL_SAMPLE).write_text(
        json.dumps(
            {
                "strata": {
                    "main": {"inclusion_probability": 0.5},
                    "negatives": {"inclusion_probability": 1.0},
                }
            }
        )
    )
    page = tmp_path / est.PAGE
    (page / "packets").mkdir(parents=True)
    pk = []
    for k in "12345":
        pk.append(
            {
                "key": k,
                "seed_id": "s" + k,
                "transcript_sha256": "h" + k,
                "items": [item("decisions/0", [1]), item("actions/0", [2], "assignment")],
            }
        )
    (page / "packets/000.json").write_text(json.dumps(pk))
    (page / "pilot.json").write_text("[]")
    (tmp_path / e4.PLANTED).write_text(json.dumps({"items": []}))
    d = tmp_path / "labels"
    d.mkdir()
    for r in labels:
        (d / f"{r['key']}.json").write_text(json.dumps(r))
    return d


def five():
    good = {"decisions/0": lab("D"), "actions/0": lab("D", type_ok=True)}
    bad = {"decisions/0": lab("Y"), "actions/0": lab("D", type_ok=True)}
    return own(
        [
            record("1", good),
            record("2", bad, decision="yes"),
            record("3", bad),
            record("4", good),
            record("5", good),
        ]
    )


def own(rs):
    """Give each record its own copy of its items."""
    for r in rs:
        r["items"] = {k: dict(v) for k, v in r["items"].items()}
    return rs


def test_estimate_uses_the_first_records_of_the_queue_with_design_weights(tmp_path):
    d = build(tmp_path, five())
    assert e4.estimate(tmp_path, d, None, b=5, limit=5)["design"]["strata"] == {
        "panel/d1pass/pm0": {"N": 10, "n": 3},
        "neg/discussion_only": {"N": 6, "n": 2},
    }
    res = e4.estimate(tmp_path, d, None, b=20, limit=4)
    assert res["design"]["used"] == 4 and res["design"]["limit"] == 4
    assert res["estimates"]["control/todo"]["value"] is None  # no control record
    # main: records 1 and 3 (weight 10/2/0.5 = 10 each): decisions 1 of 2 supported
    e = res["estimates"]
    assert e["main/precision/decisions"]["value"] == 0.5
    assert e["main/precision/struct"]["value"] == 0.75
    assert e["negatives/precision/struct"]["value"] == 0.75
    # constrained (discussion-only): record 2 broken by a decision, record 4 holds
    assert e["constrained/hold"]["value"] == 0.5
    assert e["constrained/r1_records"]["value"] == 0.5
    assert res["negatives"]["neg/discussion_only"]["dialogue"]["k"] == 1
    assert res["negatives"]["neg/discussion_only"]["dialogue"]["n"] == 2
    assert set(res["negatives"]["neg/discussion_only"]) == {"dialogue", "minutes", "unsupported"}
    assert set(res["negatives"][e4.CONTROL]) == {"dialogue", "minutes"}  # no unsupported
    assert res["raw_main"]["judged_struct"] == 4 and res["raw_negatives"] == {"cannot_judge": 0}
    assert res["labels"] == "labels" and res["bootstrap"] == {"B": 20, "rare_min": 10}
    assert res["plants"] == {} and res["judges"] is None and res["agreement"] is None


def test_estimate_runs_when_the_page_lacks_packets_past_the_limit_and_stops_inside_it(tmp_path):
    d = build(tmp_path, five()[:4])
    pk = tmp_path / est.PAGE / "packets/000.json"
    pk.write_text(json.dumps([p for p in json.loads(pk.read_text()) if p["key"] != "5"]))
    assert e4.estimate(tmp_path, d, None, b=5, limit=4)["design"]["used"] == 4
    with pytest.raises(SystemExit, match="no packet"):
        e4.estimate(tmp_path, d, None, b=5, limit=5)


def test_estimate_writes_the_estimands_the_results_keep(tmp_path):
    d = build(tmp_path, five())
    res = e4.estimate(tmp_path, d, d, b=5, limit=5)
    secs = ("decisions", "actions", "follow_ups", "open_questions", "risks")
    want = {"main/precision/summary", "main/precision/struct", "negatives/precision/struct"}
    want |= {
        f"main/{v}/{s}" for v in ("precision", "precision_placed", "precision_adj") for s in secs
    }
    want |= {f"main/{v}/struct" for v in e4.NUM}
    want |= {
        "main/type_sup/actions",
        "main/recall/actions",
        "main/recall/decisions",
        "main/missing",
        "main/conv_hi",
        "main/terms_hi",
        "negatives/conv_hi",
        "main/todo",
        "constrained/todo",
        "control/todo",
        "constrained/r1_records",
        "constrained/hold",
    }
    assert set(res["estimates"]) == want
    assert set(res["raw_main"]) <= set(e4.RAW_MAIN)
    assert res["agreement"]["records"] == 5
    assert res["follow_ups_constrained"]["records"] == 2  # records 2 and 4, not the 3 main ones


def test_record_shares_with_few_events_get_wilson_and_item_shares_none(tmp_path):
    d = build(tmp_path, five())
    res = e4.estimate(tmp_path, d, None, b=20, limit=5)
    e = res["estimates"]
    # main: three records, every decision and action judged: fewer than ten events either way
    assert e["main/precision/struct"]["ci95"] is None
    w = [(10 / 3 / 0.5, {"e": v, "r": 1}) for v in (0, 0, 0)]  # no main record has a spot
    assert e["main/missing"]["ci95"] == pytest.approx(est.wilson_neff(w, "e", "r"))


def test_item_shares_with_enough_events_keep_the_bootstrap_interval(tmp_path):
    rs = five()
    many = {f"decisions/{i}": lab("D" if i % 2 else "Y") for i in range(24)}
    for r in rs:
        r["items"] = dict(many)
    d = build(tmp_path, rs)
    for f in (tmp_path / est.PAGE / "packets").glob("*.json"):
        pk = json.loads(f.read_text())
        for p in pk:
            p["items"] = [item(f"decisions/{i}", [1]) for i in range(24)]
        f.write_text(json.dumps(pk))
    e = e4.estimate(tmp_path, d, None, b=50, limit=5)["estimates"]
    lo, hi = e["main/precision/struct"]["ci95"]
    assert e["main/precision/struct"]["value"] == 0.5 and lo <= 0.5 <= hi


def test_estimate_refuses_a_label_of_an_older_protocol(tmp_path):
    rs = five()
    rs[0]["protocol"] = "v3"
    d = build(tmp_path, rs)
    with pytest.raises(SystemExit, match="protocol"):
        e4.estimate(tmp_path, d, None, b=5, limit=4)


def test_misplacement_is_split_into_grey_pairs_and_the_rest(tmp_path):
    rs = five()
    rs[0]["items"]["decisions/0"] = lab("D", ok=False, alt="follow_ups")  # grey pair
    rs[2]["items"]["actions/0"] = lab("D", ok=False, alt="risks", type_ok=True)  # not grey
    d = build(tmp_path, rs)
    res = e4.estimate(tmp_path, d, None, b=5, limit=4)
    e = {k: v["value"] for k, v in res["estimates"].items()}
    m = res["misplaced_main_struct"]
    assert m["all"] == e["main/precision/struct"] - e["main/precision_placed/struct"] == 0.5
    assert m["grey"] == e["main/precision_adj/struct"] - e["main/precision_placed/struct"]
    assert m["grey_share"] == m["grey"] / m["all"] == 0.5
    d = build(tmp_path / "x", five())
    assert e4.estimate(tmp_path / "x", d, None, b=5)["misplaced_main_struct"]["grey_share"] is None


def test_record_fields_get_a_bootstrap_kappa_interval_too():
    first, second = {}, {}
    for i, (x, y) in enumerate([("yes", "yes"), ("no", "no"), ("yes", "no"), ("no", "no")]):
        first[str(i)] = record(str(i), {"decisions/0": lab("D")}, task=x)
        second[str(i)] = record(str(i), {"decisions/0": lab("D")}, task=y)
    res = e4.agreement(first, second, b=50)
    assert res["records"] == 4
    assert res["rec_task"]["kappa"] == 0.5 and res["rec_task"]["raw"] == 0.75
    lo, hi = res["rec_task"]["kappa_ci95"]
    assert -1 <= lo < 0.5 < hi <= 1
    assert res["rec_task"]["classes"] == 2 and res["rec_task"]["n"] == 4
    assert res["type_ok"] == {"n": 0, "raw": None, "kappa": None, "ac1": None, "kappa_ci95": None}


def test_the_kappa_interval_matches_a_record_bootstrap_reference():
    # referee: resample records with the estimator's seed, kappa of each resample, percentiles
    import random

    tasks = [("yes", "yes"), ("no", "no"), ("yes", "no"), ("no", "no"), ("no", "yes")] * 3
    first = {str(i): record(str(i), {}, task=x) for i, (x, _) in enumerate(tasks)}
    second = {str(i): record(str(i), {}, task=y) for i, (_, y) in enumerate(tasks)}
    rng = random.Random(est.SEED)
    keys = sorted(first)
    vals = []
    for _ in range(100):
        bk = [rng.choice(keys) for _ in keys]
        v = agr.kappa(
            [first[k]["blind"]["task"] for k in bk], [second[k]["blind"]["task"] for k in bk]
        )
        if v is not None:
            vals.append(v)
    vals.sort()
    ref = [vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals)) - 1]]
    assert e4.agreement(first, second, b=100)["rec_task"]["kappa_ci95"] == ref


def test_the_estimator_reads_the_plant_file_the_annotators_page_was_built_with(tmp_path):
    # the archived plant list and a packet in the shape of the page's packet 2, which shows its
    # content plant at position `at` of the actions with the replaced text
    assert e4.PLANTED == "results/annotation/planted_v2.json"
    plants = json.loads((ROOT / e4.PLANTED).read_text(encoding="utf-8"))
    p = next(x for x in plants["items"] if x["key"] == "2")
    assert (p["kind"], p["section"], p["at"]) == ("content", "actions", 1)
    actions = [
        "Mert — Crash root cause analizi ve feature flag kontrolü",
        f"Mert — {p['to']}",
        "Emre — Stripe SDK değişikliğinin güvenlik ve uyumluluk açısından incelenmesi",
    ]
    pk = {
        "key": "2",
        "pos": 2,
        "seed_id": "s2",
        "lang": False,
        "turns": [{"turn": 18, "name": "Mert", "role": "Dev", "text": "Crash root cause bende."}],
        "items": [item("summary/0", [18])]
        + [
            {**item(f"actions/{i}", [18], "assignment"), "text": t, "has_time": False}
            for i, t in enumerate(actions)
        ],
        "sents": [[[0, 23]]],
        "segmenter": "sent-v1",
        "transcript_sha256": "h2",
    }
    page = tmp_path / est.PAGE
    (page / "packets").mkdir(parents=True)
    (page / "packets/000.json").write_text(json.dumps([pk], ensure_ascii=False))
    (page / "pilot.json").write_text("[]")
    (tmp_path / "results/annotation").mkdir(parents=True)
    (tmp_path / e4.PLANTED).write_text(json.dumps(plants, ensure_ascii=False))
    shown = est.load_packets(tmp_path, e4.PLANTED)["2"]["items"]
    assert [(i["id"], i["text"][:4]) for i in shown] == [
        ("summary/0", "x"),
        ("actions/0", "Mert"),
        ("actions/1", "Emre"),
    ]
    assert all(p["to"] not in i["text"] for i in shown)


def test_cli_has_no_plant_file_option():
    a = e4.parse_args(["--labels", "x", "--name", "n"])
    assert a.second is None and a.b == est.B and "planted" not in vars(a)


def test_main_writes_the_named_json_only(tmp_path, monkeypatch):
    d = build(tmp_path, five())
    monkeypatch.setattr(e4, "ROOT", tmp_path)
    d = d.rename(tmp_path / "etiketçi")  # the labels field keeps the non-ASCII name
    e4.main(["--labels", "etiketçi", "--second", "etiketçi", "--name", "x", "--b", "5"])
    text = (tmp_path / "results/annotation/estimates_v4_x.json").read_text(encoding="utf-8")
    res = e4.estimate(tmp_path, d, d, b=5)
    assert text == json.dumps(res, indent=1, ensure_ascii=False) + "\n"
    assert '"labels": "etiketçi"' in text
    assert not list((tmp_path / "results/annotation").glob("estimates_v4_x.*[!n]"))  # no .tex
    e4.main(["--labels", "etiketçi", "--name", "y", "--b", "5"])
    out = json.loads((tmp_path / "results/annotation/estimates_v4_y.json").read_text())
    assert out["agreement"] is None


def test_a_missing_plant_file_stops_the_estimate(tmp_path):
    d = build(tmp_path, five())
    (tmp_path / e4.PLANTED).unlink()
    with pytest.raises(SystemExit, match="planted"):
        e4.estimate(tmp_path, d, None, b=5, limit=4)


def test_labelled_items_must_be_the_shown_items_without_the_plant(tmp_path):
    rs = five()
    del rs[2]["items"]["actions/0"]  # an item shown but not labelled
    d = build(tmp_path, rs)
    with pytest.raises(SystemExit, match=r"3: .*actions/0"):
        e4.estimate(tmp_path, d, None, b=5, limit=4)


def test_cannot_judge_counts_as_not_supported_and_is_reported(tmp_path):
    rs = five()
    rs[0]["items"]["decisions/0"] = lab("C")  # main record
    rs[1]["items"]["decisions/0"] = lab("C")  # negative record
    d = build(tmp_path, rs)
    res = e4.estimate(tmp_path, d, d, b=5, limit=4)
    assert res["raw_main"]["cannot_judge"] == 1
    assert res["raw_negatives"]["cannot_judge"] == 1
    assert res["agreement"]["support"]["classes"] == 4  # the table's class count, from the scale
    # main judged decisions: 1 (C, record 1) and 3 (Y): neither supported
    assert res["estimates"]["main/precision/decisions"]["value"] == 0


def test_support_agreement_keeps_cannot_judge_and_ac1_uses_the_scale():
    a = record("1", {"decisions/0": lab("C"), "actions/0": lab("D", type_ok=True)})
    b = record("1", {"decisions/0": lab("D"), "actions/0": lab("D", type_ok=True)})
    res = e4.agreement({"1": a}, {"1": b}, b=5)
    assert ("C", "D") in e4.agreement_pairs({"1": a}, {"1": b})["support"]
    xs, ys = ["D", "C"], ["D", "D"]  # actions/0, decisions/0 (id order)
    assert res["support"]["ac1"] == agr.ac1(xs, ys, e4.SCALE["support"])
    assert res["support"]["ac1"] != agr.ac1(xs, ys, ("C", "D"))
    assert res["support"]["kappa"] == agr.kappa(xs, ys)
    assert len(e4.SCALE["support"]) == 4


def test_ac1_compares_the_answers_as_text():
    a = record("1", {"decisions/0": lab("D", ok=True), "actions/0": lab("D", ok=False)})
    b = record("1", {"decisions/0": lab("D", ok=True), "actions/0": lab("D", ok=True)})
    res = e4.agreement({"1": a}, {"1": b}, b=5)
    xs, ys = ["False", "True"], ["True", "True"]
    assert res["section_ok"]["ac1"] == agr.ac1(xs, ys, e4.SCALE["section_ok"])


def test_follow_ups_of_constrained_records_and_plants_per_annotator(tmp_path):
    rs = five()
    for r in rs:
        r["annotator"] = "a"
    rs[1]["planted"] = {"kind": "content", "answer": {"support": "Y"}}
    rs[3]["planted"] = {"kind": "content", "answer": {"support": "D"}}
    rs[2]["planted"] = {"kind": "content", "answer": {"support": "K"}}
    rs[4]["planted"] = {"kind": "content", "answer": {"support": "K"}}  # beyond the limit
    d = build(tmp_path, rs)
    res = e4.estimate(tmp_path, d, None, b=5, limit=4)
    assert res["plants"] == {"a": {"shown": 3, "caught": 2}}
    assert res["follow_ups_constrained"] == {
        "records": 2,
        "with_follow_ups": 0,
        "items": 0,
        "supported": 0,
    }


def two_annotators(rs, names=("a", "b")):
    for i, r in enumerate(rs):
        r["annotator"] = names[i % len(names)]
    return rs


def test_annotator_interval_needs_two_annotators(tmp_path):
    d = build(tmp_path, five())
    res = e4.estimate(tmp_path, d, None, b=20, limit=5)
    assert res["annotator_ci"] == dict.fromkeys(e4.ANN_CI)


def test_annotator_interval_resamples_annotators_then_their_records(tmp_path):
    rs = two_annotators(five())  # main records 1 (a), 3 (a), 5 (a): one annotator in main
    d = build(tmp_path, rs)
    ci = e4.estimate(tmp_path, d, None, b=20, limit=5)["annotator_ci"]
    assert ci["main/precision/struct"] is None
    rs = two_annotators(five(), names=("a", "a", "b", "b", "b"))
    # main: 1 (a, all supported), 3 (b, decision Y), 5 (b, all supported)
    d2 = build(tmp_path / "x", rs)
    ci = e4.estimate(tmp_path / "x", d2, None, b=200, limit=5)["annotator_ci"]
    lo, hi = ci["main/precision/struct"]
    assert lo < hi and 0.5 <= lo and hi == 1.0
    for k in ("main/precision_placed/struct", "main/precision_adj/struct"):
        assert ci[k] is not None


def test_a_second_copy_must_hold_the_shown_items_too(tmp_path):
    d = build(tmp_path, five())
    rs = five()
    del rs[0]["items"]["decisions/0"]
    d2 = tmp_path / "second"
    d2.mkdir()
    (d2 / "1.json").write_text(json.dumps(rs[0]))
    with pytest.raises(SystemExit, match="decisions/0"):
        e4.estimate(tmp_path, d, d2, b=5, limit=4)


def unit(num):
    return {"n": num, "d": 1}


def test_annotator_ci_resamples_the_annotators():
    # one record each: only the annotator draw can move the share (aa: 1, bb: 0, ab: 0.5)
    w = {"a1": 1.0, "b1": 1.0}
    ci = e4.annotator_ci(
        ["a1", "b1"],
        {"a1": "a", "b1": "b"},
        w,
        {"a1": unit(1), "b1": unit(0)},
        [("x", "n", "d")],
        400,
    )
    assert ci["x"] == [0.0, 1.0]


def test_annotator_ci_resamples_records_within_an_annotator():
    # each annotator has one record of each kind: only the record draw can move the share
    keys = ["a1", "a2", "b1", "b2"]
    who = {"a1": "a", "a2": "a", "b1": "b", "b2": "b"}
    counts = {"a1": unit(1), "a2": unit(0), "b1": unit(1), "b2": unit(0)}
    lo, hi = e4.annotator_ci(keys, who, dict.fromkeys(keys, 1.0), counts, [("x", "n", "d")], 400)[
        "x"
    ]
    assert lo < 0.5 < hi


def test_annotator_ci_matches_a_two_stage_reference():
    # referee: annotators with replacement, then each drawn annotator's records, weighted ratio;
    # a record without a count holds 0 of it
    import random

    who = {f"{a}{i}": a for a in "abcd" for i in range(6)}
    keys = sorted(who)
    w = {k: 1.0 + i % 4 for i, k in enumerate(keys)}
    counts = {k: {"n": i % 3, "d": 1 + i % 2} for i, k in enumerate(keys)}
    counts["a0"], counts["b1"], counts["c2"] = {}, {"d": 2}, {"n": 1}
    got = e4.annotator_ci(keys, who, w, counts, [("x", "n", "d")], 400)["x"]
    rng = random.Random(est.SEED)
    by = {a: [k for k in keys if who[k] == a] for a in "abcd"}
    vals = []
    for _ in range(400):
        drawn = []
        for _ in range(4):  # an annotator, then that annotator's records
            a = rng.choice("abcd")
            drawn += [rng.choice(by[a]) for _ in by[a]]
        d = sum(w[k] * counts[k].get("d", 0) for k in drawn)
        vals.append(sum(w[k] * counts[k].get("n", 0) for k in drawn) / d)
    vals.sort()
    assert len(set(vals)) > 300
    assert got == [vals[10], vals[389]]


def test_the_arguments_and_the_page_scales():
    with pytest.raises(SystemExit):
        e4.parse_args(["--name", "n"])
    with pytest.raises(SystemExit):
        e4.parse_args(["--labels", "x"])
    yes_no = ("no", "yes")
    flag = ("False", "True")
    assert e4.SCALE == {
        "support": ("C", "D", "K", "Y"),
        "support_win": flag,
        "section_ok": flag,
        "type_ok": flag,
        "rec_task": yes_no,
        "rec_decision": yes_no,
        "rec_todo": yes_no,
        "rec_missing": flag,
    }


def routing(root, rows):
    # the shape of results/panel/human_sample_panel_v1.json and of the judges' votes
    comb = "+".join(agr.MODELS)
    (root / agr.HUMAN_SAMPLE).write_text(
        json.dumps({"routing": "data/raw/routing.jsonl", "combination": comb})
    )
    lines = [
        {
            "combination": comb,
            "seed_id": sid,
            "kind": "item",
            "id": iid,
            "route": "auto" if len(set(votes)) == 1 else "human",
            "votes": {
                m: {"support": v, "elsewhere": [], "type_ok": None} if v else None
                for m, v in zip(agr.MODELS, votes, strict=True)
            },
        }
        for sid, iid, votes in rows
    ]
    lines.append({**lines[0], "combination": "other", "votes": {}})
    lines.append({"combination": comb, "seed_id": "s1", "kind": "missed"})
    (root / agr.VOTES).write_text("".join(json.dumps(x) + "\n" for x in lines))


def test_judges_compare_the_majority_with_the_annotator_on_main_items(tmp_path):
    rs = five()
    rs[0]["items"]["actions/0"] = lab("K", type_ok=True)  # rejected by the annotator
    d = build(tmp_path, rs)
    sup, par, uns = "supported", "partial", "unsupported"
    routing(
        tmp_path,
        [
            ("s1", "decisions/0", (sup, sup, sup)),  # accepted, majority accepts
            ("s1", "actions/0", (par, uns, sup)),  # rejected, no majority
            ("s3", "decisions/0", (uns, uns, sup)),  # rejected (Y), majority rejects
            ("s3", "actions/0", (par, sup, None)),  # accepted, one valid vote each: no majority
            ("s5", "decisions/0", (par, par, sup)),  # accepted, majority rejects
            ("s5", "actions/0", (sup, sup, par)),  # accepted, majority accepts
            ("s2", "decisions/0", (uns, uns, uns)),  # a negative record: not a main item
        ],
    )
    j = e4.estimate(tmp_path, d, None, b=5, limit=5)["judges"]
    assert j["raw"] == {"rej": 1}  # the results keep the rejected count only
    assert j["sensitivity"] == 1.0 and j["specificity"] == pytest.approx(2 / 3)
    rs = five()
    rs[2]["items"]["decisions/0"] = lab("D")
    d = build(tmp_path / "x", rs)
    rows = [
        (s, i, (sup, sup, sup)) for s in ("s1", "s3", "s5") for i in ("decisions/0", "actions/0")
    ]
    routing(tmp_path / "x", rows)
    j = e4.estimate(tmp_path / "x", d, None, b=5, limit=5)["judges"]
    assert j["sensitivity"] is None and j["specificity"] == 1.0


def test_judges_stop_on_a_main_item_without_judge_votes(tmp_path):
    d = build(tmp_path, five())
    sup = "supported"
    rows = [
        (s, i, (sup, sup, sup)) for s in ("s1", "s3", "s5") for i in ("decisions/0", "actions/0")
    ]
    routing(tmp_path, rows[:-1])  # s5 actions/0 has no row
    with pytest.raises(SystemExit, match="5 actions/0: no judge votes"):
        e4.estimate(tmp_path, d, None, b=5, limit=5)


def many(tmp_path, sup=0, unsup=0, spot=0, none=0):
    """Main records only, one action item at most: `sup` supported, `unsup` unsupported,
    `spot` with no item and one task spot clicked as missing, `none` with no item at all."""
    n = sup + unsup + spot + none
    man = {
        "total": n,
        "strata": {"panel/d1pass/pm0": {"N": 2 * n}},
        "queue": [
            {"pos": i, "seed_id": f"s{i}", "stratum": "panel/d1pass/pm0"} for i in range(1, n + 1)
        ],
    }
    (tmp_path / "results/annotation").mkdir(parents=True)
    (tmp_path / "results/panel").mkdir(parents=True)
    (tmp_path / est.MANIFEST).write_text(json.dumps(man))
    ps = {
        "strata": {
            "main": {"inclusion_probability": 0.5},
            "negatives": {"inclusion_probability": 1},
        }
    }
    (tmp_path / est.PANEL_SAMPLE).write_text(json.dumps(ps))
    (tmp_path / e4.PLANTED).write_text(json.dumps({"items": []}))
    page = tmp_path / est.PAGE
    (page / "packets").mkdir(parents=True)
    d = tmp_path / "labels"
    d.mkdir()
    pk = []
    for i in range(1, n + 1):
        has_item = i <= sup + unsup
        items = [item("actions/0", [1], "assignment")] if has_item else []
        pk.append({"key": str(i), "seed_id": f"s{i}", "transcript_sha256": f"h{i}", "items": items})
        labs = {"actions/0": lab("D" if i <= sup else "Y", type_ok=True)} if has_item else {}
        spots = [(3, "task")] if sup + unsup < i <= sup + unsup + spot else ()
        (d / f"{i}.json").write_text(json.dumps(record(str(i), labs, spots=spots)))
    (page / "packets/000.json").write_text(json.dumps(pk))
    (page / "pilot.json").write_text("[]")
    return e4.estimate(tmp_path, d, None, b=50)["estimates"]


def test_an_item_share_needs_ten_events_and_ten_non_events_for_an_interval(tmp_path):
    # a record without an item of the share holds 0 of its numerator and denominator
    e = many(tmp_path / "a", sup=10, spot=10)["main/recall/actions"]
    assert e["value"] == 0.5 and e["ci95"] is not None
    e = many(tmp_path / "b", sup=10, unsup=9, none=1)["main/precision/actions"]
    assert e["value"] == 10 / 19 and e["ci95"] is None
    assert many(tmp_path / "c", sup=9, unsup=10, none=1)["main/precision/actions"]["ci95"] is None
    assert many(tmp_path / "d", sup=10, unsup=10)["main/precision/actions"]["ci95"] is not None


def test_owner_and_time_answers_are_not_read(tmp_path):
    # the page asked them; the estimates do not use them, whatever they hold
    rs = five()
    d = build(tmp_path / "a", rs)
    base = e4.estimate(tmp_path / "a", d, d, b=5)
    for r in rs:
        r["items"]["actions/0"].update(owner="wrong", time="none")
        del r["items"]["decisions/0"]["owner"], r["items"]["decisions/0"]["time"]
    d = build(tmp_path / "b", rs)
    other = e4.estimate(tmp_path / "b", d, d, b=5)
    assert other == base
    assert "owner_wrong" not in base and not any(
        "owner" in k or "time" in k for k in base["raw_main"]
    )


@pytest.mark.parametrize(
    "field,value",
    [("loc", "win"), ("loc", None), ("err", "pending"), ("support", "partial")],
)
def test_an_answer_the_page_does_not_offer_stops_the_estimate(tmp_path, field, value):
    rs = five()
    rs[2]["items"]["actions/0"][field] = value  # a D item
    d = build(tmp_path, rs)
    with pytest.raises(SystemExit, match="3 actions/0: an answer the page does not offer"):
        e4.estimate(tmp_path, d, None, b=5)


def test_every_offered_answer_is_read(tmp_path):
    rs = five()
    rs[0]["items"]["decisions/0"] = lab("D", loc="adj", err="detail")
    rs[2]["items"]["decisions/0"] = lab("K", loc="else", err="overgen")
    rs[3]["items"]["decisions/0"] = lab("C", err="fabricated")
    rs[4]["items"]["decisions/0"] = lab("Y", loc="cited")  # loc is not checked for Y
    d = build(tmp_path, rs)
    assert e4.estimate(tmp_path, d, None, b=5)["design"]["used"] == 5


def test_a_plant_other_than_content_stops_the_estimate(tmp_path):
    rs = five()
    rs[0]["planted"] = {"kind": "owner", "answer": {"support": "K"}}
    d = build(tmp_path, rs)
    with pytest.raises(SystemExit, match="planted kind 'owner'"):
        e4.estimate(tmp_path, d, None, b=5)
