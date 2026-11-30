"""The panel's two calls. Blind extraction sees only the numbered transcript; verification sees
the transcript and the minutes' evidenced items. Both prompts carry the shared definitions
(trenitmix.core.definitions) in their one hole, $tanimlar.
"""

from __future__ import annotations

import json
from pathlib import Path
from string import Template

from trenitmix.core.definitions import DEFINITIONS
from trenitmix.core.minutes_v2 import items
from trenitmix.core.turns import turns_json

PROMPT_DIR = Path(__file__).parent / "prompts"


def _prompt(name: str) -> str:
    text = (PROMPT_DIR / name).read_text(encoding="utf-8")
    return Template(text).substitute(tanimlar=DEFINITIONS)


BLIND = _prompt("blind.txt")
VERIFY = _prompt("verify.txt")
OPTIONAL = ("type", "owner", "time", "person")


def blind_messages(turns: list[dict]) -> list[dict]:
    return [
        {"role": "system", "content": BLIND},
        {"role": "user", "content": turns_json(turns)},
    ]


def verify_view(m: dict) -> list[dict]:
    """The minutes' evidenced items as the verifier sees them; an action's text is its task."""
    return [
        {
            "id": iid,
            "section": (sec := iid.split("/")[0]),
            **{k: it[k] for k in OPTIONAL if k in it},
            "text": it["task" if sec == "actions" else "text"],
            "evidence": it["evidence"],
        }
        for iid, it in items(m)
    ]


def verify_messages(turns: list[dict], m: dict) -> list[dict]:
    view = json.dumps(verify_view(m), ensure_ascii=False, indent=1)
    user = f"TRANSKRİPT:\n{turns_json(turns)}\n\nTUTANAK MADDELERİ:\n{view}"
    return [{"role": "system", "content": VERIFY}, {"role": "user", "content": user}]
