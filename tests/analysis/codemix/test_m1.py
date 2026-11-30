import json
import sys

import pytest

from trenitmix.core.files import ROOT

sys.path.insert(0, str(ROOT / "analysis" / "codemix"))

import m1
from gold import Tok


def m1_of(ds):
    return m1.tr_dominant_utt(m1.pooled(ds))


def test_ci95_brackets_the_point_value():
    docs = [[["tr", "tr"]], [["en"]], [["tr"]], [["en", "en"]], [["tr", "en"]]]
    lo, hi = m1.ci95(docs, m1_of)
    assert lo <= m1_of(docs) <= hi
    assert lo < hi


def test_ci95_skips_resamples_without_a_value():
    # three of four documents are empty: some resamples have no utterance at all
    assert m1.ci95([[["tr"]], [], [], []], m1_of) == [1.0, 1.0]
    assert m1.ci95([[], []], m1_of) is None


def test_kappa():
    assert m1.kappa(["tr", "en", "tr", "en"], ["tr", "en", "tr", "en"]) == 1.0
    assert m1.kappa(["tr", "tr", "en", "en"], ["tr", "en", "tr", "en"]) == 0.0
    assert m1.kappa(["tr", "tr"], ["tr", "tr"]) == 1.0  # one class: no chance correction


def write(tmp_path, transcripts):
    f = tmp_path / "c.jsonl"
    f.write_text("".join(json.dumps({"transcript": t}) + "\n" for t in transcripts))
    return f


def test_corpus_masks_speakers_and_keeps_the_lowest_transcript(tmp_path):
    f = write(
        tmp_path,
        [
            "[Can-QA]: Can\n[Ali-BA]: tamam",  # "Can" is the speaker, not an English word
            "[Ali-BA]: deploy pipeline\n[Ali-BA]: tamam\n[Ali-BA]: tamam\n[Ali-BA]: okay",
            "",  # an empty transcript has no M1 and is no minimum
        ],
    )
    res = m1.corpus(f)
    assert res["m1"] == pytest.approx(3 / 5)  # the masked "Can" turn has no language word
    assert res["min_transcript_m1"] == 0.5


def test_reference_kappa_on_sentences_where_both_have_a_language(monkeypatch):
    doc = [
        Tok("deploy", True, "en", False, False),
        Tok("tamam", True, "tr", False, False),
        Tok("Ankara", True, "other", False, True),  # gold univ, tagger en: left out of kappa
        Tok("sprint", True, "tr", False, False),  # gold tr, tagger en
    ]
    monkeypatch.setattr(m1.gold, "sets", lambda: [("w18", [doc], False)])
    r = m1.reference()["w18"]
    assert (r["gold"], r["tagger"]) == (pytest.approx(2 / 3), 0.25)
    assert r["kappa"] == pytest.approx(m1.kappa(["en", "tr", "tr"], ["en", "tr", "en"]))
