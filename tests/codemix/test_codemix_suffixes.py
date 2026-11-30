import pytest

from trenitmix.codemix.suffixes import (
    ascii_spellings,
    is_suffixes,
    light_verb,
    softened,
    split,
    strategy,
    turkish,
    verb_stems,
)


@pytest.mark.parametrize(
    "rest,kind",
    [
        ("u", "noun"),
        ("lar", "noun"),
        ("ların", "noun"),
        ("larımızın", "noun"),
        ("te", "noun"),
        ("dan", "noun"),
        ("deki", "noun"),
        ("dır", "noun"),
        ("la", "noun"),
        ("ladım", "verb"),
        ("layacağız", "verb"),
        ("lamak", "verb"),
        ("leyip", "verb"),
        ("lanacak", "verb"),
        ("layalım", "verb"),
        ("ledik", "verb"),
        ("", None),
        ("xyz", None),
        ("mleri", None),
    ],
)
def test_is_suffixes(rest, kind):
    assert is_suffixes(rest) == kind


@pytest.mark.parametrize(
    "word,stem,kind",
    [
        ("deployu", "deploy", "noun"),
        ("deploylar", "deploy", "noun"),
        ("deployladım", "deploy", "verb"),
        ("developerların", "developer", "noun"),
        ("toollar", "tool", "noun"),
        ("testleri", "test", "noun"),  # test: an established loan
        ("pushladım", "push", "verb"),
        ("hookslar", "hooks", "noun"),
        ("linki", "link", "noun"),
        ("deploylıyoruz", "deploy", "verb"),  # -lA- + -Iyor loses the a
        ("commitliyorum", "commit", "verb"),
        ("httpda", "http", "noun"),  # the more frequent stem, not httpd + a
        ("sandleri", "sand", "noun"),
        ("sitesi", "site", "noun"),
    ],
)
def test_split_finds_english_stems(word, stem, kind):
    assert split(word)[0] == stem and split(word)[2] == kind


@pytest.mark.parametrize(
    "word",
    [
        "bankada",
        "banka",
        "kartlar",
        "sorunları",
        "toplantıda",
        "kitabı",  # Turkish nouns
        "bitti",
        "gelecek",
        "edelim",
        "gidelim",
        "vereyim",
        "eder",  # Turkish verbs
        "gordum",
        "aslinda",  # Turkish typed in ASCII
        "coffee",
        "again",
        "latte",  # whole English words
        "deploy'u",  # an apostrophe: the tagger's business
        "fixlendi",  # a three-letter stem is too short
        "alarmları",  # alarm: a Turkish root more frequent in Turkish, not a loan
        "abartır",  # -mAk verbs with a back vowel: abartmak, adamak, adlanmak
        "adadım",
        "adlandı",
    ],
)
def test_split_rejects(word):
    assert split(word) is None


def test_helpers():
    assert softened(frozenset({"kitap", "et", "masa"})) == {"kitap", "kitab", "et", "ed", "masa"}
    assert {"bit", "ed", "et", "bak", "abart"} <= verb_stems()
    # a root more frequent in English (test) is a loan, not Turkish; banka, alarm are Turkish
    assert not turkish("testleri") and turkish("bankada") and turkish("alarmları")
    assert not turkish("deployu")
    assert "gördüm" in ascii_spellings("gordum") and ascii_spellings("xyz") == []
    assert ascii_spellings("s" * 9 + "i") == []  # too many slots


@pytest.mark.parametrize(
    "word",
    [
        "et",
        "ettim",
        "edelim",
        "eder",
        "edecek",
        "etmek",
        "edildi",
        "edilecek",
        "yap",
        "yaptık",
        "yapıyorum",
        "ediyoruz",
        "yapalım",
        "yapar",
        "yapılacak",
        "yapın",
        "ettiğimiz",
        "edebiliriz",
        "edeyim",
    ],
)
def test_light_verbs(word):
    assert light_verb(word)


@pytest.mark.parametrize(
    "word", ["yapı", "yapısı", "etki", "etkisi", "etraf", "etik", "eti", "edebiyat", "etiket"]
)
def test_not_light_verbs(word):
    assert not light_verb(word)


def test_strategy():
    assert strategy("deploy'u", "mixed", None) == ("suffix", True)
    assert strategy("deploy'ladık", "mixed", None) == ("lA", True)
    assert strategy("deploy", "en", "ettik") == ("light_verb", False)
    assert strategy("deploy", "en", "süreci") == ("bare", False)  # compound: counted as bare
    assert strategy("deploy", "en", None) == ("bare", False)
    assert strategy("deployladık", "tr", None) == ("lA", False)
    assert strategy("toplantı", "tr", None) is None
    assert strategy("x", "out", None) is None
