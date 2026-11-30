import hashlib
import json
import sys

from trenitmix.core.files import ROOT

sys.path.insert(0, str(ROOT / "analysis" / "corpus"))

import splits as sp

# shape of data/corpus/full_v1.jsonl rows (only the fields the split reads)


def rows(n=400, topics=80):
    return [
        {
            "seed_id": f"{i:040x}",
            "source": "negatives" if i % 7 == 0 else "main",
            "seed": {"component": f"c{i % topics}", "work_type": f"w{(i // topics) % 3}"},
        }
        for i in range(n)
    ]


def test_a_topic_never_spans_two_splits():
    a = sp.assign(rows(), forced=set())
    by_topic = {}
    for r in rows():
        by_topic.setdefault(sp.topic(r), set()).add(a[r["seed_id"]])
    assert all(len(v) == 1 for v in by_topic.values())


def test_forced_records_and_their_topics_go_to_test():
    rs = rows()
    forced = {rs[5]["seed_id"], rs[17]["seed_id"]}
    a = sp.assign(rs, forced=forced)
    assert all(a[s] == "test" for s in forced)
    t5 = sp.topic(rs[5])
    assert all(a[r["seed_id"]] == "test" for r in rs if sp.topic(r) == t5)


def test_shares_are_near_target_and_deterministic():
    rs = rows(2000, 400)
    a = sp.assign(rs, forced=set())
    share = {k: sum(v == k for v in a.values()) / len(rs) for k in ("train", "dev", "test")}
    assert abs(share["test"] - sp.SHARE["test"]) < 0.02
    assert abs(share["dev"] - sp.SHARE["dev"]) < 0.02
    assert a == sp.assign(list(reversed(rs)), forced=set())


def test_max_jaccard_finds_a_copy_across_splits():
    docs = {"a": "bir iki üç dört beş", "b": "altı yedi sekiz dokuz on", "c": "bir iki üç dört beş"}
    best = sp.cross_max_jaccard(docs, {"a": "test", "b": "train", "c": "train"}, "test", "train")
    assert best == {"a": 1.0}


def test_compute_forces_the_labelled_queue_prefix_and_the_pilot_into_test():
    rs = rows()
    for r in rs:
        r["transcript"] = (
            f"[Ali-PM]: {r['seed']['component']} için {r['seed']['work_type']} konuşalım."
        )
    queue = [{"seed_id": r["seed_id"]} for r in rs[: sp.LABELLED + 1]]
    manifest = {"queue": queue, "pilot": [rs[-1]["seed_id"]]}
    res = sp.compute(rs, manifest)
    a = res["assignment"]
    assert list(a) == sorted(a)
    assert all(a[e["seed_id"]] == "test" for e in queue[: sp.LABELLED])
    assert a[rs[-1]["seed_id"]] == "test"
    n = {k: sum(res["counts"][k].values()) for k in res["counts"]}
    assert n == {k: sum(v == k for v in a.values()) for k in ("train", "dev", "test")}
    assert res["counts"]["test"]["negatives"] == sum(
        a[r["seed_id"]] == "test" for r in rs if r["source"] == "negatives"
    )
    assert set(res["jaccard_test_train"]) == {"median", "max"}


def test_the_labelled_prefix_is_that_of_the_labelling():
    # analysis/annotation/build_page.py labels the first 120 queue records (protocol v3)
    assert sp.LABELLED == 120


def test_main_writes_the_split_file(tmp_path, monkeypatch):
    rs = rows(40, 10)
    for r in rs:
        r["transcript"] = "[Ali-PM]: bir iki üç dört"
    (tmp_path / "data/corpus").mkdir(parents=True)
    (tmp_path / sp.CORPUS).write_text("".join(json.dumps(r) + "\n" for r in rs), "utf-8")
    manifest = {"queue": [{"seed_id": rs[0]["seed_id"]}], "pilot": []}
    (tmp_path / "results/annotation").mkdir(parents=True)
    (tmp_path / sp.MANIFEST).write_text(json.dumps(manifest), "utf-8")
    (tmp_path / "results/corpus").mkdir(parents=True)
    monkeypatch.setattr(sp, "ROOT", tmp_path)
    sp.main()
    text = (tmp_path / "results/corpus/splits_full_v1.json").read_text(encoding="utf-8")
    assert text == json.dumps(sp.compute(rs, manifest), indent=1, ensure_ascii=False) + "\n"
    assert list(json.loads(text)) == ["seed", "share", "counts", "jaccard_test_train", "assignment"]


