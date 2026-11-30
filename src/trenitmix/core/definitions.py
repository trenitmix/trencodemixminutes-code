"""The commitment and decision definitions shared by the minutes v2 prompt and the panel
prompts. They come from the human annotation guideline (in the data archive); the panel's
instructions are derived from it and fixed before any human label is seen. One file, so the
teacher and the panel read the same words.
"""

from __future__ import annotations

from pathlib import Path

PATH = Path(__file__).parent / "prompts" / "tanimlar.txt"
DEFINITIONS = PATH.read_text(encoding="utf-8").rstrip("\n")
