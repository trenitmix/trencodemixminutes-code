import pytest

from trenitmix.codemix.metrics import dominant, tr_dominant_utt
from trenitmix.codemix.transcript import mask, speakers, utterances


def test_dominant_is_majority_language():
    assert dominant(["tr", "tr", "en"]) == "tr"
    assert dominant(["en", "en", "tr"]) == "en"


def test_mixed_word_counts_as_turkish_matrix():
    assert dominant(["mixed", "mixed", "en"]) == "tr"
    assert dominant(["mixed", "en", "en"]) == "en"


def test_dominance_tie_goes_to_turkish():
    assert dominant(["tr", "en"]) == "tr"


def test_univ_words_are_not_counted():
    assert dominant(["univ", "univ", "en"]) == "en"
    assert dominant(["univ"]) is None


def test_tr_dominant_utt_skips_utterances_without_language_words():
    # tr, en, tr (tie), skipped -> 2 of 3
    utts = [["tr", "tr", "en"], ["en"], ["tr", "en"], ["univ"]]
    assert tr_dominant_utt(utts) == pytest.approx(2 / 3)
    assert tr_dominant_utt([["univ"]]) is None


T = (
    "[Can-Vendor PM]: Can'a sorduk, Vendor PM'e de yazdık.\n"
    "**[Ayşe-Backend Dev]**: backend servisi hazır, Backend Dev olarak deploy ettim.\n"
    "[Cancan-QA]: Tamam."
)


def test_speakers_reads_names_and_roles_from_tags():
    assert set(speakers(T)) == {"Can", "Vendor PM", "Ayşe", "Backend Dev", "Cancan", "QA"}
    assert speakers(T)[0] in ("Backend Dev", "Vendor PM")  # longest first


def test_mask_removes_whole_phrases_with_suffixes_only():
    assert utterances(T, mask_speakers=True)[0].split() == ["sorduk,", "de", "yazdık."]
    # the role goes only as its full phrase: "backend servisi" stays
    assert utterances(T, mask_speakers=True)[1].split() == [
        "backend",
        "servisi",
        "hazır,",
        "olarak",
        "deploy",
        "ettim.",
    ]
    assert mask("Cancan geldi", ["Can"]) == "Cancan geldi"


def test_utterances_without_masking_are_unchanged():
    assert utterances(T)[0] == "Can'a sorduk, Vendor PM'e de yazdık."


def test_mask_keeps_hyphenated_roles_whole_and_ignores_case():
    t = "[Ali-Full-stack Dev]: full-stack dev'e sorduk, vendor pm de bilsin.\n[Can-Vendor PM]: Ok."
    assert "Full-stack Dev" in speakers(t)
    assert utterances(t, mask_speakers=True)[0].split() == ["sorduk,", "de", "bilsin."]
