import sys

from trenitmix.core.files import ROOT

sys.path.insert(0, str(ROOT / "analysis" / "annotation"))

import judge_votes as jv


def test_votes_keep_the_item_rows_of_the_combination_on_the_labelled_records():
    hs = {"routing": "data/raw/routing.jsonl", "combination": "a+b+c"}
    manifest = {"queue": [{"pos": 1, "seed_id": "s1"}, {"pos": 2, "seed_id": "s2"}]}
    # the shape of the panel routing rows (results/annotation/judge_votes_v1.jsonl)
    row = {"combination": "a+b+c", "seed_id": "s1", "kind": "item", "id": "summary/0"}
    rows = [
        row,
        {**row, "id": "actions/0"},
        {**row, "seed_id": "s2"},  # queue position 2: past the limit below
        {**row, "combination": "a+b"},  # another judge combination
        {**row, "kind": "missed"},  # not an item row
    ]
    assert jv.votes(hs, manifest, rows, limit=1) == [row, {**row, "id": "actions/0"}]
    assert len(jv.votes(hs, manifest, rows, limit=2)) == 3


def test_the_limit_is_the_estimators():
    import estimates_v4 as e4

    assert jv.LIMIT == e4.LIMIT
