"""Code-mixing of the released minutes, the training targets.

    python analysis/codemix/minutes_language.py

Over the item texts of the minutes that pass D1 (summary, decision and follow-up texts, action
tasks, open questions and risks; quotations excluded), with the tagger and the clean view
(fillers, homographs and names out), one item = one utterance:
  tr_dominant        share of items whose dominant language is Turkish (ties to Turkish), as M1
  terms_in_dialogue  share of the items' English term stems that also occur as an English term
                     in the record's dialogue: whether the minutes keep the meeting's terms
Writes results/codemix/minutes_language_full_v1.json.
"""

from __future__ import annotations

import json
from pathlib import Path

from trenitmix.codemix.metrics import dominant
from trenitmix.codemix.refine import category, triples, view
from trenitmix.codemix.tagger import _split
from trenitmix.codemix.transcript import utterances
from trenitmix.core.files import ROOT, read_jsonl

MINUTES = "data/raw/minutes_v2_full_v1/minutes_v2.jsonl"
CHECKS = "data/raw/minutes_v2_full_v1/checks.jsonl"
CORPUS = "data/corpus/full_v1.jsonl"
FIELDS = {
    "summary": "text",
    "decisions": "text",
    "actions": "task",
    "follow_ups": "text",
    "open_questions": "text",
    "risks": "text",
}


def term_stems(text: str) -> list[str]:
    t = triples(text)
    out = []
    for i, (w, lab, ini) in enumerate(t):
        prev = t[i - 1] if i else None
        nxt = t[i + 1] if i + 1 < len(t) else None
        if category(w, lab, ini, prev, nxt) in ("term", "acronym"):
            out.append(_split(w)[0].lower())
    return out


def compute(root: Path) -> dict:
    failed = {r["seed_id"] for r in read_jsonl(root / CHECKS) if r["checks"]["D1"]}
    dialogue = {r["seed_id"]: r["transcript"] or "" for r in read_jsonl(root / CORPUS)}
    items = tr = terms = kept = 0
    for r in read_jsonl(root / MINUTES):
        if r["seed_id"] in failed or not isinstance(r.get("minutes"), dict):
            continue
        d_terms = {
            s for u in utterances(dialogue.get(r["seed_id"], ""), True) for s in term_stems(u)
        }
        for sec, field in FIELDS.items():
            for it in r["minutes"].get(sec) or []:
                text = it.get(field) or ""
                dom = dominant(view(triples(text), "clean")) if text else None
                if dom is None:
                    continue
                items += 1
                tr += dom == "tr"
                for s in term_stems(text):
                    terms += 1
                    kept += s in d_terms
    return {
        "items": items,
        "tr_dominant": tr / items,
        "terms": terms,
        "terms_in_dialogue": kept / terms,
    }


def main() -> None:
    res = compute(ROOT)
    out = ROOT / "results" / "codemix" / "minutes_language_full_v1.json"
    out.write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
