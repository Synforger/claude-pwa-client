"""Read which repositories this machine runs commands in: the platform's shared list, `<root>/manifest/repos.toml`.

The list a person keeps on one machine (`config/platform/repos.toml`) is not read, so a repository that belongs to one
person or to a company boundary is never in it. Called by `routes/remote_run.py`.
"""
from __future__ import annotations

import logging
import tomllib
from pathlib import Path

from backend._common import paths

logger = logging.getLogger(__name__)

LIST_PATH = Path("manifest") / "repos.toml"


def known_repos() -> dict[str, Path]:
    """The name of each listed repository → where its clone is. Empty without a platform root or with a list that cannot be
    read. A row whose path leaves the platform root is left out."""
    root = paths.PLATFORM_ROOT
    if root is None:
        return {}
    try:
        rows = tomllib.loads((root / LIST_PATH).read_text(encoding="utf-8")).get("repo", [])
    except (OSError, tomllib.TOMLDecodeError) as error:
        logger.warning("remote run: the list of repositories cannot be read: %s", error)
        return {}
    clones: dict[str, Path] = {}
    for row in rows if isinstance(rows, list) else []:
        name, path = (row.get("name"), row.get("path")) if isinstance(row, dict) else (None, None)
        if not (isinstance(name, str) and isinstance(path, str) and path):
            continue
        clone = (root / path).resolve()
        if clone.is_relative_to(root.resolve()):
            clones[name] = clone
    return clones
