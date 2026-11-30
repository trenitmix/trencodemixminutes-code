import sys

from trenitmix.core.files import ROOT, command, rel


def test_rel_writes_paths_inside_the_repo_relative_to_its_root():
    assert rel(ROOT / "data" / "corpus" / "x.jsonl") == "data/corpus/x.jsonl"
    assert rel(ROOT / "configs" / ".." / "data" / "x.jsonl") == "data/x.jsonl"


def test_command_records_the_script_relative_to_the_repo(monkeypatch):
    script = ROOT / "src" / "trenitmix" / "generate" / "teacher.py"
    monkeypatch.setattr(sys, "argv", [str(script), "transcript", "data/raw/x"])
    assert command() == ["src/trenitmix/generate/teacher.py", "transcript", "data/raw/x"]
