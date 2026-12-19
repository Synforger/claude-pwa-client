"""A path written without its start in a tab's reply (= `tiers/AP/plans/x.md`, `./x.md`) → the file it names.

The agent writes such a path from where it works: its tier's folder, the agent's root or the root of the repository it is
in. So the folder the path starts from is looked for upward from the tab's tier folder, up to the home folder, and the
first folder that holds the path is the one meant (= the nearest wins, as it does for a program reading a relative
path). A path that is nowhere there is not one: the screen then leaves the words as they were written.
"""
from pathlib import Path

from fastapi import APIRouter, Depends, Query

from backend._common.config import HOME
from backend._internal.path_rules import is_denied
from backend.routes.sessions import require_session
from backend.terminal.tab_memo import tier_folder

router = APIRouter()

# A path longer than this is not a path an agent wrote in a sentence
_MAX_PATH_CHARS = 1024


def resolve_written_path(written: str, start: Path) -> Path | None:
    """The file `written` names when read from `start` or from a folder above it (up to the home folder), or None.

    Only a path inside the home folder that `/file` would show is returned, so what is answered here never opens more than
    a path written in full does."""
    if not written or len(written) > _MAX_PATH_CHARS or written.startswith(("/", "~")):
        return None
    for base in (start, *start.parents):
        try:
            found = (base / written).resolve()
            found.relative_to(HOME)
        except (OSError, ValueError, RuntimeError):
            found = None
        if found is not None and not is_denied(found) and found.exists():
            return found
        if base == HOME:
            break
    return None


@router.get("/file/resolve")
def resolve_file(path: str = Query(...), session_id: str = Depends(require_session)) -> dict:
    """The full path of a path written in a tab's reply. `path` is null when no folder above the tab's holds it."""
    found = resolve_written_path(path, tier_folder(session_id))
    return {"path": None if found is None else str(found)}