def test_a_topic_goes_to_test_first_and_only_while_half_of_it_fits(monkeypatch):
    # 20 records, 2 per split: the first topic in hash order (4 records) goes to test because
    # half of it fits (0 + 2 <= 2); the second goes to dev; the 1-record topics stay in train
    monkeypatch.setattr(sp, "SHARE", {"test": 0.10, "dev": 0.10})
    names = [f"t{i}" for i in range(14)]
    order = sorted(
        names, key=lambda t: hashlib.sha256((sp.SEED + t + " || w").encode()).hexdigest()
    )
    size = {order[0]: 4, order[1]: 4} | {t: 1 for t in order[2:]}
    rs = [
        {"seed_id": f"{t}-{j}", "source": "main", "seed": {"component": t, "work_type": "w"}}
        for t in order
        for j in range(size[t])
    ]
    assert len(rs) == 20
    a = sp.assign(rs, forced=set())
    split = {t: {a[f"{t}-{j}"] for j in range(size[t])} for t in order}
    assert split[order[0]] == {"test"} and split[order[1]] == {"dev"}
    assert all(split[t] == {"train"} for t in order[2:])


def test_jaccard_is_over_the_speech_of_test_against_train():
    train = "[Ali-PM]: bir iki üç dört beş altı"
    rs = [
        {"seed_id": "a", "transcript": train},
        # same speech under another speaker: 1.0, as the speaker tag is not speech
        {"seed_id": "b", "transcript": "[Ece-QA]: Bir iki üç dört beş altı"},
        # shares "bir iki üç" with train: 1 of 4 + 4 - 1 trigrams
        {"seed_id": "c", "transcript": "[Ece-QA]: bir iki üç yedi sekiz dokuz"},
        {"seed_id": "d", "transcript": "[Ece-QA]: on on bir on iki on üç"},
        {"seed_id": "e", "transcript": "[Ece-QA]: bir iki üç dört beş altı"},  # dev: left out
    ]
    split = {"a": "train", "b": "test", "c": "test", "d": "test", "e": "dev"}
    texts = {r["seed_id"]: r["transcript"] for r in rs}
    best = sp.cross_max_jaccard(texts, split, "test", "train", tok=sp.words)
    assert best == {"b": 1.0, "c": 1 / 7, "d": 0.0}


def test_compute_reports_the_median_and_maximum_of_test_against_train(monkeypatch):
    rs = [
        {
            "seed_id": s,
            "source": "main",
            "seed": {"component": s, "work_type": "w"},
            "transcript": t,
        }
        for s, t in [
            ("a", "[Ali-PM]: bir iki üç dört beş altı"),
            ("b", "[Ece-QA]: bir iki üç dört beş altı"),
            ("c", "[Ece-QA]: bir iki üç yedi sekiz dokuz"),
            ("d", "[Ece-QA]: on on bir on iki on üç"),
        ]
    ]
    split = {"a": "train", "b": "test", "c": "test", "d": "test"}
    monkeypatch.setattr(sp, "assign", lambda rows, forced: split)
    res = sp.compute(rs, {"queue": [], "pilot": []})
    assert res["jaccard_test_train"] == {"median": 1 / 7, "max": 1.0}


def test_seed_and_shares_are_those_of_the_released_split():
    released = json.loads((ROOT / "results/corpus/splits_full_v1.json").read_text(encoding="utf-8"))
    assert (released["seed"], released["share"]) == (sp.SEED, sp.SHARE)
