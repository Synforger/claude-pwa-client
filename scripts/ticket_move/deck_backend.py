"""The doors of the backend this move uses, and nothing else: the tickets' list and lines, a tab's seat in Deck, the rows of a
book, a row made from an outside key, and a ticket closed. Every call is made as one tab (`tab`), the one that runs the move.
Used by `ticket_mover.py` and `tickets_to_deck.py`.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

#: A call of the backend: (method, path, form, JSON body) -> (HTTP status, JSON answer); status 0 when nothing answered
Call = Callable[[str, str, Mapping[str, str] | None, Mapping[str, Any] | None], tuple[int, Any]]
READ_TIMEOUT_SEC = 60.0
#: A write is judged by the guard first, and may wake a tab, so it waits as long as the commands of `tabs` do
WRITE_TIMEOUT_SEC = 300.0
TICKET_SOURCE = "ticket"
UNKNOWN_TAB = "deck_unknown_tab"
STANDING_PROJECT_PREFIX = "project:daily:"
STANDING_TASK_PREFIX = "task:waiting:"


class BackendRefused(Exception):
    """A door answered with an error (or nothing). `code` is the backend's own code (`deck_refused`, `deck_not_sent`, ...)."""

    def __init__(self, what: str, status: int, body: Any) -> None:
        detail = body.get("detail") if isinstance(body, dict) else None
        self.code = detail.get("code") if isinstance(detail, dict) and detail.get("code") else f"http_{status}"
        message = detail.get("message") if isinstance(detail, dict) else detail
        hits = (detail.get("params") or {}).get("hits") if isinstance(detail, dict) else None
        self.reason = f"{what}: [{self.code}] {message or body}" + (f" {hits}" if hits else "")
        super().__init__(self.reason)


@dataclass(frozen=True, slots=True)
class Seat:
    """Where a tab's rows go: the id Deck keeps for its tier and its default book."""

    tier_id: str
    book: str


def http_call(base_url: str) -> Call:
    """The call of the backend at `base_url`: a form is sent as a form, a body as JSON."""

    def call(method: str, path: str, form: Mapping[str, str] | None, body: Mapping[str, Any] | None) -> tuple[int, Any]:
        data = urllib.parse.urlencode(form).encode() if form is not None else json.dumps(body).encode() if body is not None else None
        headers = {"Content-Type": "application/json"} if body is not None else {}
        request = urllib.request.Request(base_url + path, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=READ_TIMEOUT_SEC if method == "GET" else WRITE_TIMEOUT_SEC) as answer:
                return answer.status, json.loads(answer.read().decode() or "null")
        except urllib.error.HTTPError as error:
            raw = error.read().decode(errors="replace")
            try:
                return error.code, json.loads(raw)
            except ValueError:
                return error.code, {"detail": raw[:300]}
        except (urllib.error.URLError, OSError) as error:
            return 0, {"detail": {"code": "deck_not_sent", "message": f"backend に繋がりません ({base_url}): {error}"}}

    return call


class DeckBackend:
    """The backend as the move sees it, asked as the tab `tab`."""

    def __init__(self, call: Call, tab: str) -> None:
        self._call, self._tab = call, tab

    def open_tickets(self) -> list[dict[str, Any]]:
        """Every ticket that is not closed, newest last (the list of the operator's screen: id, title, state, holder, opener, due)."""
        body = self._ask("GET", "/tickets", what="票の一覧")
        listed = [row for row in body.get("tickets", []) if row.get("status") != "closed"]
        return sorted(listed, key=lambda row: (row.get("opened_at") or "", row["id"]))

    def ticket_lines(self, ticket: str, reader: str) -> list[dict[str, Any]]:
        """The lines of `ticket` as the tab `reader` may read them."""
        path = f"/tickets/{urllib.parse.quote(ticket, safe='')}?{urllib.parse.urlencode({'reader': reader})}"
        return list(self._ask("GET", path, what=f"票 {ticket} の読み").get("entries", []))

    def seat_of(self, tab: str) -> Seat | None:
        """The seat of `tab`, or None when the backend knows no such tab. Asking as that tab also makes its tier's standing rows
        in its default book, as its own first `tabs deck` call would."""
        try:
            body = self._ask("GET", f"/deck/mine?{urllib.parse.urlencode({'tab': tab})}", what=f"タブ {tab} の席")
        except BackendRefused as refused:
            if refused.code == UNKNOWN_TAB:
                return None
            raise
        return Seat(str(body["tier"]), str(body["books"][0]))

    def readable_books(self) -> list[str]:
        """The names of the books this tab may read."""
        return [book["name"] for book in self._ask("GET", f"/deck/books?{urllib.parse.urlencode({'tab': self._tab})}",
                                                   what="帳面の一覧")["books"]]

    def rows(self, book: str) -> list[dict[str, Any]]:
        """Every row of `book`, closed ones too."""
        query = urllib.parse.urlencode({"tab": self._tab, "book": book, "state": "all"})
        return list(self._ask("GET", f"/deck/items?{query}", what=f"帳面 {book} の行")["items"])

    def add_row(self, book: str, ticket: str, fields: Mapping[str, Any]) -> int:
        """Make the row of `ticket` in `book` (the row with its source key is mended when it is there). → its number."""
        body = {"tab": self._tab, "book": book, "source": f"{TICKET_SOURCE}:{ticket}", "fields": dict(fields)}
        return int(self._ask("POST", "/deck/items", body=body, what=f"票 {ticket} の行")["item"]["id"])

    def close_ticket(self, ticket: str, words: str) -> None:
        """Close `ticket` with `words` as its last word."""
        self._ask("POST", f"/tickets/{urllib.parse.quote(ticket, safe='')}/close", form={"from": self._tab, "text": words},
                  what=f"票 {ticket} を閉じる")

    def _ask(self, method: str, path: str, *, what: str, form: Mapping[str, str] | None = None,
             body: Mapping[str, Any] | None = None) -> dict[str, Any]:
        status, answer = self._call(method, path, form, body)
        if status != 200 or not isinstance(answer, dict) or not answer.get("ok", True):
            raise BackendRefused(what, status, answer)
        return answer
