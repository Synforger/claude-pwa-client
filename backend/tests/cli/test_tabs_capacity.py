"""`tabs capacity`: what it asks the backend and how it prints the answer, with the machine's load measured without the
backend (from sample files, `CPC_LOAD_SAMPLE_FILE`)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest

from backend._common import paths
from backend.cli import capacity
from backend.tests.machine_load.load_samples import OVERLOAD, process, write_sample, write_saved_tabs

REPO_ROOT = Path(__file__).resolve().parents[3]
#: A machine under the line with nothing heavy on it
QUIET = {"load": [2.5, 2.0, 1.5], "cores": 8, "pressure": 1,
         "processes": [process(10, 10, 1, 3.0, "claude", "claude", tab="ses_a")]}

VIEW = {"machine": "company", "child_sessions_max": None, "children_of_caller": 1,
        "tabs": {"total": 4, "with_claude": 2, "asleep": 1, "without_claude": 1, "children": 1},
        "claude_mb": {"count": 2, "median": 250.0, "min": 240.0, "max": 260.0, "total": 500.0},
        "memory": {"total_mb": 32768.0, "available_mb": 5120.0, "pressure_level": 1, "swap_used_mb": 1024.0},
        "claudes_fitting_available": 20,
        "accounts": [{"id": "work", "usage": {"five_hour_pct": 11, "five_hour_resets_at": None, "seven_day_pct": 87,
                                             "seven_day_resets_at": None}, "tabs_with_claude": 2},
                     {"id": "personal", "usage": None, "tabs_with_claude": 0}]}


class _Calls:
    def __init__(self, status=200, body=None) -> None:
        self.status, self.body, self.made = status, VIEW if body is None else body, []

    def __call__(self, path, form=None, method=None, timeout=None):
        self.made.append(path)
        return self.status, self.body


@pytest.fixture(autouse=True)
def _sampled_machine(tmp_path, monkeypatch):
    """Every test measures `QUIET` unless it names another sample, and reads the tabs' names from a list of its own."""
    monkeypatch.setenv("CPC_LOAD_SAMPLE_FILE", str(write_sample(tmp_path, QUIET, "quiet.json")))
    monkeypatch.setattr(paths, "SESSION_META_PATH", write_saved_tabs(tmp_path))


def _no_backend(*args, **kwargs):
    raise AssertionError("the backend was asked")


def test_the_asking_tab_is_named_so_its_children_are_counted(monkeypatch, capsys):
    monkeypatch.setenv("PWA_SID", "ses_a")
    calls = _Calls()
    assert capacity.run([], calls) == 0
    assert calls.made == ["/capacity?session=ses_a"]
    printed = capsys.readouterr().out
    assert "machine company: child tabs no limit (this tab has 1)" in printed
    assert "tabs 4: claude running 2, asleep 1, no claude 1 (children 1)" in printed
    assert "memory: 5.0 GB available of 32.0 GB, pressure 1 (normal), swap 1.0 GB used" in printed
    assert "a running claude takes 250 MB (median of 2; 240-260 MB), so the available memory holds about 20 more" in printed
    assert "account work: 5h 11% (resets ?), 7d 87% (resets ?); claude running 2" in printed
    assert "account personal: no usage yet; claude running 0" in printed
    assert "\nload: 2.50 / 2.00 / 1.50 (1, 5, 15 min) on 8 cores; line 12.0" in printed
    assert printed.endswith("heavy bundles 0 (none at 50% CPU or more)\n")


def test_json_prints_the_backends_answer(monkeypatch, capsys):
    monkeypatch.delenv("PWA_SID", raising=False)
    calls = _Calls()
    assert capacity.run(["--json"], calls) == 0
    printed = json.loads(capsys.readouterr().out)
    assert calls.made == ["/capacity"] and {key: printed[key] for key in printed if key != "machine_load"} == VIEW
    assert printed["machine_load"]["load1"] == 2.5 and printed["machine_load"]["state"] == "unknown"


def test_a_refusal_is_printed_and_ends_with_1(capsys):
    calls = _Calls(403, {"detail": {"code": "capacity_local_only", "message": "this machine only"}})
    assert capacity.run([], calls) == 1
    assert "this machine only" in capsys.readouterr().err


