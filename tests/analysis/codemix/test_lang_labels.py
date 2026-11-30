import copy
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "analysis" / "codemix"))
spec = importlib.util.spec_from_file_location(
    "lang_labels", ROOT / "analysis" / "codemix" / "lang_labels.py"
)
ll = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ll)

# golden: the body the frozen page (protocol v4) saved for a finished #dil packet, and the packet
# it was opened on (both written from the page build)
GOLDEN = Path(__file__).resolve().parent / "golden"
BODY = json.loads((GOLDEN / "page_lang_body.json").read_text("utf-8"))
PACKET = json.loads((GOLDEN / "page_lang_packet.json").read_text("utf-8"))


def export(*bodies, annotator="Ayşe"):
    """labels_from_db.py output: one file per annotator, bodies by key."""
    return {"annotator": annotator, "packets": {b["key"]: b for b in bodies}}


def second(body, name="Mert"):
    """The same packet as #dil2 saves it for another reader (typed name in labels.annotator)."""
    b = {**copy.deepcopy(body), "key": body["key"] + "r2"}
    b["labels"]["annotator"] = name
    return b


def test_the_golden_body_becomes_the_word_labels_lang_gold_reads():
    first, sec = ll.convert([export(BODY)], {PACKET["key"]: PACKET})
    assert sec == {}
    rec = first["1"]
    assert rec["key"] == "1" and rec["transcript_sha256"] == PACKET["transcript_sha256"]
    assert rec["annotator"] == "Ayşe" and rec["reader"] == 1
    words = [(w["turn"], w["text"], w["label"]) for w in rec["language"]["words"]]
    # the four clicked words keep their labels; the phrase's two words have no label of their
    # own, so they stay unlabelled (Turkish), as the page's tally counts them
    assert words == [
        (2, "Evet", "en"),
        (2, "saat", "mix"),
        (2, "02", "ne"),
        (2, "15", "abbr"),
    ]
    assert rec["language"]["phrases"] == [{"turn": 3, "start": 5, "end": 15, "text": "root cause"}]
    assert rec["language"]["phrase_words_unlabelled"] == 2


def test_a_phrase_word_with_its_own_label_keeps_it():
    b = copy.deepcopy(BODY)
    b["labels"]["language"]["99"] = {
        "turn": 3,
        "start": 5,
        "end": 9,
        "word": "root",
        "label": "mix",
    }
    rec = ll.convert([export(b)], {PACKET["key"]: PACKET})[0]["1"]
    assert [w["label"] for w in rec["language"]["words"] if w["turn"] == 3] == ["mix"]
    assert rec["language"]["phrase_words_unlabelled"] == 1


def test_the_second_reader_goes_to_its_own_directory_under_the_same_key():
    first, sec = ll.convert(
        [export(BODY), export(second(BODY), annotator="Mert")], {PACKET["key"]: PACKET}
    )
    assert set(first) == set(sec) == {"1"}
    assert sec["1"]["reader"] == 2 and sec["1"]["annotator"] == "Mert"


def test_other_packets_of_the_export_are_left_to_labels_v4():
    other = {**copy.deepcopy(BODY), "key": "12"}
    pilot = {**copy.deepcopy(BODY), "key": "p24c83826"}
    first, _ = ll.convert([export(BODY, other, pilot)], {PACKET["key"]: PACKET})
    assert set(first) == {"1"}


def test_an_unfinished_language_packet_is_skipped():
    b = {**copy.deepcopy(BODY), "status": "open"}
    assert ll.convert([export(b)], {PACKET["key"]: PACKET}) == ({}, {})


@pytest.mark.parametrize(
    "change, msg",
    [
        (lambda b: b.update(key="x7"), "unknown key"),
        (lambda b: b.update(protocol="v3"), "protocol"),
        (lambda b: b.update(transcript_sha256="0" * 64), "transcript"),
        (lambda b: b["labels"]["language"]["23"].update(start=1), "offsets"),
        (lambda b: b["labels"]["language"]["23"].update(label="de"), "label"),
        (lambda b: b["labels"]["phrases"][0]["parts"][0].update(text="root cauz"), "offsets"),
    ],
)
def test_a_body_that_does_not_fit_its_packet_stops_the_script(change, msg):
    b = copy.deepcopy(BODY)
    change(b)
    with pytest.raises(SystemExit, match=msg):
        ll.convert([export(b)], {PACKET["key"]: PACKET})


def test_two_first_readers_of_one_packet_stop_the_script():
    with pytest.raises(SystemExit, match="twice"):
        ll.convert([export(BODY), export(BODY, annotator="Mert")], {PACKET["key"]: PACKET})


