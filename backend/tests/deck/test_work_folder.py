"""The folder a row writes in (`work_path`): `tabs deck work` makes it under the work of the tier that holds the row or inside its project's (only a tab of
that tier may, and it may give the folder another short name), `log` adds entries to its `log.md`, a closing adds its own, the record gives the entries back for the sheet, and a path that leaves the agent's folder or the
boundary of the book is neither written nor read."""
from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

import pytest

from backend.deck.doors import tier_folders
from backend.deck.doors.work_place import WorkPlace
from backend.deck.refused import Refused
from backend.deck.doors.open_books import database_of
from backend.deck.item import Item
from backend.deck.service.item_insert import insert_with_record
from backend.deck.store.book_declarations import read_declarations
from backend.deck.vocabulary import Level
from backend.tests.deck.builders import ACTUALS, ESTIMATES, HUMAN
from backend.tests.deck.deck_env import AGENT, DECK_TIER, DECK_TIER_ID, deck_env  # noqa: F401

WRITER = {"tab": "ses_deck"}


@pytest.fixture
def agent_folder(deck_env, monkeypatch) -> Path:
    """The folder of the agent `agent_a` on this machine, with the folder of the Deck tier in it."""
    folder = deck_env.root / "agents" / AGENT
    (folder / DECK_TIER).mkdir(parents=True)
    monkeypatch.setattr(tier_folders, "tier_agents", lambda: {AGENT: {"cwd": str(folder)}})
    return folder


def _goal(env) -> int:
    made = env.screen.post("/deck/operator/items", json={"book": "personal", "fields": {
        "level": "goal", "title": "Goal", "deadline": "2099-12-31", "deadline_with": "the operator", "due": "2099-12-28", "done_condition": "shipped"}})
    return made.json()["item"]["id"]


def _project(env, title: str = "Ship the log") -> int:
    made = env.client.post("/deck/items", json={**WRITER, "operator_said": True, "fields": {
        "level": "project", "for_whom": "the team", "origin": "https://example.test/talk", "parent_id": _goal(env), "title": title, "owner": "me", "deliverable": "a repo", "done_condition": "merged",
        "purpose": "to ship", "start_planned": "2099-12-01", "due": "2099-12-25"}})
    return made.json()["item"]["id"]


def _task(env, parent: int, title: str = "Build the log") -> int:
    made = env.client.post("/deck/items", json={**WRITER, "fields": {
        "level": "task", "parent_id": parent, "title": title, "assignee": "me", "done_condition": "it works", "start_planned": "2099-12-01",
        "due": "2099-12-20", **ESTIMATES, **ACTUALS}})
    return made.json()["item"]["id"]


def _old_task(env, parent: int | None, title: str) -> int:
    """A task made before a task needed a project above it (under a goal or under nothing), put into the book as it was then."""
    database = database_of(read_declarations().find("personal"))
    row = Item(level=Level.TASK, parent_id=parent, title=title, assignee=DECK_TIER_ID, done_condition="it works", start_planned="2099-12-01",
               due="2099-12-20", **ESTIMATES, **ACTUALS)
    with database.transaction() as connection:
        return insert_with_record(connection, database.stamp(), HUMAN, row).id or 0


def _subtask(env, parent: int) -> int:
    made = env.client.post("/deck/items", json={**WRITER, "fields": {
        "level": "subtask", "parent_id": parent, "title": "Part", "assignee": "me", "done_condition": "part done", "start_planned": "2099-12-01",
        "due": "2099-12-20"}})
    return made.json()["item"]["id"]


def _work(env, item: int, **body):
    return env.client.post(f"/deck/items/personal/{item}/work", json={**WRITER, **body})


def _work_by(env, tab: str, item: int, **body):
    return env.client.post(f"/deck/items/personal/{item}/work", json={"tab": tab, **body})


def _log(env, item: int, **body):
    return env.client.post(f"/deck/items/personal/{item}/log", json={**WRITER, **body})


def _codes(response) -> list[str]:
    return response.json()["detail"]["params"]["codes"]


def _path_of(env, item: int) -> str | None:
    return env.client.get(f"/deck/items/personal/{item}", params=WRITER).json()["item"]["work_path"]


