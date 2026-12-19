"""`tabs wait-load "<what to do when the load is back>"`: a tab that decided to run a heavy thing once the machine is back
under its load line asks to be woken then, and ends its turn.

    tabs wait-load "<sentence>"
                                adds one row of kind `wait` to the record of stopped calls (C, `load-blocked.jsonl`);
                                the load watch wakes the tab with the sentence once the machine is under the line
                                (`backend/machine_load/load_watch.py`). Does nothing, and says so, when the line is
                                already `under` (run it now) or the tab already asked for the same sentence

`tabs.py` reads the command word and hands the rest here. The command does not go through the backend: it reads the load
watch's state file (B) and the record C itself, so it works while the backend is stopped, and the row is read by the
watch once the backend is back (`docs/reference/load-watch.md`). The row is added with the lock the agents' hook takes
(`fcntl.flock(LOCK_EX)` on the file opened to append), and the check for the same sentence is made under that lock, so two
asks of one tab do not both add a row. The tab is `PWA_SID`; a failure goes to stderr as `tabs: <reason>` and the
command ends with 1.
"""
from __future__ import annotations

import fcntl
import json
import os
import sys
import time
from collections.abc import Mapping, Sequence
from datetime import datetime
from pathlib import Path

from backend.machine_load.blocked_rows import WAIT_KIND
from backend.machine_load.blocked_store import blocked_path
from backend.machine_load.line_config import read_line_config
from backend.machine_load.line_judge import UNDER
from backend.machine_load.line_state import read_line_state

USAGE = 'tabs wait-load "<what to do when the load is back under the line>"'
#: How much of the sentence is kept
SENTENCE_CHARS = 300

NO_ROOT = "AGENT_PLATFORM_ROOT is not set, so nothing reads the record and nobody could wake this tab"
NO_TAB = "PWA_SID is not set: this is not a tab of the client, so it could not be woken"
IS_UNDER = "今は線の下です。流してください"
ALREADY_ASKED = "既に頼んであります"
ASKED = "線の下に戻ったら起こします"


def run(argv: Sequence[str], env: Mapping[str, str] | None = None, *, now: float | None = None) -> int:
    """Run `tabs wait-load` with `argv` (= the words after `wait-load`), in the environment `env` (the process's own when
    not given) → the exit code."""
    env = os.environ if env is None else env
    sentence = argv[0].strip() if len(argv) == 1 else ""
    if not sentence:
        return _fail(f"usage: {USAGE}")
    sentence = sentence[:SENTENCE_CHARS]
    if not env.get("AGENT_PLATFORM_ROOT"):
        return _fail(NO_ROOT)
    tab = env.get("PWA_SID")
    if not tab:
        return _fail(NO_TAB)
    now = time.time() if now is None else now
    root = Path(env["AGENT_PLATFORM_ROOT"]).expanduser()
    config, _ = read_line_config(root)
    if read_line_state(config, now=now, root=root) == UNDER:
        print(IS_UNDER)
        return 0
    path = blocked_path(root)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a+", encoding="utf-8") as handle:
            fcntl.flock(handle, fcntl.LOCK_EX)
            handle.seek(0)
            if _is_asked(handle.read().splitlines(), tab, sentence):
                print(ALREADY_ASKED)
                return 0
            row = {"at": datetime.fromtimestamp(now).astimezone().isoformat(timespec="seconds"), "session_id": None,
                   "tab": tab, "cwd": os.getcwd(), "command": sentence, "kind": WAIT_KIND}
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    except OSError as error:
        return _fail(f"the record of stopped calls could not be written: {error}")
    print(ASKED)
    return 0


def _is_asked(lines: list[str], tab: str, sentence: str) -> bool:
    """Whether a row of kind `wait` of `tab` with `sentence` is in the record already."""
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if (isinstance(row, dict) and row.get("kind") == WAIT_KIND and row.get("tab") == tab
                and row.get("command") == sentence):
            return True
    return False


def _fail(reason: str) -> int:
    print(f"tabs: {reason}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))
