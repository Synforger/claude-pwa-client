"""The setting `deck_merge_from` runs a move once for each setting: a `dry` run keeps its result and writes nothing, a changed setting runs again, the same one never, a second apply of the same book is refused, a machine
that does not answer is asked again after a wait and then the move runs; the map of old numbers to new ones is read through `GET /deck/merge-map` (this machine only); and the door the other machine reads a
book through gives a book kept outside every boundary, to a configured machine only. Uses only temporary files."""
from __future__ import annotations

import asyncio
import json

import pytest
from fastapi import FastAPI
from starlette.testclient import TestClient

from backend.deck.doors.open_books import database_of
from backend.deck.doors import merge_on_start
from backend.deck.merge import merge_state
from backend.deck.merge.merge_state import MergeState
from backend.deck.store.book_declarations import read_declarations
from backend.peers.peer_call import PeerReply
from backend.routes import deck_export, deck_merge_map
from backend.tests.deck.deck_env import deck_env  # noqa: F401
from backend.tests.deck.merge.merge_books import AGENT_IDS, MACHINE, build_source, exported

PEER_ADDRESS = "203.0.113.9"
PEER_URL = "http://company.test:8766"
SETTING = {"machine": MACHINE, "book": "personal", "into": "personal", "agent_ids": AGENT_IDS}
EXPORT_PATH = "/agent-messages/deck/export/personal"


@pytest.fixture
def env(deck_env, tmp_path, monkeypatch):  # noqa: F811
    """The books of the platform's test set-up, the other machine `company` known, its answer to the door of the export written by the test (`env.answer`, what was asked in `env.asked`), and the state of the moves in a temporary file."""
    deck_env.guard.configure(machine_name="home", agent_message_peers={MACHINE: {"url": PEER_URL, "address": PEER_ADDRESS}}, deck_merge_from={**SETTING, "run": "dry"})
    source, deck_env.rows = build_source(tmp_path / "other.sqlite")
    deck_env.asked = []
    deck_env.answer = PeerReply(200, {"ok": True, **exported(source)}, connected=True)

    async def call_peer(name, peer, path, payload=None, timeout=0):
        deck_env.asked.append(path)
        return deck_env.answer

    monkeypatch.setattr(merge_on_start, "call_peer", call_peer)
    monkeypatch.setattr(merge_state, "default_path", lambda: tmp_path / "deck_merge.json")
    deck_env.state = MergeState()
    app = FastAPI()
    app.include_router(deck_export.router)
    app.include_router(deck_merge_map.router)
    with TestClient(app) as local, TestClient(app, client=(PEER_ADDRESS, 50000)) as peer, TestClient(app, client=("198.51.100.7", 50000)) as stranger:
        deck_env.local, deck_env.peer, deck_env.stranger = local, peer, stranger
        yield deck_env
    source.close()


def _look(env, setting: dict, now: float = 0.0, tried: dict | None = None) -> dict:
    env.guard.configure(deck_merge_from=setting)
    tried = {} if tried is None else tried
    asyncio.run(merge_on_start.look(env.state, tried, now))
    return tried


def _titles(env) -> list[str]:
    personal = next(book for book in read_declarations().books if book.name == "personal")
    with database_of(personal).reading() as connection:
        return [row[0] for row in connection.execute("SELECT title FROM items ORDER BY id")]


def test_a_dry_run_is_kept_with_its_result_and_writes_nothing_and_the_same_setting_does_not_run_twice(env):
    tried = _look(env, {**SETTING, "run": "dry"})
    run = next(iter(env.state.read()["runs"].values()))
    assert run["ok"] and run["result"]["run"] == "dry" and run["result"]["rows_moved"] == 19 and run["result"]["duplicates"] == [] and _titles(env) == []
    assert env.asked == [EXPORT_PATH]
    _look(env, {**SETTING, "run": "dry"}, now=10_000.0, tried=tried)
    assert env.asked == [EXPORT_PATH] and env.state.read()["applied"] == []


def test_a_changed_setting_runs_the_apply_once_and_the_map_is_read_from_the_door_of_this_machine(env):
    _look(env, {**SETTING, "run": "dry"})
    tried = _look(env, {**SETTING, "run": "apply"}, now=1.0)
    assert len(_titles(env)) == 19 and len(env.asked) == 2
    _look(env, {**SETTING, "run": "apply"}, now=10_000.0, tried=tried)
    assert len(_titles(env)) == 19 and len(env.asked) == 2
    answer = env.local.get("/deck/merge-map").json()
    (move,) = answer["moves"]
    assert (move["machine"], move["book"], move["into"]) == (MACHINE, "personal", "personal")
    assert move["map"] == {str(old): old for old in range(1, 20)} and len(answer["runs"]) == 2 and answer["pending"] == {}
    assert env.stranger.get("/deck/merge-map").status_code == 403


