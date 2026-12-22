"""The backend's pytest runs on every CPU of a GitHub Actions runner (pytest-xdist's `-n`), and as one process anywhere else
(the operator's Mac carries the production backend, so a run there does not take every core)."""
from __future__ import annotations

import pytest

from scripts.ci import related_tests, run_tests

CI = {run_tests.CI_VARIABLE: run_tests.CI_VALUE}


def test_a_ci_runner_runs_pytest_on_every_cpu():
    assert run_tests.worker_arguments(CI, cpu_count=4) == ["-n", "4"]


@pytest.mark.parametrize("cpu_count", [1, None])
def test_a_ci_runner_with_one_cpu_or_an_unknown_count_runs_one_process(cpu_count):
    assert run_tests.worker_arguments(CI, cpu_count=cpu_count) == []


@pytest.mark.parametrize("environment", [{}, {run_tests.CI_VARIABLE: "false"}, {"CI": "true"}])
def test_a_machine_that_is_not_github_actions_runs_one_process_whatever_its_cpus(environment):
    assert run_tests.worker_arguments(environment, cpu_count=16) == []


def _command_of_backend_run(monkeypatch, tmp_path, extra: list[str]) -> list[str]:
    seen: list[list[str]] = []
    monkeypatch.setattr(run_tests, "run", lambda command, folder, label=None: seen.append(command) or 0)
    plan = related_tests.Plan(backend_files=("backend/tests/x/test_a.py",))
    assert run_tests.run_backend(tmp_path, plan, None, extra) == 0
    return seen[0]


def test_the_backend_run_puts_the_workers_before_the_arguments_the_caller_gave_so_that_the_caller_wins(monkeypatch, tmp_path):
    monkeypatch.setenv(run_tests.CI_VARIABLE, run_tests.CI_VALUE)
    monkeypatch.setattr(run_tests.os, "cpu_count", lambda: 4)
    command = _command_of_backend_run(monkeypatch, tmp_path, ["-n", "1"])
    assert command[command.index("-n"):command.index("-n") + 4] == ["-n", "4", "-n", "1"]
    assert command[-1] == "backend/tests/x/test_a.py"


def test_the_backend_run_has_no_workers_off_ci(monkeypatch, tmp_path):
    monkeypatch.delenv(run_tests.CI_VARIABLE, raising=False)
    assert "-n" not in _command_of_backend_run(monkeypatch, tmp_path, [])
