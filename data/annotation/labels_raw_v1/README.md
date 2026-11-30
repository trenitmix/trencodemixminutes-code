# data/annotation/labels_raw_v1

The human labels of the minutes evaluation, one file per annotator: `labels_e1.json` …
`labels_e4.json`. Annotators are named by pseudonym (`e1`–`e4`); `annotators.json` lists them and
records that no author of the paper labelled (`author_annotator: null`).

Each file holds the annotator's finished packets as the labelling page saved them (page protocol
v4), keyed by queue position (`"12"`; `"12b"` is the second label of a record labelled twice), and
`skipped_protocol` (bodies of an older page, none here). A body keeps the page's own field names;
the label schema is in `docs/annotation/README.md`. The planted check item of a packet is flagged
(`"planted": true`) under its own id; the other items carry their minutes ids.

How the files were made: each annotator exported their labels from the page; the exports were
unpacked into one body per packet, the finished v4 bodies were collected per annotator, and the
annotators' names were replaced by the pseudonyms. These steps read files that hold the
annotators' names and are not part of the release.

`analysis/annotation/labels_v4.py` turns these files into the per-packet label files the
estimator (`analysis/annotation/estimates_v4.py`) reads:

    python analysis/annotation/labels_v4.py data/annotation/labels_raw_v1/labels_e*.json \
        --out data/annotation/labels_v4 --second-out data/annotation/labels_v4_second
