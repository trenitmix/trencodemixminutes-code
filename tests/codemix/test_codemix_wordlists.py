from collections import Counter

from trenitmix.codemix.wordlists import ewt_lists, majority, upos_counts

# Real EWT line shapes: a token line, a multiword token (19-20), an empty node (8.1).
CONLLU = """# sent_id = x-0001
# text = Ok, I can't test it. Ok ok hmm
1\tOk\tok\tINTJ\tUH\t_\t5\tdiscourse\t5:discourse\tSpaceAfter=No
2\t,\t,\tPUNCT\t,\t_\t5\tpunct\t5:punct\t_
3\tI\tI\tPRON\tPRP\tCase=Nom\t5\tnsubj\t5:nsubj\t_
19-20\tcan't\t_\t_\t_\t_\t_\t_\t_\t_
4\tca\tcan\tAUX\tMD\tVerbForm=Fin\t5\taux\t5:aux\tSpaceAfter=No
5\ttest\ttest\tVERB\tVB\tVerbForm=Inf\t0\troot\t0:root\t_
8.1\ttested\ttest\tVERB\tVBN\t_\t_\t_\t5:conj\tCopyOf=5
6\tok\tok\tADJ\tJJ\tDegree=Pos\t5\tamod\t5:amod\t_
7\tOK\tok\tADJ\tJJ\tDegree=Pos\t5\tamod\t5:amod\t_
8\thmm\thmm\tINTJ\tUH\t_\t5\tdiscourse\t5:discourse\t_
9\tthat\tthat\tPRON\tDT\t_\t5\tobj\t5:obj\t_
10\tthat\tthat\tSCONJ\tIN\t_\t5\tmark\t5:mark\t_
11\tthat\tthat\tDET\tDT\t_\t5\tdet\t5:det\t_
12\tdoesn't\tdo\tAUX\tVBZ\t_\t5\taux\t5:aux\t_
"""


def test_upos_counts_skip_multiword_and_empty_nodes():
    c = upos_counts([CONLLU])
    assert c["ok"] == Counter({"ADJ": 2, "INTJ": 1})  # case folded
    assert "can't" not in c and "tested" not in c
    assert c["ca"] == Counter({"AUX": 1})


def test_majority_breaks_ties_by_name():
    assert majority(Counter({"PRON": 1, "SCONJ": 1, "DET": 1})) == "DET"
    assert majority(Counter({"ADJ": 2, "INTJ": 1})) == "ADJ"


def test_lists():
    function, fillers = ewt_lists(upos_counts([CONLLU]))
    assert function == ["ca", "i", "that"]  # doesn't: not letters only
    assert "test" not in function
    assert "hmm" in fillers
    assert {"ok", "okay"} <= set(fillers)  # added by hand, ok is mostly ADJ here
