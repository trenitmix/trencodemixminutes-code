import json
from pathlib import Path

import pytest

from trenitmix.core.files import rel
from trenitmix.core.minutes_v2 import items as minutes_items
from trenitmix.eval.panel.merge import main, missed

EX = json.loads(
    (Path(__file__).parents[2] / "core" / "golden" / "minutes_v2_example.json").read_text("utf-8")
)
S = {"support": "supported", "elsewhere": [], "type_ok": True}


C = {"type": "self_commitment", "person": "Mert", "text": "x", "turns": [6]}
BT = {"commitments": [C], "decisions": []}


def test_missed_is_a_task_whose_turns_no_item_cites():
    m = {**EX["minutes"], "follow_ups": []}  # now turn 6 is cited by nothing
    blind = {"commitments": [C, {**C, "type": "hedged"}, {**C, "turns": [4, 5]}], "decisions": []}
    assert missed(blind, m) == [C]


def panel_dir(root, name, verify, blind=BT, minutes=None):
    d = root / name
    d.mkdir()
    run = {"minutes": rel(minutes or root / "m.jsonl")}
    (d / "run.json").write_text(json.dumps(run), "utf-8")
    rows = [
        {"call": "blind", "seed_id": "s1", "parsed": blind},
        {"call": "verify", "seed_id": "s1", "parsed": verify},
    ]
    (d / "panel.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), "utf-8")
    return str(d)


def test_cli_writes_each_judges_vote_and_each_possible_miss_once(tmp_path):
    rec = {"seed_id": "s1", "source": "main", "minutes": {**EX["minutes"], "follow_ups": []}}
    bad = {"seed_id": "s2", "source": "main", "minutes": {"summary": []}}  # fails D1: skipped
    mfile = tmp_path / "m.jsonl"
    mfile.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in (rec, bad)), "utf-8")
    good = {i: S for i, _ in minutes_items(rec["minutes"])}
    dirs = [panel_dir(tmp_path, n, good) for n in ("a", "b")]
    dirs.append(panel_dir(tmp_path, "c", None))  # its verification answer was not JSON
    out = tmp_path / "merge"
    main([str(out), "--minutes", str(mfile), "--panel", *dirs])
    rows = [json.loads(x) for x in (out / "routing.jsonl").read_text("utf-8").splitlines()]
    assert {(r["combination"], r["seed_id"]) for r in rows} == {("a+b+c", "s1")}
    item = [r for r in rows if r["kind"] == "item"]
    assert [r["id"] for r in item] == list(good)
    assert item[0]["votes"] == {"a": S, "b": S, "c": None}
    # all three blind answers hold the same uncited commitment (turn 6): one row, first judge
    assert [r["votes"] for r in rows if r["kind"] == "missed"] == [{"a": C}]


def test_cli_refuses_panels_run_on_other_minutes(tmp_path):
    # Item ids are positional (actions/0): votes on other minutes would attach to other items.
    rec = {"seed_id": "s1", "minutes": EX["minutes"]}
    mfile = tmp_path / "m.jsonl"
    mfile.write_text(json.dumps(rec, ensure_ascii=False) + "\n", "utf-8")
    good = {i: S for i, _ in minutes_items(EX["minutes"])}
    dirs = [panel_dir(tmp_path, n, good) for n in ("a", "b")]
    dirs.append(panel_dir(tmp_path, "c", good, minutes=tmp_path / "other.jsonl"))
    with pytest.raises(SystemExit, match="c"):
        main([str(tmp_path / "merge"), "--minutes", str(mfile), "--panel", *dirs])
