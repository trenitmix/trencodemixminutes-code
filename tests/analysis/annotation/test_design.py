import json
import sys

import pytest

from trenitmix.core.files import ROOT

sys.path.insert(0, str(ROOT / "analysis" / "annotation"))

import design


def entry(pos, stratum, role="single"):
    # the shape of a results/annotation/packets_v1.json queue entry
    return {
        "pos": pos,
        "seed_id": f"s{pos}",
        "stratum": stratum,
        "packet": "content",
        "role": role,
        "reserve": False,
    }


def manifest():
    strata = {
        "neg/discussion_only": {"N": 7, "target": 2},
        "panel/d1pass/pm0": {"N": 9, "target": 3},
    }
    queue = [
        entry(1, "panel/d1pass/pm0", "overlap"),
        entry(2, "neg/discussion_only", "overlap"),
        entry(3, "panel/d1pass/pm0"),
        entry(4, "panel/d1pass/pm0", "overlap"),
        entry(5, "neg/discussion_only", "overlap"),  # beyond limit=4: not counted
    ]
    return {"strata": strata, "queue": queue}


def test_sample_counts_the_queue_prefix():
    res = design.sample(manifest(), limit=4)
    assert res["frame"] == {
        "strata": {"neg/discussion_only": 7, "panel/d1pass/pm0": 9},
        "main": 9,
        "negatives": 7,
    }
    assert res["limit"] == 4
    assert res["sample"] == {
        "strata": {"neg/discussion_only": 1, "panel/d1pass/pm0": 3},
        "main": 3,
        "negatives": 1,
    }
    assert res["overlap"] == {"all": 3, "main": 2, "negatives": 1}


def page_dir(tmp_path, html="<script>const DIL2 = 2;</script>"):
    # the shapes of the page build's assign.json, pilot.json, dil.json and index.html
    (tmp_path / "assign.json").write_text(
        json.dumps(
            {
                "seed": 1,
                "annotators": {"1": ["1", "2b"], "2": ["2"], "3": ["3"]},
                "pairs": {"1-2": 1, "1-3": 0, "2-3": 2},
            }
        )
    )
    (tmp_path / "pilot.json").write_text(json.dumps([{"key": "p1"}, {"key": "p2"}]))
    (tmp_path / "dil.json").write_text(json.dumps([{"key": "d1"}, {"key": "d2"}, {"key": "d3"}]))
    (tmp_path / "index.html").write_text(html)
    return tmp_path


def test_page(tmp_path):
    assert design.page(page_dir(tmp_path)) == {
        "annotators": 3,
        "pair_min": 0,
        "pair_max": 2,
        "pilot": 2,
        "lang": 3,
        "lang_second": 2,
    }


def test_page_without_dil2_stops(tmp_path):
    with pytest.raises(SystemExit):
        design.page(page_dir(tmp_path, html="<script></script>"))


def plant(key, section, kind="content"):
    # the shape of a results/annotation/planted_v2.json item (fields the count reads)
    return {"key": key, "kind": kind, "id": f"{section}/1", "section": section, "at": 1}


def test_plants_count_the_labelled_prefix_by_section_and_overlap():
    planted = {
        "items": [
            plant("1", "follow_ups"),  # overlap record
            plant("3", "actions"),
            plant("4", "follow_ups"),  # overlap record
            plant("5", "actions"),  # beyond limit=4: not counted
        ]
    }
    res = design.plants(manifest(), planted, limit=4)
    assert res == {"all": 3, "actions": 1, "follow_ups": 2, "overlap": 2}


def test_a_plant_of_another_kind_in_the_labelled_prefix_stops():
    with pytest.raises(SystemExit):
        design.plants(manifest(), {"items": [plant("2", "actions", kind="owner")]}, limit=4)
    # outside the prefix it is not read
    assert (
        design.plants(manifest(), {"items": [plant("5", "actions", kind="owner")]}, limit=4)["all"]
        == 0
    )
