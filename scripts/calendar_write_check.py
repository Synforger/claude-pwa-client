"""Measure two things before Deck writes to a company Google calendar. A throwaway developer tool, run by hand.

  1. Does the company's admin settings stop the consent for the writing scope (`calendar.events`)?
  2. How long does a meeting room, invited to an event of one's own, take to answer, and with what?

One file with four verbs. It is a measuring tool, not a part of the backend, so its roles (the way in, the verdicts, the
reads and writes) stay together and it uses nothing but the standard library and `backend.google_calendar`.

  check    --key KEY
  url      --key KEY
  exchange --key KEY --out NEW_KEY LANDED_URL
  probe    --key NEW_KEY --room EMAIL --start ISO8601 [--minutes 30] [--wait 120]

`check` asks Google's consent page once, with no login, and says on one line whether the page opens
(`consent_page: opens`) or Google refuses it (`consent_page: refused <word>`). It reads `client_id` of the key file and
nothing else. The verdict is `classify_consent_page`, and it goes by two things:

  * the visible text of a refused page, `Error 400: redirect_uri_mismatch` or `Error 401: invalid_client`: the word after
    the colon is the word that is printed; with no such text, an HTTP status of 400 or more is `refused http_<status>`;
  * a page that opens (the sign-in page) has no `Error NNN:` text and answers 2xx.

Google answers a refused page with HTTP 200 and the same title as the sign-in page ("Sign in - Google Accounts"), so
the `Error NNN:` line is what tells them apart. This was checked on 2026-12-21 against a page fetched from Google with a
made-up client id (`Error 401: invalid_client`), and the company key's own client gave `opens` the same day.

`url` writes `pending.json` (the PKCE verifier, the redirect address and the state) with only the owner able to read it
and prints the consent address. The operator opens it, consents, and copies the address the browser stops at (it is a
loopback address on this machine's port that nothing listens on, so the page does not open). `exchange` takes that
address, swaps its `code` for a refresh token at Google's token door and writes the new key file. Google can also refuse
on its own page (`admin_policy_enforced`, `access_denied`) without leading the browser back; then the word the operator
reads on that page is the answer to the first question.

`probe` puts one event into the primary calendar with the room as its only guest (`sendUpdates=none`), reads it again
every five seconds, prints each change of the room's answer with the seconds since the insert, and deletes the event at
the end, also when it fails on the way.

A token, a code, a secret and a refresh token are never printed. A failure ends as `failed: <short word>` on stderr with
exit code 1.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import http.client
import json
import os
import re
import secrets
import socket
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path

# Run as `python scripts/calendar_write_check.py`, the first place Python looks is `scripts/`, not the repository's root.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.google_calendar import google_transport  # noqa: E402
from backend.google_calendar.access_tokens import AccessTokens  # noqa: E402
from backend.google_calendar.calendar_failure import CalendarFailure  # noqa: E402

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
SCOPES = (
    "https://www.googleapis.com/auth/calendar.readonly",
    "https://www.googleapis.com/auth/calendar.events",
)
PENDING_FILE = Path.home() / "agent-platform/state/claude-pwa-client/calendar-write-check/pending.json"
EVENT_TITLE = "calendar write check"
PRIMARY_EVENTS = "/calendars/primary/events"
POLL_INTERVAL_SEC = 5
#: Google answers a deleted event with 404, or 410 when it is gone for good.
GONE_STATUSES = (404, 410)

_ERROR_LINE = re.compile(r"Error\s+\d{3}\s*:\s*([a-z][a-z_]{2,60})")
_SAFE_WORD = re.compile(r"[A-Za-z][A-Za-z_]{0,40}")
_SCOPE_WORD = re.compile(r"[A-Za-z0-9:/._-]{1,200}")


def say(line: str) -> None:
    print(line, flush=True)


# --- consent -------------------------------------------------------------------------------------------------------


def classify_consent_page(status: int, body: str) -> str:
    """`opens`, or `refused <word>` with the word Google named (`http_<status>` when it named none)."""
    named = _ERROR_LINE.search(body)
    if named:
        return f"refused {named.group(1)}"
    if status >= 400:
        return f"refused http_{status}"
    return "opens"


def new_challenge() -> tuple[str, str]:
    """A PKCE verifier and its S256 challenge."""
    verifier = secrets.token_urlsafe(64)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return verifier, base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def consent_url(client_id: str, redirect_uri: str, state: str, challenge: str) -> str:
    query = urllib.parse.urlencode({
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": " ".join(SCOPES),
        "access_type": "offline",
        "prompt": "consent",
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    })
    return f"{AUTH_URL}?{query}"


def free_loopback_uri() -> str:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return f"http://127.0.0.1:{probe.getsockname()[1]}"


def read_key_fields(path: Path, names: tuple[str, ...]) -> dict[str, str]:
    """Only the named fields of a key file; the others are never read out of the JSON."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except OSError:
        raise CalendarFailure("key_unreadable") from None
    except ValueError:
        raise CalendarFailure("key_invalid") from None
    fields = {name: raw.get(name) for name in names} if isinstance(raw, dict) else {}
    if not fields or not all(isinstance(value, str) and value for value in fields.values()):
        raise CalendarFailure("key_invalid")
    return fields


