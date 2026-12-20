"""The hand `tasks`: ask the window for the tasks it can run."""
from __future__ import annotations

from backend.ide.hands._hand import Hand
from backend.ide.hands.shared_args import HandArgs


class TasksArgs(HandArgs):
    """No field: the window answers with all of its tasks."""


HAND = Hand(kind="tasks", flow="query", args=TasksArgs)
