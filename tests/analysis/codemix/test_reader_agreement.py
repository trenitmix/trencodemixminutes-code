import copy
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "analysis" / "codemix"))
spec = importlib.util.spec_from_file_location(
    "reader_agreement", ROOT / "analysis" / "codemix" / "reader_agreement.py"
)
ra = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ra)

GOLDEN = Path(__file__).resolve().parent / "golden"
PACKET = json.loads((GOLDEN / "page_lang_packet.json").read_text("utf-8"))


def doc(labels: dict[str, str]):
    """Gold word triples of the packet's first three turns, a word's label from `labels` (tr when
    absent), in the shape lang_gold.documents returns."""
    return [
        [(w, labels.get(w, "tr"), i == 0) for i, w in enumerate(t["text"].split()[:6])]
        for t in PACKET["turns"][:3]
    ]


def test_agreement_counts_words_and_kappa_over_the_four_labels():
    a = doc({"sprint": "en", "planning'e": "mixed"})
    b = doc({"sprint": "en", "planning'e": "en"})
    r = ra.agreement([a, a], [b, a])
    n = 2 * sum(len(u) for u in a)
    assert r["words"] == n and r["agreement"] == (n - 1) / n
    assert 0 < r["kappa"] < 1 and r["kappa_ci95"] is not None


def test_identical_readers_agree_fully():
    a = doc({"sprint": "en"})
    r = ra.agreement([a, a], [copy.deepcopy(a), copy.deepcopy(a)])
    assert r["agreement"] == 1.0 and r["kappa"] == 1.0


def test_the_readers_are_paired_on_the_packets_both_labelled(tmp_path):
    first, second = tmp_path / "a", tmp_path / "b"
    first.mkdir()
    assert ra.paired(first, second) == []  # no second reader yet: nothing to pair
    second.mkdir()
    for d, keys in ((first, ("1", "2", "3")), (second, ("2", "3", "9"))):
        for k in keys:
            (d / f"{k}.json").write_text("{}")
    assert ra.paired(first, second) == ["2", "3"]
