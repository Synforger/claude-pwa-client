"""The folder a row writes in (`work_path`): `tabs deck work` makes it under the work of the tier that holds the row or inside its project's, `log` adds
entries to its `log.md`, a closing adds its own, the record gives the entries back for the sheet, and a path that leaves the agent's folder or the
boundary of the book is neither written nor read."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from backend.deck.doors import tier_folders
from backend.deck.doors.work_place import WorkPlace
from backend.deck.refused import Refused
from backend.tests.deck.builders import ACTUALS, ESTIMATES
from backend.tests.deck.deck_env import AGENT, DECK_TIER, deck_env  # noqa: F401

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
        "level": "project", "parent_id": _goal(env), "title": title, "owner": "me", "deliverable": "a repo", "done_condition": "merged",
        "purpose": "to ship", "start_planned": "2099-12-01", "due": "2099-12-25"}})
    return made.json()["item"]["id"]


def _task(env, parent: int, title: str = "Build the log") -> int:
    made = env.client.post("/deck/items", json={**WRITER, "fields": {
        "level": "task", "parent_id": parent, "title": title, "assignee": "me", "done_condition": "it works", "start_planned": "2099-12-01",
        "due": "2099-12-20", **ESTIMATES, **ACTUALS}})
    return made.json()["item"]["id"]


def _subtask(env, parent: int) -> int:
    made = env.client.post("/deck/items", json={**WRITER, "fields": {
        "level": "subtask", "parent_id": parent, "title": "Part", "assignee": "me", "done_condition": "part done", "start_planned": "2099-12-01",
        "due": "2099-12-20"}})
    return made.json()["item"]["id"]


def _work(env, item: int, **body):
    return env.client.post(f"/deck/items/personal/{item}/work", json={**WRITER, **body})


def _log(env, item: int, **body):
    return env.client.post(f"/deck/items/personal/{item}/log", json={**WRITER, **body})


def _codes(response) -> list[str]:
    return response.json()["detail"]["params"]["codes"]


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
    again = _work(deck_env, task, name="another")
    assert (again.json()["made"], again.json()["work_path"]) == (False, first.json()["work_path"])
    assert (agent_folder / first.json()["work_path"] / "log.md").read_text() == "kept\n"
    assert len(list((agent_folder / DECK_TIER / "work").iterdir())) == 1


def test_a_task_of_a_project_with_a_folder_is_made_inside_it(deck_env, agent_folder) -> None:
    project = _project(deck_env)
    made_project = _work(deck_env, project)
    assert made_project.json()["work_path"] == f"{DECK_TIER}/work/{project}-ship-the-log/"
    task = _task(deck_env, project)
    assert _work(deck_env, task).json()["work_path"] == f"{DECK_TIER}/work/{project}-ship-the-log/{task}-build-the-log/"


def test_a_task_under_a_goal_or_with_no_parent_is_made_in_the_work_of_its_tier_and_not_inside_a_folder(deck_env, agent_folder) -> None:
    goal = _goal(deck_env)
    under_goal = _task(deck_env, goal, title="Under the goal")
    parentless = deck_env.client.post("/deck/items", json={**WRITER, "fields": {
        "level": "task", "title": "No parent", "assignee": "me", "done_condition": "it works", "start_planned": "2099-12-01",
        "due": "2099-12-20", **ESTIMATES, **ACTUALS}}).json()["item"]["id"]
    assert _work(deck_env, under_goal).json()["work_path"] == f"{DECK_TIER}/work/{under_goal}-under-the-goal/"
    assert _work(deck_env, parentless).json()["work_path"] == f"{DECK_TIER}/work/{parentless}-no-parent/"
    assert sorted(path.name for path in (agent_folder / DECK_TIER / "work").iterdir()) == sorted([f"{under_goal}-under-the-goal", f"{parentless}-no-parent"])
    assert _log(deck_env, parentless, what="written with no project above").status_code == 200
    assert [entry["what"] for entry in _record(deck_env, parentless)["work_log"]] == ["written with no project above"]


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


def test_an_entry_of_a_row_with_no_folder_makes_the_folder_first(deck_env, agent_folder) -> None:
    task = _task(deck_env, _project(deck_env))
    assert _record(deck_env, task)["work_log"] == []
    _log(deck_env, task, what="first words")
    assert (agent_folder / DECK_TIER / "work" / f"{task}-build-the-log" / "log.md").is_file()
    japanese = _task(deck_env, _project(deck_env, "Other"), title="日本語の題")
    assert _codes(_log(deck_env, japanese, what="x")) == ["work_name_required"]
    assert _log(deck_env, japanese, what="x", name="jp").status_code == 200


def test_the_entry_of_a_subtask_goes_to_its_task_headed_with_its_number(deck_env, agent_folder) -> None:
    task = _task(deck_env, _project(deck_env))
    subtask = _subtask(deck_env, task)
    _log(deck_env, subtask, what="part is going")
    entries = _record(deck_env, task)["work_log"]
    assert [entry["what"] for entry in entries] == [f"personal#{subtask}: part is going"]
    assert _record(deck_env, subtask)["work_log"] == []


def test_an_entry_of_a_goal_is_refused(deck_env, agent_folder) -> None:
    assert _codes(_log(deck_env, _goal(deck_env), what="x")) == ["work_not_for_level"]


def test_an_entry_needs_what_happened(deck_env, agent_folder) -> None:
    task = _task(deck_env, _project(deck_env))
    assert deck_env.client.post(f"/deck/items/personal/{task}/log", json=WRITER).status_code == 422


def test_closing_a_row_with_a_folder_adds_one_entry_with_the_first_line_of_the_proof(deck_env, agent_folder) -> None:
    task = _task(deck_env, _project(deck_env))
    path = _work(deck_env, task).json()["work_path"]
    done = deck_env.client.post(f"/deck/items/personal/{task}/state", json={**WRITER, "to": "done", "evidence": "commit abc123\nlong story"})
    assert done.status_code == 200 and done.json()["log_written"] is True
    assert [entry["what"] for entry in _record(deck_env, task)["work_log"]] == ["済: commit abc123"]
    assert (agent_folder / path / "log.md").read_text().count("## ") == 1


def test_closing_a_row_with_no_folder_makes_none(deck_env, agent_folder) -> None:
    task = _task(deck_env, _project(deck_env))
    done = deck_env.client.post(f"/deck/items/personal/{task}/state", json={**WRITER, "to": "done", "evidence": "commit abc123"})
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
    _log(deck_env, task, what="seen on the screen")
    shown = deck_env.screen.get(f"/deck/operator/items/personal/{task}/record").json()
    assert [entry["what"] for entry in shown["work_log"]] == ["seen on the screen"]


def test_a_path_is_used_only_inside_the_agent_s_folder_and_the_boundary(tmp_path) -> None:
    agent, boundary = tmp_path / "agent", tmp_path / "agent" / "tiers" / "inside"
    boundary.mkdir(parents=True)
    (tmp_path / "elsewhere").mkdir()
    (agent / "link").symlink_to(tmp_path / "elsewhere")
    place = WorkPlace(agent, boundary)
    assert place.make("tiers/inside/work/1-a/") == (boundary / "work" / "1-a").resolve()
    for bad in ("../elsewhere/x/", "/abs/x/", "link/x/", "tiers/other/work/", "tiers/inside/../other/"):
        with pytest.raises(Refused):
            place.make(bad)
        assert place.read(bad) == []
    assert not (tmp_path / "elsewhere" / "x").exists()
    free = WorkPlace(agent)
    assert free.make("tiers/other/work/2-b/").is_dir()
