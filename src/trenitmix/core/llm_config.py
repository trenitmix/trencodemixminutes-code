"""The central LLM configuration (configs/llm.toml): which model, which provider, and every
request value of every call.

check() refuses a configuration that leaves a routing field ([provider]) or a sending value
([run]) unset, or that does not account for every parameter the model's catalog entry
supports: each is pinned in every call or listed in [not_sent] with a reason. A pinned
parameter the model does not support is refused too: OpenRouter drops an unknown parameter
silently, so the request would not carry what the configuration says.
"""

from __future__ import annotations

import copy
import tomllib
from pathlib import Path


class ConfigError(ValueError):
    pass


# Routing fields written out in [provider] and how requests are sent in [run]; none is left to
# a platform default.
ROUTING = ("only", "allow_fallbacks", "require_parameters", "quantizations", "data_collection")
RUN = ("concurrency", "max_retries", "retry_initial_s", "retry_max_s", "timeout_s")


def load(path: Path) -> dict:
    return tomllib.loads(path.read_text(encoding="utf-8"))


def check(cfg: dict, supported: list[str]) -> None:
    supported_set = set(supported)
    excused = set(cfg.get("not_sent", {}))
    calls = cfg["calls"]
    pinned = set().union(*(set(c) for c in calls.values()))
    problems = []
    for section, keys in (("provider", ROUTING), ("run", RUN)):
        for key in keys:
            if key not in cfg.get(section, {}):
                problems.append(f"[{section}] does not set {key}")
    for name, call in calls.items():
        for key in sorted(pinned - set(call)):
            problems.append(f"call {name} does not pin {key}")
    for key in sorted(pinned - supported_set):
        problems.append(f"{key} is pinned but the model does not support it")
    for key in sorted(supported_set - pinned - excused):
        problems.append(f"{key} is supported but neither pinned nor in [not_sent]")
    for key in sorted(pinned & excused):
        problems.append(f"{key} is both pinned and in [not_sent]")
    if problems:
        raise ConfigError("; ".join(problems))


def request_body(cfg: dict, call: str, messages: list[dict]) -> dict:
    """The request body of one call: the messages and every pinned value (a deep copy)."""
    return {"messages": messages, **copy.deepcopy(cfg["calls"][call])}
