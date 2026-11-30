"""Zero-shot baseline table: how two models outside the teacher's and the panel's families do
the corpus's minutes task on the test split.

    python analysis/baseline/table.py

Every system gets the same numbered transcript and the teacher's prompt
(trenitmix.generate.minutes_v2 with configs/baseline/*.toml). Over the test records of
results/corpus/splits_full_v1.json, per system: the share of records whose answer follows
the schema (D1); among those, the share passing each deterministic check D2-D7
(trenitmix.select.checks_v2), D8 over the designed negatives that forbid actions; items per
section (actions and open questions); ROUGE-L F1 of the item text against the teacher's
minutes (records where both pass D1); and the share of content items the panel's majority (two
of three judges) calls supported and unsupported, over the records every system passes D1 on
and every judge answered, with a record bootstrap interval for the supported share.
Descriptive only: no ranking is claimed.
Writes results/baseline/table.json.
"""

from __future__ import annotations

import json
import math
import random
import tomllib
from collections import Counter
from pathlib import Path

from trenitmix.core.files import ROOT, read_json, read_jsonl
from trenitmix.core.minutes_v2 import EVIDENCED, items, schema_problems
from trenitmix.select.checks_v2 import CHECKS, fold, run, squash

SPLITS = "results/corpus/splits_full_v1.json"
SYSTEMS = {
    "Teacher": "data/raw/minutes_v2_full_v1/minutes_v2.jsonl",
    "Gemma": "data/baseline/full_gemma-4-31b/minutes_v2.jsonl",
    "Gptoss": "data/baseline/full_gpt-oss-120b/minutes_v2.jsonl",
}
JUDGES = ("glm-5.3", "nemotron-3-ultra", "mimo-v2.6-pro")
PANEL = {
    "Teacher": "data/raw/panel_full_v1/{judge}",
    "Gemma": "data/baseline/panel_full/gemma-4-31b__{judge}",
    "Gptoss": "data/baseline/panel_full/gpt-oss-120b__{judge}",
}
CONTENT = tuple(s for s in EVIDENCED if s != "summary")
TEXT = {"actions": "task"}  # the item's text field; "text" elsewhere
NO_ACTIONS = ("decisions_only", "discussion_only")
BOOT_B, BOOT_SEED = 2000, 20261019  # panel interval: record bootstrap
CONFIGS = {"Gemma": "gemma-4-31b", "Gptoss": "gpt-oss-120b"}
# D1 failures by their first schema problem (trenitmix.core.minutes_v2.schema_problems); topics
# do not import each other, so this is a copy of analysis/corpus/d1_reasons.REASONS (tested)
REASONS = (
    ("not a JSON object", "not JSON"),
    ("follow_ups/", "type must be one of", "follow-up type outside the list"),
    ("summary/", "evidence must be a list", "summary evidence not 1-3 items"),
    ("actions/", "owner must be non-empty", "empty action owner"),
    ("actions/", "type must be one of", "action type outside the list"),
    ("summary: must have", "summary not 2-4 sentences"),
)
PER_SECTION = ("actions", "open_questions")


def tokens(s: str) -> list[str]:
    return s.replace("İ", "i").replace("I", "ı").lower().split()


def lcs(a: list[str], b: list[str]) -> int:
    prev = [0] * (len(b) + 1)
    for x in a:
        cur = [0]
        for j, y in enumerate(b):
            cur.append(prev[j] + 1 if x == y else max(prev[j + 1], cur[j]))
        prev = cur
    return prev[-1]


def rouge_l(cand: str, ref: str) -> float:
    """ROUGE-L F1 (beta 1) over whitespace tokens after Turkish case folding."""
    c, r = tokens(cand), tokens(ref)
    n = lcs(c, r)
    if not n:
        return 0.0
    p, q = n / len(c), n / len(r)
    return 2 * p * q / (p + q)


def item_text(m: dict) -> str:
    return " ".join(it[TEXT.get(iid.split("/")[0], "text")] for iid, it in items(m))


def share(k: int, n: int) -> float | None:
    return k / n if n else None


def latest(rows: list[dict]) -> dict[str, dict]:
    """One answer per record: a later line (a retry run) replaces an earlier error."""
    out: dict[str, dict] = {}
    for r in rows:
        if r["seed_id"] not in out or r.get("minutes") is not None:
            out[r["seed_id"]] = r
    return out


def answers(path: Path) -> dict[str, dict]:
    """A run's rows plus its sibling `<run>_retry/` rows (re-sent errors), retry last."""
    retry = path.parent.with_name(path.parent.name + "_retry") / path.name
    return latest(read_jsonl(path) + (read_jsonl(retry) if retry.exists() else []))


