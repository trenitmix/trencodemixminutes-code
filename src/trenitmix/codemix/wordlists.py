"""Build the word lists in data/ from published resources.

    python -m trenitmix.codemix.wordlists

  en_words.txt               SCOWL (Spell Checker Oriented Word Lists, Kevin Atkinson,
                             http://wordlist.aspell.net/) as packaged by Debian: wamerican
                             2020.12.07-2, /usr/share/dict/american-english. Lowercased, entries
                             with an apostrophe dropped, sorted. The tagger's English lexicon.
  tr_roots_zemberek.txt      roots of the master dictionary of Zemberek-NLP (Ahmet A. Akın and
                             Mehmet D. Akın, Apache 2.0); lowercased, one-word roots only. An
                             English term whose stem is a root here is an established loan (test,
                             sprint, link, format).
  en_function_words_ewt.txt  from UD English-EWT r2.14 (Silveira et al. 2014), CC BY-SA 4.0: word
                             forms (lowercased, ASCII letters only) whose most frequent UPOS over
                             train, dev and test (ties broken by UPOS name) is a closed class:
                             ADP AUX CCONJ DET NUM PART PRON SCONJ (an, can, in, is, the, ...);
                             not an English content word
  en_fillers_ewt.txt         the same, for INTJ (umm, hmm, uh, yeah, ...): a filler, not a
                             language word; plus ADDED_FILLERS, which EWT tags mostly ADJ
Downloads go to data/external/ (not committed) and are checked against the sha256 below;
the URLs are pinned to a package version, a commit or a tag. The lists go to
src/trenitmix/codemix/data/, their sha256 to MANIFEST.json there.
"""

from __future__ import annotations

import hashlib
import io
import json
import tarfile
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

from trenitmix.codemix.tagger import WORD

ROOT = Path(__file__).resolve().parents[3]
CACHE = ROOT / "data" / "external"
DATA = Path(__file__).parent / "data"
DEB = "debian/wamerican_2020.12.07-2_all.deb"
ZEMBEREK = "zemberek/master-dictionary.dict"
EWT_URL = "https://raw.githubusercontent.com/UniversalDependencies/UD_English-EWT/r2.14/"
EWT = [f"ewt/en_ewt-ud-{part}.conllu" for part in ("dev", "test", "train")]
SOURCES = {  # cache path -> (URL, sha256)
    DEB: (
        "https://deb.debian.org/debian/pool/main/s/scowl/wamerican_2020.12.07-2_all.deb",
        "c8f8e2b2ad0d37bfdd41f0e40f1e4c8e5f907467d768a1d3698b164e9617f0b4",
    ),
    ZEMBEREK: (
        (
            "https://raw.githubusercontent.com/ahmetaa/zemberek-nlp/"
            "6b90eac24bfbb9eaefc1ca625c403a0fc8bbc1e5/morphology/src/main/resources/tr/"
            "master-dictionary.dict"
        ),
        "c539e12904d1ccac4792073f05deeae2babe692249dc4a359da254f1bd338f6f",
    ),
    EWT[0]: (
        EWT_URL + "en_ewt-ud-dev.conllu",
        "dd514122385fd3374dd10051ddaf477c957d3da0bba48931d6f969820ece233f",
    ),
    EWT[1]: (
        EWT_URL + "en_ewt-ud-test.conllu",
        "5e0044aa9b786bfb81dbd5687400583a61635a65839e747b59b2ec907c8ab662",
    ),
    EWT[2]: (
        EWT_URL + "en_ewt-ud-train.conllu",
        "c081876811507cb9437000ea5e6a1741795d8fe8755537ef024bd3b4a713ff14",
    ),
}
CLOSED = frozenset({"ADP", "AUX", "CCONJ", "DET", "NUM", "PART", "PRON", "SCONJ"})
# Not from EWT: fillers in meeting talk that EWT tags mostly ADJ (ok: 43 ADJ, 26 INTJ;
# okay: 12 ADJ, 10 INTJ).
ADDED_FILLERS = ("ok", "okay")


def fetch(name: str) -> bytes:
    url, sha = SOURCES[name]
    path = CACHE / name
    if path.exists():
        data = path.read_bytes()
    else:
        data = urllib.request.urlopen(url, timeout=60).read()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    digest = hashlib.sha256(data).hexdigest()
    if digest != sha:
        raise RuntimeError(f"{name}: sha256 {digest} != {sha}")
    return data


