import copy
import sys

from trenitmix.core.files import ROOT

sys.path.insert(0, str(ROOT / "analysis" / "corpus"))

import d1_reasons as dr

# shape of data/raw/minutes_v2_full_v1/minutes_v2.jsonl rows
TURNS = [
    {
        "turn": 1,
        "name": "Deniz",
        "role": "Backend Dev",
        "text": "Başlayalım, release konuşalım.",
        "tag": "strict",
    },
    {
        "turn": 2,
        "name": "Elif",
        "role": "QA",
        "text": "Elif test planını yazsın dedik.",
        "tag": "strict",
    },
]
MINUTES = {
    "summary": [
        {"text": "Release konuşuldu.", "evidence": [{"turn": 1, "quote": "release konuşalım"}]},
        {"text": "Test planı.", "evidence": [{"turn": 2, "quote": "Test planını"}]},  # case
    ],
    "participants": [{"name": "Deniz", "role": "Backend Dev"}, {"name": "Elif", "role": "QA"}],
    "decisions": [],
    "actions": [],
    "follow_ups": [],
    "open_questions": [],
    "risks": [],
}


def row(sid, minutes=MINUTES):
    return {
        "seed_id": sid,
        "source": "main",
        "profile": None,
        "turns": TURNS,
        "minutes": copy.deepcopy(minutes) if minutes else minutes,
    }


def test_reasons_count_d1_failures_by_their_first_schema_problem():
    bad_fu = {
        **MINUTES,
        "follow_ups": [
            {
                "type": "nope",
                "person": None,
                "text": "x",
                "evidence": [{"turn": 1, "quote": "release"}],
            }
        ],
    }
    rows = [row("d", None), row("a"), row("b", bad_fu), row("c", bad_fu)]  # most common first
    r = dr.reasons(rows)
    assert r["records"] == 4 and r["fail"] == 3
    assert list(r["by_reason"].items()) == [("follow-up type outside the list", 2), ("not JSON", 1)]
    assert r["top"] == ("follow-up type outside the list", 2)


def test_quotations_are_counted_over_d1_passing_records():
    r = dr.reasons([row("a"), row("d", None)])
    assert (r["quotes"], r["quote_miss"]) == (2, 1)  # "Test planını" differs in case only
    m = copy.deepcopy(MINUTES)
    m["summary"][0]["evidence"] += [
        {"turn": 9, "quote": "x"},  # no such turn: D2's business, not counted
        {"turn": 1, "quote": "release  konuşalım"},  # whitespace only: in the turn
    ]
    r = dr.reasons([row("a", m)])
    assert (r["quotes"], r["quote_miss"]) == (3, 1)


def test_the_first_problem_names_the_reason():
    two = {
        **MINUTES,
        "actions": [
            {
                "owner": "",
                "task": "t",
                "type": "assignment",
                "time": None,
                "evidence": [{"turn": 1, "quote": "release"}],
            }
        ],
        "follow_ups": [
            {
                "type": "nope",
                "person": None,
                "text": "x",
                "evidence": [{"turn": 1, "quote": "release"}],
            }
        ],
    }
    assert dr.reasons([row("a", two)])["by_reason"] == {"empty action owner": 1}


def test_each_schema_message_has_its_reason():
    # first problems of real D1 failures in data/raw/minutes_v2_full_v1/minutes_v2.jsonl
    msgs = {
        "not a JSON object": "not JSON",
        "follow_ups/0: type must be one of hedged, unowned, meeting_chore, deferral, scheduling": (
            "follow-up type outside the list"
        ),
        "summary/2: evidence must be a list of 1-3 items": "summary evidence not 1-3 items",
        "actions/0: owner must be non-empty text": "empty action owner",
        "actions/3: type must be one of assignment, self_commitment": "action type outside the list",
        "summary: must have 2-4 sentences": "summary not 2-4 sentences",
        # "follow_ups/" alone is not enough: every part must be in the message
        "follow_ups/1: person must be non-empty text": "other",
    }
    assert {m: dr.d1_reason(m) for m in msgs} == msgs


def test_a_tie_for_the_top_reason_goes_to_the_later_name():
    r = dr.reasons([row("d", None), row("e", {**MINUTES, "summary": MINUTES["summary"][:1]})])
    assert r["by_reason"] == {"not JSON": 1, "summary not 2-4 sentences": 1}
    assert r["top"] == ("summary not 2-4 sentences", 1)
