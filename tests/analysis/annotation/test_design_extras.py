import json
import random
import sys

import pytest

from trenitmix.core.files import ROOT

sys.path.insert(0, str(ROOT / "analysis" / "annotation"))

import agreement as agr
import design_extras as dx
import estimates as est
import estimates_v4 as e4

# shapes of results/annotation/packets_v1.json queue entries and estimates_v4_<name>.json
Q = {"seed_id": "x", "packet": "content", "reserve": False}


def estimates(**kw):
    return {"plants": {}, **kw}


def test_extras_keeps_the_intervals_and_counts():
    est4 = estimates(plants={"a": {"shown": 3, "caught": 2}, "b": {"shown": 4, "caught": 4}})
    boot = {"sensitivity": [0.2081, 0.4979], "specificity": None}
    content = {"sensitivity": 0.3, "specificity": 0.99, "ci95": {"sensitivity": [0.1, 0.5]}}
    res = dx.extras(est4, boot, content)
    assert res == {
        "judge_sens": {"ci95": [0.2081, 0.4979]},
        "judge_spec": {"ci95": None},
        "bootstrap": {"B": 2000, "method": dx.BOOT_METHOD},
        "judge_content": content,
        "plant_annotators": 2,
    }
    assert "not stratified" in res["bootstrap"]["method"]


def unit(w, rej=0, rej_flag=0, acc=0, acc_ok=0):
    return (w, {"rej": rej, "rej_flag": rej_flag, "acc": acc, "acc_ok": acc_ok})


def test_judge_ratio_is_the_weighted_estimator_the_estimator_prints():
    units = [unit(2.0, rej=2, rej_flag=1, acc=3, acc_ok=3), unit(1.0, rej=1, rej_flag=1)]
    # sensitivity: (2*1 + 1*1) / (2*2 + 1*1) = 3/5; specificity: 6/6
    assert dx.judge_ratio(units, "rej_flag", "rej") == 3 / 5
    assert dx.judge_ratio(units, "acc_ok", "acc") == 1.0
    assert dx.judge_ratio([unit(1.0, acc=1, acc_ok=1)], "rej_flag", "rej") is None


def test_judge_bootstrap_resamples_records_and_is_fixed_by_its_seed():
    units = [unit(1.0, rej=1, rej_flag=i % 2, acc=2, acc_ok=1 + i % 2) for i in range(30)]
    a = dx.judge_boot(units, b=400, seed=3)
    assert a == dx.judge_boot(units, b=400, seed=3)
    lo, hi = a["sensitivity"]
    assert 0.2 < lo < 0.5 < hi < 0.8
    assert a["specificity"][0] < 0.75 < a["specificity"][1]
    # every record agrees: a degenerate, not a missing, interval
    same = [unit(1.0, rej=1, rej_flag=1) for _ in range(5)]
    assert dx.judge_boot(same, b=50, seed=1)["sensitivity"] == [1.0, 1.0]
    assert dx.judge_boot(same, b=50, seed=1)["specificity"] is None


def test_judge_boot_matches_a_plain_resampling_reference():
    # referee: the same percentile bootstrap written out by hand on records
    units = [unit(1.0 + i % 3, rej=1 + i % 2, rej_flag=i % 2, acc=1, acc_ok=1) for i in range(20)]
    rng = random.Random(9)
    vals = []
    for _ in range(300):
        s = [units[rng.randrange(len(units))] for _ in units]
        n = sum(w * r["rej"] for w, r in s)
        if n:
            vals.append(sum(w * r["rej_flag"] for w, r in s) / n)
    vals.sort()
    ref = [vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals)) - 1]]
    assert dx.judge_boot(units, b=300, seed=9)["sensitivity"] == ref
    assert dx.judge_boot(units) == dx.judge_boot(units, b=dx.B, seed=dx.SEED)


def test_drop_sections_removes_summary_items_only():
    labels = {
        "4": {"key": "4", "items": {"summary/0": {}, "decisions/0": {}, "actions/1": {}}},
        "5": {"key": "5", "items": {"summary/1": {}}},
    }
    out = dx.drop_sections(labels, ("summary",))
    assert out["4"]["items"] == {"decisions/0": {}, "actions/1": {}}
    assert out["5"]["items"] == {} and out["4"]["key"] == "4"
    assert labels["4"]["items"].keys() == {"summary/0", "decisions/0", "actions/1"}  # copy


# a small tree the estimator runs on: two main records and one negative, judges' votes per item


