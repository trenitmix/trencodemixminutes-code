"""The tagger against the human word-language labels of the language set (dialogues of the
corpus, labelled on the annotation page).

    python analysis/codemix/lang_gold.py --labels data/annotation/packets_v1/lang_labels \\
        --name human --split test

Only the labelled packets of the language split named by --split are read (test or dev: the
split frozen in results/annotation/packets_v1.json; dil, dil2: the language set and the part a
second reader labels); nothing is tuned here. The
tagger, the cleaning and the measures are the frozen ones of trenitmix.codemix; this script
only maps the labels onto the tagger's words.

Unit: one dialogue turn is one utterance (the packets hold the turn text without the speaker
tag; speaker names inside the text are not masked, unlike m1.py on the corpus). Words are the
tagger's words (tagger.WORD). Gold label of a word, from the label whose character range
overlaps it: en -> en; mix -> mixed; ne -> univ; abbr -> mixed if the word carries an
apostrophe suffix, else en (the acronym category of refine applies to both); no label ->
univ if the word has no letter, else tr.
Agreement: word-level raw agreement and Cohen's kappa over the four labels, English (en + mixed)
precision and recall of the tagger, with a 95 % percentile bootstrap over dialogues, and the
gold-Turkish words the tagger calls English, by what the cleaning (refine.category) and the loan
list (refine.loan) make of them.
Writes results/codemix/lang_gold_<split>_<name>.json.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import unicodedata
from collections import Counter
from pathlib import Path

from trenitmix.codemix.refine import category, loan
from trenitmix.codemix.tagger import SENTENCE_END, WORD, tag
from trenitmix.core.files import ROOT

sys.path.insert(0, str(ROOT / "analysis" / "codemix"))

import m1

MANIFEST = "results/annotation/packets_v1.json"
PAGE = "data/annotation/packets_v1/page"
LABELS4 = ("tr", "en", "mixed", "univ")


def gold_of(word: str, lab: str | None) -> str:
    if lab is None:
        return "tr" if any(ch.isalpha() for ch in word) else "univ"
    if lab == "en":
        return "en"
    if lab == "mix":
        return "mixed"
    if lab == "ne":
        return "univ"
    w = word.replace("’", "'")
    return "mixed" if "'" in w and w.partition("'")[2] else "en"


def turn_triples(text: str, words: list[dict]) -> tuple[list[tuple], list[tuple]]:
    """(gold triples, tagger triples) of one turn, on the tagger's words."""
    text = unicodedata.normalize("NFC", text)
    g, t = [], []
    for i, m in enumerate(WORD.finditer(text)):
        w = m.group()
        ini = i == 0 or bool(SENTENCE_END.search(text[: m.start()]))
        hit = next((x for x in words if x["start"] < m.end() and m.start() < x["end"]), None)
        g.append((w, gold_of(w, hit["label"] if hit else None), ini))
        t.append((w, tag(w, ini), ini))
    return g, t


LANGUAGE = 10  # the language set: the first 10 "full" packets of the queue (dil.json)


def split_seeds(man: dict, split: str) -> set[str]:
    """test / dev: the manifest's frozen language split. dil: the protocol v3/v4 language set,
    the first LANGUAGE "full" packets in queue order (one reader); dil2: its first half, read
    by a second reader."""
    if split in ("dil", "dil2"):
        full = [e["seed_id"] for e in man["queue"] if e["packet"] == "full"][:LANGUAGE]
        return set(full if split == "dil" else full[: LANGUAGE // 2])
    return {e["seed_id"] for e in man["queue"] if e.get("language_split") == split}


def documents(root: Path, labels_dir: Path, split: str) -> tuple[list, list, list[str]]:
    man = json.loads((root / MANIFEST).read_text(encoding="utf-8"))
    want = split_seeds(man, split)
    packets = {}
    for f in sorted((root / PAGE / "packets").glob("*.json")):
        for p in json.loads(f.read_text(encoding="utf-8")):
            if p["seed_id"] in want:
                packets[p["key"]] = p
    gdocs, tdocs, keys = [], [], []
    for k in sorted(packets, key=int):
        f = labels_dir / f"{k}.json"
        if not f.exists():
            continue
        rec = json.loads(f.read_text(encoding="utf-8"))
        if rec["transcript_sha256"] != packets[k]["transcript_sha256"]:
            raise SystemExit(f"{k}: transcript hash differs")
        by_turn: dict[int, list] = {}
        for w in rec["language"]["words"]:
            by_turn.setdefault(w["turn"], []).append(w)
        gd, td = [], []
        for t in packets[k]["turns"]:
            g, tt = turn_triples(t["text"], by_turn.get(t["turn"], []))
            gd.append(g)
            td.append(tt)
        gdocs.append(gd)
        tdocs.append(td)
        keys.append(k)
    return gdocs, tdocs, keys


def kappa(pairs: list[tuple[str, str]]) -> float | None:
    if not pairs:
        return None
    return m1.kappa([a for a, _ in pairs], [b for _, b in pairs])


def _word_stats(conf: Counter) -> dict:
    en = {"en", "mixed"}
    n = sum(conf.values())
    tp = sum(v for (g, t), v in conf.items() if g in en and t in en)
    gold_en = sum(v for (g, _), v in conf.items() if g in en)
    tag_en = sum(v for (_, t), v in conf.items() if t in en)
    po = sum(v for (g, t), v in conf.items() if g == t) / n
    labs = {g for g, _ in conf} | {t for _, t in conf}
    pe = sum(
        sum(v for (g, _), v in conf.items() if g == c)
        * sum(v for (_, t), v in conf.items() if t == c)
        for c in labs
    ) / (n * n)
    return {
        "kappa": (po - pe) / (1 - pe) if pe < 1 else 1.0,
        "english_precision": tp / tag_en if tag_en else None,
        "english_recall": tp / gold_en if gold_en else None,
    }


def _doc_conf(gd: list, td: list) -> Counter:
    return Counter(
        (g[1], t[1]) for gu, tu in zip(gd, td, strict=True) for g, t in zip(gu, tu, strict=True)
    )


def _boot(n_docs: int, stat, b: int = m1.B) -> list:
    rng = random.Random(m1.SEED)
    return [stat([rng.randrange(n_docs) for _ in range(n_docs)]) for _ in range(b)]


def _pct(vals: list[float]) -> list[float] | None:
    vals = sorted(v for v in vals if v is not None)
    if not vals:
        return None
    return [vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals)) - 1]]


