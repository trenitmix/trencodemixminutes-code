"""Word lists the tagger reads, loaded from data/*.txt and checked against MANIFEST.json."""

from __future__ import annotations

import hashlib
import json
from functools import cache
from pathlib import Path

DATA = Path(__file__).parent / "data"


def _check(name: str) -> Path:
    path = DATA / name
    expected = json.loads((DATA / "MANIFEST.json").read_text(encoding="utf-8"))[name]
    # LF-normalised: git on Windows may check text files out with CRLF line endings.
    actual = hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    if actual != expected:
        raise RuntimeError(f"{name}: sha256 {actual} != MANIFEST {expected}")
    return path


@cache
def words(name: str) -> frozenset[str]:
    lines = _check(name).read_text(encoding="utf-8").splitlines()
    return frozenset(s.strip() for s in lines if s.strip() and not s.startswith("#"))
