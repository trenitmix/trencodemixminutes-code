# results/annotation

- `packets_v1.json`: the frozen two-phase sample and the queue the annotators labelled in
  (`analysis/annotation/select_packets.py`).
- `planted_v2.json`: the planted check items of the page the annotators used; the estimator
  reads it and removes them before it estimates.
- `design_v1.json`: the labelling design, without labels (sample sizes, records labelled twice,
  annotators, pilot, language set, planted items), written by `analysis/annotation/design.py`.
- `judge_votes_v1.jsonl`: the judges' item votes on the 120 labelled records, written by
  `analysis/annotation/judge_votes.py` from the panel routing.
- `estimates_v4_human_v4.json`: the estimates from the human labels, written by
  `analysis/annotation/estimates_v4.py`; `design_extras_human_v4.json`: the judges' intervals and
  the content-only judge comparison, written by `analysis/annotation/design_extras.py`. Both are
  rebuilt from `data/annotation/labels_raw_v1/` by `labels_v4.py` and the two scripts, with the
  commands in their docstrings.
