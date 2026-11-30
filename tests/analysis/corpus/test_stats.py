import json
import sys

from trenitmix.core.files import ROOT
from trenitmix.core.minutes_v2 import SECTIONS

sys.path.insert(0, str(ROOT / "analysis" / "corpus"))

import stats as st


def turn(n, name, role, text):
    return {"turn": n, "name": name, "role": role, "text": text, "tag": "strict"}


# shape of data/raw/minutes_v2_full_v1/minutes_v2.jsonl rows
TURNS = [
    turn(1, "Selin", "BA", "Arkadaşlar başlıyoruz."),
    turn(2, "Mert", "Architect", "Deploy'u yarın yaparım."),
    turn(3, "Selin", "BA", "Tamam, API/CI hazır."),  # split_words: 4 words, str.split: 3
]
ITEM = {"text": "x", "evidence": [{"turn": 1, "quote": "başlıyoruz"}]}
ACT = {"owner": "Mert", "task": "a", "type": "self_commitment", "time": None, "evidence": []}


def minutes(**given):
    return {s: given.get(s, []) for s in SECTIONS}


ROW = {
    "seed_id": "a",
    "source": "main",
    "profile": None,
    "turns": TURNS,
    "minutes": minutes(
        summary=[ITEM, ITEM],  # not counted: the summary is one paragraph
        participants=[{"name": "Selin", "role": "BA"}, {"name": "Mert", "role": "Architect"}],
        decisions=[ITEM],
        actions=[ACT, ACT],
        risks=[ITEM],
    ),
}


def test_record_features_count_words_turns_speakers_and_items():
    f = st.features(ROW)
    assert (f["turns"], f["speakers"], f["words"]) == (3, 2, 9)
    assert {k: f[k] for k in st.COUNTED} == {
        "decisions": 1,
        "actions": 2,
        "follow_ups": 0,
        "open_questions": 0,
        "risks": 1,
    }


def test_a_speaker_is_a_name_and_a_role():
    nameless = [turn(1, None, "CTO", "Başlayalım."), turn(2, None, "Tech Lead", "Olur.")]
    same_role = [turn(1, "Ali", "QA", "Başlayalım."), turn(2, "Ece", "QA", "Olur.")]
    assert st.features({**ROW, "turns": nameless})["speakers"] == 2
    assert st.features({**ROW, "turns": same_role})["speakers"] == 2


def test_summary_gives_mean_median_and_range():
    s = st.summarise([1, 2, 3, 10])
    assert s == {"mean": 4.0, "median": 2.5, "min": 1, "max": 10}


def test_a_record_whose_minutes_did_not_parse_has_no_items():
    f = st.features({**ROW, "minutes": None})
    assert f["turns"] == 3 and f["actions"] is None


def test_compute_groups_main_and_negatives(tmp_path):
    neg = {**ROW, "seed_id": "b", "source": "negatives", "profile": "discussion_only"}
    rows = [ROW, {**ROW, "seed_id": "c", "minutes": None}, neg]
    path = tmp_path / st.MINUTES
    path.parent.mkdir(parents=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    res = st.compute(tmp_path)
    assert (res["main"]["records"], res["negatives"]["records"]) == (2, 1)
    assert res["main"]["turns"] == {"mean": 3, "median": 3.0, "min": 3, "max": 3}
    assert res["main"]["words"] == {"mean": 9, "median": 9.0, "min": 9, "max": 9}
    assert res["main"]["actions"] == {"mean": 2, "median": 2, "min": 2, "max": 2}  # c has none
    assert res["negatives"]["follow_ups"]["max"] == 0
