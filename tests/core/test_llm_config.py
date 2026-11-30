import copy
from pathlib import Path

import pytest

from trenitmix.core.llm_config import ConfigError, check, load, request_body

CFG = load(Path(__file__).parents[2] / "configs" / "llm.toml")
# supported_parameters of deepseek/deepseek-v4.1-flash:batch (catalog, 2026-10-15)
SUPPORTED = [
    "frequency_penalty", "include_reasoning", "logit_bias", "max_tokens", "min_p",
    "presence_penalty", "reasoning", "reasoning_effort", "repetition_penalty",
    "response_format", "seed", "stop", "structured_outputs", "temperature", "tool_choice",
    "tools", "top_k", "top_p",
]  # fmt: skip
MSGS = [{"role": "system", "content": "s"}, {"role": "user", "content": "u"}]


def test_shipped_config_accounts_for_every_supported_parameter():
    check(CFG, SUPPORTED)


def test_every_call_pins_the_same_keys():
    keys = {name: set(c) for name, c in CFG["calls"].items()}
    assert set(keys) == {"transcript", "minutes_v2", "has_task"}
    assert len({frozenset(k) for k in keys.values()}) == 1


def test_a_supported_parameter_neither_pinned_nor_excused_fails():
    with pytest.raises(ConfigError, match="web_search_options"):
        check(CFG, [*SUPPORTED, "web_search_options"])


def test_a_pinned_parameter_the_model_does_not_support_fails():
    # OpenRouter drops it silently: the request would not carry what the config says
    with pytest.raises(ConfigError, match="top_k"):
        check(CFG, [p for p in SUPPORTED if p != "top_k"])


def test_a_call_missing_a_pinned_key_fails():
    cfg = copy.deepcopy(CFG)
    del cfg["calls"]["minutes_v2"]["seed"]
    with pytest.raises(ConfigError, match="minutes_v2.*seed"):
        check(cfg, SUPPORTED)


def test_excused_and_pinned_at_once_fails():
    cfg = copy.deepcopy(CFG)
    cfg["not_sent"]["seed"] = "x"
    with pytest.raises(ConfigError, match="seed"):
        check(cfg, SUPPORTED)


def test_request_body_carries_every_pinned_value_and_the_messages():
    body = request_body(CFG, "transcript", MSGS)
    assert body["messages"] == MSGS
    for k, v in CFG["calls"]["transcript"].items():
        assert body[k] == v
    assert set(body) == {"messages", *CFG["calls"]["transcript"]}
    assert body["reasoning"] == {"enabled": False}


def test_request_body_is_a_copy():
    body = request_body(CFG, "minutes_v2", MSGS)
    body["reasoning"]["enabled"] = True
    assert CFG["calls"]["minutes_v2"]["reasoning"] == {"enabled": False}


def test_unknown_call_fails():
    with pytest.raises(KeyError):
        request_body(CFG, "summary", MSGS)


@pytest.mark.parametrize(
    ("section", "key"),
    [
        ("provider", "only"),
        ("provider", "allow_fallbacks"),
        ("provider", "require_parameters"),
        ("provider", "quantizations"),
        ("provider", "data_collection"),
        ("run", "concurrency"),
        ("run", "max_retries"),
        ("run", "retry_initial_s"),
        ("run", "retry_max_s"),
        ("run", "timeout_s"),
    ],
)
def test_an_unset_routing_or_run_value_fails(section, key):
    cfg = copy.deepcopy(CFG)
    del cfg[section][key]
    with pytest.raises(ConfigError, match=f"\\[{section}\\] does not set {key}"):
        check(cfg, SUPPORTED)


def test_shipped_temperatures_follow_the_decision():
    # transcripts 0.7, minutes 0.3, the label 0; one seed everywhere
    t = {name: c["temperature"] for name, c in CFG["calls"].items()}
    assert t == {"transcript": 0.7, "minutes_v2": 0.3, "has_task": 0.0}
    assert {c["seed"] for c in CFG["calls"].values()} == {42}
