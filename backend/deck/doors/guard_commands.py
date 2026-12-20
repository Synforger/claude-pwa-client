"""The two commands of the guard that Deck asks, as the words the configuration lists (a word `{name}` is filled in when it
runs, `{text_file}` is the file holding the text):

- `deck_write_check`: whether a text may be written into the place of a book (`peers.py --to-place {place} --text {text_file}`;
  exit 0 passes, 1 refuses with a reason, any other cannot judge)
- `deck_covers_check`: whether a tab may read what a book's place keeps (`peers.py --to {session} --covers-place {place}
  --folder {folder}`; exit 0 may, anything else may not)

- `deck_roles_check`: the outward names a reader of a book's place may be shown (`peers.py --roles --folder {folder}`; each line of what it
  prints is a name, a tab and the folder the name stands for), with which the tiers are written in a book that has a boundary
  (`doors/book_parties.py`); exit 0 answers, anything else leaves the tiers as they are

A key left out takes the guard's own `peers.py` under the platform's tools when that file is there. With no such file and no
key, a machine whose messages the guard judges (`agent_message_check`) refuses what the command guards
(`deck_check_missing`), as the tickets do; any other machine has no judgement. Used by `doors/write_check.py` and
`doors/book_access.py`.
"""
from __future__ import annotations

from pathlib import Path

from backend._common import config as _config
from backend._common.errors import raise_error

PEERS_SCRIPT = Path("~/agent-platform/tools/guard-dispatcher/agent-hooks/claude-code/peers.py")
WRITE_KEY = "deck_write_check"
COVERS_KEY = "deck_covers_check"
ROLES_KEY = "deck_roles_check"


def write_command() -> list[str] | None:
    """The words that judge a text for a place, None for no judgement."""
    return _command(WRITE_KEY, ["--to-place", "{place}", "--text", "{text_file}"])


def covers_command() -> list[str] | None:
    """The words that ask whether a tab may read a place, None for no judgement."""
    return _command(COVERS_KEY, ["--to", "{session}", "--covers-place", "{place}", "--folder", "{folder}"])


def roles_command() -> list[str] | None:
    """The words that ask the outward names a reader of a place may be shown, None for no judgement."""
    return _command(ROLES_KEY, ["--roles", "--folder", "{folder}"])


def _command(key: str, arguments: list[str]) -> list[str] | None:
    configured = _config.get_config().get(key)
    if isinstance(configured, list) and configured and all(isinstance(word, str) for word in configured):
        return list(configured)
    if PEERS_SCRIPT.expanduser().is_file():
        return ["python3", str(PEERS_SCRIPT), *arguments]
    if _config.AGENT_MESSAGE_CHECK:
        raise_error(503, "deck_check_missing",
                    f"番人が連絡を判定する機械で、 Deck の検査コマンド `{key}` が設定にありません。 設定に書くまで Deck は使えません")
    return None
