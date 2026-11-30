"""Estimates from protocol v4 labels.

    python analysis/annotation/estimates_v4.py --labels <first copies> --second <second copies> \\
        --name <name>

Label fields: docs/annotation/README.md, "Label schema". Every finished label (first and second
copies) must hold exactly the items the packet showed, minus the plant listed in PLANTED (the
plant file the page was built with), and its support, location and error answers must be ones the
page offers; anything else stops the script.

Design: the first LIMIT (120) queue records of results/annotation/packets_v1.json, a prefix
that holds each stratum within one record of its share (select_packets.py). Weights, the
two-phase Rao-Wu bootstrap, the rare-share rule (Wilson on Kish's effective n) and the planted
item removal are estimates.py's; every share is a ratio estimator over records. Every figure is
descriptive: no threshold or decision rule is attached.

Estimands (domain main = panel strata, negatives = the three negative strata):
  precision           D inside the window (cited or +-1; "else" is not supported) / judged; C
                      (cannot judge) counts as not supported and is reported as a count
  precision_partial   D or K inside the window / judged
  precision_anywhere  D at any location / judged
  precision_placed    D inside the window, section_ok, actions also type_ok (in-section, strict)
  precision_adj       as placed, but section_alt in a grey pair (ADJ_SECTION) also counts, and
                      an action called "not a task" too (lenient)
  type_sup            supported actions whose type is right
  recall              per category (actions, decisions): supported items / (supported items +
                      spots the annotator clicked as missing); missing = records with a spot
  todo                records whose blind to-do answer is yes
  hold                constrained negatives: blind task no (discussion-only: decision no too)
  r1                  constrained records with a decision or action item no turn supports (Y)
  naturalness         ratings 4-5 (conversation, terms)
  negatives table     per profile, counts with Wilson intervals (within a negative stratum the
                      records are a simple random sample): dialogue breaks the profile, minutes
                      list a forbidden item, a forbidden item is unsupported
  judges              main items: share of annotator-rejected items (not D inside the window)
                      that the judges' majority also rejects, and of accepted items it accepts
  agreement           the overlap records (second copies), pooled over annotator pairs: raw
                      agreement, Cohen's kappa with a bootstrap interval over records (None when
                      both copies use one class) and Gwet's AC1 with Q from the field's scale
                      (SCALE: every answer the page offers), for item fields and record fields
  annotator interval  a second interval for content and in-section precision (strict, lenient)
                      of main records: two-stage bootstrap, annotators with replacement, then
                      each drawn annotator's own records with replacement, design weights kept
                      (annotator_ci); None with fewer than two annotators
  plants              per annotator: planted content items shown and caught (K or Y)
Writes results/annotation/estimates_v4_<name>.json; its `bootstrap` field holds B and
RARE_MIN (rare_min), the event count below which a share gets Wilson or no interval.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

from trenitmix.core.files import ROOT

sys.path.insert(0, str(ROOT / "analysis" / "annotation"))

import agreement as agr
import estimates as est

LIMIT = 120  # the labelled queue prefix, packets_v1 queue[:120]
PLANTED = "results/annotation/planted_v2.json"  # the plants the page shows (content plants)
PROTOCOL = "v4"
WINDOW = ("cited", "adj")
LOC = (*WINDOW, "else")  # the location the page asks for a D or K item
SUPPORT = ("C", "D", "K", "Y")
ERRS = (None, "fabricated", "detail", "overgen", "other")  # not estimated; checked only
CONTROL = "neg/decisions_and_actions"
# Each agreement field's scale: every answer the page offers for it (Gwet's AC1 takes Q from the
# scale, not from the classes two annotators happened to use). The page also asked whether an
# action's owner and time are right; no estimate reads those answers.
SCALE = {
    "support": SUPPORT,
    "support_win": ("False", "True"),
    "section_ok": ("False", "True"),
    "type_ok": ("False", "True"),
    "rec_task": ("no", "yes"),
    "rec_decision": ("no", "yes"),
    "rec_todo": ("no", "yes"),
    "rec_missing": ("False", "True"),
}
# estimands with a second, annotator-level interval
ANN_CI = ("main/precision/struct", "main/precision_placed/struct", "main/precision_adj/struct")
# grey pairs: a section next to the item's section that also counts in the lenient reading
ADJ_SECTION = {
    "open_questions": {"follow_ups"},
    "actions": {"follow_ups"},
    "decisions": {"follow_ups"},
    "follow_ups": {"open_questions", "actions", "decisions"},
}
# estimand -> numerator prefix (the denominator is judged_<section>)
NUM = {
    "precision": "supported",
    "precision_partial": "suppart",
    "precision_anywhere": "anywhere",
    "precision_placed": "placed",
    "precision_adj": "placedadj",
}
# raw counts the results keep: main records, and negatives
RAW_MAIN = (
    *(f"judged_{s}" for s in (*est.SECTIONS, "struct")),
    "cannot_judge",
    "gold_actions",
    "gold_decisions",
)
RAW_NEG = ("cannot_judge",)


def supported(lab: dict) -> bool:
    return lab["support"] == "D" and lab["loc"] in WINDOW


def packet_counts(p: dict, rec: dict) -> dict[str, float]:
    c: dict[str, float] = {}

    def add(k: str, v: float = 1) -> None:
        c[k] = c.get(k, 0) + v

    items = {it["id"]: it for it in p["items"]}
    for iid, lab in rec["items"].items():
        sec = items[iid]["section"]
        sup = supported(lab)
        action = sec == "actions"
        placed = sup and lab["section_ok"] is True and (not action or lab["type_ok"] is True)
        sec_adj = lab["section_ok"] is True or lab.get("section_alt") in ADJ_SECTION.get(sec, ())
        placed_adj = sup and sec_adj
        if action:
            placed_adj = placed_adj and (
                lab["type_ok"] is True or lab.get("type_correct") == "not_task"
            )
        groups = [sec, "all"] if sec == "summary" else [sec, "all", "struct"]
        for s in groups:
            add(f"judged_{s}")
            add(f"supported_{s}", sup)
            add(f"suppart_{s}", lab["support"] in ("D", "K") and lab["loc"] in WINDOW)
            add(f"anywhere_{s}", lab["support"] == "D")
            add(f"placed_{s}", placed)
            add(f"placedadj_{s}", placed_adj)
        add("cannot_judge", lab["support"] == "C")
        if action and lab["type_ok"] is not None and sup:
            add("typed_sup_actions")
            add("typeok_sup_actions", lab["type_ok"] is True)
        if sec in ("actions", "decisions"):
            add(f"found_{sec}", sup)
            add(f"gold_{sec}", sup)
    spots = rec["missing"]["spots"]
    for sec, cat in (("actions", "task"), ("decisions", "decision")):
        add(f"gold_{sec}", sum(s["cat"] == cat for s in spots))
    add("records")
    add("missing_record", bool(rec["missing"]["any"]))
    b = rec["blind"]
    add("has_task", b["task"] == "yes")
    add("has_decision", b["decision"] == "yes")
    add("todo_yes", b["todo_broad"] == "yes")
    add(
        "fabricated_record",
        any(
            items[iid]["section"] in ("decisions", "actions") and lab["support"] == "Y"
            for iid, lab in rec["items"].items()
        ),
    )
    nat = rec.get("naturalness")
    if nat:
        add("nat_rated")
        add("conv_hi", nat["conversation"] >= 4)
        add("terms_hi", nat["terms"] >= 4)
    fus = [iid for iid in rec["items"] if items[iid]["section"] == "follow_ups"]
    add("fu_record", bool(fus))
    add("fu_items", len(fus))
    add("fu_supported", sum(supported(rec["items"][i]) for i in fus))
    return c


def profile_flags(stratum: str, p: dict, rec: dict) -> dict:
    """Negatives table: does the dialogue break the profile (blind answers), do the minutes list
    a forbidden item, is a forbidden item unsupported (Y). Control: no task / no action item."""
    b = rec["blind"]
    secs = {it["section"] for it in p["items"]}
    if stratum == CONTROL:
        return {"dialogue": b["task"] != "yes", "minutes": "actions" not in secs}
    forbidden = {"actions"} if stratum == "neg/decisions_only" else {"actions", "decisions"}
    broken = b["task"] == "yes" or (stratum == "neg/discussion_only" and b["decision"] == "yes")
    items = {it["id"]: it for it in p["items"]}
    bad = [iid for iid in rec["items"] if items[iid]["section"] in forbidden]
    return {
        "dialogue": broken,
        "minutes": bool(secs & forbidden),
        "unsupported": any(rec["items"][i]["support"] == "Y" for i in bad),
    }


def agreement_pairs(first: dict, second: dict) -> dict[str, list]:
    """Per agreement field, the (first, second) answer pairs of the records in both copies;
    item fields only where both answered."""
    out: dict[str, list] = {k: [] for k in SCALE}
    for k in sorted(first.keys() & second.keys()):  # every statistic ignores the order
        a, b = first[k], second[k]
        for iid in sorted(set(a["items"]) & set(b["items"])):
            x, y = a["items"][iid], b["items"][iid]
            out["support"].append((x["support"], y["support"]))
            out["support_win"].append((supported(x), supported(y)))
            for f in ("section_ok", "type_ok"):
                if x[f] is None or y[f] is None:
                    continue
                out[f].append((x[f], y[f]))
        for f, g in (
            ("task", "rec_task"),
            ("decision", "rec_decision"),
            ("todo_broad", "rec_todo"),
        ):
            out[g].append((a["blind"][f], b["blind"][f]))
        out["rec_missing"].append((bool(a["missing"]["any"]), bool(b["missing"]["any"])))
    return out


def agreement(first: dict, second: dict, b: int) -> dict:
    keys = sorted(k for k in second if k in first)
    res: dict = {"records": len(keys)}
    rng = random.Random(est.SEED)
    boots = [[rng.choice(keys) for _ in keys] for _ in range(b)] if keys else []
    boot_pairs = [
        agreement_pairs(
            {f"{i}": first[k] for i, k in enumerate(bk)},
            {f"{i}": second[k] for i, k in enumerate(bk)},
        )
        for bk in boots
    ]
    for f, ps in agreement_pairs(first, second).items():
        if not ps:
            res[f] = {"n": 0, "raw": None, "kappa": None, "ac1": None, "kappa_ci95": None}
            continue
        xs, ys = [p[0] for p in ps], [p[1] for p in ps]
        r = {
            "n": len(ps),
            "raw": sum(x == y for x, y in ps) / len(ps),
            "kappa": agr.kappa(xs, ys),
            "ac1": agr.ac1([str(x) for x in xs], [str(y) for y in ys], SCALE[f]),
            "classes": len(SCALE[f]),
            "kappa_ci95": None,
        }
        vals = []
        for bp in boot_pairs:
            pp = bp[f]
            v = agr.kappa([p[0] for p in pp], [p[1] for p in pp]) if pp else None
            if v is not None:
                vals.append(v)
        vals.sort()
        if vals:
            r["kappa_ci95"] = [vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals)) - 1]]
        res[f] = r
    return res


def annotator_ci(
    keys: list[str], who: dict[str, str], w: dict, counts: dict, specs: list, b: int
) -> dict[str, list[float] | None]:
    """A two-stage bootstrap. Each replicate draws the annotators with replacement, then, for
    each drawn annotator, that many of their own records (first copies) with replacement; the
    share is the same design-weighted ratio estimator over the drawn records. Percentile
    interval; None with fewer than two annotators in the domain."""
    by: dict[str, list[str]] = {}
    for k in keys:
        by.setdefault(who[k], []).append(k)
    names = sorted(by)
    if len(names) < 2:
        return {name: None for name, _, _ in specs}
    out: dict[str, list[float] | None] = {}
    rng = random.Random(est.SEED)
    reps = []
    for _ in range(b):
        drawn = []
        for a in (rng.choice(names) for _ in names):
            drawn += [rng.choice(by[a]) for _ in by[a]]
        reps.append(drawn)
    for name, num, den in specs:
        vals = []
        for drawn in reps:
            d = sum(w[k] * counts[k].get(den, 0) for k in drawn)
            if d:
                vals.append(sum(w[k] * counts[k].get(num, 0) for k in drawn) / d)
        vals.sort()
        out[name] = (
            [vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals)) - 1]] if vals else None
        )
    return out


def judges(root: Path, packets: dict, labels: dict, keys: list[str], w: dict) -> dict | None:
    """Main items with a judge majority: the share of annotator-rejected items the majority
    rejects too (sensitivity) and of accepted items it accepts (specificity), weighted."""
    if not (root / agr.HUMAN_SAMPLE).exists():
        return None
    items = agr.panel_rows(root)
    num = {"rej": 0.0, "rej_flag": 0.0, "acc": 0.0, "acc_ok": 0.0}
    raw = {"rej": 0, "rej_flag": 0, "acc": 0, "acc_ok": 0}
    for k in keys:
        sid = packets[k]["seed_id"]
        for iid, lab in labels[k]["items"].items():
            row = items.get((sid, iid))
            if row is None:
                raise SystemExit(f"{k} {iid}: no judge votes for a labelled main item")
            maj = agr.majority([(row["votes"].get(m) or {}).get("support") for m in agr.MODELS])
            if maj not in agr.CLASSES:  # no majority
                continue
            if supported(lab):
                num["acc"] += w[k]
                num["acc_ok"] += w[k] * (maj == "supported")
                raw["acc"] += 1
                raw["acc_ok"] += maj == "supported"
            else:
                num["rej"] += w[k]
                num["rej_flag"] += w[k] * (maj != "supported")
                raw["rej"] += 1
                raw["rej_flag"] += maj != "supported"
    return {
        "sensitivity": num["rej_flag"] / num["rej"] if num["rej"] else None,
        "specificity": num["acc_ok"] / num["acc"] if num["acc"] else None,
        "raw": raw,
    }


def load(path: Path | None, packets: dict) -> dict[str, dict]:
    if path is None:
        return {}
    out = est.load_labels(path, packets)
    for k, r in out.items():
        if r.get("protocol") != PROTOCOL:
            raise SystemExit(f"{k}: protocol {r.get('protocol')!r}, not {PROTOCOL}")
        if r.get("planted") and r["planted"]["kind"] != "content":
            raise SystemExit(f"{k}: planted kind {r['planted']['kind']!r}, not 'content'")
        for iid, lab in r["items"].items():
            dk = lab["support"] in ("D", "K")
            if (
                lab["support"] not in SUPPORT
                or dk
                and lab["loc"] not in LOC
                or lab["err"] not in ERRS
            ):
                raise SystemExit(f"{k} {iid}: an answer the page does not offer: {lab}")
    return out


def estimate(
    root: Path,
    labels_dir: Path,
    second_dir: Path | None,
    b: int = est.B,
    limit=LIMIT,
):
    if not (root / PLANTED).exists():
        raise SystemExit(f"{PLANTED}: the planted-item file the page was built with is missing")
    packets = est.load_packets(root, PLANTED)
    labels = load(labels_dir, packets)
    second = load(second_dir, packets)
    for recs in (labels, second):
        for k, r in recs.items():
            shown = {it["id"] for it in packets[k]["items"]}
            if set(r["items"]) != shown:
                diff = sorted(set(r["items"]) ^ shown)
                raise SystemExit(f"{k}: labelled items differ from the shown items: {diff}")
    rows, strata, pi_panel = est.frame(root, packets)
    rows = [r for r in rows if r["pos"] <= limit]
    if any(r["key"] is None for r in rows):
        raise SystemExit("a queue row inside the labelled prefix has no packet on the page")
    inside = est.select(rows, labels)
    w = est.weights(inside, strata, pi_panel)
    counts = {r["key"]: packet_counts(packets[r["key"]], labels[r["key"]]) for r in inside}
    stratum = {r["key"]: r["stratum"] for r in inside}
    for k, c in counts.items():
        if stratum[k] in est.CONSTRAINED:
            bad = c["has_task"] or (stratum[k] == "neg/discussion_only" and c["has_decision"])
            c["held"] = 0 if bad else 1
    dom = {
        "main": lambda k: stratum[k].startswith("panel/"),
        "negatives": lambda k: stratum[k].startswith("neg/"),
        "constrained": lambda k: stratum[k] in est.CONSTRAINED,
        "control": lambda k: stratum[k] == CONTROL,
    }
    m = dom["main"]
    specs = []
    for s in (*est.SECTIONS, "struct"):
        if s == "summary":
            names = ("precision",)
        elif s == "struct":
            names = tuple(NUM)
        else:
            names = ("precision", "precision_placed", "precision_adj")
        specs += [(f"main/{v}/{s}", m, f"{NUM[v]}_{s}", f"judged_{s}") for v in names]
    specs += [
        ("negatives/precision/struct", dom["negatives"], "supported_struct", "judged_struct"),
        ("main/type_sup/actions", m, "typeok_sup_actions", "typed_sup_actions"),
        ("main/recall/actions", m, "found_actions", "gold_actions"),
        ("main/recall/decisions", m, "found_decisions", "gold_decisions"),
        ("main/missing", m, "missing_record", "records"),
        ("main/conv_hi", m, "conv_hi", "nat_rated"),
        ("main/terms_hi", m, "terms_hi", "nat_rated"),
        ("negatives/conv_hi", dom["negatives"], "conv_hi", "nat_rated"),
        ("main/todo", m, "todo_yes", "records"),
        ("constrained/todo", dom["constrained"], "todo_yes", "records"),
        ("control/todo", dom["control"], "todo_yes", "records"),
        ("constrained/r1_records", dom["constrained"], "fabricated_record", "records"),
        ("constrained/hold", dom["constrained"], "held", "records"),
    ]
    units = {k: (w[k], counts[k]) for k in counts}
    point = {
        name: est.ratio([units[k] for k in units if keep(k)], num, den)
        for name, keep, num, den in specs
    }
    pi_h = {r["stratum"]: pi_panel[r["stratum"].split("/")[0]] for r in inside}
    ci = est.rao_wu(inside, w, counts, specs, pi_h, b=b)
    for name, keep, num, den in specs:
        cs = [counts[k] for k in counts if keep(k)]
        ev = sum(c.get(num, 0) for c in cs)
        tot = sum(c.get(den, 0) for c in cs)
        if est.is_rare(cs, num, den):
            ci[name] = est.wilson_neff([units[k] for k in counts if keep(k)], num, den)
        elif den != "records" and min(ev, tot - ev) < est.RARE_MIN:
            ci[name] = None  # too few events or non-events among items: no interval
    main_raw: dict[str, float] = {}
    neg_raw: dict[str, float] = {}
    for k, c in counts.items():
        into = main_raw if stratum[k].startswith("panel/") else neg_raw
        for name, v in c.items():
            into[name] = into.get(name, 0) + v
    # negatives table: plain shares within each profile
    negs: dict = {}
    for h in (*est.CONSTRAINED, CONTROL):
        flags = [profile_flags(h, packets[k], labels[k]) for k in counts if stratum[k] == h]
        negs[h] = {}
        for f in (
            ("dialogue", "minutes") if h == CONTROL else ("dialogue", "minutes", "unsupported")
        ):
            vals = [x[f] for x in flags]
            negs[h][f] = {
                "k": sum(vals),
                "n": len(vals),
                "ci95": est.wilson_neff([(1.0, {"e": v, "r": 1}) for v in vals], "e", "r"),
            }
    con = [k for k in counts if stratum[k] in est.CONSTRAINED]
    fu = {
        "records": len(con),
        "with_follow_ups": sum(counts[k]["fu_record"] for k in con),
        "items": sum(counts[k]["fu_items"] for k in con),
        "supported": sum(counts[k]["fu_supported"] for k in con),
    }
    plants: dict[str, dict] = {}
    for r in labels.values():
        if r.get("planted") and r["pos"] <= limit:
            p = plants.setdefault(r["annotator"], {"shown": 0, "caught": 0})
            p["shown"] += 1
            p["caught"] += r["planted"]["answer"]["support"] in ("K", "Y")
    # supported items not in their section (strict), and the part the grey pairs explain
    mis_all = point["main/precision/struct"] - point["main/precision_placed/struct"]
    mis_grey = point["main/precision_adj/struct"] - point["main/precision_placed/struct"]
    main_keys = [k for k in counts if m(k)]
    j = judges(root, packets, labels, main_keys, w)
    return {
        "misplaced_main_struct": {
            "all": mis_all,
            "grey": mis_grey,
            "grey_share": mis_grey / mis_all if mis_all else None,
        },
        "labels": labels_dir.relative_to(root).as_posix()
        if labels_dir.is_relative_to(root)
        else labels_dir.as_posix(),
        "bootstrap": {"B": b, "rare_min": est.RARE_MIN},
        "design": {
            "limit": limit,
            "used": len(inside),
            "strata": {
                h: {"N": strata[h]["N"], "n": sum(1 for r in inside if r["stratum"] == h)}
                for h in strata
            },
        },
        "estimates": {k: {"value": point[k], "ci95": ci.get(k)} for k in point},
        "raw_main": {k: v for k, v in main_raw.items() if k in RAW_MAIN},
        "raw_negatives": {k: v for k, v in neg_raw.items() if k in RAW_NEG},
        "annotator_ci": annotator_ci(
            main_keys,
            {k: labels[k]["annotator"] for k in counts},
            w,
            counts,
            [(n, num, den) for n, _, num, den in specs if n in ANN_CI],
            b,
        ),
        "negatives": negs,
        "follow_ups_constrained": fu,
        "plants": plants,
        "judges": None if j is None else {**j, "raw": {"rej": j["raw"]["rej"]}},
        "agreement": agreement(labels, second, b) if second else None,
    }


def parse_args(argv=None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--labels", required=True, type=Path)
    ap.add_argument("--second", type=Path)
    ap.add_argument("--name", required=True)
    ap.add_argument("--b", type=int, default=est.B)
    return ap.parse_args(argv)


def main(argv=None) -> None:
    a = parse_args(argv)
    second = None if a.second is None else ROOT / a.second
    res = estimate(ROOT, ROOT / a.labels, second, b=a.b)
    out = ROOT / "results" / "annotation" / f"estimates_v4_{a.name}.json"
    out.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(out.relative_to(ROOT))


if __name__ == "__main__":
    main()
