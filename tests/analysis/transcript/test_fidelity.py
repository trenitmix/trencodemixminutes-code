import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location(
    "fidelity", ROOT / "analysis" / "transcript" / "fidelity.py"
)
fidelity = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fidelity)

# Shapes seen in teacher output: a strict tag, markdown around a tag, a space inside a tag,
# a chorus line, a stage direction without a tag, an empty turn.
TRANSCRIPT = (
    "[Ali-Tech Lead]: Deploy'u yarın yapalım.\n"
    "**[Ayşe-Senior Backend Dev]:** Pipeline hazır, test ettim.\n"
    "[Elif- Customer Success]: Müşteriye haber veririm.\n"
    "[Hepsi]: Tamam!\n"
    "(gülüşmeler)\n"
    "[Can-CS]:\n"
    "\n"
    "[Ali-Tech Lead]: O zaman toplantıyı bitirelim.\n"
)
CARD = {"meeting_type": "one_on_one", "roles": ["Backend Dev", "Customer Success", "Tech Lead"]}


def test_unusual_checks():
    cards = [
        {"meeting_type": "one_on_one", "roles": ["CTO", "CTO", "PM"]},
        {"meeting_type": "one_on_one", "roles": ["PM", "QA"]},
        {"meeting_type": "vendor_call", "roles": ["PM", "QA"]},
        {"meeting_type": "security_review", "roles": ["Security"]},
        {"meeting_type": "code_review", "roles": ["QA", "PM"]},
        {"meeting_type": "retro", "roles": ["CTO", "QA"]},
    ]
    res = fidelity.unusual(cards)
    assert res["one_on_one_gt2"] == {"cards": 2, "hits": 1, "share": 0.5}
    assert res["vendor_call_no_vendor"] == {"cards": 1, "hits": 1, "share": 1.0}
    assert res["security_review_no_sec"] == {"cards": 1, "hits": 0, "share": 0.0}
    assert res["any_check"] == {"cards": 6, "hits": 2, "share": pytest.approx(1 / 3)}


def test_unusual_cards_on_the_released_cards():
    # \SeedUnusualShare; a change here means the cards or the checks changed
    res = fidelity.unusual(fidelity.generate(fidelity.load_config(fidelity.CONFIG)))
    assert (res["one_on_one_gt2"]["hits"], res["one_on_one_gt2"]["cards"]) == (260, 314)
    assert (res["any_check"]["hits"], res["any_check"]["cards"]) == (692, 3500)


def test_card_axes_on_the_released_config():
    # the card-axis macros of the paper; a change here means configs/seeds.toml changed
    res = fidelity.card_axes(fidelity.load_config(fidelity.CONFIG))
    assert res["participant_counts"] == [2, 3, 4, 6, 8]
    assert res["axes"] == {
        "meeting_type": 11,
        "company": 7,
        "participant_count": 5,
        "roles": 12,
        "tone": 5,
        "component": 40,
        "work_type": 30,
    }


def test_record():
    r = fidelity.record(TRANSCRIPT, CARD)
    # Can's empty turn is not a turn; Ayşe's "Senior Backend Dev" is not exactly Backend Dev
    assert (r["declared"], r["speakers"], r["turns"], r["exact"]) == (3, 3, 5, 2)
    assert (r["empty"], r["nameless"]) == (False, 0)


def test_speaker_role_is_the_most_frequent_tag_role():
    t = "[Ali-PM]: Bir.\n[Ali-QA]: İki.\n[Ali-QA]: Üç.\n"
    r = fidelity.record(t, {"roles": ["QA"]})
    assert r["speakers"] == 1 and r["exact"] == 1
    # one name written in two cases is one speaker
    assert fidelity.record("[Ali-QA]: Bir.\n[ali-QA]: İki.\n", {"roles": ["QA"]})["speakers"] == 1


def test_each_slot_and_each_speaker_counts_once():
    t = "[Ali-Backend Dev]: Bir.\n[Can-Backend Dev]: İki.\n"
    assert fidelity.record(t, {"roles": ["Backend Dev", "PM"]})["exact"] == 1
    assert fidelity.record(t, {"roles": ["Backend Dev", "Backend Dev"]})["exact"] == 2


def test_summary_counts():
    good = fidelity.record(TRANSCRIPT, CARD)
    short = fidelity.record("[Ali-PM]: Tamam.\n", {"roles": ["PM", "QA"]})
    s = fidelity.summary([good, short])
    assert s["speakers_equal_declared"] == 0.5
    assert s["slots_realised_exact"] == pytest.approx(3 / 5)


def test_nameless_tags_and_empty_transcripts():
    some = fidelity.record("[PM]: Bir.\n[Ali-QA]: İki.\n", {"roles": ["PM", "QA"]})
    every = fidelity.record("[PM]: Bir.\n[QA]: İki.\n", {"roles": ["PM", "QA"]})
    chorus = fidelity.record("[PM]: Bir.\n[Hepsi]: Tamam.\n", {"roles": ["PM"]})
    empty = fidelity.record("", {"roles": ["PM"]})
    untagged = fidelity.record("(gülüşmeler)\n", {"roles": ["PM"]})  # text but no tag
    s = fidelity.summary([some, every, chorus, empty, untagged])
    assert s["transcripts"] == 5 and s["empty_transcripts"] == 1
    assert s["nameless_transcripts"] == 3  # some, every, chorus
    assert s["all_nameless_transcripts"] == 1  # every; a chorus tag is not nameless
    # the empty transcript is left out of the shares: some 1/2 speakers, every 0/2, chorus 0/1,
    # untagged 0/1
    assert s["speakers_equal_declared"] == 0.0
    assert fidelity.summary([empty]) == {"transcripts": 1, "empty_transcripts": 1}


def test_swapped_tags():
    # majority NAME-ROLE; the one ROLE-NAME tag reads as name "PM", role "Ayşe"
    t = "[Ali-QA]: Bir.\n[Can-Dev]: İki.\n[PM-Ayşe]: Üç.\n"
    r = fidelity.record(t, {"roles": ["QA", "Dev", "PM"]})
    assert r["swapped"] == 1 and r["exact"] == 2
    assert fidelity.record(TRANSCRIPT, CARD)["swapped"] == 0
    two = "[Ali-QA]: Bir.\n[Can-Dev]: İki.\n[Ece-Ops]: Üç.\n[PM-Ayşe]: Dört.\n[Lead-Mert]: Beş.\n"
    r2 = fidelity.record(two, {"roles": ["QA", "Dev", "Ops", "PM", "Lead"]})
    assert fidelity.summary([r, r2])["swapped_tag_speakers"] == 3  # speakers, not dialogues
