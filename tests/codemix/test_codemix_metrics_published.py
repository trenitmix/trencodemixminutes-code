"""profile() against cases taken from the papers that define the measures, not from this code.

I-index (Guzmán et al. 2017, Interspeech): switch points over the n - 1 possible switch sites;
0 for a monolingual text, 1 when every word switches. Language span: a stretch between switch
points. The papers' wording says adjacent tokens, which is what profile() counts.
"""

import pytest

from trenitmix.codemix.metrics import profile


def test_gamback_das_2016_footnote_3():
    # "wL1 wL1 wL2 wL2" has 1 code alternation point, "wL1 wL2 wL1 wL2" has 3
    assert profile([["tr", "tr", "en", "en"]])["i_index"] == pytest.approx(1 / 3)
    assert profile([["tr", "en", "tr", "en"]])["i_index"] == 1.0


def test_guzman_2017_bounds():
    assert profile([["tr"] * 5])["i_index"] == 0.0
    assert profile([["en", "tr"] * 3])["i_index"] == 1.0


def test_muysken_patterns_as_guzman_2017_writes_them():
    # insertion A A A B A A: one English span of one word
    p = profile([["tr", "tr", "tr", "en", "tr", "tr"]])
    assert (p["i_index"], p["en_share"], p["en_span_single"]) == (
        pytest.approx(2 / 5),
        pytest.approx(1 / 6),
        1.0,
    )
    # alternation A A A B B B: one English span of three words
    p = profile([["tr", "tr", "tr", "en", "en", "en"]])
    assert (p["i_index"], p["en_share"], p["en_span_single"]) == (pytest.approx(1 / 5), 0.5, 0.0)


def test_switch_sites_stay_inside_an_utterance():
    # departure from Guzmán et al., who count over the corpus as one sequence: a turn boundary
    # is no switch site (as one sequence these give 1/3 and 2/3)
    assert profile([["tr", "tr"], ["en", "en"]])["i_index"] == 0.0
    assert profile([["tr", "en"], ["en", "tr"]])["i_index"] == 1.0
