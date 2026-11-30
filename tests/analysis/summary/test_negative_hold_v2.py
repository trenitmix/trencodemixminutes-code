import json
import sys

import pytest

from trenitmix.core.files import ROOT

sys.path.insert(0, str(ROOT / "analysis" / "summary"))

import negative_hold_v2 as nh

from trenitmix.core.minutes_v2 import SECTIONS

ACT = {"owner": "Mert", "task": "x", "type": "self_commitment", "time": None, "evidence": []}
DEC = {"text": "x", "type": "substantive", "evidence": []}


def test_profiles_read_the_minutes_sections():
    assert nh.holds_minutes("discussion_only", {"actions": [], "decisions": []})
    assert not nh.holds_minutes("discussion_only", {"actions": [], "decisions": [DEC]})
    assert nh.holds_minutes("decisions_only", {"actions": [], "decisions": [DEC]})
    assert not nh.holds_minutes("decisions_only", {"actions": [ACT], "decisions": []})
    assert nh.holds_minutes("decisions_and_actions", {"actions": [ACT]})
    assert not nh.holds_minutes("decisions_and_actions", {"actions": [], "decisions": [DEC]})


def test_label():
    assert nh.holds_label("discussion_only", "HAYIR")
    assert not nh.holds_label("discussion_only", "EVET")
    assert nh.holds_label("decisions_and_actions", "EVET")
    assert not nh.holds_label("decisions_and_actions", "HAYIR")
    assert not nh.holds_label("decisions_only", None)  # no label holds nothing
    # read as generate.ground_truth.parse_verdict reads it
    assert nh.holds_label("decisions_and_actions", "Evet.")
    assert nh.holds_label("discussion_only", "**hayır**")
    assert not nh.holds_label("discussion_only", "Evet ya da hayır, emin değilim")


def minutes(**given):
    """A D1-passing record has every section, empty ones as []."""
    return {s: given.get(s, []) for s in SECTIONS}


def write(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def test_compute_needs_both_and_leaves_d1_failures_out(tmp_path):
    def rec(sid, profile, minutes, source="negatives"):
        return {"seed_id": sid, "source": source, "profile": profile, "minutes": minutes}

    none = minutes()
    write(
        tmp_path / nh.MINUTES,
        [
            rec("a", "discussion_only", none),  # held by both
            rec("b", "discussion_only", none),  # minutes hold, label does not
            rec("c", "discussion_only", minutes(actions=[ACT])),
            rec("d", "discussion_only", None),  # no minutes
            rec("e", "discussion_only", none),  # fails D1
            rec("f", "decisions_only", minutes(decisions=[DEC])),
            rec("g", "decisions_and_actions", minutes(actions=[ACT])),
            rec("h", None, none, source="main"),  # not a negative card
        ],
    )
    failed = {"e": ["follow_ups/1: person must be non-empty text"]}
    write(
        tmp_path / nh.CHECKS,
        [{"seed_id": s, "checks": {"D1": failed.get(s, [])}} for s in "abcdefgh"],
    )
    labels = {"a": "HAYIR", "b": "EVET", "c": "HAYIR", "e": "HAYIR", "f": "HAYIR", "g": "EVET"}
    write(tmp_path / nh.CORPUS, [{"seed_id": s, "has_task": labels.get(s)} for s in "abcdefgh"])
    res = nh.compute(tmp_path)
    assert res["discussion_only"] == {
        "cards": 5,
        "d1_pass": 3,
        "held": 1,
        "share": pytest.approx(1 / 3),
    }
    assert res["decisions_only"]["share"] == 1.0
    assert res["decisions_and_actions"]["share"] == 1.0
