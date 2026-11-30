"""Topic realisation of the dialogues: does the speech name the card's topic?

    python analysis/corpus/diversity.py

Over the speech of every dialogue (speakers' names and roles masked;
trenitmix.codemix.transcript), words as tagger.split_words, lower-cased; a topic word is a word
of three letters or more of the card's phrase, found as a substring of the speech, so that
Turkish inflected forms count ("cluster" in "cluster'da"):
  topic_lexical      share of dialogues whose speech contains a word of the card's component
                     (e.g. "kafka" for "Kafka event bus"): a lower bound on topic realisation,
                     which says nothing about meeting type or tone
  work_type_lexical  the same for the card's kind of work
Writes results/corpus/diversity_full_v1.json.
"""

from __future__ import annotations

import json
from pathlib import Path

from trenitmix.codemix.tagger import split_words
from trenitmix.codemix.transcript import utterances
from trenitmix.core.files import ROOT, read_jsonl

CORPUS = "data/corpus/full_v1.jsonl"


def words(text: str) -> list[str]:
    return [w.lower() for u in utterances(text, True) for w in split_words(u)]


def topic_words(phrase: str) -> list[str]:
    return [w.lower() for w in split_words(phrase) if len(w) >= 3]


def compute(root: Path) -> dict:
    recs = read_jsonl(root / CORPUS)
    hit = wt_hit = 0
    for r in recs:
        text = " ".join(words(r["transcript"] or ""))
        hit += any(w in text for w in topic_words(r["seed"]["component"]))
        wt_hit += any(w in text for w in topic_words(r["seed"]["work_type"]))
    return {
        "dialogues": len(recs),
        "topic_lexical": hit / len(recs),
        "work_type_lexical": wt_hit / len(recs),
    }


def main() -> None:
    res = compute(ROOT)
    out = ROOT / "results" / "corpus" / "diversity_full_v1.json"
    out.write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
