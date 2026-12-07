"""`cpc retier` (= `backend/cli/retier.py`): the tiers the client's state holds for one agent move by a map file, only
the agent's rows move, a second run changes nothing, each file is copied before it is written, and a running backend
stops it. The state is a sample folder of the test; the agent's folders are already in the new form, as after the move."""

from __future__ import annotations

import json
import socket
from pathlib import Path

import pytest

import backend._common.config as config_mod
from backend._common import paths
from backend.cli import retier, retier_stores
from backend.cli.retier_map import RetierMap, RetierMapError

MAP = """# the organisation was a project; its subprojects are its projects now
projects/org-a/subprojects orgs/org-a/projects
projects/org-a orgs/org-a
"""
OLD_SUB = "projects/org-a/subprojects/proj"
NEW_SUB = "orgs/org-a/projects/proj"
OLD_BOUND = f"{OLD_SUB}/subprojects/bound"
NEW_BOUND = f"{NEW_SUB}/subprojects/bound"


class Sample:
    """The sample: the folders of two agents (`main` with a child agent, and `other`), the state folder and the map."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.agent = (root / "agents/main").resolve()
        self.other = (root / "agents/other").resolve()
        self.state = root / "state"
        self.map = root / "map.txt"

    def read(self, path: Path) -> object:
        return json.loads(path.read_text(encoding="utf-8"))

    def ticket_tiers(self, path: Path) -> list[str]:
        return [json.loads(line)["tier"] for line in path.read_text(encoding="utf-8").splitlines()]

    @property
    def outside_ticket(self) -> Path:
        return paths.TICKETS_DIR / "t-out.jsonl"

    @property
    def bound_tickets(self) -> Path:
        return self.agent / NEW_BOUND / "tickets"


@pytest.fixture
def sample(tmp_path, monkeypatch) -> Sample:
    s = Sample(tmp_path)
    for name, value in {"DATA_DIR": s.state / "data", "TICKETS_DIR": s.state / "tickets",
                        "PAGE_STORE_DIR": s.state / "page-store", "BACKUPS_DIR": s.state / "backups"}.items():
        monkeypatch.setattr(paths, name, value)
        value.mkdir(parents=True)
    monkeypatch.setattr(paths, "SESSION_META_PATH", paths.DATA_DIR / "session_meta.json")
    monkeypatch.setattr(paths, "TIER_TABS_PATH", paths.DATA_DIR / "tier_tabs.json")
    monkeypatch.setattr(paths, "CONFIG_PATH", tmp_path / "config.json")
    monkeypatch.delenv("PWA_PORT", raising=False)

    for rel in ("orgs/org-a/pages", f"{NEW_SUB}/pages", f"{NEW_BOUND}/tickets"):
        (s.agent / rel).mkdir(parents=True)
    (s.other / "projects/org-a").mkdir(parents=True)
    (s.agent / f"{NEW_SUB}/pages/p.html").write_text("<p>p</p>", encoding="utf-8")
    s.map.write_text(MAP, encoding="utf-8")

    agent = {"cwd": str(s.agent), "launcher": True, "launch_alias": "main", "tier_tabs": True,
             "tiers": {"projects/org-a": {"sleep": None}, "normal": {}}}
    paths.CONFIG_PATH.write_text(json.dumps({"agents": {
        "main": agent, "main_child": {"cwd": str(s.agent), "launcher": True, "launch_alias": "main --child"},
        "other": {"cwd": str(s.other)}},
        "page_origin": {"folder": str(s.root / "agents"), "port": 1,
                        "folders": ["*/pages", "main/projects/org-a/research"]}}), encoding="utf-8")
    paths.SESSION_META_PATH.write_text(json.dumps([
        {"id": "ses_a", "agent_id": "main", "tier": OLD_SUB, "tier_tab": OLD_SUB},
        {"id": "ses_n", "agent_id": "main", "tier": "normal", "tier_tab": "normal"},
        {"id": "ses_kid", "agent_id": "main_child", "tier": "projects/org-a", "tier_tab": None},
        {"id": "ses_o", "agent_id": "other", "tier": "projects/org-a", "tier_tab": "projects/org-a"},
    ]), encoding="utf-8")
    paths.TIER_TABS_PATH.write_text(json.dumps({
        "main": ["normal", "projects/org-a", OLD_SUB, OLD_BOUND], "other": ["normal", "projects/org-a"]}), encoding="utf-8")
    s.outside_ticket.write_text("".join(json.dumps(entry, ensure_ascii=False) + "\n" for entry in [
        {"kind": "opened", "tab": "ses_a", "tab_title": "proj", "tier": OLD_SUB, "text": "a"},
        {"kind": "added", "tab": "ses_o", "tab_title": "other", "tier": "projects/org-a", "text": "b"},
        {"kind": "added", "tab": "ses_gone", "tab_title": "closed", "tier": "projects/org-a", "text": "c"},
        {"kind": "passed", "tab": "", "tab_title": "", "tier": "", "text": ""},
    ]), encoding="utf-8")
    (s.bound_tickets / "t-in.jsonl").write_text(
        json.dumps({"kind": "opened", "tab": "ses_a", "tab_title": "bound", "tier": OLD_BOUND, "text": "x"}) + "\n",
        encoding="utf-8")
    old_tickets = s.agent / OLD_BOUND / "tickets"
    (paths.TICKETS_DIR / "index.json").write_text(json.dumps({
        "t-out": {"place_key": retier_stores.place_key(paths.TICKETS_DIR), "holder": "ses_a", "opener": "ses_a",
                  "status": "open"},
        "t-in": {"place_key": retier_stores.place_key(old_tickets), "holder": "ses_a", "opener": "ses_a",
                 "status": "open"}}), encoding="utf-8")
    retier_stores.page_box(s.agent / f"{OLD_SUB}/pages/p.html").write_text('{"kept": 1}', encoding="utf-8")
    return s


def run(sample: Sample, *extra: str) -> int:
    return retier.main(["--agent-dir", str(sample.agent), "--map", str(sample.map), "--port", "1", *extra])


def state_files(sample: Sample) -> dict[Path, str]:
    found = [*sample.state.rglob("*"), *sample.bound_tickets.rglob("*")]
    return {path: path.read_text(encoding="utf-8") for path in found if path.is_file()}


# --- the map -----------------------------------------------------------------------------------------------------

def test_the_longest_old_head_moves_a_value_and_a_value_no_head_fits_stays():
    retier_map = RetierMap.parse(MAP)
    assert retier_map.moved("projects/org-a") == "orgs/org-a"
    assert retier_map.moved(OLD_BOUND) == NEW_BOUND
    assert retier_map.moved("projects/org-ab") is None
    assert retier_map.moved(NEW_SUB) is None
    assert retier_map.moved("normal") is None


@pytest.mark.parametrize("text", ["projects/a", "projects/a b c", "/abs b", "a/../b c", "a//b c"])
def test_a_line_that_is_not_two_relative_heads_is_named(text):
    with pytest.raises(RetierMapError, match="1 行目"):
        RetierMap.parse(text)


# --- what moves ---------------------------------------------------------------------------------------------------

def test_a_dry_run_shows_every_move_and_writes_nothing(sample, capsys):
    before = state_files(sample)
    assert run(sample, "--dry-run") == 0
    out = capsys.readouterr().out
    assert f"{OLD_SUB} → {NEW_SUB}" in out and "計: 6 file" in out
    assert "設定 (手で直す。 この命令は書かない): agents.main.tiers.projects/org-a → orgs/org-a" in out
    assert "page_origin.folders: main/projects/org-a/research → main/orgs/org-a/research" in out
    assert state_files(sample) == before


def test_the_agent_s_rows_move_and_another_agent_s_rows_stay(sample, capsys):
    assert run(sample) == 0
    meta = {row["id"]: row for row in sample.read(paths.SESSION_META_PATH)}
    assert (meta["ses_a"]["tier"], meta["ses_a"]["tier_tab"]) == (NEW_SUB, NEW_SUB)
    assert meta["ses_kid"]["tier"] == "orgs/org-a"          # the child agent shares the folder
    assert meta["ses_n"]["tier"] == "normal"
    assert (meta["ses_o"]["tier"], meta["ses_o"]["tier_tab"]) == ("projects/org-a", "projects/org-a")
    assert sample.read(paths.TIER_TABS_PATH) == {"main": ["normal", "orgs/org-a", NEW_SUB, NEW_BOUND],
                                                 "other": ["normal", "projects/org-a"]}
    # a line of a tab this machine does not know moves, and is counted apart
    assert sample.ticket_tiers(sample.outside_ticket) == [NEW_SUB, "projects/org-a", "orgs/org-a", ""]
    assert "うち持ち主のタブを知らない行 1" in capsys.readouterr().out
    assert sample.ticket_tiers(sample.bound_tickets / "t-in.jsonl") == [NEW_BOUND]


def test_the_place_of_a_moved_boundary_and_the_box_of_a_moved_page_follow_their_folders(sample):
    assert run(sample) == 0
    index = sample.read(paths.TICKETS_DIR / "index.json")
    assert index["t-in"]["place_key"] == retier_stores.place_key(sample.bound_tickets)
    assert index["t-out"]["place_key"] == retier_stores.place_key(paths.TICKETS_DIR)
    page = sample.agent / f"{NEW_SUB}/pages/p.html"
    assert retier_stores.page_box(page).read_text(encoding="utf-8") == '{"kept": 1}'
    assert not retier_stores.page_box(sample.agent / f"{OLD_SUB}/pages/p.html").exists()


def test_a_second_run_changes_nothing(sample, capsys):
    assert run(sample) == 0
    after = state_files(sample)
    capsys.readouterr()
    assert run(sample) == 0
    assert "計: 0 file・0 件" in capsys.readouterr().out
    assert state_files(sample) == after


def test_after_the_move_the_tier_tabs_place_no_second_tab(sample, monkeypatch, isolated_state):
    from backend.tier_tabs import record, tier_tabs  # noqa: PLC0415
    monkeypatch.setattr(record, "TIER_TABS_PATH", paths.TIER_TABS_PATH)
    monkeypatch.setattr(config_mod, "CONFIG_PATH", paths.CONFIG_PATH)
    config_mod.get_config.cache_clear()
    assert run(sample) == 0
    assert tier_tabs.place_new_tiers() == []


# --- the copies and the refusals ------------------------------------------------------------------------------------

def test_each_file_is_copied_before_it_is_written_and_a_boundary_s_copy_stays_in_the_boundary(sample):
    before = state_files(sample)
    assert run(sample) == 0
    [copies] = list(paths.BACKUPS_DIR.glob("retier-*"))
    assert (copies / "data/session_meta.json").read_text(encoding="utf-8") == before[paths.SESSION_META_PATH]
    assert (copies / "data/tier_tabs.json").read_text(encoding="utf-8") == before[paths.TIER_TABS_PATH]
    assert (copies / "tickets/index.json").is_file() and (copies / "tickets/t-out.jsonl").is_file()
    [inside] = list((sample.bound_tickets / "_backups").glob("retier-*/t-in.jsonl"))
    assert inside.read_text(encoding="utf-8") == before[sample.bound_tickets / "t-in.jsonl"]


def test_a_running_backend_stops_it_before_anything_is_written(sample, capsys):
    before = state_files(sample)
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        port = listener.getsockname()[1]
        assert retier.main(["--agent-dir", str(sample.agent), "--map", str(sample.map), "--port", str(port)]) == 2
    assert "backend が port" in capsys.readouterr().err
    assert state_files(sample) == before


def test_a_folder_no_agent_has_is_refused(sample, tmp_path, capsys):
    assert retier.main(["--agent-dir", str(tmp_path), "--map", str(sample.map), "--port", "1"]) == 2
    assert "エージェントがありません" in capsys.readouterr().err


# --- the hashes are the client's own --------------------------------------------------------------------------------

def test_the_place_key_and_the_page_box_are_the_ones_the_client_uses(sample, monkeypatch, isolated_state):
    from backend.routes import files as files_mod  # noqa: PLC0415
    from backend.tickets import ticket_places  # noqa: PLC0415
    assert retier_stores.place_key(sample.bound_tickets) == ticket_places.key_of(sample.bound_tickets)
    page = sample.agent / f"{NEW_SUB}/pages/p.html"
    monkeypatch.setattr(files_mod, "PAGE_STORE_DIR", paths.PAGE_STORE_DIR)
    monkeypatch.setattr(files_mod, "_in_folder", lambda _: page)
    assert retier_stores.page_box(page) == files_mod._store_file("main/x.html")
