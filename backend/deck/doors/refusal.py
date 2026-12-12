"""What a refused write answers: the codes of `Refused` as one HTTP error. A row or a book that is not there is a 404; a
write that only a human may make (or only another tab) is a 403; a move or a change the state does not allow is a 409; the rest,
a fault in what was written, is a 400. The codes are in `params.codes` for the screen and the command to say. Used by
`routes/deck.py` and `routes/deck_operator.py`.
"""
from __future__ import annotations

from typing import NoReturn

from backend._common.errors import raise_error
from backend.deck.refused import Refused

_NOT_FOUND = {"not_found": "deck_not_found", "unknown_book": "deck_unknown_book"}
_FORBIDDEN_PREFIXES = ("operator_only", "human_answer_required", "human_only", "not_the_closer")
_CONFLICT_PREFIXES = ("move_not_allowed", "already_in_state", "permanent_cannot_close", "not_exactly_the_children",
                      "dependency_loop", "dependency_open", "wait_loop", "no_recommendation", "not_the_operators")


def status_of(codes: list[str]) -> int:
    """The HTTP status of a refusal with these codes (the heaviest one decides)."""
    heads = [code.partition(":")[0] for code in codes]
    if any(head in _NOT_FOUND for head in heads):
        return 404
    if any(head.startswith(_FORBIDDEN_PREFIXES) for head in heads):
        return 403
    if any(head.startswith(_CONFLICT_PREFIXES) for head in heads):
        return 409
    return 400


def raise_refused(error: Refused) -> NoReturn:
    """Answer the refusal `error` as an HTTP error."""
    codes = list(error.codes)
    if len(codes) == 1 and codes[0] in _NOT_FOUND:
        raise_error(404, _NOT_FOUND[codes[0]], "その行はありません" if codes[0] == "not_found" else "その帳面はありません", codes=codes)
    raise_error(status_of(codes), "deck_refused", f"Deck が書きを断りました: {', '.join(codes)}", codes=codes)
    raise AssertionError("raise_error always raises")