def _record(env, item: int) -> dict:
    return env.client.get(f"/deck/items/personal/{item}/record", params=WRITER).json()


def test_a_task_gets_its_folder_in_the_work_of_the_tier_that_holds_it(deck_env, agent_folder) -> None:
    task = _task(deck_env, _project(deck_env))
    made = _work(deck_env, task)
    assert made.status_code == 200
    path = f"{DECK_TIER}/work/{task}-build-the-log/"
    assert (made.json()["made"], made.json()["work_path"], made.json()["item"]["work_path"]) == (True, path, path)
    assert (agent_folder / path / "log.md").read_text() == ""
    shown = deck_env.client.get(f"/deck/items/personal/{task}", params=WRITER).json()["item"]
    assert shown["work_path"] == path
    changed = [event for event in _record(deck_env, task)["events"] if event["kind"] == "fields_changed"]
    assert changed[-1]["payload"] == {"work_path": {"from": None, "to": path}}


def test_a_row_that_has_a_folder_is_answered_with_it_and_nothing_is_made(deck_env, agent_folder) -> None:
    task = _task(deck_env, _project(deck_env))
    first = _work(deck_env, task, name="chosen")
    (agent_folder / first.json()["work_path"] / "log.md").write_text("kept\n")
    again = _work(deck_env, task)
    assert (again.json()["made"], again.json()["work_path"], again.json()["moved_from"]) == (False, first.json()["work_path"], None)
    assert (agent_folder / first.json()["work_path"] / "log.md").read_text() == "kept\n"
    assert len(list((agent_folder / DECK_TIER / "work").iterdir())) == 1


def test_a_task_of_a_project_with_a_folder_is_made_inside_it(deck_env, agent_folder) -> None:
    project = _project(deck_env)
    made_project = _work(deck_env, project)
    assert made_project.json()["work_path"] == f"{DECK_TIER}/work/{project}-ship-the-log/"
    task = _task(deck_env, project)
    assert _work(deck_env, task).json()["work_path"] == f"{DECK_TIER}/work/{project}-ship-the-log/{task}-build-the-log/"


def test_an_old_task_under_a_goal_or_with_no_parent_is_made_in_the_work_of_its_tier_and_not_inside_a_folder(deck_env, agent_folder) -> None:
    goal = _goal(deck_env)
    under_goal = _old_task(deck_env, goal, "Under the goal")
    parentless = _old_task(deck_env, None, "No parent")
    assert _work(deck_env, under_goal).json()["work_path"] == f"{DECK_TIER}/work/{under_goal}-under-the-goal/"
    assert _work(deck_env, parentless).json()["work_path"] == f"{DECK_TIER}/work/{parentless}-no-parent/"
    assert sorted(path.name for path in (agent_folder / DECK_TIER / "work").iterdir()) == sorted([f"{under_goal}-under-the-goal", f"{parentless}-no-parent"])
    assert _log(deck_env, parentless, what="written with no project above").status_code == 200
    assert [entry["what"] for entry in _record(deck_env, parentless)["work_log"]] == ["written with no project above"]


def test_a_tab_of_a_tier_that_does_not_hold_the_row_makes_no_folder_for_it(deck_env, agent_folder) -> None:
    task = _task(deck_env, _project(deck_env))
    refused = _work_by(deck_env, "ses_client", task, name="typo")
    assert refused.status_code == 403 and _codes(refused) == ["not_your_row"] and "その行を持つ段" in refused.json()["detail"]["message"]
    assert not (agent_folder / DECK_TIER / "work").exists()
    held = _work(deck_env, task).json()["work_path"]
    again = _work_by(deck_env, "ses_client", task)
    assert again.status_code == 403 and _codes(again) == ["not_your_row"]
    assert [path.name for path in (agent_folder / DECK_TIER / "work").iterdir()] == [Path(held).name]
    assert _path_of(deck_env, task) == held


def test_a_tab_of_another_tier_cannot_make_a_folder_by_a_log_entry_or_move_one(deck_env, agent_folder) -> None:
    task = _task(deck_env, _project(deck_env))
    made = deck_env.client.post(f"/deck/items/personal/{task}/log", json={"tab": "ses_client", "what": "wrong row"})
    assert made.status_code == 403 and _codes(made) == ["not_your_row"]
    assert not (agent_folder / DECK_TIER / "work").exists()
    held = _work(deck_env, task).json()["work_path"]
    moved = _work_by(deck_env, "ses_client", task, name="mine")
    assert moved.status_code == 403 and _codes(moved) == ["not_your_row"]
    assert (agent_folder / held / "log.md").is_file()
    assert _path_of(deck_env, task) == held


