import json
import sys

from trenitmix.core.files import ROOT
from trenitmix.select.checks_v2 import CHECKS

sys.path.insert(0, str(ROOT / "analysis" / "panel"))

import checks_rates as cr


def row(source, profile=None, **bad):
    # shape of data/raw/minutes_v2_full_v1/checks.jsonl rows (markdown left out)
    return {
        "seed_id": "x",
        "source": source,
        "profile": profile,
        "checks": {c: bad.get(c, []) for c in CHECKS},
    }


def test_d1_runs_on_every_record_and_the_rest_only_on_d1_passes():
    rows = [
        row("main"),
        row("main", D1=["summary: must have 2-4 sentences"]),  # real D1 failures: rest empty
        row("negatives", "discussion_only", D5=["actions/1: an assignment's evidence needs …"]),
    ]
    r = cr.rates(rows)
    assert r["all"]["D1"] == {"passed": 2, "run": 3, "share": 2 / 3}
    # the D1 failure is not run for D5
    assert r["all"]["D5"] == {"passed": 1, "run": 2, "share": 0.5}
    assert r["all"]["D2"] == {"passed": 2, "run": 2, "share": 1.0}
    assert list(r["all"]) == ["D1", "D2", "D3", "D4", "D5"]


def test_d8_is_over_the_negatives_that_pass_d1():
    rows = [
        row("main", D8=["y"]),  # cannot happen in real data; shows main is left out
        row("negatives", "decisions_only", D8=["actions: must be empty"]),
        row("negatives", "discussion_only"),
        row("negatives", "discussion_only", D1=["not a JSON object"], D8=["z"]),
    ]
    assert cr.rates(rows)["negatives"] == {"D8": {"passed": 1, "run": 2, "share": 0.5}}


def test_main_writes_the_rates(tmp_path, monkeypatch):
    rows = [row("main"), row("negatives", "discussion_only", D8=["discussion_only: x"])]
    path = tmp_path / cr.CHECKS
    path.parent.mkdir(parents=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    (tmp_path / "results/panel").mkdir(parents=True)
    monkeypatch.setattr(cr, "ROOT", tmp_path)
    cr.main()
    text = (tmp_path / "results/panel/checks_rates_full_v1.json").read_text(encoding="utf-8")
    assert text == json.dumps(cr.rates(rows), indent=1) + "\n"
    assert text.startswith('{\n "all": {\n  "D1": {\n   "passed": 2,')


def test_the_input_is_the_released_checks_file():
    assert cr.CHECKS == "data/raw/minutes_v2_full_v1/checks.jsonl"