def check_consent_page(key_file: Path) -> str:
    """Ask the consent page once, without a login, and give the verdict line."""
    client_id = read_key_fields(key_file, ("client_id",))["client_id"]
    _, challenge = new_challenge()
    url = consent_url(client_id, free_loopback_uri(), secrets.token_urlsafe(8), challenge)
    try:
        body = google_transport.send(urllib.request.Request(url), google_transport.TIMEOUT_SEC)
        verdict = classify_consent_page(200, body.decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as error:
        verdict = classify_consent_page(error.code, error.read().decode("utf-8", errors="replace"))
    except TimeoutError:
        raise CalendarFailure("consent_timeout") from None
    except (OSError, http.client.HTTPException):
        raise CalendarFailure("consent_network") from None
    return f"consent_page: {verdict}"


def write_secret_file(path: Path, content: str, *, replace: bool) -> None:
    """Write `content` to `path` with only the owner able to read it. Without `replace` an existing file is refused."""
    flags = os.O_WRONLY | os.O_CREAT | (os.O_TRUNC if replace else os.O_EXCL)
    try:
        descriptor = os.open(path, flags, 0o600)
    except FileExistsError:
        raise CalendarFailure("out_exists") from None
    except OSError:
        raise CalendarFailure("file_unwritable") from None
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        os.fchmod(handle.fileno(), 0o600)
        handle.write(content)


def start_consent(key_file: Path) -> str:
    """Keep what `exchange` needs in `PENDING_FILE` and give the consent address."""
    client_id = read_key_fields(key_file, ("client_id",))["client_id"]
    verifier, challenge = new_challenge()
    pending = {"code_verifier": verifier, "redirect_uri": free_loopback_uri(), "state": secrets.token_urlsafe(24)}
    try:
        PENDING_FILE.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    except OSError:
        raise CalendarFailure("file_unwritable") from None
    write_secret_file(PENDING_FILE, json.dumps(pending), replace=True)
    return consent_url(client_id, pending["redirect_uri"], pending["state"], challenge)


def read_pending() -> dict[str, str]:
    try:
        pending = json.loads(PENDING_FILE.read_text(encoding="utf-8"))
    except OSError:
        raise CalendarFailure("pending_missing") from None
    except ValueError:
        raise CalendarFailure("pending_invalid") from None
    names = ("code_verifier", "redirect_uri", "state")
    if not isinstance(pending, dict) or not all(isinstance(pending.get(name), str) for name in names):
        raise CalendarFailure("pending_invalid")
    return {name: pending[name] for name in names}


def finish_consent(key_file: Path, out_file: Path, landed_url: str) -> list[str]:
    """Swap the code in `landed_url` for a refresh token and write the new key to `out_file`. Gives the lines to print.

    `pending.json` is gone afterwards, whether this succeeded or not; an `out_file` that is there is refused before it is touched.
    """
    if out_file.exists():
        raise CalendarFailure("out_exists")
    pending = read_pending()
    try:
        landed = urllib.parse.parse_qs(urllib.parse.urlsplit(landed_url).query)
        state = landed.get("state", [""])[0]
        if not hmac.compare_digest(state.encode(), pending["state"].encode()):
            raise CalendarFailure("state_mismatch")
        if "error" in landed:
            word = _SAFE_WORD.fullmatch(landed["error"][0])
            return [f"consent: refused {word.group(0) if word else 'unknown'}"]
        code = landed.get("code", [""])[0]
        if not code:
            raise CalendarFailure("no_code")
        key = read_key_fields(key_file, ("client_id", "client_secret"))
        answer = google_transport.post_form(google_transport.TOKEN_URL, {
            **key,
            "grant_type": "authorization_code",
            "code": code,
            "code_verifier": pending["code_verifier"],
            "redirect_uri": pending["redirect_uri"],
        })
        refresh_token = answer.get("refresh_token")
        if not isinstance(refresh_token, str) or not refresh_token:
            raise CalendarFailure("no_refresh_token")
        write_secret_file(out_file, json.dumps({**key, "refresh_token": refresh_token}), replace=False)
        scope = answer.get("scope")
        words = [word for word in (scope.split() if isinstance(scope, str) else []) if _SCOPE_WORD.fullmatch(word)]
        return [f"granted_scope: {' '.join(words) if words else 'unknown'}", f"wrote: {out_file}"]
    finally:
        PENDING_FILE.unlink(missing_ok=True)


# --- probe ---------------------------------------------------------------------------------------------------------


def parse_start(start: str) -> datetime:
    try:
        moment = datetime.fromisoformat(start)
    except ValueError:
        raise CalendarFailure("start_invalid") from None
    if moment.tzinfo is None:
        raise CalendarFailure("start_needs_offset")
    return moment


def call_events(method: str, path: str, query: dict[str, str], token: str, body: dict | None = None) -> dict:
    """One request of the calendar API as the owner of `token`; the JSON object it answers (empty for none)."""
    url = f"{google_transport.API_URL}{path}?{urllib.parse.urlencode(query)}"
    headers = {"Authorization": f"Bearer {token}"}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        raw = google_transport.send(request, google_transport.TIMEOUT_SEC)
    except urllib.error.HTTPError as error:
        raise CalendarFailure(f"api_http_{error.code}", error.code) from None
    except TimeoutError:
        raise CalendarFailure("api_timeout") from None
    except (OSError, http.client.HTTPException):
        raise CalendarFailure("api_network") from None
    try:
        answer = json.loads(raw) if raw else {}
    except ValueError:
        raise CalendarFailure("api_bad_answer") from None
    if not isinstance(answer, dict):
        raise CalendarFailure("api_bad_answer")
    return answer


def room_status(event: dict, room: str) -> str:
    """The room's answer on `event` (`needsAction`, `accepted`, `declined`, `tentative`), `absent` when it is not a guest."""
    for guest in event.get("attendees") or []:
        if isinstance(guest, dict) and str(guest.get("email", "")).lower() == room.lower():
            word = _SAFE_WORD.fullmatch(str(guest.get("responseStatus", "")))
            return word.group(0) if word else "other"
    return "absent"


def remove_event(event_id: str, token: str) -> bool:
    """Delete the event and read it again: `True` when it is gone (404, 410) or cancelled."""
    path = f"{PRIMARY_EVENTS}/{urllib.parse.quote(event_id, safe='')}"
    try:
        call_events("DELETE", path, {"sendUpdates": "none"}, token)
    except CalendarFailure as failure:
        say(f"delete: failed {failure.reason}")
    try:
        return call_events("GET", path, {}, token).get("status") == "cancelled"
    except CalendarFailure as failure:
        return failure.status in GONE_STATUSES


def probe_room(
    key_file: Path, room: str, start: str, minutes: int, wait_sec: int,
    *, clock: Callable[[], float] = time.monotonic, sleep: Callable[[float], None] = time.sleep,
) -> bool:
    """Insert the event, watch the room's answer, delete the event. `True` when the event is gone at the end."""
    if minutes <= 0 or wait_sec < 0:
        raise CalendarFailure("range_invalid")
    begins = parse_start(start)
    token = AccessTokens().load(key_file)
    body = {
        "summary": EVENT_TITLE,
        "start": {"dateTime": begins.isoformat()},
        "end": {"dateTime": (begins + timedelta(minutes=minutes)).isoformat()},
        "attendees": [{"email": room, "resource": True}],
    }
    event_id = ""
    deleted = "n/a"
    try:
        try:
            created = call_events("POST", PRIMARY_EVENTS, {"sendUpdates": "none"}, token, body)
        except CalendarFailure as failure:
            deleted = "no" if failure.status is None else "n/a"
            raise
        found = created.get("id")
        if not isinstance(found, str) or not found:
            deleted = "no"
            raise CalendarFailure("insert_bad_answer")
        event_id = found
        started = clock()
        say(f"insert: ok id={event_id} title={EVENT_TITLE!r} room={room}")
        last = room_status(created, room)
        say(f"t=0s {last}")
        while last == "needsAction" and clock() - started < wait_sec:
            sleep(POLL_INTERVAL_SEC)
            current = room_status(call_events("GET", f"{PRIMARY_EVENTS}/{urllib.parse.quote(event_id, safe='')}", {}, token), room)
            if current != last:
                say(f"t={clock() - started:.0f}s {current}")
                last = current
        say(f"final: {last} after {clock() - started:.0f}s")
    finally:
        if event_id:
            deleted = "yes" if remove_event(event_id, token) else "no"
        say(f"deleted: {deleted}")
    return deleted == "yes"


# --- the way in ----------------------------------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Measure what writing to a company Google calendar takes.")
    verbs = parser.add_subparsers(dest="verb", required=True)
    for name in ("check", "url", "exchange", "probe"):
        verb = verbs.add_parser(name)
        verb.add_argument("--key", type=Path, required=True, help="a key file (client_id, client_secret, refresh_token)")
        if name == "exchange":
            verb.add_argument("--out", type=Path, required=True, help="the new key file; refused when it is there")
            verb.add_argument("landed_url", help="the address the browser stopped at after the consent")
        if name == "probe":
            verb.add_argument("--room", required=True, help="the room's address")
            verb.add_argument("--start", required=True, help="ISO 8601 with an offset")
            verb.add_argument("--minutes", type=int, default=30)
            verb.add_argument("--wait", type=int, default=120, help="seconds to watch the room's answer")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    key = args.key.expanduser()
    try:
        if args.verb == "check":
            say(check_consent_page(key))
        elif args.verb == "url":
            say(start_consent(key))
        elif args.verb == "exchange":
            for line in finish_consent(key, args.out.expanduser(), args.landed_url):
                say(line)
        else:
            return 0 if probe_room(key, args.room, args.start, args.minutes, args.wait) else 1
    except CalendarFailure as failure:
        print(f"failed: {failure.reason}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
