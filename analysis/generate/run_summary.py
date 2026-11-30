"""Summary of one generation run: what was sent, what came back, what it cost.

    python analysis/generate/run_summary.py data/raw/full_v1 --name full_v1

Input: a direct run directory of trenitmix.generate.teacher (OUT/<stage>.jsonl for every stage
the run has: transcript, has_task). The records are checked one by one, because a summary can
only say what the client counted:
  records per call, records with a problem, providers and models that answered,
  finish reasons, how close completion_tokens came to the call's max_tokens
  (a cut answer is detected from usage: providers do not report it the same way), and cost.
A stage's OUT/<stage>.summary.json, where the run has one, adds its environment and totals
(base_url, provider routing, concurrency, wall time, completion tokens, usage.cost, budget);
a stage without one is summarised from its records alone.
Writes results/generate/run_summary_<name>.json. data/ is not in git; this file is the
record of the run that the paper cites.
"""

from __future__ import annotations

import argparse
import json
import math
from collections import Counter
from pathlib import Path

from trenitmix.core.files import ROOT, read_json, read_jsonl

STAGES = ("transcript", "has_task")
# Fields of <stage>.summary.json copied as they are.
SUMMARY_FIELDS = (
    "started_at",
    "base_url",
    "provider",
    "concurrency",
    "requests",
    "errors",
    "wall_s",
    "completion_tokens",
    "completion_tokens_per_s",
    "cost_usd",
    "budget_usd",
    "stopped_by_budget",
    "sent",
    "not_sent",
)


def check_records(records: list[dict]) -> dict:
    """Per call: counts, problems, who answered, and the largest share of max_tokens used."""
    by_call: dict[str, list[dict]] = {}
    for r in records:
        by_call.setdefault(r["call"], []).append(r)
    out = {}
    for call, rs in sorted(by_call.items()):
        used = [r["usage"]["completion_tokens"] / r["params"]["max_tokens"] for r in rs]
        out[call] = {
            "records": len(rs),
            "with_problem": sum(1 for r in rs if r["problems"]),
            "problems": dict(Counter(p for r in rs for p in r["problems"])),
            "providers": dict(Counter(r["provider"] for r in rs)),
            "models": dict(Counter(r["model"] for r in rs)),
            "finish_reasons": dict(Counter(str(r["finish_reason"]) for r in rs)),
            "max_tokens_share_max": max(used),
            "at_max_tokens": sum(1 for u in used if u >= 1.0),
            "cost_usd": sum(r["usage"]["cost"] for r in rs),
        }
    return out


def summarise(run: Path) -> dict:
    stages = {}
    for stage in [s for s in STAGES if (run / f"{s}.jsonl").exists()]:
        records = check_records(read_jsonl(run / f"{stage}.jsonl"))
        stages[stage] = {"records": records}
        if not (run / f"{stage}.summary.json").exists():
            continue
        s = read_json(run / f"{stage}.summary.json")
        # The summary file's cost and the records must add up to the same total.
        counted = sum(c["cost_usd"] for c in records.values())
        if not math.isclose(s["cost_usd"], counted, rel_tol=1e-9, abs_tol=1e-12):
            raise SystemExit(f"{stage}: summary cost {s['cost_usd']} != records {counted}")
        stages[stage] = {"summary": {k: s[k] for k in SUMMARY_FIELDS}, "records": records}
    calls = [c for st in stages.values() for c in st["records"].values()]
    return {
        "source": run.as_posix(),
        "stages": stages,
        "total": {
            "requests": sum(c["records"] for c in calls),
            "cost_usd": sum(c["cost_usd"] for c in calls),
            "records_with_problem": sum(c["with_problem"] for c in calls),
        },
    }


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("run", type=Path)
    ap.add_argument("--name", required=True)
    args = ap.parse_args(argv)
    res = summarise(args.run)
    out = ROOT / "results" / "generate" / f"run_summary_{args.name}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    t = res["total"]
    print(
        f"requests={t['requests']} problems={t['records_with_problem']} "
        f"cost_usd={t['cost_usd']:.4f} -> {out.relative_to(ROOT)}"
    )


if __name__ == "__main__":
    main()
