"""`tabs tier-account`: the account the tab of a tier belongs to, and the one its child tabs start on.

    tabs tier-account <tab id or name> --label <name> --parent <account> --child <account>
    tabs tier-account <tab id or name> --hierarchy --label <name> --parent <account> --child <account>
    tabs tier-account <tab id or name> --remove
    tabs tier-account --default --parent <account> --child <account>

The first writes the row of the table of accounts by tier (`tier_accounts` of the client's configuration) for the tier
the named tab works in, and the tiers in its folder follow it. `--hierarchy` writes that row as a hierarchy: every
tier in its folder takes these accounts, so the rows of single tiers inside it are removed (the answer says how many).
`--default` writes what the tiers without a row take, the same way for the tiers no hierarchy holds. The
tier is named by a tab, so nobody types its path, and no answer prints it; `--label` is the name the settings screen
shows the row by.

Writing the table puts it onto the tabs that exist: each tab that is not a child and not pinned belongs to the account
its tier names from then on, and moves there at its next break, its next wake-up or its rollover. Nothing is stopped.
The child account is used by the children opened afterwards. Running the command again gives the same result. A child
tab cannot run it.

`tabs.py` reads the command word and hands the rest here with its way of calling the backend. The door is
`POST /tier-accounts` (`backend/routes/settings.py`). A failure goes to stderr as `tabs: <reason>` and the command ends
with 1.
"""
from __future__ import annotations

import os
import sys
from collections.abc import Callable

USAGE = ("tabs tier-account <tab id or name> --label <name> --parent <account> --child <account>\n"
         "       tabs tier-account <tab id or name> --hierarchy --label <name> --parent <account> --child <account>\n"
         "       tabs tier-account <tab id or name> --remove\n"
         "       tabs tier-account --default --parent <account> --child <account>")
#: The options that take a value
VALUED = ("--label", "--parent", "--child")


def parse(argv: list[str]) -> dict[str, str] | None:
    """The words after `tier-account` as the form the door takes, None when they are not one of the three forms."""
    form: dict[str, str] = {}
    words = list(argv)
    while words:
        word = words.pop(0)
        if word in VALUED:
            if word[2:] in form or not words or not words[0].strip():
                return None
            form[word[2:]] = words.pop(0).strip()
        elif word in ("--remove", "--default", "--hierarchy"):
            form[word[2:]] = "true"
        elif word.startswith("--") or "tab" in form:
            return None
        else:
            form["tab"] = word
    given = set(form)
    forms = ({"tab", "label", "parent", "child"}, {"tab", "hierarchy", "label", "parent", "child"}, {"tab", "remove"},
             {"default", "parent", "child"})
    return form if given in forms else None


def run(argv: list[str], call: Callable[..., tuple[int, object]]) -> int:
    """Run `tabs tier-account` with `argv` (= the words after `tier-account`)."""
    form = parse(argv)
    if form is None:
        print(f"usage: {USAGE}", file=sys.stderr)
        return 2
    if os.environ.get("AGENT_CHILD"):
        print("tabs: a child tab does not change the accounts of a tier; ask the parent (`tabs report`)", file=sys.stderr)
        return 1
    status, body = call("/tier-accounts", form)
    if status != 200 or not isinstance(body, dict):
        print(f"tabs: the table was not changed {_refusal(status, body)}", file=sys.stderr)
        return 1
    print(_written_line(body))
    print(_applied_line(body.get("applied") or {}))
    return 0


def _refusal(status: int, body: object) -> str:
    detail = body.get("detail") if isinstance(body, dict) else None
    if not isinstance(detail, dict):
        return f"[{status}]: {detail or body}"
    reasons = (detail.get("params") or {}).get("reasons")
    why = "; ".join(reasons) if isinstance(reasons, list) else ""
    return f"[{detail.get('code', status)}]: {detail.get('message')}" + (f" ({why})" if why else "")


def _written_line(body: dict) -> str:
    inside = f"  (rows of single tiers inside removed: {body.get('removed_rows', 0)})"
    if body.get("default"):
        return f"written: default  parent={body.get('parent')}  child={body.get('child')}{inside}"
    if body.get("hierarchy"):
        return f"written: {body.get('label')} (hierarchy)  parent={body.get('parent')}  child={body.get('child')}{inside}"
    if body.get("parent"):
        return f"written: {body.get('label')}  parent={body.get('parent')}  child={body.get('child')}"
    if body.get("removed"):
        return f"removed: {body.get('label')}"
    return "nothing to remove: that tab's tier has no row of its own"


def _applied_line(applied: dict) -> str:
    line = (f"tabs that exist now: {applied.get('rewritten', 0)} changed account, "
            f"{applied.get('unchanged', 0)} already on it, {applied.get('pinned', 0)} left pinned")
    if applied.get("busy"):
        line += f", {applied['busy']} being moved right now (run the command again for those)"
    return line
