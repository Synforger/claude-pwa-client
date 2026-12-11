"""The sample the tests of `cpc retier` move: two agents' folders (`main`, shared with a child agent, and `other`), the
client's state and configuration, and the map that renames `projects/…/subprojects/…` to `tiers/…/tiers/…`. The folders
start in the old form; `move_command` renames them the way the caller of the command would."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from backend._common import paths
from backend.accounts.tier_account_settings import tier_mark
from backend.cli import retier, retier_service, retier_stores

OLD_TOP = "projects/org-a"
NEW_TOP = "tiers/org-a"
OLD_SUB = f"{OLD_TOP}/subprojects/unit-b"
NEW_SUB = f"{NEW_TOP}/tiers/unit-b"
OLD_BOUND = f"{OLD_SUB}/subprojects/walled"
NEW_BOUND = f"{NEW_SUB}/tiers/walled"
MAP = f"""# the three levels, each by its own line
{OLD_TOP} {NEW_TOP}
{OLD_SUB} {NEW_SUB}
{OLD_BOUND} {NEW_BOUND}
"""
#: Marks that stand for no tier anyone has
UNKNOWN_MARKS = ("ffffffffffff", "eeeeeeeeeeee")

MOVE_SCRIPT = """
import os, sys
os.chdir(sys.argv[1])
os.makedirs("tiers")
os.rename("projects/org-a", "tiers/org-a")
os.rename("tiers/org-a/subprojects", "tiers/org-a/tiers")
os.rename("tiers/org-a/tiers/unit-b/subprojects", "tiers/org-a/tiers/unit-b/tiers")
"""


def account_row(label: str) -> dict:
    return {"label": label, "parent": "personal", "child": "personal"}


class Sample:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.agent = self.root / "agents/main"
        self.other = self.root / "agents/other"
        self.state = self.root / "state"
        self.map = self.root / "map.txt"
        self.launch_agents = self.root / "LaunchAgents"

    @property
    def move_command(self) -> list[str]:
        return [sys.executable, "-c", MOVE_SCRIPT, str(self.agent)]

    def move_folders(self) -> None:
        """Rename the folders as the move command does."""
        top = self.agent / "tiers"
        top.mkdir()
        (self.agent / OLD_TOP).rename(self.agent / NEW_TOP)
        (self.agent / NEW_TOP / "subprojects").rename(self.agent / NEW_TOP / "tiers")
        (self.agent / NEW_SUB / "subprojects").rename(self.agent / NEW_SUB / "tiers")

    def run(self, *extra: str) -> int:
        return retier.main(["--agent-dir", str(self.agent), "--map", str(self.map), *extra])

    def config(self) -> dict:
        return json.loads(paths.CONFIG_PATH.read_text(encoding="utf-8"))

    def read(self, path: Path) -> object:
        return json.loads(path.read_text(encoding="utf-8"))

    def ticket_tiers(self, path: Path) -> list[str]:
        return [json.loads(line)["tier"] for line in path.read_text(encoding="utf-8").splitlines()]

    def written_files(self) -> dict[str, bytes]:
        """Every file of the state, the configuration and the favorites (copies aside), by its path."""
        found = [*self.state.rglob("*"), *self.agent.rglob("tickets/*"), paths.CONFIG_PATH, paths.FAVORITES_PATH]
        return {str(path): path.read_bytes() for path in found
                if path.is_file() and "backups" not in path.parts and "_backups" not in path.parts}


def make_sample(root: Path, monkeypatch) -> Sample:
    s = Sample(root)
    for name, value in {"DATA_DIR": s.state / "data", "TICKETS_DIR": s.state / "tickets",
                        "PAGE_STORE_DIR": s.state / "page-store", "BACKUPS_DIR": s.state / "backups"}.items():
        monkeypatch.setattr(paths, name, value)
        value.mkdir(parents=True)
    monkeypatch.setattr(paths, "SESSION_META_PATH", paths.DATA_DIR / "session_meta.json")
    monkeypatch.setattr(paths, "TIER_TABS_PATH", paths.DATA_DIR / "tier_tabs.json")
    monkeypatch.setattr(paths, "CONFIG_PATH", s.root / "config.json")
    monkeypatch.setattr(paths, "FAVORITES_PATH", s.root / "favorites.txt")
    monkeypatch.setattr(paths, "PLATFORM_ROOT", None)
    s.launch_agents.mkdir()
    monkeypatch.setattr(retier_service, "LAUNCH_AGENTS_DIR", s.launch_agents)
    monkeypatch.setattr(retier_service, "answers", lambda port: False)
    monkeypatch.setenv("PWA_PORT", "1")
    _write_folders(s)
    _write_config(s)
    _write_state(s)
    return s


def _write_folders(s: Sample) -> None:
    for rel in (f"{OLD_TOP}/research", f"{OLD_SUB}/pages", f"{OLD_BOUND}/tickets"):
        (s.agent / rel).mkdir(parents=True)
    (s.other / OLD_TOP).mkdir(parents=True)
    (s.agent / f"{OLD_SUB}/pages/p.html").write_text("<p>p</p>", encoding="utf-8")
    s.map.write_text(MAP, encoding="utf-8")


def _write_config(s: Sample) -> None:
    agent = {"cwd": str(s.agent), "launcher": True, "launch_alias": "main", "tier_tabs": True,
             "tiers": {OLD_TOP: {"sleep": None}, "normal": {}}}
    paths.CONFIG_PATH.write_text(json.dumps({
        "agents": {"main": agent, "main_child": {"cwd": str(s.agent), "launch_alias": "main --child"},
                   "other": {"cwd": str(s.other), "tiers": {OLD_TOP: {"sleep": None}}}},
        "tier_accounts": {"default": {"parent": "personal", "child": "personal"}, "tiers": {
            tier_mark(OLD_SUB): account_row("sub"),
            tier_mark(OLD_TOP): account_row("top, which the other agent has too"),
            UNKNOWN_MARKS[0]: account_row("of no folder"),
        }},
        "extensions": [{"id": "plain"}, {"id": "board", "urls": {"default": "http://board.example/", "tiers": {
            tier_mark(OLD_BOUND): "http://board.example/walled",
            UNKNOWN_MARKS[1]: "http://board.example/unknown",
        }}}],
        "calendar": {"default": {"credentials_file": "/keys/own.json"}, "tiers": {
            tier_mark(OLD_BOUND): {"credentials_file": "/keys/walled.json"},
            tier_mark(OLD_TOP): {"credentials_file": "/keys/top.json"},
        }},
        "page_origin": {"folder": str(s.root / "agents"), "port": 1,
                        "folders": ["*/pages", f"main/{OLD_TOP}/research", "*/projects/**/pages"]},
    }, indent=4) + "\n", encoding="utf-8")
    paths.CONFIG_PATH.chmod(0o600)
    paths.FAVORITES_PATH.write_text(
        f"{s.agent}/{OLD_SUB}/pages/p.html\n{s.other}/{OLD_TOP}/note.md\n~/elsewhere.md\n", encoding="utf-8")


def _write_state(s: Sample) -> None:
    paths.SESSION_META_PATH.write_text(json.dumps([
        {"id": "ses_a", "agent_id": "main", "tier": OLD_SUB, "tier_tab": OLD_SUB},
        {"id": "ses_n", "agent_id": "main", "tier": "normal", "tier_tab": "normal"},
        {"id": "ses_kid", "agent_id": "main_child", "tier": OLD_TOP, "tier_tab": None},
        {"id": "ses_o", "agent_id": "other", "tier": OLD_TOP, "tier_tab": OLD_TOP},
    ]), encoding="utf-8")
    paths.TIER_TABS_PATH.write_text(json.dumps({
        "main": ["normal", OLD_TOP, OLD_SUB, OLD_BOUND], "other": ["normal", OLD_TOP]}), encoding="utf-8")
    (paths.TICKETS_DIR / "t-out.jsonl").write_text("".join(json.dumps(entry) + "\n" for entry in [
        {"kind": "opened", "tab": "ses_a", "tab_title": "a", "tier": OLD_SUB, "text": "about projects/org-a"},
        {"kind": "added", "tab": "ses_o", "tab_title": "o", "tier": OLD_TOP, "text": "b"},
        {"kind": "added", "tab": "ses_gone", "tab_title": "closed", "tier": OLD_TOP, "text": "c"},
        {"kind": "passed", "tab": "", "tab_title": "", "tier": "", "text": ""},
    ]), encoding="utf-8")
    old_tickets = s.agent / OLD_BOUND / "tickets"
    (old_tickets / "t-in.jsonl").write_text(
        json.dumps({"kind": "opened", "tab": "ses_a", "tab_title": "w", "tier": OLD_BOUND, "text": "x"}) + "\n",
        encoding="utf-8")
    (paths.TICKETS_DIR / "index.json").write_text(json.dumps({
        "t-out": {"place_key": retier_stores.place_key(paths.TICKETS_DIR), "holder": "ses_a", "opener": "ses_a",
                  "status": "open"},
        "t-in": {"place_key": retier_stores.place_key(old_tickets), "holder": "ses_a", "opener": "ses_a",
                 "status": "open"}}), encoding="utf-8")
    retier_stores.page_box(s.agent / f"{OLD_SUB}/pages/p.html").write_text('{"kept": 1}', encoding="utf-8")
