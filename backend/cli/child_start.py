"""The words `tabs new` takes and the `<child-start>` block it writes at the head of a child tab's first message.

    tabs new <title> <task file> [--model <name>] [--effort <level>] [--account <account>]

The block names the child's tier, and, when given, the model and the effort the parent chose for it, one `key=value`
line each. The agent's launch script reads the block and takes only the values its own settings allow (falling back to
its default otherwise), so the client keeps no list of names: it only refuses a value that could break the block (= a
word of letters, digits, `.`, `_` and `-`).

`--account` is not part of the block: the backend takes it with the request, keeps it as the account of the child's
tab, and refuses an account it does not have. Without it the backend chooses one (`accounts/child_account.py`).

The backend reads the chosen settings back from the block when it opens the child (`routes/child_sessions.py`), keeps
them on the tab's record, and writes the same lines into the envelope of the child's rollover (`routes/rollover.py`),
so that a child started again keeps what its parent chose. Pure: no file, no call. Used by `tabs.py` and those two.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import NamedTuple

#: The options `tabs new` takes, each once, and the key each one writes in the block
OPTIONS = {"--model": "model", "--effort": "effort"}
#: The option that names the child's account, which goes to the backend and not into the block
ACCOUNT_OPTION = "--account"
#: What a value may be: one word that cannot end the block's line or open another
VALUE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
#: The block at the head of a child's first message, and what is inside it
BLOCK = re.compile(r"<child-start>\n(.*?)\n</child-start>", re.S)


class NewChild(NamedTuple):
    """What `tabs new` was asked to do. `settings` maps a block key (`model`, `effort`) to its value; `account` is
    the account named for the child, None to leave it to the backend."""

    title: str
    file: Path
    settings: dict[str, str]
    account: str | None = None


def parse_new(words: list[str]) -> NewChild | str | None:
    """The words after `new`. → the request, a reason a value is refused, or None when the words are not the form."""
    if len(words) < 2:
        return None
    values: dict[str, str] = {}
    options = words[2:]
    while options:
        key = "account" if options[0] == ACCOUNT_OPTION else OPTIONS.get(options[0])
        if key is None or key in values or len(options) < 2:
            return None
        if not VALUE.match(options[1]):
            return f"{options[0]} の値は英数字と . _ - の 1 語で書いてください: {options[1]!r}"
        values[key], options = options[1], options[2:]
    account = values.pop("account", None)
    return NewChild(words[0], Path(words[1]), values, account)


def settings_lines(settings: dict[str, str]) -> list[str]:
    """The `key=value` lines of the chosen settings, in a fixed order (= model, then effort). A value that is not one
    word is left out, so that a stored value can never break the block or the envelope it is written into."""
    return [f"{key}={settings[key]}" for key in OPTIONS.values()
            if isinstance(settings.get(key), str) and VALUE.match(settings[key])]


def child_start_text(tier: str, settings: dict[str, str], task: str) -> str:
    """The child's first message: the block (tier first, then the chosen settings in a fixed order) and the task."""
    lines = [f"tier={tier}", *settings_lines(settings)]
    return "<child-start>\n" + "\n".join(lines) + "\n</child-start>\n\n" + task


def account_lines(child: dict) -> str:
    """What `tabs new` prints about the account of the child it opened, from the backend's answer: the account it runs
    on, and a warning when it will be stopped at its first break."""
    lines = f"\n  口座={child.get('account_id') or 'personal'}" + (" (固定)" if child.get("account_pinned") else "")
    if child.get("account_override"):
        lines += f"\n  {child['account_override']}"
    stops = child.get("stops_at_once")
    if not isinstance(stops, dict):
        return lines
    if stops.get("only"):
        name = stops.get("name")
        return lines + f"\n  注意: この階層は {name} のみなので、{name} が線を下回るまでこの子は止まります。"
    lines += f"\n  注意: {stops.get('name')} の口座が止める線の上なので、この子はすぐ止まります。"
    for other in stops.get("instead") or []:
        lines += f"{other.get('name')} の口座で立てるなら `{ACCOUNT_OPTION} {other.get('id')}`"
    return lines


def read_settings(text: str) -> dict[str, str]:
    """The settings the block at the head of `text` carries (= what `child_start_text` wrote). Empty when `text` does
    not start with the block; a line of another key, or with a value that is not one word, is left out."""
    found = BLOCK.match(text.lstrip())
    if found is None:
        return {}
    pairs = (line.partition("=") for line in found.group(1).splitlines())
    keys = set(OPTIONS.values())
    return {key: value for key, sep, value in pairs if sep and key in keys and VALUE.match(value)}
