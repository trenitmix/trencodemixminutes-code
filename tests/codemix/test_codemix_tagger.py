import unicodedata

import pytest

from trenitmix.codemix.tagger import frequent_in_english, split_words, tag, tag_utterance
from trenitmix.codemix.transcript import utterances


def test_rule_order_examples():
    assert tag("toplantı", False) == "tr"  # Turkish letter
    assert tag("ama", False) == "tr"  # stopword (Can et al. 2008)
    assert tag("can", False) == "en"  # homograph: no hand list, SCOWL decides
    assert tag("I'll", False) == "en"  # contraction
    assert tag("deploy'u", False) == "mixed"  # English stem + apostrophe suffix
    assert tag("API'yı", False) == "mixed"  # Turkish letter, English stem before apostrophe
    assert tag("Jira'yı", False) == "mixed"  # Turkish letter, stem English by wordfreq
    assert tag("Ayşe'yi", False) == "tr"  # Turkish letter, stem in neither list
    assert tag("rollback", False) == "en"  # SCOWL
    assert tag("frontend", False) == "en"  # not in SCOWL, frequent in English (wordfreq)
    assert tag("backend'i", False) == "mixed"  # wordfreq stem + suffix
    assert tag("tamam", False) == "tr"  # wordfreq: more frequent in Turkish -> rule 6
    assert tag("request", False) == "en"  # dictionary word
    assert tag("Ahmet", False) == "univ"  # proper noun mid-utterance
    assert tag("gelecek", True) == "tr"  # elimination
    assert tag("kubernetes'e", False) == "mixed"  # wordfreq stem (not in SCOWL) + suffix
    assert tag("ok", False) == "en"  # 2 letters: SCOWL needs >= 3, wordfreq still decides
    assert tag("ev", False) == "univ"  # 2 letters, more frequent in Turkish
    assert tag("Ahmet", True) == "tr"  # capital at utterance start is not a proper-noun cue


@pytest.mark.parametrize(
    "stem", ["limiter", "handover", "SDK", "SLA", "frontend", "kubernetes", "Jira"]
)
def test_suffix_vowel_does_not_change_the_label(stem):
    # The stem is English by wordfreq, not SCOWL. A suffix with a Turkish letter (ı) sends the
    # word to rule 1, one without (e) to rule 3; both must find the English stem.
    assert tag(f"{stem}'e", False) == tag(f"{stem}'ı", False) == "mixed"


def test_dotted_capital_i_stem_is_looked_up_without_the_combining_dot():
    # "İncident".lower() starts with i + U+0307 (combining dot); SCOWL and wordfreq lack it.
    assert tag("İncident'lerin", False) == "mixed"


def test_utterances_parses_tags():
    t = "[Ali-Tech Lead]: Deploy'u yarın yapalım.\n**[Ayşe-QA]**: Tamam.\nnot a line\n[Hepsi]:"
    assert utterances(t) == ["Deploy'u yarın yapalım.", "Tamam."]
    assert [lab for _, lab in tag_utterance(utterances(t)[0])] == ["mixed", "tr", "tr"]


def test_lexicon_hash_survives_crlf_checkout(tmp_path, monkeypatch):
    from trenitmix.codemix import lexicon

    for f in lexicon.DATA.iterdir():
        data = f.read_bytes()
        (tmp_path / f.name).write_bytes(
            data.replace(b"\n", b"\r\n") if f.suffix == ".txt" else data
        )
    monkeypatch.setattr(lexicon, "DATA", tmp_path)
    lexicon.words.cache_clear()
    assert "ama" in lexicon.words("tr_stopwords_can2008.txt")
    (tmp_path / "tr_stopwords_can2008.txt").write_text("tampered\n", encoding="utf-8")
    lexicon.words.cache_clear()
    with pytest.raises(RuntimeError):
        lexicon.words("tr_stopwords_can2008.txt")
    lexicon.words.cache_clear()


