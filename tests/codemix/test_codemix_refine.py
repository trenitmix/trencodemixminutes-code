import pytest

from trenitmix.codemix.lexicon import words
from trenitmix.codemix.refine import category, triples, view
from trenitmix.codemix.tagger import tag_utterance


def test_categories():
    assert category("umm", "en", False) == "filler"
    assert category("ok", "en", True) == "filler"
    assert category("can", "en", False) == "function"
    assert category("an", "en", False) == "function"
    assert category("PR'ı", "mixed", False) == "acronym"
    assert category("API", "en", True) == "acronym"
    assert category("Kafka'ya", "mixed", False) == "ne"
    assert category("ilk", "en", False) == "homograph"
    assert category("son", "mixed", False) == "homograph"
    assert category("deploy", "en", False) == "term"
    assert category("deploy'u", "mixed", False) == "term"
    assert category("tamam", "tr", False) is None
    assert category("x", "univ", False) is None


def test_capital_at_sentence_start_is_not_a_name():
    assert category("Kafka", "en", True) == "homograph"  # lowercased check decides
    assert category("Deploy", "en", True) == "term"


def test_word_unknown_to_wordfreq_is_a_term_not_a_homograph():
    assert category("zzqxdeploy", "en", False) == "term"


def test_filler_and_function_only_apply_to_bare_english():
    # a suffixed filler or function word is not dropped as one
    assert category("ok'ledim", "mixed", False) != "filler"
    assert category("ok", "tr", False) is None


def test_triples_keep_tagger_labels_and_find_sentence_starts():
    text = "Tamam. Deploy'u Kafka'ya bağladık, ok? Son durum: PR açık."
    t = triples(text)
    assert [(w, lab) for w, lab, _ in t] == tag_utterance(text)
    initial = {w: ini for w, _, ini in t}
    assert initial["Tamam"] and initial["Deploy'u"] and initial["Son"] and initial["PR"]
    assert not initial["Kafka'ya"] and not initial["bağladık"]


def test_views():
    t = [
        ("Umm", "en", True),
        ("Kafka'ya", "mixed", False),
        ("deploy", "en", False),
        ("ettim", "tr", False),
        ("the", "en", False),
        ("ilk", "en", False),
    ]
    assert view(t, "clean") == ["out", "out", "en", "tr", "en", "out"]
    assert view(t, "clean", keep_ne=True) == ["out", "mixed", "en", "tr", "en", "out"]
    assert view(t, "content") == ["out", "out", "en", "tr", "out", "out"]
    # gold labels: definitions apply, tagger corrections do not
    assert view(t, "content", corrections=False) == ["out", "mixed", "en", "tr", "out", "en"]
    with pytest.raises(ValueError):
        view(t, "raw")


def test_ewt_lists_load_and_are_checked():
    assert {"can", "the", "an", "is"} <= words("en_function_words_ewt.txt")
    assert {"umm", "ok", "okay", "hmm", "yeah"} <= words("en_fillers_ewt.txt")
    assert "deploy" not in words("en_function_words_ewt.txt") | words("en_fillers_ewt.txt")


def test_function_words_only_bare_english():
    assert category("can'ı", "mixed", False) == "term"


def test_acronym_needs_two_capitals():
    assert category("X'e", "mixed", False) == "ne"


def test_homograph_on_equal_frequency(monkeypatch):
    from trenitmix.codemix import refine

    monkeypatch.setattr(refine, "zipf_frequency", lambda w, lang: 4.0)
    assert refine.category("foo", "en", False) == "homograph"


def test_homograph_checks_the_stem():
    assert category("ilk'i", "mixed", False) == "homograph"


def test_triples_normalise_nfd_input():
    import unicodedata

    nfd = unicodedata.normalize("NFD", "Şimdi deploy'u yapalım")
    assert [w for w, _, _ in triples(nfd)] == ["Şimdi", "deploy'u", "yapalım"]


def test_triples_label_is_tag_utterances_after_a_sentence_end_too():
    # A word after a period starts a sentence, for the label as for the flag: "Kerem" there
    # is tagged like an utterance-initial name (tr), not taken for a mid-sentence name (univ)
    text = "Tamam. Kerem gelsin."
    t = triples(text)
    assert [(w, lab) for w, lab, _ in t] == tag_utterance(text)
    assert t[1] == ("Kerem", "tr", True)


@pytest.mark.parametrize(
    "text, word",
    [
        ("Şu an deploy bitti.", "an"),
        ("Bir an önce merge edelim.", "an"),
        ("O an fark ettim.", "an"),
        ("Aksiyonları not alıyorum.", "not"),
        ("Bunu not edelim.", "not"),
        ("Ben not et diyorum.", "not"),
        ("On dakika sonra deploy.", "on"),
        ("Yüzde on artış var.", "on"),
        ("Bu iş gerçekten can sıkıcı.", "can"),
    ],
)
def test_turkish_collocation_is_a_homograph(text, word):
    t = triples(text)
    i = [w.lower() for w, _, _ in t].index(word)
    assert t[i][1] == "en"  # the tagger alone calls it English
    assert category(*t[i], prev=t[i - 1] if i else None, nxt=t[i + 1]) == "homograph"
    assert view(t, "clean")[i] == "out"


@pytest.mark.parametrize(
    "text, word",
    [
        ("We have an issue.", "an"),
        ("Give her an update.", "an"),
        ("Bence bunun an issue olduğunu sanmıyorum.", "an"),  # bunun is not bu
        ("I'm not sure yet.", "not"),
        ("It depends on the cache.", "on"),
        ("We can share the logs.", "can"),
        ("Not also tamam.", "not"),  # an English next word does not make it Turkish
    ],
)
def test_english_function_word_stays_english(text, word):
    t = triples(text)
    i = [w.lower() for w, _, _ in t].index(word)
    nxt = t[i + 1] if i + 1 < len(t) else None
    assert category(*t[i], prev=t[i - 1] if i else None, nxt=nxt) == "function"
    assert view(t, "clean")[i] == "en"


def test_collocation_is_a_tagger_correction():
    # gold labels are not corrected; without neighbours the word is a function word
    t = triples("Şu an deploy bitti.")
    assert view(t, "clean", corrections=False)[1] == t[1][1]
    assert category("an", "en", False) == "function"
