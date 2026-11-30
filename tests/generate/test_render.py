import json
from pathlib import Path

import pytest

from trenitmix.core.definitions import DEFINITIONS
from trenitmix.generate.render import minutes_v2_messages, transcript_messages

GOLDEN = Path(__file__).parent / "golden"

# First card of configs/seeds.toml (random_seed = 42), copied by hand so the
# prompt test does not depend on the seed generator.
CARD = {
    "meeting_type": "security_review",
    "company": "startup_fintech",
    "tone": "calm",
    "component": "CI/CD pipeline",
    "work_type": "compliance requirement",
    "roles": ["Backend Dev", "Backend Dev", "Security"],
    "seed_id": "903d9a72bc298b4042c9b73f37904cd2b5fed78f",
}


def test_prompt_matches_golden():
    # A deliberate prompt change updates the golden in the same commit.
    system = transcript_messages(CARD)[0]["content"]
    assert system == (GOLDEN / "transcript_first_card.txt").read_text(encoding="utf-8")


def test_every_card_field_reaches_the_prompt():
    system = transcript_messages(CARD)[0]["content"]
    assert "$" not in system
    for key in ("meeting_type", "company", "tone", "component", "work_type"):
        assert CARD[key] in system
    assert "Backend Dev, Backend Dev, Security" in system


def _card(profile=None):
    return {**CARD, "outcome_profile": profile} if profile else dict(CARD)


def _system(profile=None):
    return transcript_messages(_card(profile))[0]["content"]


CLOSING = "Sadece transkripti döndür"


def test_default_profile_renders_the_profileless_prompt():
    # decisions_and_actions is the name of the unconditioned behaviour: byte-identical
    assert _system("decisions_and_actions") == _system()


def test_profileless_prompt_has_no_outcome_line():
    assert "çıktısı" not in _system()[: _system().index("Format kuralları")].lower()
    assert "ÇIKTI KISITI" not in _system()


@pytest.mark.parametrize("profile", ["discussion_only", "decisions_only"])
def test_negative_prompt_matches_golden(profile):
    golden = GOLDEN / f"transcript_{profile}.txt"
    assert _system(profile) == golden.read_text(encoding="utf-8")


@pytest.mark.parametrize("profile", ["discussion_only", "decisions_only"])
def test_constraint_is_a_parameter_and_a_rule_before_the_closing(profile):
    # the constraint is a parameter and a numbered rule, both before the closing line
    s = _system(profile)
    params = s[: s.index("Format kuralları")]
    assert "Toplantının çıktısı:" in params
    assert "- Toplantı türü: security_review\n- Toplantının çıktısı:" in s
    rules = s[s.index("Format kuralları") : s.index(CLOSING)]
    assert "10. ÇIKTI KISITI" in rules
    assert "görev dağıtılmaz" in rules
    assert "\n\n" + CLOSING in s


def test_discussion_only_forbids_decisions_decisions_only_allows_them():
    assert "karar alınmaz" in _system("discussion_only")
    assert "karar alınır ama görev dağıtılmaz" in _system("decisions_only")


def test_unknown_profile_fails():
    with pytest.raises(KeyError):
        _system("decisions_maybe")


TURNS_V2 = [
    {"turn": 1, "name": "Deniz", "role": "Backend Dev", "text": "Başlayalım mı?", "tag": "strict"}
]


def test_minutes_v2_prompt_matches_golden():
    # A deliberate prompt change updates the golden in the same commit.
    system, user = minutes_v2_messages(TURNS_V2)
    assert system["content"] == (GOLDEN / "minutes_v2.txt").read_text(encoding="utf-8")
    assert json.loads(user["content"]) == [
        {"turn": 1, "name": "Deniz", "role": "Backend Dev", "text": "Başlayalım mı?"}
    ]


def test_minutes_v2_prompt_carries_the_shared_definitions():
    system = minutes_v2_messages(TURNS_V2)[0]["content"]
    assert DEFINITIONS in system and "$" not in system