def test_the_tier_that_holds_a_row_gives_its_folder_another_name_and_the_log_goes_with_it(deck_env, agent_folder) -> None:
    task = _task(deck_env, _project(deck_env))
    first = _work(deck_env, task, name="typo").json()["work_path"]
    _log(deck_env, task, what="written before the rename")
    renamed = _work(deck_env, task, name="right-name")
    path = f"{DECK_TIER}/work/{task}-right-name/"
    assert renamed.status_code == 200
    assert (renamed.json()["made"], renamed.json()["work_path"], renamed.json()["moved_from"], renamed.json()["item"]["work_path"]) == (False, path, first, path)
    assert not (agent_folder / first).exists()
    assert "written before the rename" in (agent_folder / path / "log.md").read_text()
    assert [entry["what"] for entry in _record(deck_env, task)["work_log"]] == ["written before the rename"]
    changed = [event for event in _record(deck_env, task)["events"] if event["kind"] == "fields_changed" and "work_path" in event["payload"]]
    assert [event["payload"]["work_path"] for event in changed] == [{"from": None, "to": first}, {"from": first, "to": path}]
    assert _log(deck_env, task, what="written after").status_code == 200
    assert "written after" in (agent_folder / path / "log.md").read_text()


def test_the_same_name_moves_nothing_and_a_name_that_is_not_of_the_form_is_refused(deck_env, agent_folder) -> None:
    task = _task(deck_env, _project(deck_env))
    first = _work(deck_env, task, name="same").json()["work_path"]
    again = _work(deck_env, task, name="same")
    assert (again.json()["moved_from"], again.json()["work_path"]) == (None, first)
    assert len([event for event in _record(deck_env, task)["events"] if event["kind"] == "fields_changed" and "work_path" in event["payload"]]) == 1
    assert _codes(_work(deck_env, task, name="Bad Name")) == ["work_name_invalid"]
    assert (agent_folder / first / "log.md").is_file()


def test_a_name_whose_folder_is_there_already_is_refused_and_nothing_moves(deck_env, agent_folder) -> None:
    task = _task(deck_env, _project(deck_env))
    first = _work(deck_env, task, name="old").json()["work_path"]
    taken = agent_folder / DECK_TIER / "work" / f"{task}-taken"
    taken.mkdir()
    (taken / "log.md").write_text("somebody's\n")
    refused = _work(deck_env, task, name="taken")
    assert refused.status_code == 409 and _codes(refused) == ["work_target_exists"]
    assert (agent_folder / first / "log.md").is_file() and (taken / "log.md").read_text() == "somebody's\n"
    assert _path_of(deck_env, task) == first


def test_a_project_s_folder_is_moved_with_the_folders_of_the_tasks_inside_it(deck_env, agent_folder) -> None:
    project = _project(deck_env)
    held = _work(deck_env, project, name="old-name").json()["work_path"]
    task = _task(deck_env, project)
    inside = _work(deck_env, task, name="inner").json()["work_path"]
    assert inside == f"{held}{task}-inner/"
    _log(deck_env, task, what="inside the project")
    renamed = _work(deck_env, project, name="new-name")
    new_project = f"{DECK_TIER}/work/{project}-new-name/"
    assert renamed.json()["work_path"] == new_project
    assert _path_of(deck_env, task) == f"{new_project}{task}-inner/"
    assert "inside the project" in (agent_folder / new_project / f"{task}-inner" / "log.md").read_text()
    assert not (agent_folder / held).exists()


def test_a_path_that_points_at_no_folder_is_mended_by_a_name(deck_env, agent_folder) -> None:
    task = _task(deck_env, _project(deck_env))
    first = _work(deck_env, task, name="lost").json()["work_path"]
    (agent_folder / first / "log.md").unlink()
    (agent_folder / first).rmdir()
    mended = _work(deck_env, task, name="found")
    assert mended.json()["work_path"] == f"{DECK_TIER}/work/{task}-found/" and (agent_folder / mended.json()["work_path"] / "log.md").is_file()


