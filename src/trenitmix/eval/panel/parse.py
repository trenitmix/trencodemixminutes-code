"""Reading the panel's answers. An answer that does not follow the schema is a failure, not a
guess: blind answers with any problem are None; in a verification answer, an item whose vote
is missing, duplicated or malformed gets None. Unanimity routing sends None to a human.
"""

from __future__ import annotations

from trenitmix.core.minutes_v2 import TYPES, parse_json

TASK = TYPES["actions"]
SUPPORT = ("supported", "partial", "unsupported", "cannot_judge")
VOTE_KEYS = {"id", "support", "elsewhere", "type_ok"}


def _turns(v, allow_empty: bool = False) -> bool:
    return (
        isinstance(v, list)
        and (allow_empty or len(v) >= 1)
        and all(isinstance(t, int) and not isinstance(t, bool) and t >= 1 for t in v)
    )


def parse_blind(content) -> tuple[dict | None, list[str]]:
    obj = parse_json(content)
    if obj is None:
        return None, ["not a JSON object"]
    if set(obj) != {"commitments", "decisions"}:
        return None, ["keys must be commitments, decisions"]
    problems = []
    for sec, types, keys in (
        ("commitments", TASK + TYPES["follow_ups"], {"type", "person", "text", "turns"}),
        ("decisions", TYPES["decisions"], {"type", "text", "turns"}),
    ):
        if not isinstance(obj[sec], list):
            problems.append(f"{sec}: must be a list")
            continue
        for i, it in enumerate(obj[sec]):
            w = f"{sec}/{i}"
            if not isinstance(it, dict) or set(it) != keys:
                problems.append(f"{w}: keys must be {', '.join(sorted(keys))}")
                continue
            if it["type"] not in types:
                problems.append(f"{w}: unknown type {it['type']!r}")
            if not _turns(it["turns"]):
                problems.append(f"{w}: turns must be a non-empty list of positive integers")
    return (None if problems else obj), problems


def _vote(it: dict) -> dict | None:
    """The vote, or None when a value is malformed. type_ok must be a bool or None:
    `1 in (True, False, None)` is true in Python, so membership is not enough."""
    type_ok = it["type_ok"]
    ok = (
        it["support"] in SUPPORT
        and _turns(it["elsewhere"], allow_empty=True)
        and (type_ok is None or isinstance(type_ok, bool))
    )
    return {k: it[k] for k in ("support", "elsewhere", "type_ok")} if ok else None


def parse_verify(content, ids: list[str]) -> tuple[dict[str, dict | None] | None, list[str]]:
    obj = parse_json(content)
    if obj is None:
        return None, ["not a JSON object"]
    if set(obj) != {"items"} or not isinstance(obj["items"], list):
        return None, ["keys must be items (a list)"]
    votes: dict[str, dict | None] = {}
    problems = []
    for i, it in enumerate(obj["items"]):
        w = f"items/{i}"
        if not isinstance(it, dict) or set(it) != VOTE_KEYS:
            problems.append(f"{w}: keys must be {', '.join(sorted(VOTE_KEYS))}")
            continue
        iid = it["id"]
        if iid not in ids:
            problems.append(f"{w}: unknown id {iid!r}")
            continue
        if iid in votes:
            problems.append(f"{w}: id {iid} answered twice")
            votes[iid] = None
            continue
        votes[iid] = _vote(it)
        if votes[iid] is None:
            problems.append(f"{w}: malformed vote")
    for iid in ids:
        if iid not in votes:
            problems.append(f"no answer for {iid}")
            votes[iid] = None
    return votes, problems
