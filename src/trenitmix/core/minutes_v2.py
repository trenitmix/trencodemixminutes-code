"""Minutes v2: the JSON the teacher writes, its schema check (D1) and the Markdown made from it
by script.

Every section but participants carries evidence: 1-3 items {turn, quote}. participants is
checked against the speaker tags instead (D7, trenitmix.select.checks_v2). The checks here
are about form only; whether a quote is in its turn is D3.
"""

from __future__ import annotations

import json
import re

HEADINGS = {  # the sections in order, with their Markdown headings
    "summary": "Özet",
    "participants": "Katılımcılar",
    "decisions": "Kararlar",
    "actions": "Aksiyonlar",
    "follow_ups": "Takip Notları",
    "open_questions": "Açık Sorular",
    "risks": "Riskler",
}
SECTIONS = tuple(HEADINGS)
EVIDENCED = tuple(s for s in SECTIONS if s != "participants")
TYPES = {
    "decisions": ("substantive", "procedural"),
    "actions": ("assignment", "self_commitment"),
    "follow_ups": ("hedged", "unowned", "meeting_chore", "deferral", "scheduling"),
}
FIELDS = {
    "summary": {"text", "evidence"},
    "participants": {"name", "role"},
    "decisions": {"text", "type", "evidence"},
    "actions": {"owner", "task", "type", "time", "evidence"},
    "follow_ups": {"person", "text", "type", "evidence"},
    "open_questions": {"text", "evidence"},
    "risks": {"text", "evidence"},
}
NULLABLE = {("actions", "time"), ("follow_ups", "person")}
EMPTY_OK = {("participants", "name")}  # a nameless tag ("[CTO]:")
SUMMARY_SENTENCES = (2, 4)
EVIDENCE_ITEMS = (1, 3)
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
FENCE = re.compile(r"^```(?:json)?\s*\n(.*)\n```$", re.DOTALL)
EMPTY = "- yok"


def parse_json(content: str | None) -> dict | None:
    """The answer as a JSON object; one ```json fence around the whole answer is removed.
    None when the answer is not a JSON object."""
    if not content:
        return None
    s = content.strip()
    m = FENCE.match(s)
    if m:
        s = m.group(1)
    try:
        obj = json.loads(s)
    except json.JSONDecodeError:
        return None
    return obj if isinstance(obj, dict) else None


def _text(v) -> bool:
    return isinstance(v, str) and v.strip() != ""


def _turn(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and v >= 1


def _evidence_problems(where: str, ev) -> list[str]:
    lo, hi = EVIDENCE_ITEMS
    if not isinstance(ev, list) or not lo <= len(ev) <= hi:
        return [f"{where}: evidence must be a list of {lo}-{hi} items"]
    out = []
    for j, e in enumerate(ev):
        w = f"{where}.evidence/{j}"
        if not isinstance(e, dict) or set(e) != {"turn", "quote"}:
            out.append(f"{w}: keys must be quote, turn")
            continue
        if not _turn(e["turn"]):
            out.append(f"{w}: turn must be a positive integer")
        if not _text(e["quote"]):
            out.append(f"{w}: quote must be non-empty text")
    return out


def _item_problems(sec: str, where: str, it) -> list[str]:
    if not isinstance(it, dict) or set(it) != FIELDS[sec]:
        return [f"{where}: keys must be {', '.join(sorted(FIELDS[sec]))}"]
    out = []
    for k in sorted(FIELDS[sec] - {"evidence", "type"}):
        v = it[k]
        if (sec, k) in NULLABLE and v is None:
            continue
        if (sec, k) in EMPTY_OK and isinstance(v, str):
            continue
        if not _text(v):
            out.append(f"{where}: {k} must be non-empty text")
    if sec in TYPES and it["type"] not in TYPES[sec]:
        out.append(f"{where}: type must be one of {', '.join(TYPES[sec])}")
    if "evidence" in it:
        out += _evidence_problems(where, it["evidence"])
    if sec == "actions" and isinstance(it["time"], str) and DATE.search(it["time"]):
        out.append(f"{where}: time must not be a calendar date")
    return out


def schema_problems(m) -> list[str]:
    """D1: everything that keeps m from being a minutes v2 object; [] when it is one."""
    if not isinstance(m, dict):
        return ["not a JSON object"]
    if set(m) != set(SECTIONS):
        return [f"sections must be exactly {', '.join(SECTIONS)}"]
    out = []
    for sec in SECTIONS:
        if not isinstance(m[sec], list):
            out.append(f"{sec}: must be a list")
            continue
        for i, it in enumerate(m[sec]):
            out += _item_problems(sec, f"{sec}/{i}", it)
    lo, hi = SUMMARY_SENTENCES
    if isinstance(m["summary"], list) and not lo <= len(m["summary"]) <= hi:
        out.append(f"summary: must have {lo}-{hi} sentences")
    return out


def items(m: dict) -> list[tuple[str, dict]]:
    """Every evidenced item with its id "<section>/<index>", in SECTIONS order."""
    return [(f"{sec}/{i}", it) for sec in EVIDENCED for i, it in enumerate(m[sec])]


def _lines(sec: str, its: list[dict]) -> list[str]:
    if not its:
        return [EMPTY]
    if sec == "summary":
        return [" ".join(it["text"].strip() for it in its)]
    if sec == "participants":
        return [f"- {p['name']} — {p['role']}" if p["name"] else f"- {p['role']}" for p in its]
    if sec == "actions":
        return [
            f"- [ ] **Sahip:** {a['owner']} — **Görev:** {a['task']}"
            + (f" — {a['time']}" if a["time"] else "")
            for a in its
        ]
    if sec == "follow_ups":
        return [f"- {f['person']}: {f['text']}" if f["person"] else f"- {f['text']}" for f in its]
    return [f"- {it['text']}" for it in its]


def to_markdown(m: dict) -> str:
    """Sections in SECTIONS order, the summary as one paragraph, evidence left out, an empty
    section as "- yok", the time unlabelled at the end of an action line."""
    blocks = [f"## {HEADINGS[sec]}\n" + "\n".join(_lines(sec, m[sec])) for sec in SECTIONS]
    return "\n\n".join(blocks) + "\n"