def test_a_goal_and_a_subtask_have_no_folder_of_their_own(deck_env, agent_folder) -> None:
    project = _project(deck_env)
    task = _task(deck_env, project)
    for row in (_goal(deck_env), _subtask(deck_env, task)):
        refused = _work(deck_env, row)
        assert refused.status_code == 400 and _codes(refused) == ["work_not_for_level"]
    assert not (agent_folder / DECK_TIER / "work").exists()


def test_a_title_with_a_japanese_word_asks_for_a_name_and_a_bad_name_is_refused(deck_env, agent_folder) -> None:
    task = _task(deck_env, _project(deck_env), title="Deck 単位 45 の行")
    assert _codes(_work(deck_env, task)) == ["work_name_required"]
    assert _codes(_work(deck_env, task, name="Bad Name")) == ["work_name_invalid"]
    assert _work(deck_env, task, name="unit-45").json()["work_path"] == f"{DECK_TIER}/work/{task}-unit-45/"


def test_a_row_whose_holder_is_no_tier_of_this_machine_has_no_folder(deck_env, agent_folder, monkeypatch) -> None:
    task = _task(deck_env, _project(deck_env))
    monkeypatch.setattr(tier_folders, "tier_agents", lambda: {})
    refused = _work(deck_env, task)
    assert refused.status_code == 400 and _codes(refused) == ["work_holder_not_here"]
    assert _record(deck_env, task)["work_log"] == []


def test_no_write_sets_the_path_of_a_folder(deck_env, agent_folder) -> None:
    task = _task(deck_env, _project(deck_env))
    refused = deck_env.client.patch(f"/deck/items/personal/{task}", json={**WRITER, "changes": {"work_path": "elsewhere/"}})
    assert refused.status_code == 400 and _codes(refused) == ["field_not_editable:work_path"]
    assert _codes(deck_env.client.post("/deck/items", json={**WRITER, "fields": {"level": "task", "title": "t", "work_path": "x/"}})) == ["field_not_allowed:work_path"]


def test_an_entry_is_added_at_the_end_with_the_lines_it_has(deck_env, agent_folder) -> None:
    task = _task(deck_env, _project(deck_env))
    _work(deck_env, task)
    first = _log(deck_env, task, what="made the door", decided="one file", next="test it")
    assert first.status_code == 200
    path = first.json()["work_path"]
    _log(deck_env, task, what="second thing")
    text = (agent_folder / path / "log.md").read_text()
    assert re.fullmatch(r"## \d{4}-\d\d-\d\d \d\d:\d\d\n- 起きた事: made the door\n- 決め: one file\n- 次の 1 手: test it\n\n"
                        r"## \d{4}-\d\d-\d\d \d\d:\d\d\n- 起きた事: second thing\n", text)
    entries = _record(deck_env, task)["work_log"]
    assert [(entry["what"], entry["decided"], entry["next"]) for entry in entries] == [("made the door", "one file", "test it"), ("second thing", None, None)]
    assert all(entry["at"].endswith("+09:00") for entry in entries)


def test_an_entry_of_a_row_with_no_folder_is_a_line_of_its_record_and_makes_no_folder_unless_it_is_given_a_name(deck_env, agent_folder) -> None:
    task = _task(deck_env, _project(deck_env))
    assert _record(deck_env, task)["work_log"] == [] and _record(deck_env, task)["notes"] == []
    written = _log(deck_env, task, what="first words", decided="plain", next="go on")
    assert written.status_code == 200 and written.json()["work_path"] is None
    assert not (agent_folder / DECK_TIER / "work").exists()
    assert [(note["what"], note["decided"], note["next"]) for note in _record(deck_env, task)["notes"]] == [("first words", "plain", "go on")]
    japanese = _task(deck_env, _project(deck_env, "Other"), title="日本語の題")
    assert _log(deck_env, japanese, what="x").status_code == 200
    named = _log(deck_env, japanese, what="y", name="jp")
    assert named.status_code == 200 and named.json()["work_path"] is not None
    assert [note["what"] for note in _record(deck_env, japanese)["notes"]] == ["y", "x"]
    assert [entry["what"] for entry in _record(deck_env, japanese)["work_log"]] == ["x", "y"]