@pytest.mark.parametrize("argv", [["--all"], ["--json", "--json"], ["--machine", "--machine"], ["machine"]])
def test_other_words_print_the_usage(argv):
    assert capacity.run(argv, _Calls()) == 2


@pytest.mark.parametrize(("usage", "expected"), [
    ({"five_hour_pct": None, "seven_day_pct": 11}, "7d 11% (resets ?)"),
    ({"five_hour_pct": 99, "five_hour_resets_at": 1, "seven_day_pct": 11}, "7d 11% (resets ?)"),
    ({"five_hour_pct": 11, "seven_day_pct": None}, "5h 11% (resets ?)"),
    ({"five_hour_pct": None, "seven_day_pct": None}, "no usage yet"),
])
def test_a_window_the_account_does_not_have_now_is_not_named(usage, expected, capsys):
    calls = _Calls(body={**VIEW, "accounts": [{"id": "work", "usage": usage, "tabs_with_claude": 1}]})
    assert capacity.run([], calls) == 0
    assert f"account work: {expected}; claude running 1" in capsys.readouterr().out


def test_accounts_logged_in_to_one_login_get_a_warning_line_each_and_none_otherwise():
    quiet = capacity.lines_of(VIEW)
    assert not any(line.startswith("warning:") for line in quiet)
    warned = capacity.lines_of({**VIEW, "same_login": [["personal", "work"], ["a", "b", "c"]]})
    assert warned[-2].startswith("warning: accounts personal and work are logged in to the same account (")
    assert warned[-1].startswith("warning: accounts a, b and c are logged in to the same account (")


def test_the_compactions_before_the_close_get_one_warning_line_naming_the_latest_and_none_otherwise():
    assert not any("compaction" in line for line in capacity.lines_of(VIEW))
    rows = [{"at": "2026-12-06T10:00:00+00:00", "session": "ses_a", "uuid": "u-1", "pre_tokens": 367000, "line_pct": 50, "asks": 0},
            {"at": "2026-12-05T10:00:00+00:00", "session": "ses_b", "uuid": "u-2", "pre_tokens": None, "line_pct": None,
             "asks": 1}]
    warned = [line for line in capacity.lines_of({**VIEW, "compacted_first": rows}) if "compaction" in line]
    assert warned == ["warning: 2 compaction(s) ran before the rollover's close in 7 days (latest "
                      "2026-12-06T10:00:00+00:00 session=ses_a pre_tokens=367000 line_pct=50)"]


