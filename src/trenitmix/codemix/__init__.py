"""Word-level Turkish/English tagging and code-mixing metrics for meeting transcripts.

tagger.py     one language label per word
lexicon.py    word lists in data/, checked against MANIFEST.json
suffixes.py   Turkish suffixes on English stems (deploy'u, deployu, deploy-lar)
metrics.py    corpus metrics from label sequences (stdlib)
transcript.py "[NAME-ROLE]: text" lines -> utterances of words
refine.py     which tagger-English words count as English terms (fillers, homographs, names)
wordlists.py  builds the word lists in data/ from SCOWL, Zemberek and UD English-EWT
"""