def lab(sup):
    return {
        "section": "",
        "support": sup,
        "loc": "cited" if sup in ("D", "K") else None,
        "section_ok": True,
        "section_alt": None,
        "type_ok": None,
        "type_correct": None,
        "owner": None,
        "time": "ok",
        "err": None,
    }


def tree(root, labels_name="labels"):
    strata = {"panel/d1pass/pm0": {"N": 10, "target": 2}, "neg/discussion_only": {"N": 3}}
    queue = [
        {**Q, "pos": 1, "seed_id": "s1", "stratum": "panel/d1pass/pm0", "role": "overlap"},
        {**Q, "pos": 2, "seed_id": "s2", "stratum": "neg/discussion_only", "role": "single"},
        {**Q, "pos": 3, "seed_id": "s3", "stratum": "panel/d1pass/pm0", "role": "single"},
    ]
    (root / "results/annotation").mkdir(parents=True)
    (root / "results/panel").mkdir(parents=True)
    (root / est.MANIFEST).write_text(json.dumps({"total": 3, "strata": strata, "queue": queue}))
    ps = {
        "strata": {
            "main": {"inclusion_probability": 0.5},
            "negatives": {"inclusion_probability": 1.0},
        }
    }
    (root / est.PANEL_SAMPLE).write_text(json.dumps(ps))
    (root / e4.PLANTED).write_text(json.dumps({"items": []}))
    ids = ("summary/0", "decisions/0", "decisions/1", "actions/0")
    page = root / est.PAGE
    (page / "packets").mkdir(parents=True)
    pk = [
        {
            "key": k,
            "pos": int(k),
            "seed_id": f"s{k}",
            "items": [
                {"id": i, "section": i.split("/")[0], "type": None, "evidence": [1]} for i in ids
            ],
            "transcript_sha256": f"h{k}",
        }
        for k in "123"
    ]
    (page / "packets/000.json").write_text(json.dumps(pk))
    (page / "pilot.json").write_text("[]")
    sups = {"1": ("D", "Y", "D", "D"), "2": ("D", "D", "D", "D"), "3": ("K", "D", "D", "D")}
    d = root / labels_name
    d.mkdir()
    for k, ss in sups.items():
        rec = {
            "key": k,
            "pos": int(k),
            "annotator": "a",
            "protocol": "v4",
            "status": "done",
            "transcript_sha256": f"h{k}",
            "blind": {"task": "no", "decision": "yes", "todo_broad": "no"},
            "items": {i: lab(s) for i, s in zip(ids, ss, strict=True)},
            "missing": {"any": False, "spots": []},
            "naturalness": None,
            "planted": None,
        }
        (d / f"{k}.json").write_text(json.dumps(rec))
    comb = "+".join(agr.MODELS)
    (root / agr.HUMAN_SAMPLE).write_text(
        json.dumps({"routing": "routing.jsonl", "combination": comb})
    )
    # majority per item: record 1 rejects decisions/0 and the judges agree; record 3 rejects the
    # summary and the judges accept it; every other item accepted by both
    rej = {("s1", "decisions/0"), ("s3", "decisions/1")}
    rows = [
        {
            "combination": comb,
            "seed_id": f"s{k}",
            "kind": "item",
            "id": i,
            "route": "human",
            "votes": {
                m: {"support": "unsupported" if (f"s{k}", i) in rej else "supported"}
                for m in agr.MODELS
            },
        }
        for k in "123"
        for i in ids
    ]
    (root / agr.VOTES).write_text("".join(json.dumps(r) + "\n" for r in rows))
    return d


def test_judge_units_are_the_estimators_main_records_and_values(tmp_path):
    d = tree(tmp_path)
    units, point = dx.judge_units(tmp_path, d)
    res = e4.estimate(tmp_path, d, None, b=5)
    assert {**point, "raw": {"rej": point["raw"]["rej"]}} == res["judges"]
    # records 1 and 3 (main), weight 10 / 2 / 0.5 = 10 each
    assert [w for w, _ in units] == [10.0, 10.0]
    assert units[0][1] == {"rej": 1, "rej_flag": 1, "acc": 3, "acc_ok": 3}
    assert units[1][1] == {"rej": 1, "rej_flag": 0, "acc": 3, "acc_ok": 2}
    cunits, cpoint = dx.judge_units(tmp_path, d, exclude=("summary",))
    assert cunits[1][1] == {"rej": 0, "rej_flag": 0, "acc": 3, "acc_ok": 2}
    assert cpoint["sensitivity"] == 1.0 and cpoint["specificity"] == pytest.approx(4 / 5)


