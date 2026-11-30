import copy
import json
from pathlib import Path

import pytest

from trenitmix.core.minutes_v2 import items, parse_json, schema_problems, to_markdown

GOLDEN = Path(__file__).parent / "golden"
EX = json.loads((GOLDEN / "minutes_v2_example.json").read_text("utf-8"))
MIN = EX["minutes"]


def broken(path, value):
    """A copy of MIN with the field at path replaced by value."""
    m = copy.deepcopy(MIN)
    *head, last = path
    target = m
    for k in head:
        target = target[k]
    target[last] = value
    return m


def test_the_example_is_valid():
    assert schema_problems(MIN) == []


def test_parse_json_takes_a_fenced_answer():
    s = json.dumps(MIN, ensure_ascii=False)
    assert parse_json(s) == MIN
    assert parse_json("```json\n" + s + "\n```") == MIN
    assert parse_json("İşte tutanak:\n" + s) is None
    assert parse_json("[]") is None
    assert parse_json("") is None and parse_json(None) is None


@pytest.mark.parametrize(
    "path,value",
    [
        (("summary",), MIN["summary"][:1]),  # one sentence
        (("decisions", 0, "type"), "deferral"),
        (("actions", 0, "type"), "hedged"),
        (("actions", 0, "time"), "2026-10-23"),
        (("actions", 0, "evidence"), []),
        (("actions", 0, "evidence", 0, "turn"), "4"),
        (("actions", 0, "evidence", 0, "turn"), 0),
        (("actions", 0, "evidence", 0, "turn"), True),
        (("actions", 0, "evidence", 0, "quote"), " "),
        (("actions", 0, "owner"), ""),
        (("follow_ups", 0, "type"), "assignment"),
        (("risks",), ["Onay adımı deploy'u yavaşlatabilir."]),  # the v1 [str] form
        (("open_questions",), ["Neden?"]),
        (("participants", 0, "role"), ""),
    ],
)
def test_schema_problems_name_the_broken_field(path, value):
    assert schema_problems(broken(path, value)) != []


def test_four_evidence_items_are_too_many():
    ev = MIN["actions"][0]["evidence"]
    assert schema_problems(broken(("actions", 0, "evidence"), ev + ev)) != []


def test_a_missing_or_extra_section_or_key_is_refused():
    m = copy.deepcopy(MIN)
    del m["risks"]
    assert schema_problems(m) != []
    assert schema_problems({**MIN, "has_task": "EVET"}) != []
    m = copy.deepcopy(MIN)
    m["actions"][0]["deadline"] = "cuma"
    assert schema_problems(m) != []
    assert schema_problems(None) == ["not a JSON object"]


def test_nullable_and_empty_fields():
    assert schema_problems(broken(("actions", 0, "time"), None)) == []
    assert schema_problems(broken(("follow_ups", 0, "person"), None)) == []
    assert schema_problems(broken(("participants", 0, "name"), "")) == []


def test_items_are_the_evidenced_ones_with_ids():
    assert [i for i, _ in items(MIN)] == [
        "summary/0",
        "summary/1",
        "decisions/0",
        "actions/0",
        "follow_ups/0",
        "open_questions/0",
    ]


def test_markdown_matches_golden():
    assert to_markdown(MIN) == (GOLDEN / "minutes_v2_example.md").read_text("utf-8")


def test_markdown_without_time_or_person():
    md = to_markdown(broken(("actions", 0, "time"), None))
    assert "- [ ] **Sahip:** Ece — **Görev:** Pipeline'a approval gate eklemek\n" in md
    md = to_markdown(broken(("follow_ups", 0, "person"), None))
    assert "- Audit log formatına bakabilir.\n" in md
    md = to_markdown(broken(("participants", 2, "name"), ""))
    assert "- Security\n" in md
