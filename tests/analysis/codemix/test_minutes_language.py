import json
import sys

import pytest

from trenitmix.core.files import ROOT

sys.path.insert(0, str(ROOT / "analysis" / "codemix"))

import minutes_language as ml


def test_term_stems_strip_suffixes():
    stems = ml.term_stems("Deploy'u yarın yapalım, rollback planı ve pipeline'ı hazır olsun.")
    assert stems == ["deploy", "rollback", "pipeline"]
    assert ml.term_stems("Yarın toplantı yapalım.") == []


def write(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), "utf-8")


def test_compute_counts_d1_passing_items_without_quotes(tmp_path):
    quote = [{"turn": 1, "quote": "Merge the release branch and review the hotfix"}]
    minutes = {
        "summary": [
            {
                "text": "Deploy ve rollback planı backend için konuşuldu, PR'ı da açılacak.",
                "evidence": quote,
            }
        ],
        "decisions": [],
        "actions": [{"owner": "Ali", "task": "Review the pipeline and merge the branch"}],
        "follow_ups": [],
        "open_questions": [{"text": ""}],
        # English function words count in the clean view (they are left out of the content view)
        "risks": [{"text": "Karar PM'e iletilecek."}, {"text": "Yarın the and of"}],
    }
    write(
        tmp_path / ml.CHECKS,
        [
            {"seed_id": "a", "checks": {"D1": []}},
            {"seed_id": "b", "checks": {"D1": ["follow_ups/1: person must be non-empty text"]}},
            {"seed_id": "c", "checks": {"D1": []}},
        ],
    )
    write(
        tmp_path / ml.CORPUS,
        [
            {
                "seed_id": "a",
                "transcript": "[Ali-Backend Dev]: Deploy'u yarın yapalım, pipeline hazır.\n\n"
                "[Can-Vendor PM]: Tamam.",
            },
            {"seed_id": "b", "transcript": "[Ece-QA]: Merge the branch."},
            {"seed_id": "c", "transcript": "[Ece-QA]: Tamam."},
        ],
    )
    write(
        tmp_path / ml.MINUTES,
        [
            {"seed_id": "a", "minutes": minutes},
            {"seed_id": "b", "minutes": {"risks": [{"text": "Merge the branch"}]}},  # D1 fails
            {"seed_id": "c", "minutes": None},  # no parsable minutes
        ],
    )
    res = ml.compute(tmp_path)
    # items: the summary (tr), the action (en), two risks (tr, en); the empty question is none
    assert res["items"] == 4
    assert res["tr_dominant"] == pytest.approx(2 / 4)
    # stems deploy, rollback, backend, pr, review, pipeline, merge, branch, pm; the dialogue has
    # deploy and pipeline ("PM" is only in a speaker tag, which is no turn text)
    assert (res["terms"], res["terms_in_dialogue"]) == (9, pytest.approx(2 / 9))
