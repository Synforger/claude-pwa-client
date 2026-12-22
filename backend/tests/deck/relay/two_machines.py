"""Two machines in one process, for the tests of a book kept on the other machine: `company` declares `personal peer:home <place> -` (and its own `company` book), `home` keeps the
`personal` book in a file. The app is the same for both: a call from one to the other (`peers/peer_call.py`, replaced here) switches the configuration to the machine it goes to,
runs the call from the sender's address, and switches back, so each machine reads its own declarations and writes its own file. `machines` starts as the company
(`deck_env`'s clients are the company's tabs and screen); `machines.machines.use("home")` makes the same clients the home machine's.
"""
from __future__ import annotations

import urllib.error
from types import SimpleNamespace

import pytest
from starlette.testclient import TestClient

from backend.deck.doors import notice_sender, tab_opener, tier_folders, tier_holder
from backend.deck.relay import remote_conversation
from backend.peers import peer_call, peer_health
from backend.tests.deck.deck_env import AGENT, DECK_TIER, deck_env  # noqa: F401

URLS = {"company": "http://company.test:8766", "home": "http://home.test:8766"}
ADDRESSES = {"company": "203.0.113.9", "home": "203.0.113.10"}
OTHER = {"company": "home", "home": "company"}


class Machines:
    """Which machine this process is now, the calls between them (`calls`: `(sender, method, path)`), the machines that do not answer (`down`) and the ones whose version has no door (`old`)."""

    def __init__(self, env, monkeypatch) -> None:
        self.env = env
        self.monkeypatch = monkeypatch
        #: The folder of the agent on each machine, with the folder of the Deck tier in it (the folders the tabs of a machine hold).
        self.agent_folders = {name: env.root / f"agent-{name}" for name in URLS}
        for folder in self.agent_folders.values():
            (folder / DECK_TIER).mkdir(parents=True)
        self.now = "company"
        self.calls: list[tuple[str, str, str]] = []
        self.down: set[str] = set()
        self.old: set[str] = set()
        self.last_seen: dict[str, dict] = {}
        self.peer_options: dict[str, dict] = {"company": {}, "home": {}}
        declared = {"company": {"personal": f"personal peer:home {env.root / 'state'} -\n", "company": f"company {env.root / 'firm' / 'company.sqlite'} {env.root / 'firm'} company\n"},
                    "home": {"personal": f"personal {env.root / 'home' / 'personal.sqlite'} {env.root / 'home'} -\n"}}
        for name, books in declared.items():
            folder = env.root / f"books-{name}"
            folder.mkdir()
            for book, line in books.items():
                (folder / f"{book}.txt").write_text(line)
        self.use("company")

    def use(self, name: str) -> None:
        """Make this process `name`: its name, its declarations, the other machine it knows."""
        other = OTHER[name]
        self.now = name
        agents = {AGENT: {"cwd": str(self.agent_folders[name])}}
        self.monkeypatch.setattr(tier_folders, "tier_agents", lambda: agents)
        self.monkeypatch.setattr(tier_holder, "tier_agents", lambda: agents)
        self.env.guard.configure(machine_name=name, deck_books_dir=str(self.env.root / f"books-{name}"),
                                 agent_message_peers={other: {"url": URLS[other], "address": ADDRESSES[other], **self.peer_options[name]}})

    def trust_nothing_from(self, name: str) -> None:
        """`name` is not trusted with the operator's word by the other machine (`operator_said: false` in its entry)."""
        self.peer_options[OTHER[name]] = {"operator_said": False}
        self.use(self.now)

    def call(self, url: str, payload: dict | None, timeout: float) -> tuple[int, dict]:
        target = "home" if url.startswith(URLS["home"]) else "company"
        path = url.removeprefix(URLS[target])
        sender = self.now
        self.calls.append((sender, "POST" if payload is not None else "GET", path))
        if target in self.down:
            raise urllib.error.URLError("refused")
        if target in self.old and path.startswith("/agent-messages/deck/relay"):
            return 404, {"detail": "Not Found"}
        self.use(target)
        try:
            other = TestClient(self.env.client.app, client=(ADDRESSES[sender], 50000))
            answer = other.post(path, json=payload) if payload is not None else other.get(path)
        finally:
            self.use(sender)
        return answer.status_code, answer.json() if answer.content else {}

    def calls_to(self, path: str) -> list[tuple[str, str, str]]:
        return [call for call in self.calls if call[2].startswith(path)]


@pytest.fixture
def machines(deck_env, monkeypatch):
    """The company's tabs and screen (`deck_env.client`, `.screen`) with the `personal` book at `home`; the operator's last words a tab's write rests on are `go ahead`."""
    made = Machines(deck_env, monkeypatch)
    monkeypatch.setattr(peer_call, "_call_peer", made.call)
    monkeypatch.setattr(peer_health, "tailnet_peers", SimpleNamespace(peer_status=lambda address: made.last_seen.get(address, {"online": None, "last_seen": None})))
    woken: list[str] = []

    async def wake(tab_id: str) -> bool:
        woken.append(tab_id)
        return False

    monkeypatch.setattr(tab_opener, "wake_tab", wake)
    monkeypatch.setattr(tab_opener, "tab_needs_wake", lambda tab_id: True)
    made.woken = woken
    monkeypatch.setattr(remote_conversation, "deliver_or_keep", notice_sender.deliver_or_keep)
    monkeypatch.setattr("backend.deck.relay.said_words.operator_words_of", lambda tab_id: "go ahead")
    monkeypatch.setattr("backend.deck.relay.said_words.operator_quote_is_said", lambda tab_id, quote: quote.strip() == "put it in")
    deck_env.machines = made
    return deck_env