def test_an_entry_given_a_time_is_kept_at_that_time_in_the_record_and_in_the_log(deck_env, agent_folder) -> None:
    at = "2026-12-20T09:15:00+09:00"
    bare = _task(deck_env, _project(deck_env))
    assert _log(deck_env, bare, what="written later", at=at).status_code == 200
    assert [(note["what"], datetime.fromisoformat(note["at"])) for note in _record(deck_env, bare)["notes"]] == [("written later", datetime.fromisoformat(at))]
    kept = _task(deck_env, _project(deck_env, "Other"))
    _work(deck_env, kept)
    path = _log(deck_env, kept, what="in the folder", at=at).json()["work_path"]
    assert (agent_folder / path / "log.md").read_text().startswith("## 2026-12-20 09:15\n- 起きた事: in the folder\n")
    assert [(note["what"], datetime.fromisoformat(note["at"])) for note in _record(deck_env, kept)["notes"]] == [("in the folder", datetime.fromisoformat(at))]


def test_the_entry_of_a_subtask_goes_to_its_task_headed_with_its_number_and_is_a_line_of_its_own_record(deck_env, agent_folder) -> None:
    task = _task(deck_env, _project(deck_env))
    subtask = _subtask(deck_env, task)
    _work(deck_env, task)
    _log(deck_env, subtask, what="part is going")
    entries = _record(deck_env, task)["work_log"]
    assert [entry["what"] for entry in entries] == [f"personal#{subtask}: part is going"]
    assert _record(deck_env, subtask)["work_log"] == []
    assert [note["what"] for note in _record(deck_env, subtask)["notes"]] == ["part is going"]


def test_an_entry_of_a_goal_is_refused_because_it_is_the_operators_and_no_tab_holds_it(deck_env, agent_folder) -> None:
    assert _codes(_log(deck_env, _goal(deck_env), what="x")) == ["not_your_row"]


def test_an_entry_needs_what_happened(deck_env, agent_folder) -> None:
    task = _task(deck_env, _project(deck_env))
    assert deck_env.client.post(f"/deck/items/personal/{task}/log", json=WRITER).status_code == 422


def test_closing_a_row_with_a_folder_adds_one_entry_with_the_first_line_of_the_proof(deck_env, agent_folder) -> None:
    task = _task(deck_env, _project(deck_env))
    path = _work(deck_env, task).json()["work_path"]
    done = deck_env.client.post(f"/deck/items/personal/{task}/state", json={**WRITER, "to": "done", "evidence": "commit abc123\nlong story https://example.test/proof"})
    assert done.status_code == 200 and done.json()["log_written"] is True
    assert [entry["what"] for entry in _record(deck_env, task)["work_log"]] == ["済: commit abc123"]
    assert (agent_folder / path / "log.md").read_text().count("## ") == 1


def test_closing_a_row_with_no_folder_makes_none(deck_env, agent_folder) -> None:
    task = _task(deck_env, _project(deck_env))
    done = deck_env.client.post(f"/deck/items/personal/{task}/state", json={**WRITER, "to": "done", "evidence": "commit abc123 https://example.test/proof"})
    assert done.status_code == 200 and done.json()["log_written"] is False
    assert not (agent_folder / DECK_TIER / "work").exists()


def test_closing_a_subtask_writes_in_its_task_s_log_only_when_the_task_has_a_folder(deck_env, agent_folder) -> None:
    task = _task(deck_env, _project(deck_env))
    subtask = _subtask(deck_env, task)
    body = {**WRITER, "to": "done", "evidence": "answered"}
    deck_env.client.post(f"/deck/items/personal/{subtask}/actual", json={**WRITER, "head_pct": 1.0, "children_pct": 1.0, "hours": 1.0})
    _work(deck_env, task)
    done = deck_env.client.post(f"/deck/items/personal/{subtask}/state", json=body)
    assert done.status_code == 200 and done.json()["log_written"] is True
    assert [entry["what"] for entry in _record(deck_env, task)["work_log"]] == [f"personal#{subtask}: 済: answered"]


