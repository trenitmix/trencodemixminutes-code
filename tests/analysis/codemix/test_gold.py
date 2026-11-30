import sys

from trenitmix.core.files import ROOT

sys.path.insert(0, str(ROOT / "analysis" / "codemix"))

import gold
from gold import Tok, triples

# Gold tokens the tagger's tokenizer reads differently: a hyphen and a dot stay one word,
# punctuation gives no word and a slash two (both left out on the tagger side)
DOC = [
    Tok("front-end", True, "en", False, False),
    Tok("hazır", False, "tr", False, False),
    Tok("node.js", False, "other", False, True),
    Tok("!", False, "other", False, False),
    Tok("ve/ya", False, "tr", False, False),
    Tok("Deployu", True, "en", True, False),
]


def test_tagger_triples_keep_hyphen_and_dot_gold_tokens():
    # "!" is no word for the tagger's tokenizer; a new sentence starts at Deployu
    t = triples(DOC, True, "tagger")
    assert [[lab for _, lab, _ in s] for s in t] == [["en", "tr", "en"], ["tr"]]
    assert [w for w, _, _ in t[0]] == ["front-end", "hazır", "node.js"]


def test_gold_triples_label_by_set():
    g = triples(DOC, True, "gold")
    assert [[lab for _, lab, _ in s] for s in g] == [["en", "tr", "univ", "univ", "tr"], ["mixed"]]
    assert triples(DOC, False, "gold")[1] == [("Deployu", "en", True)]  # W18: no mixed label


def test_w18_reads_crlf_posts(tmp_path, monkeypatch):
    # as the released file: CRLF, "word tag", a blank line between posts, none after the last
    (tmp_path / "w18").mkdir()
    (tmp_path / "w18/tagged.txt").write_bytes(b"o t\r\nstrong e\r\n\r\nyar\xc4\xb1n t\r\nok e \r\n")
    monkeypatch.setattr(gold, "GOLD", tmp_path)
    assert gold.w18() == [
        [Tok("o", True, "tr", False, False), Tok("strong", False, "en", False, False)],
        [Tok("yarın", True, "tr", False, False), Tok("ok", False, "en", False, False)],
    ]


def test_turengmix_reads_posts_mixed_and_names(tmp_path, monkeypatch):
    # rows as in benchmark.csv; tok_id restarts at 0 with each sentence
    (tmp_path / "turengmix").mkdir()
    (tmp_path / "turengmix/benchmark.csv").write_text(
        "doc_id,sent_id,tok_id,token,lid,borrowed_suffix,ner,doc_num,source_tok_id\n"
        "post_054,1,0,entrylerinde,MIXED,MIXED,O,54,0\n"
        "post_054,1,1,yapay,TR,,O,54,1\n"
        "post_054,2,0,neural,EN,,O,54,2\n"
        "post_055,1,0,netflix'e,NE,MIXED,B-PROD,55,0\n"
        "post_055,1,1,bence,AMBIGUOUS,,O,55,1\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(gold, "GOLD", tmp_path)
    assert gold.turengmix() == [
        [
            Tok("entrylerinde", True, "other", True, False),
            Tok("yapay", False, "tr", False, False),
            Tok("neural", True, "en", False, False),
        ],
        [Tok("netflix'e", True, "other", True, True), Tok("bence", False, "other", False, False)],
    ]
