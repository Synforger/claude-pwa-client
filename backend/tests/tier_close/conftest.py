"""Fakes for closing a tier: Deck's door (a module that records its calls), the guard's script (a real bash script that
records its arguments and answers one line of JSON as the real one does), the stop of a claude, and the notice's delivery.
The tabs are records in the isolated state; nothing starts a terminal.
"""
from __future__ import annotations

import json
import stat
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from starlette.testclient import TestClient

import backend._common.config as config_mod
from backend._common.state import SessionDef
from backend.routes import tier_close as tier_close_routes
from backend.terminal import tab_closing
from backend.tier_close import closed_store, deck_door, guard_door, summary_notice, tier_root

TIER = "tiers/AP/tiers/Deck"
SCRIPT = """#!/bin/bash
echo "$@" >> "$GUARD_LOG"
mode="${GUARD_MODE:-ok}"
refusal='{"from":"agents/a/tiers/AP/tiers/Deck","to":null,"refused":"uncommitted work in the folder","lines_naming_old_path":0}'
if [[ "$*" == *--restore* ]]; then
  [[ "$*" == *--evidence* ]] || { echo '{"from":"x","to":null,"refused":"evidence is needed","lines_naming_old_path":0}'; exit 3; }
  [ "$mode" = refuse_restore ] && { echo '{"from":"x","to":null,"refused":"the origin is taken","lines_naming_old_path":0}'; exit 3; }
  echo '{"from":"agents/a/tiers/AP/_archive/Deck","to":"agents/a/tiers/AP/tiers/Deck","refused":null,"lines_naming_old_path":0}'; exit 0
fi
[ "$mode" = refuse ] && { echo "$refusal"; exit 3; }
if [ "$mode" = fail_real ] && [[ "$*" != *--dry-run* ]]; then
  echo '{"from":"agents/a/tiers/AP/tiers/Deck","to":null,"refused":"the destination exists","lines_naming_old_path":0}'; exit 3
fi
running=0
[[ "$*" == *--dry-run* ]] && running="${GUARD_RUNNING:-0}"
echo "{\\"from\\":\\"agents/a/tiers/AP/tiers/Deck\\",\\"to\\":\\"agents/a/tiers/AP/_archive/Deck\\",\\"refused\\":null,\\"lines_naming_old_path\\":${GUARD_LINES:-0},\\"stops_first\\":$running}"
"""


class World(SimpleNamespace):
    """What a test reads back: the order of the calls (`calls`), the guard's arguments, the tabs stopped, the notices delivered."""


@pytest.fixture
def world(monkeypatch, tmp_path, isolated_state) -> World:
    path = tmp_path / "config.json"
    agents = {"agent_a": {"cwd": str(tmp_path / "agents" / "a"), "display_name": "A"}}
    path.write_text(json.dumps({"uploads_tmp": str(tmp_path / "uploads"), "agents": agents}))
    monkeypatch.setattr(config_mod, "CONFIG_PATH", path)
    config_mod.get_config.cache_clear()
    monkeypatch.setattr(tier_root, "PLATFORM_ROOT", tmp_path)
    monkeypatch.setattr(closed_store, "CLOSED_TIERS_PATH", tmp_path / "closed_tiers.json")
    calls: list[str] = []
    script = tmp_path / "tier-archive.sh"
    script.write_text(SCRIPT)
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    log = tmp_path / "guard.log"
    monkeypatch.setenv("GUARD_LOG", str(log))
    monkeypatch.setattr(guard_door, "script_path", lambda: script)
    deck = SimpleNamespace(fail_close=None, fail_reopen=None, hidden=3, permanent=1, elsewhere=["work#12"])

    def close_tier_book(tier_id, *, dry_run=False):
        calls.append(f"deck.close{'.dry' if dry_run else ''}")
        if deck.fail_close:
            raise RuntimeError(deck.fail_close)
        return {"hidden": deck.hidden, "permanent": deck.permanent, "assigned_elsewhere": deck.elsewhere}

    def reopen_tier_book(tier_id, *, dry_run=False):
        calls.append("deck.reopen")
        if deck.fail_reopen:
            raise RuntimeError(deck.fail_reopen)
        return {"restored": deck.hidden}

    module = SimpleNamespace(close_tier_book=close_tier_book, reopen_tier_book=reopen_tier_book)
    monkeypatch.setattr(deck_door, "_module", lambda: module)
    stopped: list[str] = []

    async def fake_stop(tab_id):
        calls.append(f"stop.{tab_id}")
        stopped.append(tab_id)
        return True

    monkeypatch.setattr(tab_closing, "stop_tab", fake_stop)
    delivered: list[tuple[str, str]] = []

    async def fake_deliver(tab_id, text, *, sender=None):
        delivered.append((tab_id, text))
        return {"ok": True}

    monkeypatch.setattr(summary_notice, "deliver_or_keep", fake_deliver)
    def ask_outward_names(folder, session):
        calls.append("roles")
        return {"まとめの階層": str(tmp_path / "agents" / "a" / "tiers" / "Company")}

    monkeypatch.setattr(summary_notice, "ask_outward_names", ask_outward_names)
    sessions = isolated_state.sessions_meta
    sessions["ses_t"] = SessionDef(id="ses_t", agent_id="agent_a", title="Deck", created_at=1, tier_tab=TIER, tier=TIER)
    sessions["ses_c"] = SessionDef(id="ses_c", agent_id="agent_a", title="child", created_at=2, child=True,
                                   parent_id="ses_t", tier=TIER)
    sessions["ses_f"] = SessionDef(id="ses_f", agent_id="agent_a", title="fork", created_at=3, parent_id="ses_c")
    sessions["ses_b"] = SessionDef(id="ses_b", agent_id="agent_a", title="Sub", created_at=4, tier_tab=f"{TIER}/tiers/Sub",
                                   tier=f"{TIER}/tiers/Sub")
    sessions["ses_x"] = SessionDef(id="ses_x", agent_id="agent_a", title="Deck2", created_at=5, tier_tab="tiers/AP/tiers/Deck2",
                                   tier="tiers/AP/tiers/Deck2")
    sessions["ses_n"] = SessionDef(id="ses_n", agent_id="agent_a", title="normal", created_at=6, tier_tab="normal", tier="normal")
    sessions["ses_s"] = SessionDef(id="ses_s", agent_id="agent_a", title="summary", created_at=7, tier_tab="tiers/Company",
                                   tier="tiers/Company")
    (tmp_path / "agents" / "a" / TIER).mkdir(parents=True)
    app = FastAPI()
    app.include_router(tier_close_routes.router)
    return World(client=TestClient(app), calls=calls, stopped=stopped, delivered=delivered, deck=deck, log=log,
                 sessions=sessions, agents_folder=tmp_path / "agents" / "a")


def guard_words(world: World) -> list[str]:
    """The lines the guard's script was called with, in order."""
    return world.log.read_text().splitlines() if world.log.exists() else []


def put_folder(world: World, state: str) -> None:
    """Make the folder of the tier `TIER` as it is in `state` (`present`, `archived` or `missing`) on the disk: the tier's folder, the
    same tier in the `_archive/` beside it, or neither."""
    folder = world.agents_folder / TIER
    archived = folder.parent / "_archive" / folder.name
    if state != "present":
        folder.rmdir()
    if state == "archived":
        archived.mkdir(parents=True)
