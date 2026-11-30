# Licences and third-party material

| What | Licence |
|---|---|
| Code (`src/`, `analysis/`, `tests/`) | MIT, `LICENSE` |
| Corpus, model outputs, human annotations (data archive, DOI) and `results/` | CC BY 4.0, `LICENSES/CC-BY-4.0.txt` |
| Bundled word lists, `src/trenitmix/codemix/data/` | their own licences, below; **not** MIT |

## Word lists the tagger reads (`src/trenitmix/codemix/data/`)

| File | Source | Licence | Notice |
|---|---|---|---|
| `tr_roots_zemberek.txt` | zemberek-nlp master dictionary (Akın & Akın) | Apache-2.0 | `ZEMBEREK_NOTICE.txt`, `LICENSE-Apache-2.0.txt` |
| `en_words.txt` | SCOWL via Debian `wamerican` 2020.12.07-2; the accented spellings of 159 entries come from UKACD | SCOWL terms (permissive, notices required); UKACD terms | `SCOWL_NOTICE.txt`, `UKACD_README.txt` (UKACD v1.7 README, verbatim as its licence requires) |
| `en_function_words_ewt.txt`, `en_fillers_ewt.txt` | UD English EWT r2.14 | CC BY-SA 4.0 | `EWT_NOTICE.txt` |
| `en_contractions.txt` | Penn Treebank clitics (Marcus et al. 1993), listed by hand | MIT | — |

**Not included:** `tr_stopwords_can2008.txt`, the 147-word Turkish stopword list of Can, Koçberber,
Balçık, Kaynak, Öcalan and Vursavaş, "Information retrieval on Turkish texts", JASIST 59(3):407–421,
2008, doi:10.1002/asi.20750, Appendix Table A1. It is cited, not redistributed. The tagger needs it:
rebuild it as described in `README.md`; `MANIFEST.json` holds its sha256.

## Models whose outputs are released (data archive)

| Role | Model | Licence |
|---|---|---|
| Teacher (dialogues, minutes) | DeepSeek-V4.1-Flash | MIT |
| Judges | GLM-5.3; MiMo-V2.6-Pro; Nemotron-3-Ultra; Qwen3.8-27B (replaced, votes kept) | GLM-5.3 License; MIT; OpenMDW-1.1; Apache-2.0 |

None of these licences restricts the use or redistribution of outputs or asks for a "built with"
name. The outputs are machine-generated and must not be presented as written by people. They may
carry no copyright; CC BY 4.0 applies to the extent that rights exist. Licences as stated on each
model's card, checked on 2026-10-21.

## Labelling page

`data/annotation/packets_v1/page/index.html` links its typefaces (IBM Plex, Fraunces; SIL OFL) from
Google Fonts; no font file is included. Opening the page sends the viewer's IP address to Google.
