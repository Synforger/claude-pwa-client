"""`tabs ide`: read, mark and ask the VS Code window the operator last spoke to this tab from. The commands are the rows
of `COMMANDS` below, one file each in `backend/cli/ide_commands/`; run with no word, it prints each one's form.

`tabs.py` reads the command word and hands the rest here with its way of calling the backend. The doors are the ones
of `backend/routes/ide.py` under `/sessions/{tab}/ide`; the tab that asks is `PWA_SID`. A file may be given from the
folder the command runs in. A failure goes to stderr as `tabs: <reason>` and the command ends with 1.
"""
from __future__ import annotations

import os
import sys
import urllib.parse
from collections.abc import Callable

from backend.cli.ide_commands import (
    Command, calls, clear_marks, decorate_files, diff_proposal, fill_timeline, find_files, hint, hover, lens,
    list_breakpoints, locations, mark_lines, note, notify_operator, open_file, open_url, pick_options, problems,
    read_debug_state, read_notebook, review, review_scm, show_tour, symbols, tasks, where,
)

#: The word of the command → the command. A command is added by writing its file and putting one row here.
COMMANDS: dict[str, Command] = {command.word: command for command in (
    where.COMMAND,
    open_file.COMMAND,
    mark_lines.COMMAND,
    clear_marks.COMMAND,
    diff_proposal.COMMAND,
    review.COMMAND,
    lens.COMMAND,
    hint.COMMAND,
    hover.COMMAND,
    *locations.COMMANDS,
    calls.COMMAND,
    symbols.COMMAND,
    problems.COMMAND,
    note.COMMAND,
    decorate_files.COMMAND,
    show_tour.COMMAND,
    notify_operator.COMMAND,
    pick_options.COMMAND,
    list_breakpoints.COMMAND,
    read_debug_state.COMMAND,
    tasks.COMMAND,
    open_url.COMMAND,
    review_scm.COMMAND,
    fill_timeline.COMMAND,
    find_files.COMMAND,
    read_notebook.COMMAND,
)}
#: How long past the backend's own wait a command waits for the backend's answer.
ANSWER_GRACE_SEC = 10.0
#: What each refusal of the doors means for the one who asked.
REFUSALS = {
    "ide_not_from_vscode": ("VS Code の横の欄から話しかけられていません "
                            "(backend の再起動でも外れます。次に横の欄から話すと戻ります)"),
    "ide_window_gone": "話しかけられた VS Code の窓が今つながっていません (窓を閉じたか、拡張が切れています)",
    "ide_no_answer": "VS Code の窓が時間内に答えませんでした (窓が閉じかけているか、拡張が古い可能性があります)",
    "ide_kind_unsupported": "この VS Code の拡張はこの手を受けられません (拡張を新しい版に入れ直してください)",
}


def usage() -> str:
    """The forms of every command, in one line."""
    return " | ".join(command.usage for command in COMMANDS.values())


def run(argv: list[str], call: Callable[..., tuple[int, object]]) -> int:
    """Run `tabs ide` with `argv` (= the words after `ide`)."""
    command = COMMANDS.get(argv[0]) if argv else None
    asked = command.parse(argv[1:]) if command else None
    if command is None or asked is None:
        print(f"usage: {usage()}", file=sys.stderr)
        return 2
    tab = os.environ.get("PWA_SID")
    if not tab:
        print("tabs: ide works only inside a tab of the client (PWA_SID is not set)", file=sys.stderr)
        return 1
    status, body = _ask(call, f"/sessions/{urllib.parse.quote(tab)}/ide", command, asked)
    if status != 200 or not isinstance(body, dict):
        print(f"tabs: {_reason(status, body)}", file=sys.stderr)
        return 1
    print(command.show(asked, body))
    return 0


def _ask(call: Callable[..., tuple[int, object]], door: str, command: Command, asked: dict) -> tuple[int, object]:
    if command.door == "place":
        return call(door)
    reached = command.door_of(asked) if command.door_of else command.door
    if reached == "actions" or command.wait_sec is None:
        return call(f"{door}/{reached}", body=asked)
    return call(f"{door}/{reached}", body=asked, timeout=command.wait_sec + ANSWER_GRACE_SEC)


def _reason(status: int, body: object) -> str:
    detail = body.get("detail") if isinstance(body, dict) else None
    code = detail.get("code") if isinstance(detail, dict) else None
    if code in REFUSALS:
        return f"[{code}] {REFUSALS[code]}"
    message = detail.get("message") if isinstance(detail, dict) else detail
    return f"VS Code の口が断りました [{code or status}]: {message}"
