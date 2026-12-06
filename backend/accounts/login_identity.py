"""Which accounts of the settings are logged in to one login (= one Claude account of one organization).

Each account keeps its login in the `oauthAccount` of its own `.claude.json`: the one in the account's
`env.CLAUDE_CONFIG_DIR` folder, or `~/.claude.json` for an account without one (the same rule as the account's `projects`
folder in `_common/config.py`). Two accounts whose `oauthAccount` is the same are one login to the usage limits: a limit
of one is the limit of the other, and a fallback from one to the other gains nothing.

Reading and the judgement over what was read are in this one file because both are a few lines each and are always used
together (`routes/capacity.py` and `routes/accounts.py`). What is compared is a mark of 12 hex digits, a hash of the account
uuid and the organization uuid: no uuid, mail address or name of the login is returned, logged or kept.
"""
from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

MARK_LENGTH = 12
#: a config file already read → (modified time, size, its mark): the file is read again only when it changed
_marks_by_file: dict[Path, tuple[int, int, str | None]] = {}


def read_login_marks(accounts: dict[str, Any]) -> dict[str, str | None]:
    """Each account of the settings → the mark of its login, or None when its login cannot be read (no file, not JSON, no
    `oauthAccount` with both uuids). An account with no mark is compared with none."""
    return {name: _mark_of_file(_config_file_of(cfg)) for name, cfg in accounts.items()}


def same_login_groups(marks: dict[str, str | None]) -> list[list[str]]:
    """The accounts that share a mark, as one list of account ids per login, in the order of the settings. A login held by
    one account makes no group."""
    members: dict[str, list[str]] = {}
    for name, mark in marks.items():
        if mark is not None:
            members.setdefault(mark, []).append(name)
    return [group for group in members.values() if len(group) > 1]


def same_login_partners(marks: dict[str, str | None]) -> dict[str, list[str]]:
    """Each account → the other accounts that are logged in to the same login (empty when none)."""
    partners: dict[str, list[str]] = {name: [] for name in marks}
    for group in same_login_groups(marks):
        for name in group:
            partners[name] = [other for other in group if other != name]
    return partners


def _config_file_of(account_config: dict[str, Any] | None) -> Path:
    env = (account_config or {}).get("env") or {}
    folder = env.get("CLAUDE_CONFIG_DIR")
    return Path(folder).expanduser() / ".claude.json" if folder else Path.home() / ".claude.json"


def _mark_of_file(path: Path) -> str | None:
    try:
        status = path.stat()
    except OSError:
        _marks_by_file.pop(path, None)
        return None
    cached = _marks_by_file.get(path)
    if cached is not None and cached[:2] == (status.st_mtime_ns, status.st_size):
        return cached[2]
    mark = _read_mark(path)
    _marks_by_file[path] = (status.st_mtime_ns, status.st_size, mark)
    return mark


def _read_mark(path: Path) -> str | None:
    try:
        login = json.loads(path.read_text(encoding="utf-8")).get("oauthAccount")
    except (OSError, ValueError, AttributeError):
        logger.debug("login_identity: the login in %s could not be read", path)
        return None
    if not isinstance(login, dict):
        return None
    account_uuid, organization_uuid = login.get("accountUuid"), login.get("organizationUuid")
    if not (isinstance(account_uuid, str) and account_uuid and isinstance(organization_uuid, str) and organization_uuid):
        return None
    return hashlib.sha256(f"{account_uuid}|{organization_uuid}".encode()).hexdigest()[:MARK_LENGTH]
