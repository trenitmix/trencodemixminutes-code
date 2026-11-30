"""Tests of generate.ground_truth; messages are dicts.

The label of a designed negative: did the transcript really assign a task? The card's
outcome_profile is design intent, not ground truth: the teacher does not always comply. The
answer is three-valued: yes / no / unreadable.
"""

import pytest

from trenitmix.generate.ground_truth import VERIFY_SYSTEM, build_verify_messages, parse_verdict


@pytest.mark.parametrize("text", ["EVET", "evet", " Evet. ", "EVET\n", "**EVET**"])
def test_yes_in_any_casing_or_decoration(text):
    assert parse_verdict(text) is True


@pytest.mark.parametrize("text", ["HAYIR", "hayır", " Hayır. ", "HAYIR\n", "**hayır**"])
def test_no_in_any_casing_or_decoration(text):
    assert parse_verdict(text) is False


@pytest.mark.parametrize("text", ["", "   ", "Bilmiyorum", "Belki", "EVET ve HAYIR"])
def test_unreadable_answers_are_none_not_a_guess(text):
    assert parse_verdict(text) is None


def test_hayir_is_not_read_as_evet_by_substring():
    assert parse_verdict("Bu toplantıda görev yok, HAYIR") is False


def test_turkish_dotless_i_variants_are_accepted():
    for form in ("HAYIR", "hayir", "Hayır", "HAYİR"):
        assert parse_verdict(form) is False, form


@pytest.mark.parametrize(
    "text", ["Bu bir hayırseverlik toplantısıydı", "hayırlı işler dilendi", "evetleme eğilimi"]
)
def test_word_boundaries_stop_ordinary_turkish_words_from_becoming_a_verdict(text):
    assert parse_verdict(text) is None


def test_prompt_asks_for_one_word_and_defines_the_task():
    assert "EVET" in VERIFY_SYSTEM and "HAYIR" in VERIFY_SYSTEM
    assert "görev" in VERIFY_SYSTEM.lower()


def test_messages_put_the_transcript_in_the_user_turn():
    msgs = build_verify_messages("[Ali-PM]: merhaba")
    assert msgs[0] == {"role": "system", "content": VERIFY_SYSTEM}
    assert msgs[1] == {"role": "user", "content": "[Ali-PM]: merhaba"}
