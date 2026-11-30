import json
from pathlib import Path

from trenitmix.core.definitions import DEFINITIONS
from trenitmix.core.turns import numbered
from trenitmix.eval.panel.render import BLIND, VERIFY, blind_messages, verify_messages, verify_view

GOLDEN = Path(__file__).parent / "golden"
EX = json.loads(
    (Path(__file__).parents[2] / "core" / "golden" / "minutes_v2_example.json").read_text("utf-8")
)
TURNS = numbered(EX["transcript"], EX["roles"])["turns"]


def test_prompts_match_golden_and_carry_the_definitions():
    # A deliberate prompt change updates the golden in the same commit.
    assert BLIND == (GOLDEN / "blind.txt").read_text("utf-8")
    assert VERIFY == (GOLDEN / "verify.txt").read_text("utf-8")
    for p in (BLIND, VERIFY):
        assert DEFINITIONS in p and "$" not in p


def test_blind_sees_only_the_transcript():
    system, user = blind_messages(TURNS)
    assert system["content"] == BLIND
    assert [t["turn"] for t in json.loads(user["content"])] == [1, 2, 3, 4, 5, 6]
    assert "Pipeline'a approval gate eklemek" not in user["content"]


def test_verify_view_lists_the_evidenced_items():
    view = verify_view(EX["minutes"])
    assert [v["id"] for v in view] == [
        "summary/0", "summary/1", "decisions/0", "actions/0", "follow_ups/0", "open_questions/0",
    ]  # fmt: skip
    act = view[3]
    assert act == {
        "id": "actions/0",
        "section": "actions",
        "type": "assignment",
        "owner": "Ece",
        "time": "cuma gününe kadar",
        "text": "Pipeline'a approval gate eklemek",
        "evidence": EX["minutes"]["actions"][0]["evidence"],
    }
    assert "type" not in view[0] and view[4]["person"] == "Mert"


def test_verify_messages_carry_transcript_and_items():
    user = verify_messages(TURNS, EX["minutes"])[1]["content"]
    head, _, tail = user.partition("\n\nTUTANAK MADDELERİ:\n")
    assert head.startswith("TRANSKRİPT:\n")
    assert "cuma gününe kadar" in tail  # Turkish letters as they are, not \u escapes
    assert json.loads(tail)[0]["id"] == "summary/0"
