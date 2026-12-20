"""Fixtures of the route tests: the same file of launch marks as the terminal tests, since a delivery to a tab that has no claude
types a launch."""
from __future__ import annotations

from backend.tests.terminal.conftest import isolated_launch_marks  # noqa: F401  (= an autouse fixture, shared)
