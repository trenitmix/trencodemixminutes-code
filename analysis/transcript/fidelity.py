"""Card fidelity: unusual combinations on the seed cards; does each dialogue realise its card?

    python analysis/transcript/fidelity.py
    python analysis/transcript/fidelity.py data/corpus/full_v1.jsonl --name full_v1

Without a corpus, the main seed cards of configs/seeds.toml: the number of values on each card
axis (axes), the participant counts a card can have (participant_counts), the share of cards
that hold one of three unusual combinations (any_check), and each check on the cards of its
meeting type:
  one_on_one_gt2          a one_on_one card with more than two roles
  vendor_call_no_vendor   a vendor_call card without "Vendor PM"
  security_review_no_sec  a security_review card without "Security"
The checks are our conventions of each meeting type, not errors: such meetings can exist. To
check more, add an entry to CHECKS: any_check counts every check in it. The paper's
SeedUnusualShare macro is any_check over these three; another check changes it.
With a corpus (each record holds its transcript and its card, "seed"), declared vs realised:
  speakers_equal_declared   share of dialogues with as many distinct speaker names as the card
                            has roles
  slots_realised_exact      share of the card's role slots realised by a speaker whose most
                            frequent tag role is exactly that role; each slot and each speaker
                            counts once
  nameless_transcripts      dialogues with at least one nameless tag ("[CTO]:")
  all_nameless_transcripts  dialogues whose every tag is nameless: no speaker is counted in them
  swapped_tag_speakers      speakers whose name is one of the card's roles: a dialogue that mixes
                            "[NAME-ROLE]" and "[ROLE-NAME]" tags is read in its majority order,
                            so the minority tags swap name and role and miss an exact slot
An empty transcript is a failed generation, not evidence about fidelity: it is counted
(empty_transcripts) and left out of the shares.
Writes results/transcript/fidelity_seeds.json or results/transcript/fidelity_<name>.json.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from trenitmix.core.files import ROOT, read_jsonl
from trenitmix.core.turns import norm, parse
from trenitmix.seeds.seeds import generate, load_config

CONFIG = ROOT / "configs" / "seeds.toml"
# check: (meeting type it applies to, test on the card's roles)
CHECKS = {
    "one_on_one_gt2": ("one_on_one", lambda roles: len(roles) > 2),
    "vendor_call_no_vendor": ("vendor_call", lambda roles: "Vendor PM" not in roles),
    "security_review_no_sec": ("security_review", lambda roles: "Security" not in roles),
}


def share(cards: list[dict], hit) -> dict:
    n = sum(hit(c) for c in cards)
    return {"cards": len(cards), "hits": n, "share": n / len(cards) if cards else None}


def card_axes(cfg: dict) -> dict:
    axes = cfg["axes"]
    return {
        "axes": {name: len(values) for name, values in axes.items()},
        "participant_counts": sorted(axes["participant_count"]),
    }


def unusual(cards: list[dict]) -> dict:
    out = {
        k: share([c for c in cards if c["meeting_type"] == mt], lambda c, t=test: t(c["roles"]))
        for k, (mt, test) in CHECKS.items()
    }
    out["any_check"] = share(
        cards, lambda c: any(c["meeting_type"] == mt and t(c["roles"]) for mt, t in CHECKS.values())
    )
    return out


def record(transcript: str, card: dict) -> dict:
    roles = card.get("roles") or []
    p = parse(transcript, roles)
    by_name: dict[str, Counter] = {}
    for t in p.turns:
        if t.name:
            by_name.setdefault(t.name.casefold(), Counter())[t.role] += 1
    # a speaker's role is the most frequent role of their tags (ties: alphabetical)
    speaker_roles = Counter(min(c, key=lambda r: (-c[r], r)) for c in by_name.values())
    return {
        "empty": not transcript.strip(),
        "declared": len(roles),
        "speakers": len(by_name),
        "exact": sum((speaker_roles & Counter(roles)).values()),
        "turns": len(p.turns),
        "nameless": p.nameless,
        "swapped": sum(norm(n) in {norm(r) for r in roles} for n in by_name),
    }


def summary(recs: list[dict]) -> dict:
    out: dict = {"transcripts": len(recs), "empty_transcripts": sum(r["empty"] for r in recs)}
    recs = [r for r in recs if not r["empty"]]
    if recs:
        slots = sum(r["declared"] for r in recs)
        out["speakers_equal_declared"] = sum(r["speakers"] == r["declared"] for r in recs) / len(
            recs
        )
        out["slots_realised_exact"] = sum(r["exact"] for r in recs) / slots if slots else None
        out["nameless_transcripts"] = sum(r["nameless"] > 0 for r in recs)
        out["all_nameless_transcripts"] = sum(0 < r["turns"] == r["nameless"] for r in recs)
        out["swapped_tag_speakers"] = sum(r["swapped"] for r in recs)
    return out


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("corpus", type=Path, nargs="?")
    ap.add_argument("--name")
    args = ap.parse_args(argv)
    if args.corpus and not args.name:
        ap.error("--name is required with a corpus")
    if args.corpus:
        recs = [record(r["transcript"] or "", r["seed"] or {}) for r in read_jsonl(args.corpus)]
        res = {"source": args.corpus.as_posix(), **summary(recs)}
        out = ROOT / "results" / "transcript" / f"fidelity_{args.name}.json"
    else:
        cfg = load_config(CONFIG)
        cards = generate(cfg)
        res = {"config": CONFIG.relative_to(ROOT).as_posix(), "cards": len(cards)}
        res |= card_axes(cfg)
        res |= unusual(cards)
        out = ROOT / "results" / "transcript" / "fidelity_seeds.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for k, v in res.items():
        print(f"{k:26} {v}")
    print(f"-> {out.relative_to(ROOT).as_posix()}")


if __name__ == "__main__":
    main()
