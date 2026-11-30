import json
import sys

import pytest

from trenitmix.core.files import ROOT

sys.path.insert(0, str(ROOT / "analysis" / "codemix" / "validation"))
sys.path.insert(0, str(ROOT / "analysis" / "codemix"))

import suffix_eval
from gold import Tok

# One TurEngMix post: split() is judged only where m5 uses it, on tagger-tr words without an
# apostrophe. platform is more frequent in English than in Turkish, internet is not.
DOC = [
    Tok("turntablea", True, "other", True, False),  # mixed, split() finds it
    Tok("mixler", False, "other", True, False),  # mixed, split() misses it
    Tok("toplantı'da", False, "tr", False, False),  # tagger tr, apostrophe: not split()'s case
    Tok("the", False, "en", False, False),  # tagger en: not split()'s case
    Tok("ve/ya", False, "tr", False, False),  # two words for the tagger: left out
    Tok("platformdur", False, "tr", False, False),  # wrong hit, loan stem
    Tok("internette", False, "tr", False, False),  # wrong hit
    Tok("toplantı", False, "tr", False, False),
]


def test_counts_only_split_cases(tmp_path, monkeypatch):
    monkeypatch.setattr(suffix_eval.gold, "turengmix", lambda: [DOC])
    monkeypatch.setattr(suffix_eval, "ROOT", tmp_path)
    suffix_eval.main()
    res = json.loads((tmp_path / "results/codemix/validation/suffix_eval.json").read_text())
    r = res["turengmix"]
    assert r["counts"] == {
        "gold_mixed": 2,
        "gold_tr": 3,
        "hit_gold_mixed": 1,
        "hit_gold_tr": 2,
        "hit_gold_tr_loanstem": 1,
    }
    assert r["recall"] == 0.5
    assert r["precision"] == pytest.approx(1 / 3)
    assert r["precision_without_loan_stems"] == 0.5
