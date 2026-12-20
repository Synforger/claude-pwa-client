"""Fixtures of the terminal tests: the file of launch marks is a file of the test's own, and no mark is left from one test to the
next (= a launch typed in a test would otherwise be written to the state folder of whoever runs the tests)."""
from __future__ import annotations

import pytest

from backend.terminal import input_ready


@pytest.fixture(autouse=True)
def isolated_launch_marks(monkeypatch, tmp_path):
    monkeypatch.setattr(input_ready, "LAUNCH_MARKS_PATH", tmp_path / "launch_marks.json")
    monkeypatch.setattr(input_ready, "_marks", {})
    return input_ready.LAUNCH_MARKS_PATH
