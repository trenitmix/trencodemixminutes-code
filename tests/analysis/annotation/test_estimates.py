import json
import math
import sys

import pytest

from trenitmix.core.files import ROOT

sys.path.insert(0, str(ROOT / "analysis" / "annotation"))

import estimates as est

# shapes follow results/annotation/packets_v1.json (queue entries), the page's packet files
# (data/annotation/packets_v1/page/packets/*.json) and results/annotation/planted_v2.json


def item(iid, ev, typ=None):
    return {"id": iid, "section": iid.split("/")[0], "type": typ, "text": "x", "evidence": ev}


def packet(key, sid, items):
    return {
        "key": key,
        "pos": 0 if key.startswith("p") else int(key),  # pilot packets: pos 0
        "seed_id": sid,
        "lang": False,
        "turns": [{"turn": 1, "name": "Elif", "role": "PM", "text": "Redis ile gidiyoruz."}],
        "items": items,
        "segmenter": "sent-v1",
        "transcript_sha256": "h" + key,
    }


def page(root, packets, pilot=()):
    d = root / est.PAGE
    (d / "packets").mkdir(parents=True)
    (d / "packets" / "000.json").write_text(json.dumps(packets))
    (d / "pilot.json").write_text(json.dumps(list(pilot)))


def manifest(root, total=2):
    queue = [
        {"pos": 1, "seed_id": "s1", "stratum": "panel/d1pass/pm0"},
        {"pos": 2, "seed_id": "s2", "stratum": "neg/discussion_only"},
        {"pos": 3, "seed_id": "s3", "stratum": "panel/d1pass/pm0"},
    ]
    man = {
        "total": total,
        "strata": {"panel/d1pass/pm0": {"N": 10}, "neg/discussion_only": {"N": 6}},
        "queue": [{**e, "packet": "content", "role": "single", "reserve": False} for e in queue],
    }
    (root / "results/annotation").mkdir(parents=True, exist_ok=True)
    (root / "results/panel").mkdir(parents=True, exist_ok=True)
    (root / est.MANIFEST).write_text(json.dumps(man))
    ps = {
        "strata": {
            "main": {"population": 20, "sampled": 10, "inclusion_probability": 0.5},
            "negatives": {"population": 6, "sampled": 6, "inclusion_probability": 1.0},
        }
    }
    (root / est.PANEL_SAMPLE).write_text(json.dumps(ps))


def test_load_packets_drops_the_plants_of_the_file_it_is_given(tmp_path):
    pk = packet("1", "s1", [item("summary/0", [1]), item("actions/0", [1]), item("actions/1", [1])])
    page(tmp_path, [pk], pilot=[packet("p04b25e6a", "sp", [item("actions/0", [1])])])
    (tmp_path / "results/annotation").mkdir(parents=True)
    plants = {"items": [{"key": "1", "kind": "content", "section": "actions", "at": 0}]}
    (tmp_path / "results/annotation/v2.json").write_text(json.dumps(plants))
    out = est.load_packets(tmp_path, "results/annotation/v2.json")
    assert [i["id"] for i in out["1"]["items"]] == ["summary/0", "actions/0"]
    assert set(out) == {"1", "p04b25e6a"}  # the pilot packets are read too
    with pytest.raises(FileNotFoundError):  # the plant file must exist
        est.load_packets(tmp_path, "results/annotation/none.json")


def test_drop_planted_restores_minutes_ids():
    items = [
        {"id": "summary/0", "section": "summary"},
        {"id": "actions/0", "section": "actions", "text": "real 0"},
        {"id": "actions/1", "section": "actions", "text": "planted"},
        {"id": "actions/2", "section": "actions", "text": "real 1"},
    ]
    out = est.drop_planted(items, "actions", 1)
    assert [(x["id"], x.get("text")) for x in out] == [
        ("summary/0", None),
        ("actions/0", "real 0"),
        ("actions/1", "real 1"),
    ]


