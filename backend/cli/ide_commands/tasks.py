"""`tabs ide tasks`: the tasks the window can run. `tabs ide tasks --run <name>`: ask the operator, in the window, to
run one; it runs only when they press the button of the confirmation, and nothing comes back."""
from __future__ import annotations

from typing import Literal

from backend.cli.ide_commands._command import Command
from backend.cli.ide_commands.one_line import one_line
from backend.ide.hand_limits import wait_sec_of

#: The kinds of the hands this command sends: the list of tasks, and the run of one.
LIST_KIND = "tasks"
RUN_KIND = "run-task"


def _parse(words: list[str]) -> dict | None:
    if words == []:
        return {"kind": LIST_KIND, "args": {}}
    if len(words) == 2 and words[0] == "--run":
        return {"kind": RUN_KIND, "args": {"name": words[1]}}
    return None


def _door(asked: dict) -> Literal["actions", "queries"]:
    return "actions" if asked["kind"] == RUN_KIND else "queries"


def _show(asked: dict, body: dict) -> str:
    if asked["kind"] == RUN_KIND:
        return f"asked: run the task {asked['args']['name']} (it runs only if the operator accepts in VS Code)"
    result = body.get("result") or {}
    if not result.get("trusted"):
        return "this window is not trusted: it lists and runs no task"
    tasks = result.get("tasks") or []
    return "\n".join(f"{one_line(task.get('name'))}  ({one_line(task.get('source'))})" for task in tasks) or "no tasks"


COMMAND = Command(
    word="tasks", usage="tabs ide tasks [--run <name>]", door="queries", parse=_parse, show=_show,
    wait_sec=wait_sec_of(LIST_KIND), door_of=_door)