def test_frequent_in_english_compares_both_languages():
    assert frequent_in_english("frontend")
    assert not frequent_in_english("gelecek")  # Turkish only
    assert not frequent_in_english("son")  # in both, more frequent in Turkish
    assert not frequent_in_english("xqzvw")  # unknown to both


def test_hyphenated_word_is_one_word():
    assert tag_utterance("Front-end ekibi end-to-end e-postayı back-end'e - yarın - gönderir.") == [
        ("Front-end", "en"),
        ("ekibi", "tr"),
        ("end-to-end", "en"),
        ("e-postayı", "tr"),
        ("back-end'e", "mixed"),
        ("yarın", "tr"),
        ("gönderir", "tr"),
    ]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("e-posta front-end end-to-end", ["e-posta", "front-end", "end-to-end"]),
        ("GPT-4o'yu sprint-1'de davinci-003'den", ["GPT-4o'yu", "sprint-1'de", "davinci-003'den"]),
        ("Web3.js K8s'e S3'e Python3.11", ["Web3.js", "K8s'e", "S3'e", "Python3.11"]),
        ("Node.js'e last.fm main.py v1.2", ["Node.js'e", "last.fm", "main.py", "v1.2"]),
        # a dot before a capital is a missing space, not a term
        (
            "bitti.Yarın Dr.Ahmet ASP.NET A.Ş.",
            ["bitti", "Yarın", "Dr", "Ahmet", "ASP", "NET", "A", "Ş"],
        ),
        (
            "a.Çay a.Ğı a.İş a.Öz a.Şu a.Ün",
            ["a", "Çay", "a", "Ğı", "a", "İş", "a", "Öz", "a", "Şu", "a", "Ün"],
        ),
        ("e.g. at. Bitti... -tire- .nokta.", ["e.g", "at", "Bitti", "tire", "nokta"]),
        ("real\u2011time e\u2010posta", ["real\u2011time", "e\u2010posta"]),
        ("2020–2022 Ankara–İzmir a—b x\u2212y", ["Ankara", "İzmir", "a", "b", "x", "y"]),
        ("14.30'da 3-5 2022'de", ["da", "de"]),
        (
            "a,b a--b a..b x.-y src/main.py user_id",
            ["a", "b", "a", "b", "a", "b", "x", "y", "src", "main.py", "user", "id"],
        ),
        ("deploy’u Ali'nin'ki deploy'u2", ["deploy’u", "Ali'nin", "ki", "deploy'u"]),
        (unicodedata.normalize("NFD", "çalışmayı İstanbul"), ["çalışmayı", "İstanbul"]),
    ],
)
def test_split_words(text, expected):
    assert split_words(text) == expected


def test_hyphen_and_dot_words_tagged_whole():
    assert tag("follow-up'ı", False) == "mixed"  # every hyphen part is English (SCOWL)
    assert tag("check-in'i", False) == "mixed"
    assert tag("follow\u2010up'ı", False) == "mixed"  # U+2010 splits the parts too
    assert tag("Ayşe-QA'ya", False) == "tr"  # ayşe is not English
    assert tag("node.js", False) == "en"  # dotted, English by wordfreq
    assert tag("Node.js'e", False) == "mixed"
    assert tag("Express.js", False) == "univ"  # dotted, unknown: not Turkish by elimination
    assert tag("config.yaml'ı", False) == "univ"  # the dot rule comes before the Turkish letter


def test_word_after_a_sentence_end_is_sentence_initial():
    # Rule 5 takes a capital for a name only mid-sentence; after . ! ? … or : a new
    # sentence starts, as at the start of the utterance.
    labels = dict(tag_utterance("Tamam. Peki yarın? Sonra: Herkes gelsin! Bence… Evet."))
    assert {labels[w] for w in ("Peki", "Sonra", "Herkes", "Bence", "Evet")} == {"tr"}
    assert dict(tag_utterance("Bunu Ahmet yapsın."))["Ahmet"] == "univ"