def word_ci(gdocs: list, tdocs: list) -> dict:
    """Dialogue-cluster bootstrap of the word-level kappa and English precision / recall."""
    confs = [_doc_conf(g, t) for g, t in zip(gdocs, tdocs, strict=True)]

    def stat(idx: list[int]) -> dict:
        return _word_stats(sum((confs[i] for i in idx), Counter()))

    boots = _boot(len(confs), stat)
    return {
        k: _pct([x[k] for x in boots]) for k in ("kappa", "english_precision", "english_recall")
    }


def measure(gdocs: list, tdocs: list) -> dict:
    out = {}
    pairs = [
        (g[1], t[1])
        for gd, td in zip(gdocs, tdocs, strict=True)
        for gu, tu in zip(gd, td, strict=True)
        for g, t in zip(gu, tu, strict=True)
    ]
    conf = Counter(pairs)
    en = {"en", "mixed"}
    tp = sum(n for (g, t), n in conf.items() if g in en and t in en)
    gold_en = sum(n for (g, _), n in conf.items() if g in en)
    tag_en = sum(n for (_, t), n in conf.items() if t in en)
    out["words"] = {
        "n": len(pairs),
        "agreement": sum(n for (g, t), n in conf.items() if g == t) / len(pairs) if pairs else None,
        "kappa": kappa(pairs),
        "english_precision": tp / tag_en if tag_en else None,
        "english_recall": tp / gold_en if gold_en else None,
    }
    out["words"]["ci95"] = word_ci(gdocs, tdocs)
    # gold Turkish, tagger English: what the cleaning removes and what is a loan convention
    why: Counter = Counter()
    for gd, td in zip(gdocs, tdocs, strict=True):
        for gu_, tu_ in zip(gd, td, strict=True):
            for i, (g, t) in enumerate(zip(gu_, tu_, strict=True)):
                if g[1] != "tr" or t[1] != "en":
                    continue
                prev = tu_[i - 1] if i else None
                nxt = tu_[i + 1] if i + 1 < len(tu_) else None
                c = category(t[0], "en", t[2], prev, nxt)
                if c in ("homograph", "filler", "function", "ne"):
                    why[f"removed_by_cleaning_{c}"] += 1
                elif loan(t[0]):
                    why["loan_stem"] += 1
                else:
                    why["other"] += 1
    out["words"]["tr_tagged_en"] = dict(sorted(why.items()))
    return out


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--labels", required=True, type=Path)
    ap.add_argument("--name", required=True)
    ap.add_argument("--split", default="test", choices=["test", "dev", "dil", "dil2"])
    a = ap.parse_args(argv)
    labels = a.labels if a.labels.is_absolute() else ROOT / a.labels
    gdocs, tdocs, keys = documents(ROOT, labels, a.split)
    res = {
        "labels": a.labels.as_posix(),
        "split": a.split,
        "documents": len(keys),
        "packets": keys,
        "measures": measure(gdocs, tdocs),
    }
    out = ROOT / "results" / "codemix" / f"lang_gold_{a.split}_{a.name}"
    out.with_suffix(".json").write_text(
        json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    w = res["measures"]["words"]
    print(f"{len(keys)} dialogues, {w['n']} words, kappa {w['kappa']} -> {out}.json")


if __name__ == "__main__":
    main()
