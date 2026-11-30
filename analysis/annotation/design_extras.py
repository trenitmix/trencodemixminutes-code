"""Design figures quoted beside the estimates.

    python analysis/annotation/design_extras.py --name <name> --labels <first copies>

--name picks results/annotation/estimates_v4_<name>.json. --labels must be the labels directory
that file was made from (its "labels" field): otherwise the script stops.

This script is not part of the preregistered estimator: it reads its output. The design figures
that need no labels (sample sizes, double-labelled records, the page build) are design.py's.
  judges       95 % intervals of the judges' sensitivity (of the main items annotators reject,
               the weighted share the judges' majority rejects too) and specificity, the
               estimator's point values: a percentile bootstrap over main records (B, SEED
               below), each record carrying its design weight and its item counts. The
               resampling is not stratified and is not the estimator's two-phase bootstrap.
               Like the estimator's point values these cover every main item with a judge
               majority, summary included. judge_content gives point values and intervals with
               summary items left out (the content items of the baseline table)
  plants       the number of annotators with planted items (per-annotator counts are in the
               estimates file)
Writes results/annotation/design_extras_<name>.json.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

from trenitmix.core.files import ROOT, read_json

sys.path.insert(0, str(ROOT / "analysis" / "annotation"))

import estimates as est
import estimates_v4 as e4

B, SEED = 2000, 20261019
BOOT_METHOD = (
    "percentile bootstrap over main records, not stratified; each record keeps its design "
    "weight (not the estimator's two-phase bootstrap)"
)
CONTENT_EXCLUDED = ("summary",)


def judge_ratio(units: list[tuple[float, dict]], num: str, den: str) -> float | None:
    """The estimator's weighted ratio: sum w * num / sum w * den over records."""
    d = sum(w * r[den] for w, r in units)
    return sum(w * r[num] for w, r in units) / d if d else None


def judge_boot(units: list[tuple[float, dict]], b: int = B, seed: int = SEED) -> dict:
    """Percentile intervals of sensitivity and specificity, resampling records."""
    rng = random.Random(seed)
    vals: dict[str, list[float]] = {"sensitivity": [], "specificity": []}
    for _ in range(b):
        s = [units[rng.randrange(len(units))] for _ in units]
        for key, num, den in (("sensitivity", "rej_flag", "rej"), ("specificity", "acc_ok", "acc")):
            v = judge_ratio(s, num, den)
            if v is not None:
                vals[key].append(v)
    out = {}
    for key, v in vals.items():
        v.sort()
        out[key] = [v[int(0.025 * len(v))], v[int(0.975 * len(v)) - 1]] if v else None
    return out


def drop_sections(labels: dict, sections: tuple[str, ...]) -> dict:
    """A copy of the labels without the items of the given sections ("summary/0" -> summary)."""
    return {
        k: {**r, "items": {i: v for i, v in r["items"].items() if i.split("/")[0] not in sections}}
        for k, r in labels.items()
    }


def judge_units(root: Path, labels_dir: Path, exclude: tuple = ()) -> tuple:
    """Main records as (design weight, judge counts), built with the estimator's own functions,
    and the estimator's point values on all of them (to check the units). Items of the sections
    in `exclude` are left out of the judge counts only (selection and weights are the
    estimator's, from all labels)."""
    packets = est.load_packets(root, e4.PLANTED)
    labels = e4.load(labels_dir, packets)
    rows, strata, pi_panel = est.frame(root, packets)
    inside = est.select([r for r in rows if r["pos"] <= e4.LIMIT], labels)
    w = est.weights(inside, strata, pi_panel)
    keys = [r["key"] for r in inside if r["stratum"].startswith("panel/")]
    judged = drop_sections(labels, exclude)
    units = [(w[k], e4.judges(root, packets, judged, [k], w)["raw"]) for k in keys]
    return units, e4.judges(root, packets, judged, keys, w)


def extras(est4: dict, boot: dict, content: dict) -> dict:
    return {
        "judge_sens": {"ci95": boot.get("sensitivity")},
        "judge_spec": {"ci95": boot.get("specificity")},
        "bootstrap": {"B": B, "method": BOOT_METHOD},
        "judge_content": content,
        "plant_annotators": len(est4["plants"]),
    }


def main(argv=None, root: Path = ROOT) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--name", required=True)
    ap.add_argument("--labels", required=True, help="the first-label dir of the estimates file")
    a = ap.parse_args(argv)
    est_path = root / "results" / "annotation" / f"estimates_v4_{a.name}.json"
    est4 = read_json(est_path)
    if a.labels != est4["labels"]:
        raise SystemExit(f"--labels must be {est4['labels']} (the labels of {est_path.name})")
    units, point = judge_units(root, root / a.labels)
    for key in ("sensitivity", "specificity"):  # the units must give the printed values
        if abs((point[key] or 0) - (est4["judges"][key] or 0)) > 1e-12:
            raise SystemExit(f"{key}: {point[key]} here, {est4['judges'][key]} in {est_path}")
    boot = judge_boot(units)
    cunits, cpoint = judge_units(root, root / a.labels, exclude=CONTENT_EXCLUDED)
    content = {
        "sensitivity": cpoint["sensitivity"],
        "specificity": cpoint["specificity"],
        "ci95": judge_boot(cunits),
    }
    res = extras(est4, boot, content)
    out = root / "results" / "annotation" / f"design_extras_{a.name}.json"
    out.write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
