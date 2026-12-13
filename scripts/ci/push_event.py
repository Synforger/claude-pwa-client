"""The commit a push to the base branch started from, read from the push's event file.

Used by run_tests.py. GitHub puts the event of a run in the file `GITHUB_EVENT_PATH`; for a push it names the branch's
head before the push (`before`). The tests after a push are those of the paths changed since that commit. It is read
from the file and the clone, with no call to a service, so every shard of a run reads the same commit; a number of
jobs that each asked GitHub's API for "the last green run" got different answers (a rate limit, a run that ended
between two of the questions) and so picked different tests.
"""

from __future__ import annotations

import json
from pathlib import Path

NO_COMMIT = "0" * 40


def read_before(event_file: str | None) -> str | None:
    """The commit before the push, or None when the file is not there, cannot be read, or the push made the branch."""
    if not event_file or not Path(event_file).is_file():
        return None
    try:
        before = json.loads(Path(event_file).read_text(encoding="utf-8")).get("before")
    except (OSError, ValueError):
        return None
    return before if isinstance(before, str) and before and before != NO_COMMIT else None
