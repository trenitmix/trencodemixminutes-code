import pytest

from trenitmix.codemix.metrics import dominant, profile, spans, tr_dominant_utt


def test_spans_skip_univ():
    assert spans(["tr", "univ", "tr", "en", "en", "tr"]) == [("tr", 2), ("en", 2), ("tr", 1)]


def test_profile_hand_computed():
    # utterance 1: tr tr en tr -> spans 2,1,1 ; utterance 2: en en en tr -> spans 3,1
    p = profile([["tr", "tr", "en", "tr"], ["en", "en", "en", "tr"]])
    assert p["utterances"] == 2 and p["words"] == 8
    assert p["en_share"] == pytest.approx(4 / 8)
    assert p["i_index"] == pytest.approx((2 + 1) / (3 + 3))
    assert p["en_span_single"] == pytest.approx(0.5)  # English spans 1 and 3


def test_monolingual_profile():
    p = profile([["tr", "tr", "tr"]])
    assert p["i_index"] == 0.0 and p["en_share"] == 0.0 and p["en_span_single"] is None


def test_mixed_word_counts_as_turkish_matrix():
    p = profile([["tr", "mixed", "tr", "en"]])
    assert p["en_share"] == pytest.approx(1 / 4) and p["i_index"] == pytest.approx(1 / 3)
    assert dominant(["mixed", "en"]) == "tr"


def test_dominance_tie_goes_to_turkish():
    assert dominant(["tr", "en"]) == "tr"


def test_tr_dominant_utt():
    utts = [["tr", "en"], ["en", "en", "tr"], ["univ"], ["tr"], ["en", "tr", "tr"]]
    # the univ-only utterance is left out: tr, en, tr, tr of 4
    assert tr_dominant_utt(utts) == pytest.approx(3 / 4)


def test_i_index_skips_univ_words():
    # tr univ tr en -> tr tr en: one switch in two adjacent pairs
    assert profile([["tr", "univ", "tr", "en"]])["i_index"] == pytest.approx(0.5)


def test_profile_of_no_language_words_is_empty():
    assert profile([["univ"], []]) == {}
