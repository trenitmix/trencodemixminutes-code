# data/annotation/labels_raw_lang_v1

The human word-language labels of the language set, one file per reader: `labels_e1.json` (the
first reader, all 10 packets of `data/annotation/packets_v1/page/dil.json`, keys `d<pos>`) and
`labels_e2.json` (the second reader, the first 5 of them, keys `d<pos>r2`). The pseudonyms are
the same as in `data/annotation/labels_raw_v1/`: `e1` and `e2` are two of the four minutes
annotators. `annotators.json` lists all four pseudonyms, as in `labels_raw_v1`, and records that
no author of the paper labelled (`author_annotator: null`); only `e1` and `e2` labelled this set.

Each file holds the reader's finished packets as the labelling page saved them (page protocol
v4), keyed by packet key, and `skipped_protocol` (bodies of an older page, none here). A body
keeps the page's own field names; the label schema is in `docs/annotation/README.md`.

How the files were made: as for `labels_raw_v1`, each reader exported their labels from the
page; the exports were unpacked into one body per packet, the finished v4 bodies were collected
per reader, and the readers' names were replaced by the pseudonyms. These steps read files that
hold the readers' names and are not part of the release.

`analysis/codemix/lang_labels.py` turns these files into the per-packet word labels that
`analysis/codemix/lang_gold.py` (the tagger against the labels) and
`analysis/codemix/reader_agreement.py` (the second reader against the first) read:

    python analysis/codemix/lang_labels.py data/annotation/labels_raw_lang_v1/labels_e*.json \
        --out data/annotation/packets_v1/lang_labels --second-out data/annotation/packets_v1/lang_labels_r2
