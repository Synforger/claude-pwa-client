"""The table of where this client's own requests come from. The caller logs the rows a request is outside of, and
refuses such a request only when the configuration has it do so.

Called by `request_origin.py`. This file only computes: the labels of a request and what `tailscale serve` reported
come in, and the names of the rows come out.

- A: the Host is one of the listener's own names, those of a listener that hands it only a path included. Such a
  listener is no origin: what else it serves may be another program's.
- B: a request that changes state has one of the listener's own origins, or none and no word of another site
- C: a WebSocket has one of the listener's own origins, or none
- D: a GET that changes state is held to B, and is no navigation

While this machine's names are unread, a Host of the tailnet is taken as one of its own with the origin of that same
Host, and such a request is `unread`, which is never refused. Anything else is held to the rows as usual.

A request with neither an Origin nor fetch metadata is a program or the app's native part; the table does not tell who
that is, and is no authentication.
"""
from __future__ import annotations

from typing import NamedTuple

from starlette.routing import compile_path

from backend.page_url.page_url import DEFAULT_PORTS, listeners_handing_to, listeners_of

NONE_LABEL = "(none)"
WEBSOCKET_METHOD = "WS"
READING_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
OWN_SITES = frozenset({NONE_LABEL, "same-origin", "none"})
NAVIGATE = "navigate"
# The GETs that change state. A page of a document keeps a bounded cache and is opened by navigating, so it is none.
STATE_CHANGING_GETS = frozenset({"/stream/unified", "/ide/windows/{window}/actions"})
LOOPBACK_NAMES = ("127.0.0.1", "localhost", "[::1]")
TAILNET_SUFFIX = ".ts.net"
# The router's own patterns: the table is asked before routing, and must take the paths the router takes.
_STATE_CHANGING_PATHS = tuple((template, compile_path(template)[0]) for template in sorted(STATE_CHANGING_GETS))
# The one row of a request that cannot be told apart, because this machine's names have not been read.
UNREAD = "unread"


class RequestFacts(NamedTuple):
    """What the table reads of a request; every field is a label. Held to the table, `template` is `table_template`'s."""

    method: str
    template: str
    host: str
    origin: str
    fetch_site: str
    fetch_mode: str


class KnownNames(NamedTuple):
    """One listener's own Host values and origins."""

    hosts: frozenset[str]
    origins: frozenset[str]
    is_read: bool


def known_names(port: int, serve_status: dict | None, extra_origins: tuple[str, ...] = ()) -> KnownNames:
    """The names of the listener on the local `port`.

    serve_status (dict | None): what `tailscale serve status --json` printed; None when it was never read
    extra_origins (tuple[str, ...]): origins the configuration allows besides
    """
    status = serve_status or {}
    loopback = [("http", name, port) for name in LOOPBACK_NAMES]
    handing = listeners_handing_to(status, port)
    hosts = {form for listener in loopback + handing for form in _host_forms(listener)}
    origins = {origin.lower().rstrip("/") for origin in extra_origins}
    for listener in loopback + listeners_of(status, port):
        origins.update(f"{listener[0]}://{form}" for form in _host_forms(listener))
    # No listener of the port reads the same from a serve that is down and from one that serves nothing.
    return KnownNames(frozenset(hosts), frozenset(origins), is_read=bool(handing))


def _host_forms(listener: tuple[str, str, int]) -> list[str]:
    """The Host values that reach `listener`."""
    scheme, name, port = listener
    forms = [f"{name}:{port}".lower()]
    if DEFAULT_PORTS[scheme] == port:
        forms.append(name.lower())   # a client leaves the default port out
    return forms


def table_template(route_path: str) -> str:
    """The template of the door the table names that the router gives `route_path` to; `(none)` for every other path."""
    for template, pattern in _STATE_CHANGING_PATHS:
        if pattern.match(route_path):
            return template
    return NONE_LABEL


def would_refuse(rows: tuple[str, ...]) -> bool:
    """Whether a request outside `rows` is refused where the table refuses."""
    return any(row != UNREAD for row in rows)


def rows_outside(facts: RequestFacts, known: KnownNames) -> tuple[str, ...]:
    """The rows `facts` is outside of, all of them; empty when it is inside the table."""
    rows = _rows(facts, known)
    if rows and not known.is_read and facts.host.partition(":")[0].endswith(TAILNET_SUFFIX):
        return _rows(facts, _taken_as_own(known, facts.host)) or (UNREAD,)
    return rows


def _taken_as_own(known: KnownNames, host: str) -> KnownNames:
    """`known` with `host` and the origins of that same Host."""
    origins = {f"{scheme}://{host}" for scheme in DEFAULT_PORTS}
    return known._replace(hosts=known.hosts | {host}, origins=known.origins | origins)


def _rows(facts: RequestFacts, known: KnownNames) -> tuple[str, ...]:
    rows = []
    if facts.host not in known.hosts:
        rows.append("A")
    has_origin = facts.origin != NONE_LABEL
    is_origin_other = has_origin and facts.origin not in known.origins
    is_site_other = not has_origin and facts.fetch_site not in OWN_SITES
    if facts.method == WEBSOCKET_METHOD:
        if is_origin_other:
            rows.append("C")
    elif facts.method not in READING_METHODS:
        if is_origin_other or is_site_other:
            rows.append("B")
    elif facts.method == "GET" and facts.template in STATE_CHANGING_GETS:
        if is_origin_other or facts.fetch_site not in OWN_SITES or facts.fetch_mode == NAVIGATE:
            rows.append("D")
    return tuple(rows)
