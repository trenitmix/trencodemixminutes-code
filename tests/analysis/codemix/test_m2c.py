import json
import sys

import pytest

from trenitmix.core.files import ROOT

sys.path.insert(0, str(ROOT / "analysis" / "codemix"))

import m2c
from gold import Tok

# Shape of a real teacher transcript: a Vendor PM in English. "Can" is both a speaker and an
# English function word: masking must remove it.
TRANSCRIPT = (
    "[Ahmet-Senior Backend Dev]: Can, deploy'u yarın yapalım, pipeline hazır.\n"
    "[Can-Vendor PM]: Actually, our team is already using the new pipeline.\n"
    "\n"
    "[Elif-Product Manager]:\n"
    "[Elif-Product Manager]: Tamam, Can'a sorarız. Rollback planı var mı?\n"
    "[Can-Vendor PM]: Yes, we have a rollback plan.\n"
    "[Can-Vendor PM]: ...\n"
)


def test_measures_count_function_words_among_clean_english():
    # "the" is a function word, "deploy" a term, "umm" a filler (left out of the clean view)
    t = [("umm", "en", True), ("the", "en", False), ("deploy", "en", False), ("yap", "tr", False)]
    m = m2c.measures([t])
    assert m["function_share"] == pytest.approx(0.5)
    assert m["en_share"] == pytest.approx(2 / 3)
    assert m["en_dominant_utt"] == 1.0  # the + deploy vs yap
    assert m["en_span_single"] == 0.0 and m["i_index"] == pytest.approx(0.5)


def test_measures_without_english():
    m = m2c.measures([[("tamam", "tr", True)], [("...", "univ", True)]])
    assert m["function_share"] is None and m["en_span_single"] is None
    assert (m["en_share"], m["en_dominant_utt"], m["i_index"]) == (0.0, 0.0, 0.0)


def test_corpus(tmp_path):
    f = tmp_path / "c.jsonl"
    f.write_text(json.dumps({"transcript": TRANSCRIPT}) + "\n", encoding="utf-8")
    res = m2c.corpus(f)
    assert res["en_dominant_utt"] == pytest.approx(2 / 4)  # the "..." turn has no language word
    assert 0 < res["function_share"] < 1


def test_gold_rows_skip_tagger_corrections(monkeypatch):
    # gold says en for ilk/son; only the tagger rows drop them as Turkish homographs
    doc = [Tok("ilk", True, "en", False, False), Tok("son", False, "en", False, False)]
    doc.append(Tok("tamam", False, "tr", False, False))
    monkeypatch.setattr(m2c.gold, "sets", lambda: [("w18", [doc], False)])
    res = m2c.reference()["w18"]
    assert res["gold"]["en_dominant_utt"] == 1.0
    assert res["tagger"]["en_dominant_utt"] == 0.0