def test_a_language_key_missing_from_the_packet_file_stops_the_script():
    with pytest.raises(SystemExit, match="dil.json"):
        ll.convert([export(BODY)], {})


def test_page_words_follow_the_page_tokenizer():
    # tok-v1 (the page's regex): inner ' ’ . _ / - stay in the word, edge punctuation does not
    text = "Dünkü deploy'u (API/v2) geri-aldık, ok."
    assert [w for w, _, _ in ll.page_words(text)] == [
        "Dünkü",
        "deploy'u",
        "API/v2",
        "geri-aldık",
        "ok",
    ]


def test_the_converted_words_reach_the_tagger_words_lang_gold_scores():
    pspec = importlib.util.spec_from_file_location(
        "lang_gold", ROOT / "analysis" / "codemix" / "lang_gold.py"
    )
    pg = importlib.util.module_from_spec(pspec)
    pspec.loader.exec_module(pg)
    rec = ll.convert([export(BODY)], {PACKET["key"]: PACKET})[0]["1"]
    gold = {}
    for t in PACKET["turns"][:3]:
        words = [w for w in rec["language"]["words"] if w["turn"] == t["turn"]]
        gold.update({w: g for w, g, _ in pg.turn_triples(t["text"], words)[0]})
    # en stays en, mix becomes mixed; the phrase's unlabelled words and an unlabelled word are
    # Turkish, as the page's live tally tells the annotator ("geri kalan N kelime Türkçe sayılır")
    assert (gold["Evet"], gold["saat"], gold["root"], gold["cause"]) == ("en", "mixed", "tr", "tr")
    assert gold["civarı"] == "tr"


def test_words_are_in_transcript_order_whatever_order_the_page_saved_them():
    b = copy.deepcopy(BODY)
    t1 = next(t["text"] for t in PACKET["turns"] if t["turn"] == 1)
    b["labels"]["language"]["0"] = {
        "turn": 1,
        "start": 0,
        "end": 10,
        "word": t1[:10],
        "label": "en",
    }
    rec = ll.convert([export(b)], {PACKET["key"]: PACKET})[0]["1"]
    keys = [(w["turn"], w["start"]) for w in rec["language"]["words"]]
    assert keys == sorted(keys) and keys[0] == (1, 0)


def test_one_person_as_both_readers_of_a_packet_stops_the_script():
    # intra-rater agreement must not be reported as agreement between readers
    with pytest.raises(SystemExit, match="same person"):
        ll.convert([export(BODY, second(BODY, name="Ayşe"))], {PACKET["key"]: PACKET})


def test_the_same_typed_name_under_two_handles_stops_the_script():
    # two labels files (two db uids or handles) whose bodies carry one typed name
    with pytest.raises(SystemExit, match="same person"):
        ll.convert(
            [export(BODY), export(second(BODY, name=" ayşe "), annotator="Ayşe2")],
            {PACKET["key"]: PACKET},
        )


def test_the_same_handle_with_two_typed_names_stops_the_script():
    with pytest.raises(SystemExit, match="same person"):
        ll.convert(
            [export(BODY), export(second(BODY, name="Mert"), annotator="Ayşe")],
            {PACKET["key"]: PACKET},
        )


def test_two_readers_without_typed_names_are_told_apart_by_handle():
    a, b = copy.deepcopy(BODY), second(BODY)
    del a["labels"]["annotator"], b["labels"]["annotator"]
    first, sec = ll.convert([export(a), export(b, annotator="Mert")], {PACKET["key"]: PACKET})
    assert set(first) == set(sec) == {"1"}


def test_unlabelled_words_are_those_the_page_tally_counts_as_turkish():
    # index.html renderUnits: "geri kalan WORDS.length - |labelled words| kelime Türkçe
    # sayılır": every page word without a word label, phrase words included, is Turkish
    rec = ll.convert([export(BODY)], {PACKET["key"]: PACKET})[0]["1"]
    n_words = sum(len(ll.page_words(t["text"])) for t in PACKET["turns"])
    labelled = len(BODY["labels"]["language"])
    tally_tr = n_words - labelled
    words = {(w["turn"], w["start"]) for w in rec["language"]["words"]}
    unl = [
        (t["turn"], s)
        for t in PACKET["turns"]
        for _, s, _ in ll.page_words(t["text"])
        if (t["turn"], s) not in words
    ]
    assert len(unl) == tally_tr


def test_write_leaves_no_file_of_an_earlier_run(tmp_path):
    (tmp_path / "99.json").write_text("{}")
    rec = ll.convert([export(BODY)], {PACKET["key"]: PACKET})[0]
    ll.write(rec, tmp_path)
    assert sorted(p.name for p in tmp_path.glob("*.json")) == ["1.json"]
