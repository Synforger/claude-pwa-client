"""The set-up the tests of the tickets share: three tabs, a place for the tickets under the test's folder, and the guard's
commands replaced by `fake_guard.py`. A test file takes the fixtures with
`from backend.tests.tickets.samples import ticket_env  # noqa: F401`.
"""
from __future__ import annotations

import json
import sys
import urllib.error
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

import backend._common.config as config_mod
from backend._common import paths
from backend._common.state import SessionDef, sessions_meta
from backend.peers import peer_call
from backend.tests.async_run import run
from backend.tickets import ticket_checks, ticket_entry, ticket_file, ticket_id, ticket_index, ticket_places, ticket_relay, ticket_service
from backend.tickets.ticket_entry import Writer
from backend.tickets.ticket_index import CLOSED, OPEN, ORIGIN_SELF, WAITING, WAITING_OPERATOR, IndexRow

FAKE_GUARD = Path(__file__).with_name("fake_guard.py")
#: The words of each of the guard's commands, as the configuration lists them (= the flags the guard's note names)
COMMANDS = {
    "place": ["--place-for", "{session}", "--typed-in", "{typed_in}"],
    "places": ["--places"],
    "write": ["--to-place", "{place}", "--text", "{text_file}", "--typed-in", "{typed_in}"],
    "read": ["--to", "{session}", "--text", "{text_file}"],
}
TABS = {"ses_a": "client work", "ses_b": "notes", "ses_c": "slides"}


def write_config(monkeypatch, tmp_path: Path, **values) -> None:
    """Write the configuration file and point the backend at it."""
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"uploads_tmp": str(tmp_path / "uploads"), **values}))
    monkeypatch.setattr(config_mod, "CONFIG_PATH", path)
    config_mod.get_config.cache_clear()


class Guard:
    """The fake guard of one test: what it answers (`answer`), and what it was asked (`calls`)."""

    def __init__(self, monkeypatch, tmp_path: Path) -> None:
        self._monkeypatch, self._tmp = monkeypatch, tmp_path
        self.rules_file, self.log_file = tmp_path / "rules.json", tmp_path / "guard.log"
        self.base: dict = {}                       # what the configuration holds besides the guard's commands
        self.keys: dict = {}                       # the guard's commands `use` configured
        self.rules: dict = {"log": str(self.log_file)}
        self.rules_file.write_text(json.dumps(self.rules))

    def use(self, *modes: str, **answers: dict) -> None:
        """Configure the commands of `modes` (= keys of `COMMANDS`), answering as `answers[<mode>]` says."""
        self.answer(**answers)
        self.keys = {f"ticket_{mode}_check": [sys.executable, str(FAKE_GUARD), mode, str(self.rules_file), *COMMANDS[mode]]
                     for mode in modes}
        write_config(self._monkeypatch, self._tmp, **self.base, **self.keys)

    def leave_covers_key(self) -> None:
        """Configure `ticket_covers_check` as an older configuration still has it, a command that refuses every tab: the key is
        not read any more, so nothing is stopped by it."""
        self.base = {**self.base, "ticket_covers_check": [sys.executable, "-c", "import sys; sys.exit(1)"]}
        write_config(self._monkeypatch, self._tmp, **self.base, **self.keys)

    def answer(self, **answers: dict) -> None:
        self.rules.update(answers)
        self.rules_file.write_text(json.dumps(self.rules))

    def calls(self, mode: str | None = None) -> list[dict]:
        if not self.log_file.exists():
            return []
        rows = [json.loads(line) for line in self.log_file.read_text().splitlines()]
        return [row for row in rows if mode in (None, row["mode"])]


@pytest.fixture
def ticket_env(isolated_state, tmp_path, monkeypatch):
    """Tabs `ses_a`, `ses_b`, `ses_c`, the tickets' place under `tmp_path`, no guard configured. Each tab's conversation
    is `conv-<tab>` to the guard."""
    monkeypatch.setattr(paths, "TICKETS_DIR", tmp_path / "state" / "tickets")
    monkeypatch.setattr(ticket_checks, "session_of", lambda tab: f"conv-{tab}")
    ticket_places.forget_all()
    write_config(monkeypatch, tmp_path, machine_name="home")
    for tab, title in TABS.items():
        isolated_state.sessions_meta[tab] = SessionDef(id=tab, agent_id="agent_a", title=title, created_at=0, tier="tiers/AP")
    guard = Guard(monkeypatch, tmp_path)
    guard.base = {"machine_name": "home"}
    yield SimpleNamespace(root=tmp_path, guard=guard, tickets=tmp_path / "state" / "tickets")
    ticket_places.forget_all()


def refusal(status: int, code: str) -> HTTPException:
    """The error a door of the backend raises."""
    return HTTPException(status, detail={"code": code, "message": code})