def test_a_log_that_is_a_link_to_the_outside_is_neither_read_nor_written(deck_env, agent_folder, tmp_path) -> None:
    task = _task(deck_env, _project(deck_env))
    path = _work(deck_env, task).json()["work_path"]
    outside = tmp_path / "outside.md"
    outside.write_text("## 2026-12-20 04:33\n- 起きた事: secret\n")
    log_file = agent_folder / path / "log.md"
    log_file.unlink()
    log_file.symlink_to(outside)
    assert _record(deck_env, task)["work_log"] == []
    assert _codes(_log(deck_env, task, what="x")) == ["work_folder_outside"]
    assert outside.read_text() == "## 2026-12-20 04:33\n- 起きた事: secret\n"


def test_the_screen_reads_the_same_entries(deck_env, agent_folder) -> None:
    task = _task(deck_env, _project(deck_env))
    _work(deck_env, task)
    _log(deck_env, task, what="seen on the screen")
    shown = deck_env.screen.get(f"/deck/operator/items/personal/{task}/record").json()
    assert [entry["what"] for entry in shown["work_log"]] == ["seen on the screen"]
    assert [note["what"] for note in shown["notes"]] == ["seen on the screen"]


def test_a_path_is_used_only_inside_the_agent_s_folder_and_the_boundary(tmp_path) -> None:
    agent, boundary = tmp_path / "agent", tmp_path / "agent" / "tiers" / "inside"
    boundary.mkdir(parents=True)
    (tmp_path / "elsewhere").mkdir()
    (agent / "link").symlink_to(tmp_path / "elsewhere")
    place = WorkPlace(agent, boundary)
    assert place.make("tiers/inside/work/1-a/") == (boundary / "work" / "1-a").resolve()
    assert place.move("tiers/inside/work/1-a/", "tiers/inside/work/1-b/") is True and (boundary / "work" / "1-b" / "log.md").is_file()
    for bad_target in ("tiers/other/work/1-c/", "../x/"):
        with pytest.raises(Refused):
            place.move("tiers/inside/work/1-b/", bad_target)
    for bad in ("../elsewhere/x/", "/abs/x/", "link/x/", "tiers/other/work/", "tiers/inside/../other/"):
        with pytest.raises(Refused):
            place.make(bad)
        assert place.read(bad) == []
    assert not (tmp_path / "elsewhere" / "x").exists()
    free = WorkPlace(agent)
    assert free.make("tiers/other/work/2-b/").is_dir()


def _theme(env, owner: str) -> int:
    made = env.screen.post("/deck/operator/items", json={"book": "personal", "fields": {
        "level": "goal", "title": "Theme", "owner": owner, "deadline": "2099-12-31", "deadline_with": "the operator", "due": "2099-12-28", "done_condition": "shipped"}})
    assert made.status_code == 200, made.text
    return made.json()["item"]["id"]


def test_a_tab_of_the_tier_that_owns_a_theme_writes_its_log_in_the_record_and_makes_no_folder(deck_env, agent_folder) -> None:
    theme = _theme(deck_env, DECK_TIER_ID)
    before = deck_env.client.get(f"/deck/items/personal/{theme}", params=WRITER).json()["item"]
    logged = _log(deck_env, theme, what="chose the order", decided="voice first", name="theme")
    assert logged.status_code == 200, logged.text
    events = [event for event in _record(deck_env, theme)["events"] if event["kind"] == "logged"]
    assert [event["payload"] for event in events] == [{"what": "chose the order", "decided": "voice first"}]
    item = logged.json()["item"]
    assert item["work_path"] is None and not (agent_folder / DECK_TIER / "work").exists()
    assert [item[name] for name in ("state", "title", "done_condition")] == [before[name] for name in ("state", "title", "done_condition")]
    refused = _work(deck_env, theme)
    assert _codes(refused) == ["work_not_for_level"]


def test_a_tab_of_a_tier_that_does_not_own_a_theme_does_not_write_its_log(deck_env, agent_folder) -> None:
    theme = _theme(deck_env, DECK_TIER_ID)
    refused = deck_env.client.post(f"/deck/items/personal/{theme}/log", json={"tab": "ses_client", "what": "wrong theme"})
    assert refused.status_code == 403 and _codes(refused) == ["not_your_row"]