def test_the_machine_alone_asks_no_backend_and_names_the_line_the_pressure_and_each_heavy_bundle(
        tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CPC_LOAD_SAMPLE_FILE", str(write_sample(tmp_path, OVERLOAD)))
    assert capacity.run(["--machine"], _no_backend) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == ("load: 14.00 / 10.00 / 7.00 (1, 5, 15 min) on 8 cores; line 12.0 (8 cores x 1.5, the defaults: "
                        "no load-line.toml); tabs' own 12.85, outside the tabs 1.15; memory pressure 4 (critical); "
                        "state unknown")
    assert lines[1:4] == [
        "heavy bundles 3 (50% CPU or more, most first):",
        "  - tab load list (projects/AP, ses_child00001, child of ses_head000001) | /work/repo | pytest -n 8 "
        "backend/tests | 4 processes, 270% CPU, 40 MB | 15m00s | parent running",
        "  - outside the tabs: QEMULauncher | / | QEMULauncher | 1 process, 110% CPU, 4096 MB | 2h00m"]
    assert lines[4] == ("  - tab load list (projects/AP, ses_child00001, child of ses_head000001) | /work/repo | "
                        "python3 -c while True: pass | 1 process, 60% CPU, 10 MB | 20m00s | orphaned (no parent)")
    assert lines[5:7] == ["largest in memory (pressure 4 reaches 4):",
                          "  - outside the tabs: WindowServer | cwd ? | WindowServer -daemon | 1 process, 5% CPU, "
                          "600 MB | 1m00s"]
    assert len(lines) == 7 and not any("claude" in line or "node" in line or "caffeinate" in line for line in lines)


@pytest.mark.parametrize("argv", [["--machine", "--json"], ["--json", "--machine"]])
def test_the_machine_alone_as_json_is_the_state_files_shape(tmp_path, monkeypatch, capsys, argv):
    monkeypatch.setenv("CPC_LOAD_SAMPLE_FILE", str(write_sample(tmp_path, {**OVERLOAD, "pressure": 3})))
    assert capacity.run(argv, _no_backend) == 0
    machine = json.loads(capsys.readouterr().out)
    assert datetime.fromisoformat(machine["at"]).tzinfo is not None
    assert {key: machine[key] for key in machine if key not in ("at", "top")} == {
        "cores": 8, "load1": 14.0, "load5": 10.0, "load15": 7.0, "pressure": None, "outside_load": 1.15,
        "tab_load": 12.85, "tab_heavy_bundles": 2, "state": "unknown"}
    assert [(entry["outside"], entry["name"], entry["orphaned"]) for entry in machine["top"]] == [
        (False, "load list", False), (True, "QEMULauncher", False), (False, "load list", True)]


def test_the_backends_answer_as_json_carries_the_machine(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CPC_LOAD_SAMPLE_FILE", str(write_sample(tmp_path, OVERLOAD)))
    assert capacity.run(["--json"], _Calls()) == 0
    answer = json.loads(capsys.readouterr().out)
    machine = answer["machine_load"]
    assert answer["machine"] == "company" and machine["pressure"] == 4
    assert len(machine["top"]) == 4 and machine["top"][3]["name"] == "WindowServer"


def test_the_line_comes_from_the_settings_file_and_the_state_from_the_watchs_file(tmp_path, monkeypatch, capsys):
    (tmp_path / "manifest").mkdir()
    (tmp_path / "manifest/load-line.toml").write_text("[line]\nratio = 1.0\n[bundles]\ncpu_percent = 100\n")
    (tmp_path / "state/platform").mkdir(parents=True)
    (tmp_path / "state/platform/load-line.json").write_text(json.dumps(
        {"at": datetime.now().astimezone().isoformat(), "state": "narrow"}))
    monkeypatch.setenv("AGENT_PLATFORM_ROOT", str(tmp_path))
    monkeypatch.setenv("CPC_LOAD_SAMPLE_FILE", str(write_sample(tmp_path, OVERLOAD)))
    assert capacity.run(["--machine"], _no_backend) == 0
    lines = capsys.readouterr().out.splitlines()
    assert "line 8.0 (8 cores x 1); " in lines[0] and lines[0].endswith("state narrow")
    assert lines[1] == "heavy bundles 2 (100% CPU or more, most first):"


def test_a_machine_that_cannot_be_measured_ends_with_1(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CPC_LOAD_SAMPLE_FILE", str(tmp_path / "missing.json"))
    assert capacity.run(["--machine"], _no_backend) == 1
    assert capsys.readouterr().err.startswith("tabs: the machine could not be measured: the sample file ")


def test_a_machine_that_cannot_be_measured_leaves_the_backends_part_and_an_unknown_load(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CPC_LOAD_SAMPLE_FILE", str(tmp_path / "missing.json"))
    monkeypatch.setattr(capacity, "lines_of", lambda body: ["machine home: child tabs no limit"])
    assert capacity.run([], lambda *args, **kwargs: (200, {"machine": "home"})) == 0
    captured = capsys.readouterr()
    assert captured.out.splitlines() == ["machine home: child tabs no limit",
                                         "load: UNKNOWN (the machine could not be measured)"]
    assert captured.err.startswith("tabs: the machine could not be measured: the sample file ")
    assert capacity.run(["--json"], lambda *args, **kwargs: (200, {"machine": "home"})) == 0
    assert json.loads(capsys.readouterr().out) == {"machine": "home", "machine_load": None}


def test_the_command_answers_the_machine_while_no_backend_runs(tmp_path):
    environment = {key: value for key, value in os.environ.items() if key not in ("AGENT_PLATFORM_ROOT", "PWA_SID")}
    environment.update(CPC_LOAD_SAMPLE_FILE=str(write_sample(tmp_path, OVERLOAD)), PWA_PORT="9",
                       CPC_DATA_DIR=str(tmp_path))
    done = subprocess.run([sys.executable, str(REPO_ROOT / "backend/cli/tabs.py"), "capacity", "--machine", "--json"],
                          capture_output=True, text=True, env=environment, timeout=30, check=False)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout)["top"][0]["name"] == "load list"