def make_ticket(opener: str = "ses_a", title: str = "Title", text: str = "Request", *, holder: str | None = None,
                folder: Path | None = None, status: str = OPEN, due: str | None = None, origin: str = ORIGIN_SELF,
                at: str | None = None) -> str:
    """A ticket as the tickets that were kept before Deck took the requests over look: its first line, written by `opener` in
    `folder` (= the place outside every boundary by default), and its row (held by `holder`, the opener by default). The id is
    the next free one of this machine and day."""
    folder = folder or paths.TICKETS_DIR
    key = ticket_places.remember(folder)
    number = 1
    while ticket_index.get(candidate := ticket_id.machine_part(config_mod.MACHINE_NAME) + f"-{datetime.now():%y%m%d}-{number:02d}") \
            is not None:
        number += 1
    entry = ticket_entry.make_entry(ticket_entry.OPENED, writer(opener), text, at=at or ticket_service.now(), title=title,
                                    **({"due": due} if due else {}))
    folder.mkdir(parents=True, exist_ok=True)
    ticket_file.append(folder, candidate, entry)
    ticket_index.put(candidate, IndexRow(key, holder or opener, opener, status, None, origin, due))
    return candidate


def writer(tab: str) -> Writer:
    """The tab as a line names it (= its name and tier as the sample tabs have them)."""
    meta = sessions_meta[tab]
    return Writer(tab, meta.title, meta.tier or "")


def add_line(ticket: str, tab: str, text: str, *, waiting: bool = False, due: str | None = None, at: str | None = None) -> None:
    """What `add` wrote: a line of `tab`, and the row's state following it (= `waiting` sets it aside, a plain line opens it)."""
    row = ticket_index.get(ticket)
    folder = run(ticket_places.folder_for(row.place_key))
    entry = ticket_entry.make_entry(ticket_entry.ADDED, writer(tab), text, at=at or ticket_service.now(),
                                    **({"waiting": True} if waiting else {}), **({"due": due} if due else {}))
    moved = {} if row.status == WAITING_OPERATOR else {"status": WAITING if waiting else OPEN}
    ticket_service.write_entry(ticket, folder, entry, {**moved, **({"due": due} if due else {})})


def ask_line(ticket: str, tab: str, text: str, *, kind: str = "decide", recommend: str | None = None, due: str | None = None,
             at: str | None = None) -> None:
    """What `ask` wrote: the question of `tab`, and the row waiting for the operator."""
    row = ticket_index.get(ticket)
    folder = run(ticket_places.folder_for(row.place_key))
    extra = {"ask_kind": kind, **({"recommend": recommend} if recommend else {}), **({"due": due} if due else {})}
    entry = ticket_entry.make_entry(ticket_entry.ASKED, writer(tab), text, at=at or ticket_service.now(), **extra)
    ticket_service.write_entry(ticket, folder, entry, {"status": WAITING_OPERATOR, "wants": kind, **({"due": due} if due else {})})


def close_line(ticket: str, tab: str, text: str = "", *, at: str | None = None) -> None:
    """What `close` wrote: the closing line of `tab`, the row closed, and the tally the client adds."""
    row = ticket_index.get(ticket)
    folder = run(ticket_places.folder_for(row.place_key))
    entry = ticket_entry.make_entry(ticket_entry.CLOSED, writer(tab), text, at=at or ticket_service.now())
    ticket_service.write_entry(ticket, folder, entry, {"status": CLOSED, "wants": None})
    run(ticket_service.add_tally(ticket, folder))


PEER_ADDRESS = "203.0.113.9"
PEER_URL = "http://peer.test"


@pytest.fixture
def relay_env(ticket_env, monkeypatch):
    """Two machines, seen from one of them: `ticket_env`, and the other machine's backend replaced by `peer_says` (= what each
    path ending answers: `(status, body)`, or an exception that the call raises), with every call recorded in `carried` as
    `(url, payload)`. `configure(own, peer)` names this machine and the other (`accounts` limits the peer's tabs, `values` are
    more configuration)."""
    env = SimpleNamespace(**vars(ticket_env), carried=[], peer_says={})

    def configure(own: str = "home", peer: str = "company", *, accounts=None, **values) -> None:
        entry = {"url": PEER_URL, "address": PEER_ADDRESS, **({"accounts": accounts} if accounts is not None else {})}
        env.guard.base = {"machine_name": own, "agent_message_peers": {peer: entry}, **values}
        write_config(monkeypatch, env.root, **env.guard.base)

    def call_peer(url, payload, timeout):
        env.carried.append((url, payload))
        for ending, answer in env.peer_says.items():
            if url.split("?")[0].endswith(ending):
                if isinstance(answer, BaseException):
                    raise answer
                return answer
        return 200, {"ok": True}

    async def record_reply(name, peer, reply):
        return None

    env.configure = configure
    env.down = urllib.error.URLError("no route")
    monkeypatch.setattr(peer_call, "_call_peer", call_peer)
    monkeypatch.setattr(ticket_relay.peer_health, "record_reply", record_reply)
    monkeypatch.setattr(ticket_checks, "session_of", lambda tab: f"conv-{tab}")
    configure()
    yield env


def outside_ticket(*, title: str = "Title", holder: str | None = None) -> str:
    """A ticket opened by `ses_a` on this machine (outside every boundary), held by `holder` when given."""
    return make_ticket("ses_a", title, "Request", holder=holder)
