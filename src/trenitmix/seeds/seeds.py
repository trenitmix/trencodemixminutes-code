"""Seed cards: one recipe per meeting, from which the teacher writes a transcript.

Every axis is drawn independently and uniformly, so a card can be inconsistent
(a one-on-one with six people); the teacher resolves it. Roles may repeat. Deterministic given
random_seed; seed_id is the sha1 of the card's content. A config whose axes include
outcome_profile (the designed-negative stratum) also gives each card a profile: what the
meeting may produce (generate.render turns it into a prompt constraint; intent, not a label).

Usage: python -m trenitmix.seeds.seeds configs/seeds.toml data/seeds/seeds.jsonl
"""

from __future__ import annotations

import hashlib
import json
import random
import sys
import tomllib
from pathlib import Path

AXES = ("meeting_type", "company", "tone", "component", "work_type")


def load_config(path: Path) -> dict:
    return tomllib.loads(path.read_text(encoding="utf-8"))


def seed_id(card: dict) -> str:
    blob = json.dumps(card, sort_keys=True, ensure_ascii=False)
    return hashlib.sha1(blob.encode("utf-8")).hexdigest()


def draw_card(rng: random.Random, cfg: dict) -> dict:
    axes = cfg["axes"]
    card = {name: rng.choice(axes[name]) for name in AXES}
    n_participants = rng.choice(axes["participant_count"])
    # With replacement: a meeting can have two backend devs or three testers.
    card["roles"] = sorted(rng.choices(axes["roles"], k=n_participants))
    # Only the designed-negative stratum has this axis (configs/seeds_negatives.toml). It is
    # drawn last, so the main config's random stream and seed_ids stay as they were.
    # The profile is design intent, not a label: it only asks the teacher for what the meeting
    # may produce (e.g. no action items), and the teacher may not comply; how often it does is
    # measured, not assumed. A record's label is read from its transcript
    # (generate.ground_truth), never from this field.
    if "outcome_profile" in axes:
        card["outcome_profile"] = rng.choice(axes["outcome_profile"])
    return card


def generate(cfg: dict) -> list[dict]:
    rng = random.Random(cfg["random_seed"])
    cards: dict[str, dict] = {}
    for _ in range(cfg["n_seeds"] * 50):
        if len(cards) == cfg["n_seeds"]:
            break
        card = draw_card(rng, cfg)
        cards.setdefault(seed_id(card), card)
    if len(cards) < cfg["n_seeds"]:
        raise RuntimeError(f"only {len(cards)} unique cards, {cfg['n_seeds']} requested")
    return [{**card, "seed_id": sid} for sid, card in cards.items()]


def main(argv: list[str]) -> None:
    config_path, out_path = Path(argv[1]), Path(argv[2])
    if out_path.exists():
        raise SystemExit(f"refusing to overwrite {out_path}")
    cards = generate(load_config(config_path))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        for card in cards:
            f.write(json.dumps(card, ensure_ascii=False) + "\n")
    print(f"{len(cards)} cards -> {out_path}")


if __name__ == "__main__":
    main(sys.argv)