def test_load_labels_keeps_finished_labels_and_stops_on_a_hash_mismatch(tmp_path):
    packets = {"1": packet("1", "s1", []), "2": packet("2", "s2", [])}
    d = tmp_path / "labels"
    d.mkdir()
    (d / "1.json").write_text(json.dumps({"key": "1", "status": "done", "transcript_sha256": "h1"}))
    (d / "2.json").write_text(json.dumps({"key": "2", "status": "open", "transcript_sha256": "x"}))
    assert set(est.load_labels(d, packets)) == {"1"}
    (d / "2.json").write_text(json.dumps({"key": "2", "status": "done", "transcript_sha256": "x"}))
    with pytest.raises(SystemExit, match="2.json: transcript_sha256 does not match"):
        est.load_labels(d, packets)


def test_load_labels_stops_on_two_files_with_one_key(tmp_path):
    # an overlap label dropped into the first-label directory must not replace the first label
    packets = {"5": packet("5", "s5", [])}
    d = tmp_path / "labels"
    d.mkdir()
    for f in ("5.json", "5b.json"):
        (d / f).write_text(json.dumps({"key": "5", "status": "done", "transcript_sha256": "h5"}))
    with pytest.raises(SystemExit, match="two labels for packet 5"):
        est.load_labels(d, packets)


def test_frame_takes_the_queue_up_to_total_and_the_panel_probabilities(tmp_path):
    manifest(tmp_path)
    packets = {"1": packet("1", "s1", []), "2": packet("2", "s2", []), "3": packet("3", "s3", [])}
    packets["p04b25e6a"] = packet(
        "p04b25e6a", "s1", []
    )  # a pilot packet never takes a queue position
    rows, strata, pi = est.frame(tmp_path, packets)
    assert [(r["pos"], r["key"]) for r in rows] == [(1, "1"), (2, "2")]
    assert strata["panel/d1pass/pm0"]["N"] == 10
    assert pi == {"panel": 0.5, "neg": 1.0}


def test_frame_leaves_a_queue_row_without_a_page_packet_keyless(tmp_path):
    # the human page holds packets for part of the queue only (2026-11-28: rows 121-150 missing)
    manifest(tmp_path)
    rows, _, _ = est.frame(tmp_path, {"1": packet("1", "s1", [])})
    assert [(r["pos"], r["key"]) for r in rows] == [(1, "1"), (2, None)]


def test_select_keeps_the_labelled_records():
    rows = [{"key": "1"}, {"key": "2"}, {"key": "3"}]
    assert est.select(rows, {"1": {}, "3": {}}) == [{"key": "1"}, {"key": "3"}]


def test_weights_use_panel_and_stratum_pi():
    rows = [
        {"key": "1", "stratum": "panel/d1pass/pm0"},
        {"key": "3", "stratum": "panel/d1pass/pm0"},
        {"key": "2", "stratum": "neg/discussion_only"},
    ]
    strata = {"panel/d1pass/pm0": {"N": 10}, "neg/discussion_only": {"N": 6}}
    w = est.weights(rows, strata, {"panel": 0.5, "neg": 1.0})
    assert w == {"1": 10 / 2 / 0.5, "3": 10 / 2 / 0.5, "2": 6 / 1 / 1.0}


def test_ratio_is_weighted_and_none_without_a_denominator():
    units = [(2.0, {"y": 1, "n": 1}), (1.0, {"y": 0, "n": 2})]
    assert est.ratio(units, "y", "n") == 2 / 4
    assert est.ratio([(1.0, {"y": 1})], "y", "n") is None


def test_is_rare_only_for_record_shares_with_few_events_or_non_events():
    cs = [{"e": 1, "records": 1}] * 9 + [{"e": 0, "records": 1}] * 30
    assert est.is_rare(cs, "e", "records")  # 9 events
    assert not est.is_rare(cs + [{"e": 1, "records": 1}], "e", "records")  # 10 events
    assert not est.is_rare(cs, "e", "items")  # a share of items: never Wilson
    few_non = [{"e": 1, "records": 1}] * 30 + [{"e": 0, "records": 1}] * 9
    assert est.is_rare(few_non, "e", "records")


