import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location(
    "repeat_similarity", ROOT / "analysis" / "generate" / "repeat_similarity.py"
)
rs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rs)

CARD_A = {"seed_id": "a", "roles": ["PM", "QA"]}
CARD_B = {"seed_id": "b", "roles": ["CTO"]}


def rec(sid, k, text, card, problems=()):
    return {
        "seed_id": sid,
        "repeat": k,
        "content": text,
        "card": card,
        "problems": list(problems),
        "params": {"temperature": 0.0},
    }


def test_jaccard_and_trigrams():
    a = rs.trigrams("bir iki üç dört")
    assert a == {("bir", "iki", "üç"), ("iki", "üç", "dört")}
    assert rs.jaccard(a, a) == 1.0
    assert rs.jaccard(a, rs.trigrams("bir iki üç beş")) == 1 / 3
    assert rs.jaccard(set(), set()) == 1.0


def test_summarise_counts_identical_and_distinct_repeats():
    same = "[Ali-PM]: bir iki üç dört"
    other = "[Ali-PM]: beş altı yedi sekiz"
    records = [
        rec("a", 0, same, CARD_A),
        rec("a", 1, same, CARD_A),
        rec("a", 2, same, CARD_A),
        rec("b", 0, "[Ece-CTO]: bir iki üç dört", CARD_B),
        rec("b", 1, "[Ece-CTO]: " + other.split(": ")[1], CARD_B),
        rec("b", 2, "", CARD_B, problems=["empty_content"]),
    ]
    s = rs.summarise(records)
    assert s["problems"] == 1
    assert s["cards"]["a"]["distinct"] == 1 and s["cards"]["a"]["within"] == 1.0
    assert s["cards"]["b"]["distinct"] == 2 and s["cards"]["b"]["repeats"] == 2
    assert s["cards"]["b"]["within"] == 0.0
    assert s["all_identical_cards"] == 1
    assert s["within_mean"] == 0.5 and s["cards"]["a"]["temperature"] == 0.0
    assert (s["n_cards"], s["requests"], s["distinct_outputs"]) == (2, 5, 3)
    assert (s["within_min"], s["within_max"]) == (0.0, 1.0)
    assert s["temperature"] == 0.0


def test_temperature_is_none_when_the_cards_differ():
    hot = rec("b", 0, "[Ece-CTO]: bir iki üç dört", CARD_B)
    hot["params"] = {"temperature": 0.7}
    s = rs.summarise([rec("a", 0, "[Ali-PM]: bir iki üç dört", CARD_A), hot])
    assert s["temperature"] is None
    assert rs.summarise([hot])["temperature"] == 0.7
