"""Page bodies of the language set -> the word labels lang_gold.py reads

    python analysis/codemix/lang_labels.py data/annotation/labels_raw_lang_v1/labels_e*.json \\
        --out data/annotation/packets_v1/lang_labels --second-out data/annotation/packets_v1/lang_labels_r2

Input: labels_from_db.py files (one per annotator; bodies by key). Keys "d<pos>" are the first
reader of the language set (#dil), "d<pos>r2" the second reader of its first five (#dil2); both
are written as "<pos>.json", the first to --out, the second to --second-out. Minutes packets
("<pos>", "<pos>b"), the pilot ("p...") and training packets ("t...") are labels_v4.py's and are
left out; any other key, a body of another protocol, a transcript that differs from its packet
in dil.json, a word or phrase whose offsets do not give its text, an unknown label or two bodies
of one reader for one packet stop the script. Unfinished bodies are skipped. So does one person
as both readers of a packet: the two readers must differ both in the labels
file's annotator handle and in the name typed on the page (labels.annotator), compared with case
and surrounding spaces ignored; otherwise intra-rater agreement would be reported as agreement
between readers. (Two handles and two typed names of one person cannot be told apart here.)

  page body (labels.*)                          label file (language)
  language {index: {turn,start,end,word,label}} words [{turn,start,end,text,label}]
  label en / mix / ne / abbr                    as saved
  phrases [{turns, parts: [{turn,start,end,..}]}] phrases [{turn,start,end,text}], one per part
  a phrase word with no label of its own        no word label: Turkish, as the page counts it
                                                (language.phrase_words_unlabelled counts them)

A phrase word without a word label of its own is not given one: the
page's live tally (renderUnits in index.html) tells the annotator "geri kalan N kelime
Türkçe sayılır", N = page words minus words with a word label, phrase words included, so the
annotator was told such a word counts as Turkish; lang_gold.gold_of scores a word without a
label tr. Until 2026-10-21 this script gave such a word "en"; the change follows the page and was
decided before any language label was read (recorded in a dated change record of the labelling
plan). Phrases are kept in the record as marked.

Words are the page's words (tokenizer tok-v1, the page's regular expression).
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from trenitmix.core.files import ROOT

DIL = "data/annotation/packets_v1/page/dil.json"
PROTOCOL = "v4"
LABELS = ("en", "mix", "ne", "abbr")
FIRST, SECOND = re.compile(r"^d(\d+)$"), re.compile(r"^d(\d+)r2$")
OTHER = re.compile(r"^(\d+b?|p\w+|t\w+)$")  # labels_v4.py's packets
# tok-v1: [\p{L}\p{N}][\p{L}\p{N}'’._/-]*[\p{L}\p{N}] | [\p{L}\p{N}]  ([^\W_]: a letter or digit)
_A = r"[^\W_]"
WORD = re.compile(rf"{_A}(?:{_A}|['’._/-])*{_A}|{_A}")


def page_words(text: str) -> list[tuple[str, int, int]]:
    return [(m.group(), m.start(), m.end()) for m in WORD.finditer(text)]


def record(key: str, pos: str, b: dict, packet: dict, annotator: str, reader: int) -> dict:
    if b.get("protocol") != PROTOCOL:
        raise SystemExit(f"{key}: protocol {b.get('protocol')!r}, not {PROTOCOL}")
    if b["transcript_sha256"] != packet["transcript_sha256"]:
        raise SystemExit(f"{key}: transcript hash differs from its packet")
    text = {t["turn"]: t["text"] for t in packet["turns"]}

    def at(turn: int, start: int, end: int, want: str) -> None:
        if turn not in text or text[turn][start:end] != want:
            raise SystemExit(f"{key}: offsets {turn}:{start}-{end} do not give {want!r}")

    words = {}
    for v in b["labels"]["language"].values():
        if v["label"] not in LABELS:
            raise SystemExit(f"{key}: unknown label {v['label']!r}")
        at(v["turn"], v["start"], v["end"], v["word"])
        words[(v["turn"], v["start"])] = {
            "turn": v["turn"],
            "start": v["start"],
            "end": v["end"],
            "text": v["word"],
            "label": v["label"],
        }
    phrases, unlabelled = [], set()
    for ph in b["labels"]["phrases"]:
        for p in ph["parts"]:
            at(p["turn"], p["start"], p["end"], p["text"])
            phrases.append({k: p[k] for k in ("turn", "start", "end", "text")})
            for _, s, _ in page_words(p["text"]):
                if (p["turn"], p["start"] + s) not in words:
                    unlabelled.add((p["turn"], p["start"] + s))
    return {
        "key": pos,
        "pos": int(pos),
        "seed_id": packet["seed_id"],
        "annotator": annotator,
        "reader": reader,
        "protocol": PROTOCOL,
        "source": "page",
        "transcript_sha256": b["transcript_sha256"],
        "language": {
            "tokenizer": b.get("tokenizer"),
            "words": [words[k] for k in sorted(words)],
            "phrases": phrases,
            "phrase_words_unlabelled": len(unlabelled),
        },
    }


def convert(files: list[dict], dil: dict[str, dict]) -> tuple[dict, dict]:
    """files: labels_from_db.py outputs; dil: dil.json packets by key. -> (first, second) by pos."""
    out: tuple[dict, dict] = ({}, {})
    who: tuple[dict, dict] = ({}, {})  # pos -> {handle, typed name} of each reader
    for f in files:
        for key, b in f["packets"].items():
            m1, m2 = FIRST.match(key), SECOND.match(key)
            if not (m1 or m2):
                if OTHER.match(key):
                    continue
                raise SystemExit(f"{key}: unknown key")
            if b.get("status") != "done":
                continue
            pos = (m1 or m2).group(1)
            if f"d{pos}" not in dil:
                raise SystemExit(f"{key}: no packet d{pos} in dil.json")
            reader = 1 if m1 else 2
            target = out[reader - 1]
            if pos in target:
                raise SystemExit(f"{key}: reader {reader} labelled packet d{pos} twice")
            target[pos] = record(key, pos, b, dil[f"d{pos}"], f["annotator"], reader)
            who[reader - 1][pos] = {_who(f["annotator"]), _who(b["labels"].get("annotator"))}
    for pos in sorted(set(out[0]) & set(out[1]), key=int):
        if who[0][pos] & who[1][pos] - {""}:
            raise SystemExit(f"d{pos}: the same person is first and second reader")
    return out


def _who(name: str | None) -> str:
    return (name or "").strip().casefold()


def write(recs: dict, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.json"):
        old.unlink()
    for pos, r in recs.items():
        (out / f"{pos}.json").write_text(
            json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
        )


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("labels", type=Path, nargs="+")
    ap.add_argument("--dil", type=Path, default=Path(DIL))
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--second-out", type=Path, required=True)
    a = ap.parse_args(argv)
    path = lambda p: p if p.is_absolute() else ROOT / p
    dil = {p["key"]: p for p in json.loads(path(a.dil).read_text(encoding="utf-8"))}
    files = [json.loads(path(p).read_text(encoding="utf-8")) for p in a.labels]
    first, second = convert(files, dil)
    write(first, path(a.out))
    write(second, path(a.second_out))
    print(f"{len(first)} first-reader, {len(second)} second-reader packets")


if __name__ == "__main__":
    main()
