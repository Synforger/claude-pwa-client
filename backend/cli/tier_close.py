"""`tabs tier-close`, `tabs tier-reopen` and `tabs tier-closed`: close a tier, bring a closed one back, and list the closed ones.

    tabs tier-close <tab id or name> --operator-said [--dry-run]
    tabs tier-reopen <mark> --operator-said
    tabs tier-closed

`tier-close` takes the tab placed for the tier. The tabs of the tier and of the tiers below it (children and forks too) are
stopped and leave the list, its rows in Deck's books are hidden and its folder goes into the parent's `_archive/`. `--dry-run`
only says what closing it would do. `tier-reopen` reverses the steps by the mark `tier-close` printed (and `tier-closed` lists);
the tabs come back with no claude, which starts when a message reaches the tab.

Both commands that change something need `--operator-said`: they run only on the operator's words, which the guard checks
before the command is typed. A child tab cannot run them. No folder path is printed.

`tabs.py` reads the command word and hands the rest here with its way of calling the backend. The doors are
`POST /tiers/close`, `POST /tiers/reopen` and `GET /tiers/closed` (`backend/routes/tier_close.py`). A failure goes to stderr as
`tabs: <reason>` and the command ends with 1.
"""
from __future__ import annotations

import os
import sys
import time
from collections.abc import Callable

USAGE = ("tabs tier-close <tab id or name> --operator-said [--dry-run]\n"
         "       tabs tier-reopen <mark> --operator-said\n"
         "       tabs tier-closed")
EVIDENCE = "operator-said"
Call = Callable[..., tuple[int, object]]
#: Why a closing moves no folder, by the `folder_state` the answer carries
_SKIP_WORDS = {"archived": "it is already set aside in the parent's archive", "missing": "there is no such folder"}


def run(command: str, argv: list[str], call: Call) -> int:
    """Run `tabs <command>` (`tier-close`, `tier-reopen` or `tier-closed`) with `argv` (the words after it)."""
    words = list(argv)
    if command == "tier-closed":
        return _list(call) if not words else _usage()
    said = "--operator-said" in words
    words = [word for word in words if word != "--operator-said"]
    dry_run = command == "tier-close" and "--dry-run" in words
    words = [word for word in words if word != "--dry-run" or command != "tier-close"]
    if len(words) != 1 or words[0].startswith("--"):
        return _usage()
    if os.environ.get("AGENT_CHILD"):
        return _fail("a child tab does not close or reopen a tier; ask the parent (`tabs report`)")
    if not said:
        return _fail(f"`{command}` runs only on the operator's words: add --operator-said when the operator ordered it")
    return _close(words[0], dry_run, call) if command == "tier-close" else _reopen(words[0], call)


def _close(tab: str, dry_run: bool, call: Call) -> int:
    form = {"tab": tab, "evidence": EVIDENCE, "dry_run": "true" if dry_run else "false"}
    status, body = call("/tiers/close", {**form, **_sender()})
    if status != 200 or not isinstance(body, dict):
        return _fail(f"the tier was not closed {_refusal(status, body)}")
    print(_card_line(body))
    if body.get("move_skipped"):
        print(f"the folder is not moved: {_SKIP_WORDS.get(body.get('folder_state'), 'it has nothing to move')}")
    if body.get("stops_first"):
        print(f"claudes running now (stopped when the tier closes): {body['stops_first']}")
    if body.get("closed_below"):
        print(f"{body['closed_below']} tiers below it, closed earlier, go along in the folder and stay closed when this one is reopened")
    if body.get("assigned_elsewhere"):
        print(f"rows kept (outside the tier, assigned to it): {', '.join(body['assigned_elsewhere'])}")
    if dry_run:
        print("dry run: nothing was changed")
        return 0
    print(f"closed. reopen with: tabs tier-reopen {body.get('mark')} --operator-said")
    print(f"notice to the summary tier: {body.get('notice')}")
    return 0


def _reopen(mark: str, call: Call) -> int:
    status, body = call("/tiers/reopen", {"mark": mark, "evidence": EVIDENCE, **_sender()})
    if status != 200 or not isinstance(body, dict):
        return _fail(f"the tier was not reopened {_refusal(status, body)}")
    print(f"reopened: {body.get('tabs', 0)} tabs are in the list again (no claude yet), {body.get('rows', 0)} rows shown")
    if body.get("folder_put_back") is False:
        print("no folder was put back: this tier was closed with no folder to move")
    if body.get("still_closed_below"):
        print(f"{body['still_closed_below']} tiers below it, closed earlier, stay closed (reopen each with its own `tabs tier-reopen`)")
    return 0


def _list(call: Call) -> int:
    status, body = call("/tiers/closed")
    if status != 200 or not isinstance(body, dict):
        return _fail(f"the closed tiers could not be read {_refusal(status, body)}")
    rows = body.get("closed") or []
    if not rows:
        print("no closed tiers")
    for row in rows:
        when = time.strftime("%Y-%m-%d %H:%M", time.localtime(row.get("closed_at") or 0))
        pending = "  (folder back, rows and tabs not yet)" if row.get("folder_restored") else ""
        print(f"{row.get('mark')}  {when}  {row.get('tabs')} tabs  {row.get('title')}{pending}")
    return 0


def _card_line(body: dict) -> str:
    return (f"tabs to stop: {body.get('tabs', 0)}  rows to hide: {body.get('hidden', 0)} "
            f"(standing: {body.get('permanent', 0)})  rows kept: {len(body.get('assigned_elsewhere') or [])}  "
            f"lines naming the old path: {body.get('lines_naming_old_path', 0)}")


def _sender() -> dict[str, str]:
    session = os.environ.get("PWA_SID")
    return {"sender": session} if session else {}


def _refusal(status: int, body: object) -> str:
    detail = body.get("detail") if isinstance(body, dict) else None
    if not isinstance(detail, dict):
        return f"[{status}]: {detail or body}"
    return f"[{detail.get('code', status)}]: {detail.get('message')}"


def _usage() -> int:
    print(f"usage: {USAGE}", file=sys.stderr)
    return 2


def _fail(message: str) -> int:
    print(f"tabs: {message}", file=sys.stderr)
    return 1
