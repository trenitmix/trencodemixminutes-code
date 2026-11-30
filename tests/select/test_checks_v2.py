import copy
import json
from pathlib import Path

import pytest

from trenitmix.core.turns import numbered
from trenitmix.select.checks_v2 import CHECKS, main, run

EX = json.loads(
    (Path(__file__).parents[1] / "core" / "golden" / "minutes_v2_example.json").read_text("utf-8")
)
MIN = EX["minutes"]
TURNS = numbered(EX["transcript"], EX["roles"])["turns"]


def edit(f):
    m = copy.deepcopy(MIN)
    f(m)
    return m


def failing(m, profile=None, turns=TURNS):
    return [k for k, v in run(m, turns, profile).items() if v]


def only(**sections):
    """A minimal valid minutes object over other turns: two summary sentences on turn 1."""
    s = {"text": "a", "evidence": [{"turn": 1, "quote": sections.pop("quote")}]}
    empty = {k: [] for k in ("decisions", "actions", "follow_ups", "open_questions", "risks")}
    return {"summary": [s, s], **empty, **sections}


def test_the_example_passes_every_check():
    assert run(MIN, TURNS, None) == {k: [] for k in CHECKS}


def test_a_schema_failure_stops_the_other_checks():
    res = run({**MIN, "risks": ["x"]}, TURNS, None)
    assert res["D1"] and all(res[k] is None for k in CHECKS[1:])
    assert run(None, TURNS, None)["D1"] == ["not a JSON object"]


def test_d2_turn_out_of_range():
    m = edit(lambda m: m["risks"].append({"text": "x", "evidence": [{"turn": 99, "quote": "x"}]}))
    assert failing(m) == ["D2"]


def test_d3_quote_must_be_verbatim_but_spacing_is_ignored():
    m = edit(lambda m: m["decisions"][0]["evidence"][0].update(quote="onay  adımıyla\ngidiyoruz"))
    assert failing(m) == []
    m = edit(lambda m: m["decisions"][0]["evidence"][0].update(quote="onay adımı ile gidiyoruz"))
    assert failing(m) == ["D3"]


def test_d3_quote_must_be_in_its_own_turn():
    m = edit(lambda m: m["decisions"][0]["evidence"][0].update(turn=3))
    assert failing(m) == ["D3"]


def test_d4_owner_must_speak_or_be_named_in_the_evidence():
    m = edit(lambda m: m["actions"][0].update(owner="Mert"))
    assert "D4" in failing(m)


def test_d4_owner_named_in_capitals():
    assert failing(edit(lambda m: m["actions"][0].update(owner="ECE"))) == []


def test_turkish_dotless_i_in_owner_names():
    turns = numbered("[Işıl-PM]: İndeksi ben eklerim.\n", ["PM"])["turns"]
    act = {
        "owner": "IŞIL",
        "task": "İndeks eklemek",
        "type": "self_commitment",
        "time": None,
        "evidence": [{"turn": 1, "quote": "İndeksi ben eklerim"}],
    }
    m = only(quote="İndeksi", participants=[{"name": "Işıl", "role": "PM"}], actions=[act])
    assert failing(m, turns=turns) == []


def test_d5_silent_acceptance_needs_only_the_assignment_turn():
    # Unopposed assignment counts as accepted: turn 4 alone.
    m = edit(lambda m: m["actions"][0].update(evidence=m["actions"][0]["evidence"][:1], time=None))
    assert failing(m) == []


def test_d5_assignment_needs_the_turn_where_someone_else_gives_the_work():
    m = edit(lambda m: m["actions"][0].update(evidence=m["actions"][0]["evidence"][1:]))
    assert failing(m) == ["D5"]


def test_d5_does_not_apply_to_self_commitment():
    m = edit(
        lambda m: m["actions"][0].update(
            type="self_commitment", evidence=m["actions"][0]["evidence"][1:]
        )
    )
    assert failing(m) == []


def test_d6_time_must_be_in_a_quote():
    assert failing(edit(lambda m: m["actions"][0].update(time="haftaya"))) == ["D6"]


def test_d7_participants_are_the_speakers():
    assert failing(edit(lambda m: m["participants"].pop())) == ["D7"]
    extra = {"name": "Zeynep", "role": "PM"}
    assert failing(edit(lambda m: m["participants"].append(extra))) == ["D7"]


def test_d7_ignores_chorus_and_counts_nameless_by_role():
    turns = numbered("[Ali-PM]: Başlayalım.\n[CTO]: Olur.\n[Hepsi]: Tamam!\n", ["PM", "CTO"])
    people = [{"name": "Ali", "role": "PM"}, {"name": "", "role": "CTO"}]
    assert run(only(quote="Başlayalım", participants=people), turns["turns"], None)["D7"] == []
    assert failing(only(quote="Başlayalım", participants=people[:1]), turns=turns["turns"]) == [
        "D7"
    ]


@pytest.mark.parametrize(
    "profile,expected",
    [
        ("discussion_only", ["D8"]),
        ("decisions_only", ["D8"]),
        ("decisions_and_actions", []),
        (None, []),
    ],
)
def test_d8_negative_profiles(profile, expected):
    assert failing(MIN, profile) == expected


def test_d8_decisions_only_allows_decisions():
    m = edit(lambda m: m.update(actions=[]))
    assert failing(m, "decisions_only") == []
    assert failing(m, "discussion_only") == ["D8"]


def test_cli_writes_checks_and_markdown(tmp_path):
    good = {"seed_id": "s1", "source": "main", "profile": None, "turns": TURNS, "minutes": MIN}
    bad = {**good, "seed_id": "s2", "profile": "discussion_only", "minutes": None}
    src = tmp_path / "m.jsonl"
    src.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in (good, bad)), "utf-8")
    out = tmp_path / "c.jsonl"
    main([str(src), str(out)])
    rows = [json.loads(x) for x in out.read_text("utf-8").splitlines()]
    assert rows[0]["checks"] == {k: [] for k in CHECKS}
    assert rows[0]["markdown"].startswith("## Özet\n")
    assert rows[1]["checks"]["D1"] == ["not a JSON object"] and rows[1]["markdown"] is None
    with pytest.raises(SystemExit):
        main([str(src), str(out)])  # never overwrites
