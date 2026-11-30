import pytest

from trenitmix.llm.direct import direct_catalog

M = "acme/m-20260101"
EP = {"supported_parameters": ["temperature"]}


class FakeClient:
    def __init__(self, tags):
        self.tags = tags

    def get(self, path, action):
        if path == "/models":
            return {"data": [{"id": "acme/m", "canonical_slug": M}]}
        return {"data": {"endpoints": [{**EP, "tag": t} for t in self.tags]}}


def cfg(only):
    routing = {"allow_fallbacks": False, "require_parameters": True, "quantizations": ["fp4"]}
    run = dict.fromkeys(("concurrency", "max_retries", "retry_initial_s", "retry_max_s"), 1)
    return {
        "model": M,
        "provider": {"only": [only], **routing, "data_collection": "allow"},
        "run": {**run, "timeout_s": 1},
        "calls": {"blind": {"temperature": 0}},
        "not_sent": {},
    }


def test_a_provider_with_two_endpoints_is_refused():
    # 2026-10-16: DeepInfra added deepinfra/fp4/flex beside deepinfra/fp4 for Nemotron-3-Ultra;
    # "only": ["deepinfra"] could then be served by either.
    with pytest.raises(SystemExit, match="2 endpoints"):
        direct_catalog(FakeClient(["deepinfra/fp4/flex", "deepinfra/fp4"]), cfg("deepinfra"))


def test_an_endpoint_tag_pins_exactly_that_endpoint():
    c = FakeClient(["deepinfra/fp4/flex", "deepinfra/fp4", "baseten/fp4"])
    assert direct_catalog(c, cfg("deepinfra/fp4"))["checked_against"]["tag"] == "deepinfra/fp4"