def test_wilson_neff_matches_the_plain_wilson_interval_with_equal_weights():
    # referee: the Wilson score interval for 3 of 10, written out
    z = 1.959964
    p, n = 0.3, 10
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    units = [(5.0, {"e": 1, "r": 1})] * 3 + [(5.0, {"e": 0, "r": 1})] * 7
    assert est.wilson_neff(units, "e", "r") == pytest.approx([c - h, c + h])
    # Kish's n: weights 1 and 3 give n_eff = 16 / 10; records without a denominator drop out
    units = [(1.0, {"e": 1, "r": 1}), (3.0, {"e": 0, "r": 1}), (9.0, {"e": 1, "r": 0})]
    lo, hi = est.wilson_neff(units, "e", "r")
    p, n = 0.25, 1.6
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    assert (lo, hi) == pytest.approx((max(0, c - h), min(1, c + h)))
    assert est.wilson_neff([(1.0, {"e": 1, "r": 0})], "e", "r") is None
    assert est.wilson_neff([(1.0, {"e": 0, "r": 1})] * 2, "e", "r")[0] == 0.0
    assert est.wilson_neff([(1.0, {"e": 1, "r": 1})] * 2, "e", "r")[1] == 1.0


def test_rao_wu_resamples_within_stratum_with_the_finite_population_correction():
    # negatives: one fabricated packet of two (N_h = 6, census phase 1): n_h - 1 = 1 draw, with
    # lambda = sqrt(1 - 2/6): weights 1 - lambda or 1 + lambda
    rows = [{"stratum": "neg/x", "key": "2"}, {"stratum": "neg/x", "key": "4"}]
    w = {"2": 3.0, "4": 3.0}
    counts = {"2": {"y": 1, "n": 1}, "4": {"y": 0, "n": 1}}
    spec = [("r", lambda k: True, "y", "n")]
    lo, hi = est.rao_wu(rows, w, counts, spec, {"neg/x": 1.0}, b=200)["r"]
    lam = (1 - 2 / 6) ** 0.5
    assert lo == pytest.approx((1 - lam) / 2)
    assert hi == pytest.approx((1 + lam) / 2)


def test_rao_wu_keeps_a_one_record_stratum_and_drops_empty_shares():
    rows = [{"stratum": "neg/x", "key": "1"}, {"stratum": "neg/y", "key": "2"}]
    counts = {"1": {"y": 1, "n": 1}, "2": {"y": 0, "n": 1}}
    specs = [("r", lambda k: True, "y", "n"), ("none", lambda k: False, "y", "n")]
    ci = est.rao_wu(rows, {"1": 1.0, "2": 1.0}, counts, specs, {"neg/x": 1.0, "neg/y": 1.0}, b=20)
    assert ci == {"r": [0.5, 0.5], "none": None}


def test_two_phase_bootstrap_moves_main_weights():
    rows = [
        {"stratum": "panel/a", "key": "1"},
        {"stratum": "panel/a", "key": "2"},
        {"stratum": "panel/b", "key": "3"},
        {"stratum": "panel/b", "key": "4"},
    ]
    w = {"1": 10.0, "2": 10.0, "3": 10.0, "4": 10.0}
    counts = {
        "1": {"y": 1, "n": 1},
        "2": {"y": 1, "n": 1},
        "3": {"y": 0, "n": 1},
        "4": {"y": 0, "n": 1},
    }
    spec = [("m", lambda k: True, "y", "n")]
    # stratum a all 1, stratum b all 0: only the phase-1 draw of stratum sizes moves the ratio
    ci = est.rao_wu(rows, w, counts, spec, {"panel/a": 0.5, "panel/b": 0.5}, b=300)["m"]
    assert ci[0] < 0.5 < ci[1]
    ci1 = est.rao_wu(rows, w, counts, spec, {"panel/a": 1.0, "panel/b": 1.0}, b=300)["m"]
    assert ci1 == pytest.approx([0.5, 0.5])


