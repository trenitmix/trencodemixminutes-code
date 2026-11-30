# Turkish–English IT meeting corpus: code and evaluation

A synthetic corpus of Turkish–English IT meetings with structured minutes, and the code that
generates, checks and evaluates it. Every number in the paper is produced by a script in
`analysis/` whose output is in `results/`.

## Layout

- `src/trenitmix/`: the pipeline, one folder per stage (`seeds/`, `generate/`, `select/`, `eval/`)
  and shared parts (`core/`, `llm/`, `codemix/`).
- `configs/`: the seed cards, the teacher's and the judges' request settings.
- `analysis/<topic>/`: the measurements behind the paper; each script writes
  `results/<topic>/<name>.json` and says in its docstring how to run it.
- `results/`: the committed outputs. Rerunning a script and then `git diff --exit-code results/`
  shows whether its output is unchanged; "Rerunning" below says which scripts can be rerun from what
  is released.
- `data/annotation/`: the human labels under pseudonyms (`labels_raw_v1/` for the minutes,
  `labels_raw_lang_v1/` for the language set) and the labelling page the annotators used
  (`packets_v1/page/`).
- `docs/annotation/README.md`: what the annotators saw: instructions, questions, answers, consent.
- `analysis/baseline/`, `configs/baseline/`: a zero-shot comparison of two other models on the test
  split, run during development; it is not reported in the paper.

The corpus itself (dialogues, minutes, splits) is released on Hugging Face, under CC BY 4.0:
https://huggingface.co/datasets/Olcayozz/trencodemixminutes. Other files under `data/` are pipeline
outputs and are not in git.

## Setup

    uv sync
    uv run pytest

The code-mixing tagger also reads the Turkish stopword list of Can et al. (2008), which is cited,
not redistributed (see `NOTICE.md`). Rebuild it as
`src/trenitmix/codemix/data/tr_stopwords_can2008.txt`: four comment lines, then the 147 words of
the paper's Appendix Table A1 in the table's order, one per line, UTF-8 with LF line endings and a
final newline. The comment lines are:

    # Turkish stopword list of Can et al. 2008, Appendix Table A1 (147 words), verbatim. Can, Kocberber,
    # Balcik, Kaynak, Ocalan & Vursavas, "Information retrieval on Turkish texts", JASIST 59(3):407-421,
    # doi:10.1002/asi.20750. Also contained in Apache Lucene analysis/tr/stopwords.txt (Apache-2.0).
    # One entry per line. Lines starting with # are comments.

The tagger checks the file against its sha256 in `src/trenitmix/codemix/data/MANIFEST.json` and
stops if it differs. Without the file, the code-mixing tests and scripts fail; the rest runs.

The Lucene list named in the third comment line is not a substitute: it merges this list with
another one (209 words, one of the 147 missing), so it does not match the sha256.

## Rerunning

From this repository alone, with no API key and no data download:

    uv run python -m trenitmix.seeds.seeds configs/seeds.toml data/seeds/seeds.jsonl
    uv run python analysis/annotation/labels_v4.py data/annotation/labels_raw_v1/labels_e*.json \
        --out data/annotation/labels_v4 --second-out data/annotation/labels_v4_second
    uv run python analysis/annotation/estimates_v4.py --labels data/annotation/labels_v4 \
        --second data/annotation/labels_v4_second --name human_v4
    uv run python analysis/annotation/design_extras.py --name human_v4 \
        --labels data/annotation/labels_v4
    uv run python analysis/annotation/design.py
    uv run python analysis/codemix/lang_labels.py \
        data/annotation/labels_raw_lang_v1/labels_e*.json \
        --out data/annotation/packets_v1/lang_labels \
        --second-out data/annotation/packets_v1/lang_labels_r2

The seed command rebuilds the 3500 main cards (`configs/seeds_negatives.toml` the 600 negative
ones). The label commands run in the order shown: `estimates_v4.py` reads what `labels_v4.py`
writes, and `design_extras.py` reads both. With the stopword list in place,
`analysis/codemix/lang_gold.py` and `reader_agreement.py` then give the tagger's held-out test and
the agreement of the two readers (commands in their docstrings).

The other scripts need inputs that are not in this repository:

- the reference sets W18 (Yirmibeşoğlu and Eryiğit 2018) and TurEngMix (Doğan et al. 2026), which
  are not redistributed; the scripts read them from `data/gold/w18/tagged.txt` and
  `data/gold/turengmix/benchmark.csv` (`analysis/codemix/gold.py`);
- the corpus, as `data/corpus/full_v1.jsonl`, and the teacher's raw minutes and their checks, under
  `data/raw/minutes_v2_full_v1/`. The Hugging Face release holds the corpus records with their
  minutes; the raw files are not released;
- the judges' routing file and the run and probe logs read by `annotation/judge_votes.py`,
  `generate/run_summary.py` and `generate/repeat_similarity.py`, which are not released.

For these scripts the committed outputs in `results/` are the record.

## Licences

Code: MIT (`LICENSE`). Corpus, model outputs, human annotations and `results/`: CC BY 4.0
(`LICENSES/CC-BY-4.0.txt`). The bundled word lists keep their own licences (`NOTICE.md`).
