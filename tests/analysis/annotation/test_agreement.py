import json
import sys

import pytest

from trenitmix.core.files import ROOT

sys.path.insert(0, str(ROOT / "analysis" / "annotation"))

import agreement as agr


def test_kappa_and_ac1_known_values():
    # 2x2 table: a=yes/b=yes 20, yes/no 5, no/yes 10, no/no 15
    a = [1] * 20 + [1] * 5 + [0] * 10 + [0] * 15
    b = [1] * 20 + [0] * 5 + [1] * 10 + [0] * 15
    # po = 0.7; pe(kappa) = 0.5*0.6 + 0.5*0.4 = 0.5 -> 0.4
    assert agr.kappa(a, b) == pytest.approx(0.4)
    # pi_yes = (25 + 30) / 100 = 0.55; pe = 2 * 0.55 * 0.45 / 1 = 0.495
    assert agr.ac1(a, b, (1, 0)) == pytest.approx((0.7 - 0.495) / (1 - 0.495))


def test_ac1_takes_q_from_the_scale_not_from_the_observed_classes():
    # three classes on the scale, two observed: Q - 1 = 2 divides the chance agreement
    a, b = ["x", "y", "x", "y"], ["x", "y", "y", "y"]
    pi_x, pi_y = 3 / 8, 5 / 8
    pe = (pi_x * (1 - pi_x) + pi_y * (1 - pi_y)) / 2
    assert agr.ac1(a, b, ("x", "y", "z")) == pytest.approx((0.75 - pe) / (1 - pe))
    assert agr.ac1([], [], ("x", "y")) is None


def test_ac1_of_one_observed_class_is_one():
    # both raters use one class of a two-class scale: pe = 0, AC1 = po
    assert agr.ac1(["x"] * 3, ["x"] * 3, ("x", "y")) == 1.0
    assert agr.ac1(["x", "y"], ["y", "x"], ("x", "y")) == pytest.approx(-1.0)


def test_kappa_is_undefined_when_both_raters_use_one_class():
    # pe = 1: kappa = 0/0; reported as None, not as perfect agreement
    assert agr.kappa(["ok"] * 5, ["ok"] * 5) is None
    assert agr.kappa(["ok", "wrong"], ["ok", "wrong"]) == 1.0
    assert agr.kappa([], []) is None
    assert agr.kappa(["ok", "wrong"], ["wrong", "ok"]) == pytest.approx(-1.0)


def test_majority_needs_two_votes():
    assert agr.majority(["supported", "partial", "supported"]) == "supported"
    assert agr.majority(["supported", "partial", "unsupported"]) is None
    assert agr.majority(["supported", None, None]) is None
    assert agr.majority([None, None, None]) is None
    assert agr.majority(["partial", "partial", None]) == "partial"


def test_panel_rows_reads_the_items_of_the_panel_combination(tmp_path):
    comb = "+".join(agr.MODELS)
    (tmp_path / "results/panel").mkdir(parents=True)
    (tmp_path / "results/annotation").mkdir(parents=True)
    (tmp_path / agr.HUMAN_SAMPLE).write_text(
        json.dumps({"routing": "routing.jsonl", "combination": comb})
    )
    # the shape of the panel routing rows (results/annotation/judge_votes_v1.jsonl)
    row = {
        "combination": comb,
        "seed_id": "s1",
        "kind": "item",
        "id": "summary/0",
        "route": "auto",
        "reason": "unanimous",
        "votes": {
            m: {"support": "supported", "elsewhere": [], "type_ok": None} for m in agr.MODELS
        },
    }
    rows = [row, {**row, "combination": "other", "id": "summary/1"}, {**row, "kind": "absence"}]
    (tmp_path / agr.VOTES).write_text("".join(json.dumps(r) + "\n" for r in rows))
    assert agr.panel_rows(tmp_path) == {("s1", "summary/0"): row}


def test_the_models_are_the_panel_combination_the_routing_file_names():
    hs = json.loads((ROOT / agr.HUMAN_SAMPLE).read_text(encoding="utf-8"))
    assert "+".join(agr.MODELS) == hs["combination"]


def test_two_raters_must_rate_the_same_items():
    with pytest.raises(ValueError):
        agr.kappa(["ok", "ok"], ["ok"])
    with pytest.raises(ValueError):
        agr.ac1(["ok", "ok"], ["ok"], ("ok", "wrong"))
