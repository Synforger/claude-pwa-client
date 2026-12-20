"""`tabs tier-account`: the account the tab of a tier belongs to, and the one its child tabs start on.

    tabs tier-account <tab id or name> --label <name> --parent <account> --child <account>
                      [--only-parent <account|none>] [--only-child <account|none>]
    tabs tier-account <tab id or name> --hierarchy --label <name> --parent <account> --child <account> [--only-…]
    tabs tier-account <tab id or name> --hierarchy [--only-…]
    tabs tier-account <tab id or name> --only-parent <account|none> | --only-child <account|none>
    tabs tier-account <tab id or name> --remove
    tabs tier-account --default [--parent <account> --child <account>] [--only-…]

`--only-parent` and `--only-child` set the `only` of the row: every tab of the tier (the children it opens) belongs to
that account whatever `--parent` and `--child` say, and is never moved off it to a fallback; `none` takes the side off,
and a flag left out keeps what the row has. A command with `--only-…` and nothing else changes `only` of the row that
is there (an error when there is none); `--hierarchy` alone writes the row as it is again, for every tier inside it,
and `--default` alone writes `default` as it is.

The first writes the row of the table of accounts by tier (`tier_accounts` of the client's configuration) for the tier
the named tab works in, and the tiers in its folder follow it. `--hierarchy` writes that row as a hierarchy: every
tier in its folder takes these accounts, so the rows of single tiers inside it are removed (the answer says how many).
`--default` writes what the tiers without a row take, the same way for the tiers no hierarchy holds. The
tier is named by a tab, so nobody types its path, and no answer prints it; `--label` is the name the settings screen
shows the row by.

Writing the table puts it onto the tabs that exist: each tab that is not pinned (a child too, but not one that
`tabs new --account` named) belongs to the account its tier names from then on, and moves there at its next break, its
next wake-up or its rollover. Nothing is stopped. The child account is used by the children opened afterwards. Running
the command again gives the same result. A child tab cannot run it. The first line of the answer says the `only` the
row has and the accounts it gives with `only` applied.

`tabs.py` reads the command word and hands the rest here with its way of calling the backend. The door is
`POST /tier-accounts` (`backend/routes/settings.py`). A failure goes to stderr as `tabs: <reason>` and the command ends
with 1.
"""
from __future__ import annotations

import os
import sys
from collections.abc import Callable

USAGE = ("tabs tier-account <tab id or name> --label <name> --parent <account> --child <account> "
         "[--only-parent <account|none>] [--only-child <account|none>]\n"
         "       tabs tier-account <tab id or name> --hierarchy [--label <name> --parent <account> --child <account>] "
         "[--only-parent <account|none>] [--only-child <account|none>]\n"
         "       tabs tier-account <tab id or name> --only-parent <account|none> | --only-child <account|none>\n"
         "       tabs tier-account <tab id or name> --remove\n"
         "       tabs tier-account --default [--parent <account> --child <account>] "
         "[--only-parent <account|none>] [--only-child <account|none>]")
#: The options that take a value
VALUED = ("--label", "--parent", "--child", "--only-parent", "--only-child")
#: The keys of the form that set `only`
ONLY_KEYS = ("only_parent", "only_child")
TRIPLE = {"label", "parent", "child"}


def parse(argv: list[str]) -> dict[str, str] | None:
    """The words after `tier-account` as the form the door takes, None when they are not one of the forms."""
    form: dict[str, str] = {}
    words = list(argv)
    while words:
        word = words.pop(0)
        if word in VALUED:
            key = word[2:].replace("-", "_")
            if key in form or not words or not words[0].strip():
                return None
            form[key] = words.pop(0).strip()
        elif word in ("--remove", "--default", "--hierarchy"):
            form[word[2:]] = "true"
        elif word.startswith("--") or "tab" in form:
            return None
        else:
            form["tab"] = word
    return form if _is_a_form(set(form)) else None


def _is_a_form(given: set[str]) -> bool:
    """Whether the keys given are one of the forms (`USAGE`)."""
    only, rest = given.intersection(ONLY_KEYS), given.difference(ONLY_KEYS)
    if "default" in rest:
        return rest in ({"default"}, {"default", "parent", "child"})
    if "tab" not in rest:
        return False
    if "remove" in rest:
        return rest == {"tab", "remove"} and not only
    rest = rest - {"tab", "hierarchy"}
    hierarchy = "hierarchy" in given
    if rest == TRIPLE:
        return True
    return rest == set() and (hierarchy or bool(only))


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


def _only_text(body: dict) -> str:
    """The `only` the row has and what it gives with `only` applied, for the first line of the answer."""
    only, resolved = body.get("only") or {}, body.get("resolved") or {}
    return (f"  only(parent={only.get('parent', '-')}, child={only.get('child', '-')})"
            f"  resolved(parent={resolved.get('parent', '-')}, child={resolved.get('child', '-')})")


def _written_line(body: dict) -> str:
    inside = f"  (rows of single tiers inside removed: {body.get('removed_rows', 0)})"
    only = _only_text(body)
    if body.get("default"):
        return f"written: default  parent={body.get('parent')}  child={body.get('child')}{only}{inside}"
    if body.get("hierarchy"):
        return (f"written: {body.get('label')} (hierarchy)  parent={body.get('parent')}  child={body.get('child')}"
                f"{only}{inside}")
    if body.get("parent"):
        return f"written: {body.get('label')}  parent={body.get('parent')}  child={body.get('child')}{only}"
    if body.get("removed"):
        return f"removed: {body.get('label')}"
    return "nothing to remove: that tab's tier has no row of its own"


def _applied_line(applied: dict) -> str:
    line = (f"tabs that exist now: {applied.get('rewritten', 0)} changed account, "
            f"{applied.get('unchanged', 0)} already on it, {applied.get('pinned', 0)} left pinned, "
            f"{applied.get('kept', 0)} left as they are (named by --account, or no parent to ask)")
    if applied.get("busy"):
        line += f", {applied['busy']} being moved right now (run the command again for those)"
    return line
