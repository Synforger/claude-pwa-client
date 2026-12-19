"""The messages `tabs` kept while the backend did not answer: one file each, `<message id>.json`, in `cli_spool/` of the
data folder (`backend._common.paths.DATA_DIR`, which the `tabs` command and the backend both resolve). A message is
`{message_id, kind, from, to, text, hands_work, created_at}` (epoch seconds), and a report also has
`parent_state_before` and `reported_state` (the memo's state line before the report and the one the report wrote).

The `tabs` command writes a file to a temporary name and renames it, so the backend never reads half of one. A file that
cannot be read is moved to `_broken/` and left there. Standard library and `paths` only, because `tabs` imports it.

Used by `spool_keep.py` (the `tabs` side) and `spool_patrol.py` (the backend's side).
"""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path

from backend._common.paths import DATA_DIR
from backend.cli_spool.spool_judgement import is_message

logger = logging.getLogger(__name__)

SPOOL_DIR = DATA_DIR / "cli_spool"
BROKEN_DIR = SPOOL_DIR / "_broken"
_SUFFIX = ".json"
_STAGING_SUFFIX = ".json.tmp"


def keep(message: dict) -> None:
    """Keep `message`: written to a temporary name, then renamed. Raises OSError when it cannot be written."""
    SPOOL_DIR.mkdir(parents=True, exist_ok=True)
    staged = SPOOL_DIR / f"{message['message_id']}{_STAGING_SUFFIX}"
    staged.write_text(json.dumps(message, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(staged, SPOOL_DIR / f"{message['message_id']}{_SUFFIX}")


def pending(*, quarantine: bool = True) -> list[dict]:
    """The kept messages, oldest first. A file that is not a message is moved to `_broken/` and logged, or only skipped
    when `quarantine` is False (= the `tabs` command only looks)."""
    found = []
    for path in sorted(SPOOL_DIR.glob(f"*{_SUFFIX}")) if SPOOL_DIR.is_dir() else ():
        try:
            message = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            message = None
        if not is_message(message) or path.name != f"{message['message_id']}{_SUFFIX}":
            if quarantine:
                _move_to_broken(path)
            continue
        found.append(message)
    return sorted(found, key=lambda message: (message["created_at"], message["message_id"]))


def find_same(sender: str, to: str, text: str) -> dict | None:
    """The kept message of the same sender to the same receiver with the same text, if there is one."""
    return next((message for message in pending(quarantine=False)
                 if (message["from"], message["to"], message["text"]) == (sender, to, text)), None)


def remove(message_id: str) -> None:
    """Delete a kept message (= it was delivered, refused for good, or ran out of time)."""
    (SPOOL_DIR / f"{message_id}{_SUFFIX}").unlink(missing_ok=True)


def _move_to_broken(path: Path) -> None:
    try:
        BROKEN_DIR.mkdir(parents=True, exist_ok=True)
        os.replace(path, BROKEN_DIR / path.name)
        logger.warning("kept message could not be read, moved to _broken: %s", path.name)
    except OSError:
        logger.exception("kept message could not be read or moved: %s", path)
