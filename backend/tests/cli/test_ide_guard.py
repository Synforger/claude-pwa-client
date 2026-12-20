"""The guard's judgement of which paths a tab may read (`cli/ide_commands/guard.py`): what it leaves out of a list of
paths and counts, and that it leaves out everything when the judgement cannot be had."""
from __future__ import annotations

import pytest

from backend.cli.ide_commands import guard


def _script(tmp_path, body: str):
    script = tmp_path / "area-guard.py"
    script.write_text(body)
    return script


ASKED_AS_THE_TAB = """import os, sys
print(os.environ.get("GUARD_WORK_FOLDER"), file=sys.stderr)
sys.exit(1)
"""
REFUSES_SECRET = """import sys
refused = [path for path in sys.argv[2:] if "secret" in path]
for path in refused:
    print(path, file=sys.stderr)
sys.exit(1 if refused else 0)
"""


@pytest.fixture(autouse=True)
def a_tab(monkeypatch, tmp_path):
    monkeypatch.setenv("AGENT_ROOT", str(tmp_path / "agent"))
    monkeypatch.setenv("AGENT_TIER", "tiers/A/tiers/B")


def test_the_paths_the_guard_refuses_are_left_out_and_counted(monkeypatch, tmp_path):
    monkeypatch.setattr(guard, "GUARD_SCRIPT", _script(tmp_path, REFUSES_SECRET))
    assert guard.readable(["/w/a.py", "/w/secret/b.py", "/w/c.py", "/w/secret/d.py"]) == (["/w/a.py", "/w/c.py"], 2)
    assert guard.readable(["/w/a.py"]) == (["/w/a.py"], 0)
    assert guard.readable([]) == ([], 0)


def test_it_is_asked_as_the_work_folder_of_the_tab_and_a_normal_tab_works_in_the_agent_folder(monkeypatch, tmp_path):
    script = _script(tmp_path, ASKED_AS_THE_TAB)
    monkeypatch.setattr(guard, "GUARD_SCRIPT", script)
    seen = []
    real = guard.subprocess.run
    monkeypatch.setattr(guard.subprocess, "run", lambda *a, **k: seen.append(k["env"]["GUARD_WORK_FOLDER"]) or real(*a, **k))
    guard.readable(["/w/a.py"])
    monkeypatch.setenv("AGENT_TIER", "normal")
    guard.readable(["/w/a.py"])
    assert seen == [str(tmp_path / "agent" / "tiers/A/tiers/B"), str(tmp_path / "agent")]


@pytest.mark.parametrize("script", [
    "import sys\nsys.exit(2)\n",                                  # a failure of the guard
    "import sys\nprint('not a path of the list', file=sys.stderr)\nsys.exit(1)\n",  # a refusal that names no path asked
    "import sys\nsys.exit(1)\n",                                  # a refusal that names nothing
    "import time\ntime.sleep(5)\n",                               # no answer in time
])
def test_an_answer_that_cannot_be_trusted_leaves_out_every_path(monkeypatch, tmp_path, script):
    monkeypatch.setattr(guard, "GUARD_SCRIPT", _script(tmp_path, script))
    monkeypatch.setattr(guard, "GUARD_TIMEOUT_SEC", 1.0)
    assert guard.readable(["/w/a.py", "/w/b.py"]) == ([], 2)


def test_without_a_guard_or_an_agent_folder_every_path_is_left_out(monkeypatch, tmp_path):
    monkeypatch.setattr(guard, "GUARD_SCRIPT", tmp_path / "missing.py")
    assert guard.readable(["/w/a.py"]) == ([], 1)
    monkeypatch.setattr(guard, "GUARD_SCRIPT", _script(tmp_path, "import sys\nsys.exit(0)\n"))
    monkeypatch.delenv("AGENT_ROOT")
    assert guard.readable(["/w/a.py"]) == ([], 1)


def test_a_long_list_goes_to_the_guard_in_parts_of_the_size_one_call_takes(monkeypatch, tmp_path):
    monkeypatch.setattr(guard, "GUARD_SCRIPT", _script(tmp_path, REFUSES_SECRET))
    monkeypatch.setattr(guard, "PATHS_PER_CALL", 3)
    paths = [f"/w/{n}{'/secret' if n % 4 == 0 else ''}.py" for n in range(10)]
    kept, dropped = guard.readable(paths)
    assert kept == [path for path in paths if "secret" not in path] and dropped == 3