def run_estimates(root, d, name="x"):
    res = e4.estimate(root, d, None, b=5)
    (root / f"results/annotation/estimates_v4_{name}.json").write_text(json.dumps(res))
    return res


def test_main_writes_the_json_from_the_named_estimates(tmp_path):
    d = tree(tmp_path)
    run_estimates(tmp_path, d)
    dx.main(["--name", "x", "--labels", "labels"], root=tmp_path)
    out = json.loads((tmp_path / "results/annotation/design_extras_x.json").read_text())
    units, _ = dx.judge_units(tmp_path, d)
    assert out["judge_sens"]["ci95"] == dx.judge_boot(units)["sensitivity"]
    assert out["judge_spec"]["ci95"] == dx.judge_boot(units)["specificity"]
    cunits, cpoint = dx.judge_units(tmp_path, d, exclude=("summary",))
    assert out["judge_content"] == {
        "sensitivity": cpoint["sensitivity"],
        "specificity": cpoint["specificity"],
        "ci95": dx.judge_boot(cunits),
    }
    assert not list((tmp_path / "results/annotation").glob("design_extras_x.tex"))


def test_estimates_with_labels_need_the_same_labels_dir(tmp_path):
    d = tree(tmp_path)
    run_estimates(tmp_path, d)
    with pytest.raises(SystemExit):  # --labels is required
        dx.main(["--name", "x"], root=tmp_path)
    with pytest.raises(SystemExit, match="--labels"):
        dx.main(["--name", "x", "--labels", "other"], root=tmp_path)
    assert not (tmp_path / "results/annotation/design_extras_x.json").exists()


def test_the_judge_units_must_give_the_estimates_values(tmp_path):
    d = tree(tmp_path)
    res = run_estimates(tmp_path, d)
    res["judges"]["specificity"] += 1e-9
    (tmp_path / "results/annotation/estimates_v4_x.json").write_text(json.dumps(res))
    with pytest.raises(SystemExit, match="specificity"):
        dx.main(["--name", "x", "--labels", "labels"], root=tmp_path)


def test_the_bootstrap_of_the_committed_results():
    # the bootstrap the committed results were made with
    assert (dx.B, dx.SEED) == (2000, 20261019)
    assert dx.BOOT_METHOD.endswith("(not the estimator's two-phase bootstrap)")
    assert dx.BOOT_METHOD.startswith("percentile bootstrap over main records, not stratified")


def test_judge_boot_percentiles_match_a_reference_on_many_distinct_values():
    units = [unit(1.0 + i % 7, rej=1 + i % 4, rej_flag=i % 3, acc=2, acc_ok=1) for i in range(40)]
    rng = random.Random(5)
    vals = []
    for _ in range(400):
        s = [units[rng.randrange(len(units))] for _ in units]
        vals.append(sum(w * r["rej_flag"] for w, r in s) / sum(w * r["rej"] for w, r in s))
    vals.sort()
    assert len(set(vals)) > 300
    assert dx.judge_boot(units, b=400, seed=5)["sensitivity"] == [vals[10], vals[389]]


def test_judge_units_take_the_queue_up_to_the_limit(tmp_path, monkeypatch):
    d = tree(tmp_path)
    monkeypatch.setattr(e4, "LIMIT", 3)
    assert len(dx.judge_units(tmp_path, d)[0]) == 2  # records 1 and 3
    monkeypatch.setattr(e4, "LIMIT", 2)
    assert len(dx.judge_units(tmp_path, d)[0]) == 1


def test_the_check_holds_when_both_values_are_none(tmp_path):
    # no main item rejected: sensitivity None in the estimates and here
    d = tree(tmp_path)
    for f in d.glob("*.json"):
        rec = json.loads(f.read_text())
        rec["items"] = {i: lab("D") for i in rec["items"]}
        f.write_text(json.dumps(rec))
    res = run_estimates(tmp_path, d)
    assert res["judges"]["sensitivity"] is None
    dx.main(["--name", "x", "--labels", "labels"], root=tmp_path)
    out = (tmp_path / "results/annotation/design_extras_x.json").read_text()
    assert json.loads(out)["judge_sens"] == {"ci95": None}
    assert out == json.dumps(json.loads(out), indent=1) + "\n"


def test_the_estimates_name_is_required(tmp_path):
    tree(tmp_path)
    with pytest.raises(SystemExit):
        dx.main([], root=tmp_path)
