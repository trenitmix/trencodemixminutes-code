import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location(
    "run_summary", ROOT / "analysis" / "generate" / "run_summary.py"
)
rs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rs)

SUMMARY = {k: 0 for k in rs.SUMMARY_FIELDS} | {"base_url": "https://openrouter.ai/api/v1"}


def record(call, tokens, cost, problems=()):
    return {
        "call": call,
        "usage": {"completion_tokens": tokens, "cost": cost},
        "params": {"max_tokens": 100},
        "problems": list(problems),
        "provider": "DeepInfra",
        "model": "deepseek/deepseek-v4.1-flash",
        "finish_reason": "stop",
    }


def write_stage(run, stage, records, requests, cost):
    summary = SUMMARY | {"requests": requests, "cost_usd": cost}
    (run / f"{stage}.summary.json").write_text(json.dumps(summary), "utf-8")
    (run / f"{stage}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in records), "utf-8")


def test_a_run_of_todays_teacher_is_summarised_by_its_own_stages(tmp_path):
    write_stage(tmp_path, "transcript", [record("transcript", 50, 0.002)], 1, 0.002)
    write_stage(tmp_path, "has_task", [record("has_task", 100, 0.001, ["x"])], 1, 0.001)
    res = rs.summarise(tmp_path)
    assert list(res["stages"]) == ["transcript", "has_task"]
    task = res["stages"]["has_task"]["records"]["has_task"]
    assert task["at_max_tokens"] == 1 and task["with_problem"] == 1
    assert res["total"]["requests"] == 2 and res["total"]["records_with_problem"] == 1


def test_a_stage_without_a_summary_file_is_summarised_from_its_records(tmp_path):
    # has_task.jsonl without has_task.summary.json
    write_stage(tmp_path, "transcript", [record("transcript", 50, 0.002)], 1, 0.002)
    labels = [record("has_task", 3, 0.001), record("has_task", 5, 0.003)]
    (tmp_path / "has_task.jsonl").write_text("".join(json.dumps(r) + "\n" for r in labels), "utf-8")
    res = rs.summarise(tmp_path)
    assert list(res["stages"]) == ["transcript", "has_task"]
    assert list(res["stages"]["has_task"]) == ["records"]
    assert res["stages"]["has_task"]["records"]["has_task"]["cost_usd"] == pytest.approx(0.004)
    assert res["stages"]["transcript"]["summary"]["base_url"] == "https://openrouter.ai/api/v1"
    assert res["total"] == {
        "requests": 3,
        "cost_usd": pytest.approx(0.006),
        "records_with_problem": 0,
    }


def test_a_stage_outside_stages_is_not_read(tmp_path):
    write_stage(tmp_path, "transcript", [record("transcript", 50, 0.002)], 1, 0.002)
    write_stage(tmp_path, "other", [record("other", 40, 0.003)], 1, 0.003)
    assert list(rs.summarise(tmp_path)["stages"]) == ["transcript"]


def test_a_summary_cost_the_records_do_not_add_up_to_stops_the_run(tmp_path):
    write_stage(tmp_path, "transcript", [record("transcript", 50, 0.002)], 1, 0.003)
    with pytest.raises(SystemExit, match="transcript: summary cost 0.003 != records 0.002"):
        rs.summarise(tmp_path)