def wilson(k: int, n: int, z: float = 1.959963984540054) -> list[float] | None:
    """95 % Wilson score interval for k of n."""
    if not n:
        return None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0.0, c - h), 4), round(min(1.0, c + h), 4)]


def strip_edges(s: str) -> str:
    return fold(squash(s)).strip(" .,!?;:\"'\u2026")


def quote_level(ok: dict[str, dict]) -> dict:
    """D3 per quotation: quotations not in their turn (D3's whitespace-only rule), and how many
    of those are found once case is folded and edge punctuation dropped."""
    n = bad = case = 0
    for r in ok.values():
        text = {t["turn"]: t["text"] for t in r["turns"]}
        for _, it in items(r["minutes"]):
            for e in it["evidence"]:
                if e["turn"] not in text:
                    continue
                n += 1
                q, t = e["quote"], text[e["turn"]]
                if squash(q) in squash(t):
                    continue
                bad += 1
                case += strip_edges(q) in fold(squash(t))
    return {"quotes": n, "not_in_turn": bad, "rate": share(bad, n), "case_or_edge_only": case}


def d1_reason(msg: str) -> str:
    for *parts, name in REASONS:
        if all(p in msg for p in parts):
            return name
    return "other"


def panel_counts(
    recs: dict[str, dict], answers: list[dict[str, dict]], keep: set[str]
) -> dict[str, tuple[int, int, int]]:
    """Per kept record: content items, majority-supported, majority-unsupported."""
    out = {}
    for sid in sorted(keep):
        n = sup = uns = 0
        for iid, _ in items(recs[sid]["minutes"]):
            if iid.split("/")[0] not in CONTENT:
                continue
            votes = [(a.get(sid) or {}).get(iid) for a in answers]
            n += 1
            sup += majority(votes, "supported")
            uns += majority(votes, "unsupported")
        out[sid] = (n, sup, uns)
    return out


def boot_ci(
    counts: dict[str, tuple[int, int, int]], b: int = BOOT_B, seed: int = BOOT_SEED
) -> tuple[float, float]:
    """95 % percentile interval of the supported share, resampling records (the item shares
    of one record are not independent)."""
    keys = sorted(counts)
    rng = random.Random(seed)
    vals = []
    for _ in range(b):
        draw = [counts[rng.choice(keys)] for _ in keys]
        n = sum(x[0] for x in draw)
        if n:
            vals.append(sum(x[1] for x in draw) / n)
    vals.sort()
    return vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals)) - 1]


def run_settings(base: Path, panel: Path) -> dict:
    """Request values the text names, read from the configs; unequal values stop the script."""
    calls = {
        k: tomllib.loads((base / f"{c}.toml").read_text(encoding="utf-8"))["calls"]["minutes_v2"]
        for k, c in CONFIGS.items()
    }
    temps = {c["temperature"] for c in calls.values()}
    if len(temps) != 1:
        raise SystemExit(f"baseline temperatures differ: {sorted(temps)}")
    judge = {
        tomllib.loads((panel / f"{j}.toml").read_text(encoding="utf-8"))["calls"]["verify"][
            "temperature"
        ]
        for j in JUDGES
    }
    if len(judge) != 1:
        raise SystemExit(f"judge temperatures differ: {sorted(judge)}")
    return {
        "temperature": temps.pop(),
        "gptoss_max_tokens": calls["Gptoss"]["max_tokens"],
        "gptoss_effort": calls["Gptoss"]["reasoning"]["effort"],
        "panel_temperature": judge.pop(),
    }


def run_facts(path: Path, test: list[str]) -> dict:
    """Records re-sent after a provider error (the <run>_retry/ rows), answers whose content
    did not parse, and cut answers (finish_reason "length", or empty content with the whole
    completion budget used), over the test records' final answers."""
    retry = path.parent.with_name(path.parent.name + "_retry") / path.name
    final = answers(path)
    out = {
        "retried": len(read_jsonl(retry)) if retry.exists() else 0,
        "not_json": 0,
        "truncated": 0,
    }
    for sid in test:
        r = final.get(sid)
        if not r:
            continue
        if r.get("content") and r.get("minutes") is None:
            out["not_json"] += 1
        used = (r.get("usage") or {}).get("completion_tokens") or 0
        cap = (r.get("params") or {}).get("max_tokens")
        if r.get("finish_reason") == "length" or (
            r.get("finish_reason") is not None and not r.get("content") and cap and used >= cap
        ):
            out["truncated"] += 1
    return out


def majority(votes: list[dict | None], support: str) -> bool:
    return sum(1 for v in votes if v and v["support"] == support) >= 2


