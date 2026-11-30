import json
import sys

import pytest

from trenitmix.core.files import ROOT

sys.path.insert(0, str(ROOT / "analysis" / "summary"))

import minutes_v2_stats as mv2

from trenitmix.core.minutes_v2 import SECTIONS

# as data/raw/minutes_v2_full_v1/minutes_v2.summary.json, which carries more keys
RUN = {
    "stage": "minutes_v2",
    "base_url": "https://openrouter.ai/api/v1",
    "provider": {"only": ["deepinfra"], "allow_fallbacks": False},
    "concurrency": 128,
    "requests": 3,
    "errors": 0,
    "wall_s": 771.1,
    "completion_tokens": 5400,
    "completion_tokens_per_s": 7.0,
    "cost_usd": 0.0032,
    "budget_usd": 5.0,
}


def minutes(**given):
    """A D1-passing record has every section, empty ones as []."""
    return {s: given.get(s, []) for s in SECTIONS}


def write(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def test_counts_only_d1_passing_records_and_keeps_the_run_environment(tmp_path):
    act = {"owner": "Mert", "task": "x", "type": "assignment", "time": "yarın", "evidence": []}
    item = {"text": "x", "evidence": []}
    mert = {"name": "Mert", "role": "Backend Dev"}  # participants are not items
    write(
        tmp_path / mv2.MINUTES,
        [
            {
                "seed_id": "a",
                "minutes": minutes(
                    summary=[item, item], participants=[mert], decisions=[item], actions=[act]
                ),
            },
            {"seed_id": "b", "minutes": minutes(summary=[item], decisions=[item])},
            {"seed_id": "c", "minutes": None},
            {"seed_id": "d", "minutes": minutes(summary=[item], actions=[act, act])},  # fails D1
        ],
    )
    failed = {"d": ["follow_ups/1: person must be non-empty text"]}
    write(
        tmp_path / mv2.CHECKS, [{"seed_id": s, "checks": {"D1": failed.get(s, [])}} for s in "abcd"]
    )
    (tmp_path / mv2.RUN).write_text(json.dumps(RUN), encoding="utf-8")
    res = mv2.compute(tmp_path)
    assert res["records_d1_pass"] == 2
    assert res["items"] == {
        "summary": 3,
        "decisions": 2,
        "actions": 1,
        "follow_ups": 0,
        "open_questions": 0,
        "risks": 0,
    }
    assert res["empty_actions_share"] == pytest.approx(0.5)
    assert res["run"] == {
        "base_url": "https://openrouter.ai/api/v1",
        "provider": {"only": ["deepinfra"], "allow_fallbacks": False},
        "concurrency": 128,
        "requests": 3,
        "errors": 0,
        "wall_s": 771.1,
        "completion_tokens_per_s": 7.0,
        "cost_usd": 0.0032,
    }
