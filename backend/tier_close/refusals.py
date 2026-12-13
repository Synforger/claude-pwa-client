"""The refusals of the doors that close and reopen a tier (`POST /tiers/close`, `/tiers/reopen`), with their codes, so that each is
worded once. Called by `close_sequence`, `reopen_sequence` and the route.
"""
from __future__ import annotations

from typing import NoReturn

from backend._common.errors import raise_error
from backend._common.state import sessions_meta

EVIDENCES = ("operator-door", "operator-said")


def require_evidence(evidence: str) -> None:
    """400 `tier_close_bad_evidence` unless `evidence` is one the guard takes (`operator-door` from the screen, `operator-said` from
    a command the operator ordered)."""
    if evidence not in EVIDENCES:
        raise_error(400, "tier_close_bad_evidence", f"evidence は {' か '.join(EVIDENCES)} です")


def refuse_a_child(caller: str | None) -> None:
    """403 `tier_close_child_refused` when the request comes from a child tab: a child does not close a tier; the parent asks the operator."""
    meta = sessions_meta.get(caller or "")
    if meta is not None and meta.child:
        raise_error(403, "tier_close_child_refused", "子のタブは段を閉じられません。 親のタブから操作者に頼んでください")


def unavailable(missing: list[str]) -> NoReturn:
    """409 `tier_close_unavailable`: the doors named in `missing` (`deck`, `guard`) are not on this machine."""
    raise_error(409, "tier_close_unavailable", f"段を閉じる口が、 この機械にまだありません: {', '.join(missing)}",
                missing=",".join(missing))


def refused(source: str, reason: str) -> NoReturn:
    """409 `tier_close_refused`: `source` (`deck` or `guard`) refused, with its own `reason`; nothing was changed."""
    raise_error(409, "tier_close_refused", f"{source} が断りました: {reason}", source=source, reason=reason)


def caller_inside() -> NoReturn:
    """409 `tier_close_caller_inside`: the tab that asks is one of the tabs the close would stop; it would end its own command."""
    raise_error(409, "tier_close_caller_inside", "閉じる段の中のタブからは閉じられません。 段の外のタブから頼んでください")


def busy() -> NoReturn:
    """409 `tier_close_busy`: another closing or reopening is under way."""
    raise_error(409, "tier_close_busy", "ほかの段を閉じる・開く操作の途中です。 終わってからもう一度")