def test_two_phase_bootstrap_matches_a_hand_written_reference():
    # referee: the phase-1 multinomial draw of stratum sizes, then Rao-Wu n_h - 1 draws without
    # the finite-population correction, written out for one seed
    import random

    rows = [{"stratum": h, "key": f"{h}{i}"} for h in ("panel/a", "panel/b") for i in range(3)]
    w = {r["key"]: 4.0 if r["stratum"] == "panel/a" else 2.0 for r in rows}
    counts = {r["key"]: {"y": i % 2, "n": 1} for i, r in enumerate(rows)}
    pi = {"panel/a": 0.5, "panel/b": 0.5}
    got = est.rao_wu(rows, w, counts, [("m", lambda k: True, "y", "n")], pi, b=200, seed=7)["m"]
    rng = random.Random(7)
    by = {"panel/a": [r["key"] for r in rows[:3]], "panel/b": [r["key"] for r in rows[3:]]}
    n1 = {"panel/a": 6, "panel/b": 3}  # N_h = w * n_h * pi
    vals = []
    for _ in range(200):
        pick = rng.choices(list(n1), weights=list(n1.values()), k=9)
        bw = {}
        for h, keys in by.items():
            mult = [0, 0, 0]
            for _ in range(2):
                mult[rng.randrange(3)] += 1
            for k, m in zip(keys, mult, strict=True):
                bw[k] = w[k] * pick.count(h) / n1[h] * 3 / 2 * m
        vals.append(sum(bw[k] * counts[k]["y"] for k in bw) / sum(bw.values()))
    vals.sort()
    assert got == [vals[5], vals[194]]


def test_the_bootstrap_size_and_seed_are_those_of_the_committed_results():
    # the bootstrap the committed results were made with
    assert (est.B, est.SEED, est.RARE_MIN) == (2000, 15, 10)


def test_counts_a_record_does_not_hold_are_zero():
    no_event = [{"records": 1}] * 15 + [{"e": 1, "records": 1}] * 15  # 15 of 30
    assert not est.is_rare(no_event, "e", "records")
    no_record = [{"e": 1}] * 15 + [{"e": 1, "records": 1}] * 15 + [{"e": 0, "records": 1}] * 15
    assert est.is_rare(
        no_record, "e", "records"
    )  # 30 events among the 30 records with a denominator
    units = [(1.0, {"r": 1}), (1.0, {"e": 1, "r": 1}), (1.0, {"e": 1})]
    assert est.wilson_neff(units, "e", "r") == est.wilson_neff(
        [(1.0, {"e": 0, "r": 1}), (1.0, {"e": 1, "r": 1})], "e", "r"
    )


def test_rao_wu_matches_a_hand_written_reference_over_mixed_strata():
    # referee: two phase-1 strata (pi < 1: multinomial phase-1 sizes, Rao-Wu without the
    # finite-population correction), one census stratum (Rao-Wu with lambda = sqrt(1 - n/N))
    # and a one-record phase-1 stratum (no Rao-Wu draw), one share over all of them, written out
    import random

    sizes = {"panel/a": 8, "panel/b": 6, "neg/c": 5, "panel/d": 1}
    wh = {"panel/a": 3.0, "panel/b": 5.0, "neg/c": 2.0, "panel/d": 4.0}
    pi = {"panel/a": 0.25, "panel/b": 0.5, "neg/c": 1.0, "panel/d": 0.5}
    rows = [{"stratum": h, "key": f"{h}{i}"} for h, n in sizes.items() for i in range(n)]
    w = {r["key"]: wh[r["stratum"]] for r in rows}
    counts = {r["key"]: {"y": (i * 7) % 5, "n": 1 + i % 3} for i, r in enumerate(rows)}
    spec = [("m", lambda k: True, "y", "n")]
    got = est.rao_wu(rows, w, counts, spec, pi, b=400, seed=11)["m"]
    rng = random.Random(11)
    n1 = {"panel/a": 6, "panel/b": 15, "panel/d": 2}  # N_h = w * n_h * pi
    vals = []
    for _ in range(400):
        pick = rng.choices(list(n1), weights=list(n1.values()), k=23)
        bw = {}
        for h, n in sizes.items():
            keys = [f"{h}{i}" for i in range(n)]
            scale = pick.count(h) / n1[h] if h in n1 else 1.0
            if n == 1:
                bw[keys[0]] = w[keys[0]] * scale
                continue
            mult = dict.fromkeys(keys, 0)
            for _ in range(n - 1):
                mult[keys[rng.randrange(n)]] += 1
            lam = 1.0 if h in n1 else math.sqrt(1 - n / (w[keys[0]] * n))
            for k in keys:
                bw[k] = w[k] * scale * (1 - lam + lam * n / (n - 1) * mult[k])
        vals.append(
            sum(bw[k] * counts[k]["y"] for k in bw) / sum(bw[k] * counts[k]["n"] for k in bw)
        )
    vals.sort()
    assert len(set(vals)) > 300
    assert got == [vals[10], vals[389]]
