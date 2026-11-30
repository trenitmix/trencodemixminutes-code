import json
import sys

from trenitmix.core.files import ROOT

sys.path.insert(0, str(ROOT / "analysis" / "corpus"))

import diversity as div


def rec(transcript, component, work_type):
    # shape of data/corpus/full_v1.jsonl rows
    seed = {
        "meeting_type": "standup",
        "company": "startup_fintech",
        "tone": "calm",
        "component": component,
        "work_type": work_type,
        "roles": ["Backend Dev", "CTO"],
        "seed_id": "x",
    }
    return {"seed_id": "x", "source": "main", "seed": seed, "transcript": transcript}


def test_topic_and_work_type_named_in_the_speech(tmp_path):
    # components and kinds of work from configs/seeds.toml; one rule per row
    rows = [
        # both named in the speech
        rec("[Mert-CTO]: Kafka'yı upgrade edelim.", "Kafka event bus", "version upgrade"),
        # "frontend" only in a speaker's role, which is masked from the speech
        rec("[Elif-Frontend Dev]: Frontend Dev'e sorduk.", "web frontend", "release delay"),
        # "CI" and "CD" are too short to count, or "ciddi" would name the topic
        rec("[Mert-CTO]: Bu ciddi bir sorun.", "CI/CD pipeline", "flaky tests"),
        # a substring: the inflected form names the topic
        rec("[Mert-CTO]: Cluster'da sorun var.", "Kubernetes cluster", "monitoring gap"),
        # "to" and "a" are too short to count, or "ay" would name the kind of work
        rec("[Mert-CTO]: Bu ay maliyet arttı.", "Redis cache", "migration to a new platform"),
        # "cost" names the kind of work
        rec("[Mert-CTO]: Cost bu hafta arttı.", "mobile app", "cost overrun"),
        # three letters are enough
        rec("[Mert-CTO]: VPN'e bağlanamıyorum.", "VPN and network", "release delay"),
    ]
    (tmp_path / "data/corpus").mkdir(parents=True)
    (tmp_path / div.CORPUS).write_text("".join(json.dumps(r) + "\n" for r in rows), "utf-8")
    res = div.compute(tmp_path)
    assert res == {"dialogues": 7, "topic_lexical": 3 / 7, "work_type_lexical": 2 / 7}
