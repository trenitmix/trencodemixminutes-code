from pathlib import Path

from trenitmix.seeds.seeds import generate, load_config, seed_id

CFG = load_config(Path(__file__).parents[2] / "configs" / "seeds.toml")
CARDS = generate(CFG)


def test_same_config_gives_same_cards():
    assert generate(CFG) == CARDS


def test_count_and_unique_ids():
    assert len(CARDS) == CFG["n_seeds"]
    assert len({c["seed_id"] for c in CARDS}) == len(CARDS)


def test_seed_id_is_hash_of_content():
    for c in CARDS:
        content = {k: v for k, v in c.items() if k != "seed_id"}
        assert c["seed_id"] == seed_id(content)


def test_roles_from_pool_and_allowed_count():
    for c in CARDS:
        assert set(c["roles"]) <= set(CFG["axes"]["roles"])
        assert len(c["roles"]) in CFG["axes"]["participant_count"]


def test_roles_can_repeat():
    assert any(len(set(c["roles"])) < len(c["roles"]) for c in CARDS)


ROOT = Path(__file__).parents[2]


def test_main_corpus_control_values():
    # control values of configs/seeds.toml: a change here means a decision changed or a bug
    assert CARDS[0]["seed_id"] == "903d9a72bc298b4042c9b73f37904cd2b5fed78f"
    assert len({(c["component"], c["work_type"]) for c in CARDS}) == 1138
    assert not any("outcome_profile" in c for c in CARDS)


NEG_CFG = load_config(ROOT / "configs" / "seeds_negatives.toml")
NEG = generate(NEG_CFG)


def test_negative_stratum_draws_a_profile_from_its_pool():
    assert len(NEG) == NEG_CFG["n_seeds"] == 600
    assert NEG[0]["seed_id"] == "9a1125b81eac0ce43df9c57a35173cfa5cbc0d16"  # stratum control value
    profiles = {c["outcome_profile"] for c in NEG}
    assert profiles == set(NEG_CFG["axes"]["outcome_profile"])
    assert {c["meeting_type"] for c in NEG} == {"knowledge_share", "sprint_planning"}


def test_negative_stratum_shares_every_other_axis_with_the_main_config():
    main, neg = CFG["axes"], NEG_CFG["axes"]
    assert set(neg) - set(main) == {"outcome_profile"}
    for axis in set(main) - {"meeting_type"}:
        assert neg[axis] == main[axis], axis
    assert "sprint_planning" in main["meeting_type"]  # negatives share a type with positives


def test_negative_ids_do_not_collide_with_main_ids():
    assert not {c["seed_id"] for c in NEG} & {c["seed_id"] for c in CARDS}


def test_profile_is_part_of_the_seed_id():
    for c in NEG[:20]:
        content = {k: v for k, v in c.items() if k != "seed_id"}
        assert c["seed_id"] == seed_id(content)