def scowl_words(deb: bytes) -> list[str]:
    """The word list inside the Debian package (an ar archive holding data.tar.xz)."""
    pos, members = 8, {}
    while pos < len(deb):
        name, size = deb[pos : pos + 16].decode().strip().rstrip("/"), int(deb[pos + 48 : pos + 58])
        members[name] = deb[pos + 60 : pos + 60 + size]
        pos += 60 + size + size % 2
    with tarfile.open(fileobj=io.BytesIO(members["data.tar.xz"])) as tar:
        text = tar.extractfile("./usr/share/dict/american-english").read().decode("utf-8")
    return sorted({w.lower() for w in text.splitlines() if "'" not in w})


def zemberek_roots(text: str) -> list[str]:
    """'test [P:Noun]' -> 'test'; comments, multi-word and non-word roots are skipped."""
    out = set()
    for line in text.splitlines():
        if line.startswith("#"):
            continue
        root = line.split("[", 1)[0].strip().lower()
        if root and WORD.fullmatch(root) and " " not in root:
            out.add(root)
    return sorted(out)


def upos_counts(conllu: list[str]) -> dict[str, Counter]:
    """Word form (lowercased) -> UPOS counts; multiword-token and empty-node lines skipped."""
    counts: dict[str, Counter] = defaultdict(Counter)
    for text in conllu:
        for line in text.splitlines():
            cols = line.split("\t")
            if len(cols) == 10 and cols[0].isdigit():
                counts[cols[1].lower()][cols[3]] += 1
    return counts


def majority(c: Counter) -> str:
    return min(c, key=lambda pos: (-c[pos], pos))


def ewt_lists(counts: dict[str, Counter]) -> tuple[list[str], list[str]]:
    """(function words, fillers)."""
    forms = [w for w in counts if w.isascii() and w.isalpha()]
    function = sorted(w for w in forms if majority(counts[w]) in CLOSED)
    fillers = sorted({w for w in forms if majority(counts[w]) == "INTJ"} | set(ADDED_FILLERS))
    return function, fillers


HEADER = """# {title}
# Source: {source}
# Licence: {licence}. See {notice}.
# Built by: python -m trenitmix.codemix.wordlists
"""
EWT_LICENCE = "CC BY-SA 4.0, as UD English-EWT r2.14 (Silveira et al. 2014, LREC)"


def main() -> None:
    function, fillers = ewt_lists(upos_counts([fetch(n).decode("utf-8") for n in EWT]))
    added = f"# Added, not from EWT: {', '.join(ADDED_FILLERS)} (see ADDED_FILLERS)\n"
    out = {  # file -> (title, source, licence, notice, extra header, words)
        "en_words.txt": (
            "English words of SCOWL (Kevin Atkinson), Debian wamerican 2020.12.07-2, lowercased",
            SOURCES[DEB][0],
            "SCOWL terms (permissive; UKACD notice included)",
            "SCOWL_NOTICE.txt and UKACD_README.txt",
            "",
            scowl_words(fetch(DEB)),
        ),
        "tr_roots_zemberek.txt": (
            "Roots of the Zemberek-NLP master dictionary (Ahmet A. Akın, Mehmet D. Akın)",
            SOURCES[ZEMBEREK][0],
            "Apache License 2.0",
            "ZEMBEREK_NOTICE.txt",
            "",
            zemberek_roots(fetch(ZEMBEREK).decode("utf-8")),
        ),
        "en_function_words_ewt.txt": (
            "Word forms whose most frequent UPOS in EWT is a closed class",
            EWT_URL,
            EWT_LICENCE,
            "EWT_NOTICE.txt",
            "",
            function,
        ),
        "en_fillers_ewt.txt": (
            "Word forms whose most frequent UPOS in EWT is INTJ",
            EWT_URL,
            EWT_LICENCE,
            "EWT_NOTICE.txt",
            added,
            fillers,
        ),
    }
    manifest_path = DATA / "MANIFEST.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    for name, (title, source, licence, notice, extra, words) in out.items():
        text = HEADER.format(title=title, source=source, licence=licence, notice=notice)
        text += extra + "\n".join(words) + "\n"
        (DATA / name).write_text(text, encoding="utf-8")
        manifest[name] = hashlib.sha256(text.encode("utf-8")).hexdigest()
        print(f"{name}: {len(words)} words")
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