def test_a_second_apply_of_the_same_book_is_refused_and_writes_nothing(env):
    _look(env, {**SETTING, "run": "apply"})
    _look(env, {**SETTING, "run": "apply", "again": 1}, now=1.0)
    refused = [run for run in env.state.read()["runs"].values() if not run["ok"]]
    assert len(env.state.read()["runs"]) == 2 and [run["error"] for run in refused] == ["merge_already_applied"] and len(_titles(env)) == 19


def test_a_machine_that_does_not_answer_is_asked_again_after_the_wait_and_then_the_move_runs(env):
    good = env.answer
    env.answer = PeerReply(None, connected=False)
    tried = _look(env, {**SETTING, "run": "apply"}, now=0.0)
    (key,) = env.state.read()["pending"]
    assert env.state.read()["pending"][key]["why"] == "peer_not_reached" and env.state.read()["runs"] == {} and _titles(env) == []
    env.answer = good
    _look(env, {**SETTING, "run": "apply"}, now=merge_on_start.RETRY_SEC / 2, tried=tried)
    assert len(env.asked) == 1 and _titles(env) == []
    _look(env, {**SETTING, "run": "apply"}, now=merge_on_start.RETRY_SEC + 1, tried=tried)
    assert len(_titles(env)) == 19 and env.state.read()["pending"] == {}
    env.answer = PeerReply(404, {}, connected=True)
    _look(env, {**SETTING, "run": "apply", "again": 2}, now=10 * merge_on_start.RETRY_SEC)
    assert next(iter(env.state.read()["pending"].values()))["why"] == "peer_answered_404"


def test_a_tab_reads_the_moved_rows_with_the_new_numbers_through_its_own_doors(env):
    """`tabs deck show`, `record` and `mine` of a tab whose tier the moved rows now name: the rows come back under the new numbers with the tree and the lines whole."""
    _look(env, {**SETTING, "agent_ids": {"agent_b": "agent_a"}, "run": "apply"})
    (move,) = env.state.read()["applied"]
    new = {int(old): number for old, number in move["row_map"].items()}
    blocked, blocking, project = env.rows.task_blocked, env.rows.task_blocking, env.rows.project_deck
    shown = env.client.get(f"/deck/items/personal/{new[blocked]}", params={"tab": "ses_deck"}).json()
    assert shown["ok"] and shown["item"]["id"] == new[blocked] and shown["item"]["parent_id"] == new[project] and shown["item"]["title"] == "Doors for the tabs"
    assert [(link["item_id"], link["other_id"]) for link in shown["links"] if link["other_id"]] == [(new[blocked], new[blocking])]
    record = env.client.get(f"/deck/items/personal/{new[blocked]}/record", params={"tab": "ses_deck"}).json()
    assert record["ok"] and record["events"][0]["kind"] == "noted" and record["events"][0]["payload"]["moved_from"] == {"machine": MACHINE, "book": "personal", "id": blocked}
    held = {row["id"]: row for row in env.client.get("/deck/mine", params={"tab": "ses_deck"}).json()["items"]}
    assert new[blocking] in held and held[new[blocking]]["parent_id"] == new[project]


def test_the_door_gives_a_book_outside_every_boundary_to_a_configured_machine_only(env):
    given = env.peer.get(EXPORT_PATH)
    assert given.status_code == 200 and given.json()["ok"] and set(given.json()["tables"]) >= {"items", "events", "links"}
    assert env.stranger.get(EXPORT_PATH).status_code == 403
    assert env.peer.get("/agent-messages/deck/export/company").status_code == 403
    assert env.peer.get("/agent-messages/deck/export/nothing").status_code == 404


def test_a_setting_written_into_the_file_by_hand_is_run_at_the_next_look_without_a_restart(env):
    """The backend reads its settings into memory once; the look reads its own key from the file, so a key written by hand runs without a restart."""
    _look(env, {**SETTING, "run": "dry"})
    from backend._common import config  # noqa: PLC0415
    held = config.get_config().get("deck_merge_from")
    path = config.CONFIG_PATH
    written = json.loads(path.read_text(encoding="utf-8"))
    written["deck_merge_from"] = {**SETTING, "run": "apply"}
    path.write_text(json.dumps(written), encoding="utf-8")
    assert config.get_config().get("deck_merge_from") == held  # the settings in memory did not move
    asyncio.run(merge_on_start.look(env.state, {}, 0.0))
    assert sorted(run["result"]["run"] for run in env.state.read()["runs"].values()) == ["apply", "dry"]