def verify_answers(dirs: list[Path]) -> list[dict[str, dict]]:
    """Per judge: seed_id -> the parsed verify answer."""
    return [
        {
            r["seed_id"]: r.get("parsed")
            for r in read_jsonl(d / "panel.jsonl")
            if r["call"] == "verify"
        }
        for d in dirs
    ]


def judged(recs: dict[str, dict], answers: list[dict[str, dict]]) -> set[str]:
    """Records whose minutes pass D1 and that every judge answered (the teacher's panel ran on
    a sample)."""
    return {s for s, r in recs.items() if not r["checks"]["D1"] and all(s in a for a in answers)}


def panel_shares(recs: dict[str, dict], counts: dict[str, tuple[int, int, int]]) -> dict:
    n = sum(c[0] for c in counts.values())
    return {
        "records": len(counts),
        "negatives": sum(recs[s].get("source") == "negatives" for s in counts),
        "items": n,
        "supported": share(sum(c[1] for c in counts.values()), n),
        "unsupported": share(sum(c[2] for c in counts.values()), n),
        "supported_ci": boot_ci(counts),
    }


def system_row(rows: dict[str, dict], test: list[str], teacher: dict[str, dict] | None) -> dict:
    recs = {}
    for sid in test:
        r = rows.get(sid)
        m = r.get("minutes") if r else None
        recs[sid] = {**(r or {}), "checks": run(m, r["turns"], r["profile"]) if r else None}
    ok = {s: r for s, r in recs.items() if r["checks"] and not r["checks"]["D1"]}
    out = {"records": len(test)}
    out["D1"] = share(len(ok), len(test))
    out["D1_n"] = [len(ok), len(test)]
    out["D1_reasons"] = dict(
        Counter(
            d1_reason(schema_problems(r.get("minutes"))[0]) if r.get("seed_id") else "no answer"
            for r in recs.values()
            if not (r["checks"] and not r["checks"]["D1"])
        )
    )
    for c in CHECKS[1:7]:
        out[c] = share(sum(1 for r in ok.values() if not r["checks"][c]), len(ok))
    neg = [r for r in ok.values() if r["profile"] in NO_ACTIONS]
    cnt = Counter(iid.split("/")[0] for r in ok.values() for iid, _ in items(r["minutes"]))
    out["D8"] = share(sum(1 for r in neg if not r["checks"]["D8"]), len(neg))
    out["D8_n"] = [sum(1 for r in neg if not r["checks"]["D8"]), len(neg)]
    out["D8_ci"] = wilson(*out["D8_n"])
    out["quote_level"] = quote_level(ok)
    out["items_per_record"] = share(sum(cnt.values()), len(ok))
    out["per_section"] = {s: share(cnt[s], len(ok)) for s in PER_SECTION}
    if teacher is not None:
        both = [s for s in ok if s in teacher]
        f = [rouge_l(item_text(ok[s]["minutes"]), item_text(teacher[s]["minutes"])) for s in both]
        out["rouge_l"] = {"records": len(both), "mean": sum(f) / len(f) if f else None}
    out["_ok"] = ok
    return out


def main() -> None:
    splits = read_json(ROOT / SPLITS)["assignment"]
    rows = {k: answers(ROOT / p) for k, p in SYSTEMS.items()}
    test = sorted(s for s, v in splits.items() if v == "test")
    res = {"Teacher": system_row(rows["Teacher"], test, None)}
    for k in ("Gemma", "Gptoss"):
        res[k] = system_row(rows[k], test, res["Teacher"]["_ok"])
    ans = {k: verify_answers([ROOT / PANEL[k].format(judge=j) for j in JUDGES]) for k in res}
    # paired: records every system's minutes pass D1 on and every judge answered for each
    common = set.intersection(*(judged(res[k]["_ok"], ans[k]) for k in res))
    for k, r in res.items():
        ok = r.pop("_ok")
        r["panel"] = panel_shares(ok, panel_counts(ok, ans[k], common))
    run = run_settings(ROOT / "configs" / "baseline", ROOT / "configs" / "panel")
    facts = {k: run_facts(ROOT / SYSTEMS[k], test) for k in CONFIGS}
    run.update(
        gemma_retried=facts["Gemma"]["retried"],
        gptoss_not_json=facts["Gptoss"]["not_json"],
        truncated=sum(f["truncated"] for f in facts.values()),
    )
    out = ROOT / "results" / "baseline" / "table.json"
    out.write_text(json.dumps({**res, "_run": run}, indent=2) + "\n", encoding="utf-8")
    print(out.relative_to(ROOT))


if __name__ == "__main__":
    main()
