import json

from trenitmix.eval.panel.parse import parse_blind, parse_verify

C = {"type": "self_commitment", "person": "Ece", "text": "x", "turns": [5]}
B1 = {"commitments": [C], "decisions": [{"type": "substantive", "text": "y", "turns": [4]}]}
S = {"support": "supported", "elsewhere": [], "type_ok": True}


def test_blind_ok_and_fenced():
    assert parse_blind(json.dumps(B1)) == (B1, [])
    assert parse_blind("```json\n" + json.dumps(B1) + "\n```") == (B1, [])


def test_blind_problems():
    for bad in (
        {"commitments": [{**C, "type": "task"}], "decisions": []},
        {"commitments": [{**C, "turns": ["5"]}], "decisions": []},
        {"commitments": [{**C, "turns": []}], "decisions": []},
        {"commitments": [], "decisions": [{"type": "deferral", "text": "y", "turns": [1]}]},
        {"commitments": []},
    ):
        obj, problems = parse_blind(json.dumps(bad))
        assert obj is None and problems
    assert parse_blind("bilmiyorum") == (None, ["not a JSON object"])


def test_verify_ok():
    content = json.dumps({"items": [{"id": "a/0", **S}, {"id": "b/0", **S}]})
    assert parse_verify(content, ["a/0", "b/0"]) == ({"a/0": S, "b/0": S}, [])


def test_verify_missing_unknown_duplicate():
    content = json.dumps({"items": [{"id": "a/0", **S}, {"id": "a/0", **S}, {"id": "zz", **S}]})
    votes, problems = parse_verify(content, ["a/0", "b/0"])
    assert votes == {"a/0": None, "b/0": None} and len(problems) == 3


def test_verify_bad_values_void_the_vote():
    for bad in (
        {**S, "support": "yes"},
        {**S, "elsewhere": ["3"]},
        {**S, "elsewhere": [True]},  # a bool is an int in Python
        {**S, "elsewhere": [0]},
        {**S, "type_ok": "true"},
        {**S, "type_ok": 1},  # 1 == True, so membership in (True, False, None) would let it in
    ):
        votes, problems = parse_verify(json.dumps({"items": [{"id": "a/0", **bad}]}), ["a/0"])
        assert votes == {"a/0": None} and problems


def test_verify_not_json():
    assert parse_verify("Hepsi doğru.", ["a/0"]) == (None, ["not a JSON object"])
