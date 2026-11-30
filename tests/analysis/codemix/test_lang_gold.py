import importlib.util
import sys
from pathlib import Path

import pytest

from trenitmix.codemix.refine import triples

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "analysis" / "codemix"))
spec = importlib.util.spec_from_file_location(
    "lang_gold", ROOT / "analysis" / "codemix" / "lang_gold.py"
)
pg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pg)

# shape of results/annotation/packets_v1.json queue rows
MAN = {
    "queue": [
        {"pos": i, "seed_id": f"s{i}", "packet": "full" if i % 2 else "content"}
        | ({"language_split": "dev" if i == 3 else "test"} if i % 2 else {})
        for i in range(1, 30)
    ]
}


def test_language_set_is_the_first_ten_full_packets_in_queue_order():
    # the language set (dil.json, 10 packets): dev and test alike
    assert pg.split_seeds(MAN, "dil") == {f"s{i}" for i in (1, 3, 5, 7, 9, 11, 13, 15, 17, 19)}
    assert pg.split_seeds(MAN, "dil2") == {f"s{i}" for i in (1, 3, 5, 7, 9)}


def test_old_splits_still_read_the_manifest_flag():
    assert "s3" in pg.split_seeds(MAN, "dev") and "s1" not in pg.split_seeds(MAN, "dev")
    assert "s1" in pg.split_seeds(MAN, "test")


def test_the_tagger_is_called_as_on_the_corpus_with_sentence_starts():
    # a word after . ! ? … or : is sentence-initial (tagger.words_with_starts), so a capitalised
    # unknown word there is Turkish, not a name; refine.triples is the corpus's call
    text = "Tamam. Zeynep geldi: Deploy yarın."
    _, t = pg.turn_triples(text, [])
    assert t == triples(text)
    assert [ini for _, _, ini in t] == [True, True, False, True, False]
    assert t[1] == ("Zeynep", "tr", True)


@pytest.mark.parametrize(
    "word, lab, gold",
    [
        ("deploy", "en", "en"),
        ("deploy'u", "mix", "mixed"),
        ("Kafka", "ne", "univ"),
        ("PR'ı", "abbr", "mixed"),
        ("PR’ı", "abbr", "mixed"),
        ("API", "abbr", "en"),
        ("yarın", None, "tr"),
        ("15", None, "univ"),
    ],
)
def test_a_page_label_maps_to_one_of_the_four_tagger_labels(word, lab, gold):
    assert pg.gold_of(word, lab) == gold


def test_a_page_label_scores_the_tagger_word_it_overlaps():
    text = "Bugün deploy'u yaptık."
    words = [{"turn": 1, "start": 6, "end": 14, "text": "deploy'u", "label": "mix"}]
    g, _ = pg.turn_triples(text, words)
    assert [(w, lab) for w, lab, _ in g] == [
        ("Bugün", "tr"),
        ("deploy'u", "mixed"),
        ("yaptık", "tr"),
    ]
