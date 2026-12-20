"""The numbers of the hands that `tabs ide` also needs: how long each query waits for the window's answer, and the bounds
of `find`. Standard library only: `tabs ide` runs on a bare python3, so the commands in `backend/cli/ide_commands/` read
these values here and never from the hands, whose argument models need pydantic. Read by the hands in
`backend/ide/hands/` and by those commands, so that each number has one row."""
from __future__ import annotations

#: How long a query waits for the window's answer unless `WAIT_SEC_BY_KIND` names its kind.
DEFAULT_WAIT_SEC = 10.0
#: The kind of a hand → how long its query waits, for the kinds that wait other than `DEFAULT_WAIT_SEC`. `pick` waits for
#: the operator, who may take a while to read: longer than the other queries, and shorter than what `tabs ide` and the
#: tool that runs it wait.
WAIT_SEC_BY_KIND: dict[str, float] = {"pick": 100.0}

#: The most files one answer of `find` holds, and how many it holds when the tab does not say.
FIND_MAX_LIMIT = 200
FIND_MAX_DEFAULT = 100


def wait_sec_of(kind: str) -> float:
    """How long the query of the hand of `kind` waits for the window's answer."""
    return WAIT_SEC_BY_KIND.get(kind, DEFAULT_WAIT_SEC)
