import json
import sys
from collections import Counter

import pytest

from trenitmix.codemix.refine import triples
from trenitmix.core.files import ROOT

sys.path.insert(0, str(ROOT / "analysis" / "codemix"))

import gold
import m5
from gold import Tok


def test_doc_counts_leave_acronyms_out():
    doc = [
        triples("Deploy'u yarın deploy ettik, testleri yaptık."),
        triples("PR'ı açtım, pipeline hazır."),
    ]
    assert m5.doc_counts(doc) == Counter(
        {
            ("suffix", True): 1,  # deploy'u
            ("light_verb", False): 1,  # deploy ettik
            ("suffix", False): 1,  # testleri
            ("bare", False): 1,  # pipeline; PR'ı is an acronym
        }
    )


def test_gold_strategies():
    words = ["deployu", "deploy'u", "deploy", "ettik", "toplantı"]
    labels = ["mixed", "mixed", "en", "tr", "tr"]
    assert m5.word_strategy(words, labels, 0, "turengmix") == ("suffix", False)
    assert m5.word_strategy(words, labels, 1, "turengmix") == ("suffix", True)
    assert m5.word_strategy(words, labels, 2, "turengmix") == ("light_verb", False)
    assert m5.word_strategy(words, labels, 4, "turengmix") is None  # gold tr: never claimed
    # W18 has no mixed label: a gold-English word with an apostrophe or a suffix is inflected
    assert m5.word_strategy(["deploy'u"], ["en"], 0, "w18") == ("suffix", True)
    assert m5.word_strategy(["dataları"], ["en"], 0, "w18") == ("suffix", False)
    assert m5.word_strategy(["coffee"], ["en"], 0, "w18") == ("bare", False)


def test_gold_doc_counts_skip_tagger_corrections():
    doc = [Tok("ilk", True, "en", False, False), Tok("deployu", False, "en", True, False)]
    c = m5.doc_counts(gold.triples(doc, True, "gold"), "turengmix")
    assert c == Counter({("bare", False): 1, ("suffix", False): 1})  # ilk stays English


def test_scalars():
    c = Counter(
        {
            ("bare", False): 5,
            ("light_verb", False): 1,
            ("suffix", True): 2,
            ("suffix", False): 1,
            ("lA", True): 1,
        }
    )
    s = m5.scalars(c)
    assert s["inflected"] == pytest.approx(0.4) and s["inflected_or_lv"] == pytest.approx(0.5)
    assert s["apostrophe"] == pytest.approx(0.75)
    assert m5.scalars(Counter()) == {"inflected": None, "inflected_or_lv": None, "apostrophe": None}


def test_corpus(tmp_path):
    rows = [
        {"transcript": "[Ali-QA]: Deploy'u yarın yaparız, testleri de bitirdik.\n"},
        {"transcript": "[Ayşe-PM]: Pipeline hazır, review yapalım.\n"},
    ]
    f = tmp_path / "c.jsonl"
    f.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    res = m5.corpus(f)
    assert res["inflected"] == 0.5 and res["apostrophe"] == 0.5
    lo, hi = res["inflected_ci95"]
    assert lo < hi  # transcripts are resampled


def test_a_word_in_capitals_is_judged_by_the_stem_split_finds():
    # DEPLOYU is tagged tr; split() finds the stem deploy, so it is a term, not an acronym
    assert m5.doc_counts([triples("DEPLOYU hazır.")]) == Counter({("suffix", False): 1})


def test_reference_reads_gold_labels_as_gold(monkeypatch):
    doc = [Tok("ilk", True, "en", False, False), Tok("deployu", False, "en", True, False)]
    monkeypatch.setattr(m5.gold, "sets", lambda: [("turengmix", [doc], True)])
    r = m5.reference()["turengmix"]
    assert r["gold"] == {"inflected": 0.5, "inflected_or_lv": 0.5, "apostrophe": 0.0}
