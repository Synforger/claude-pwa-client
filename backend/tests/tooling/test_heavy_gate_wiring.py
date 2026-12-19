"""The tests' runs go through the machine's heavy-run gate (`.tooling/runners/heavy_run.py`, from the repository template)
when this machine has it, keep the label and the command whole behind `--`, and run as they are without the gate or in CI."""
from __future__ import annotations

import subprocess
import sys

from scripts.ci import run_tests


def _gate_at(monkeypatch, tmp_path, present: bool):
    gate = tmp_path / "heavy_run.py"
    if present:
        gate.write_text("", encoding="utf-8")
    monkeypatch.setattr(run_tests, "HEAVY_GATE", gate)
    return gate


def test_a_run_goes_behind_the_gate_when_the_machine_has_it(monkeypatch, tmp_path):
    monkeypatch.delenv("CI", raising=False)
    gate = _gate_at(monkeypatch, tmp_path, present=True)
    assert run_tests.through_gate(["pnpm", "exec", "vitest", "run"], "test:frontend") == [
        sys.executable, str(gate), "--label", "test:frontend", "--", "pnpm", "exec", "vitest", "run"]


def test_a_run_is_as_it_is_without_the_gate_or_in_ci(monkeypatch, tmp_path):
    monkeypatch.delenv("CI", raising=False)
    _gate_at(monkeypatch, tmp_path, present=False)
    assert run_tests.through_gate(["pytest"], "test:backend") == ["pytest"]
    _gate_at(monkeypatch, tmp_path, present=True)
    monkeypatch.setenv("CI", "true")
    assert run_tests.through_gate(["pytest"], "test:backend") == ["pytest"]


def test_run_sends_a_labelled_command_through_the_gate_and_returns_its_code(monkeypatch, tmp_path):
    monkeypatch.delenv("CI", raising=False)
    gate = _gate_at(monkeypatch, tmp_path, present=True)
    seen = []

    def fake_run(command, cwd, check):
        seen.append(command)
        return subprocess.CompletedProcess(command, 3)

    monkeypatch.setattr(run_tests.subprocess, "run", fake_run)
    assert run_tests.run(["pytest", "-q"], tmp_path, "test:backend") == 3
    assert run_tests.run(["pnpm", "install"], tmp_path) == 3
    assert seen == [[sys.executable, str(gate), "--label", "test:backend", "--", "pytest", "-q"], ["pnpm", "install"]]
