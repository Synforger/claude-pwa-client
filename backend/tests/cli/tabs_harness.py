"""The stage the tests of `tabs` (= backend/cli/tabs.py) share: a made-up HOME, agent folder and backend, and `tabs` run
in another process against them.

The backend records the calls it gets and answers what a test decided. The test files of this folder that need the
`backend`, `tabs` and `family` fixtures import them from here.
"""
import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qsl

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
TABS = REPO_ROOT / "backend" / "cli" / "tabs.py"
# 一覧の伏せ方の判定 (= 番人の置き場は import の時に HOME から決まるので、 試験は HOME を変えてから読み込む)
HIDDEN_TABS = REPO_ROOT / "backend" / "cli" / "hidden_tabs.py"
SHIM = REPO_ROOT / "bin" / "tabs"
SESSION = "11111111-2222-3333-4444-555555555555"

# エージェントの起動 script のうち tabs が使う 5 つ (= 階層の決め方) だけを持つ作り物。 封筒の階層の folder が無い時の
# 行は、 本物 (`claude-launch.py` の `tier_of`) と同じ文
LAUNCHER = '''
import json
import os
import re
import sys
from pathlib import Path

AGENT = Path(__file__).resolve().parents[2]
CHILD_START = re.compile(r"<child-start>\\ntier=(.*?)\\n</child-start>", re.S)


def tier_folder(tier):
    if tier == "normal":
        return AGENT
    folder = AGENT / tier
    return folder if tier.startswith("tiers/") and folder.is_dir() else None


def handed_tier(message):
    found = CHILD_START.search(message)
    return found.group(1) if found else None


def tier_of(message):
    tier = handed_tier(message) or "normal"
    if handed_tier(message) is not None and tier_folder(tier) is None:
        print(f"引き継いだ階層が見つかりません (= {tier})。 発話から決め直します", file=sys.stderr)
    return tier, tier_folder(tier) or AGENT


def first_message(config_dir, session):
    for path in config_dir.glob(f"projects/*/{session}.jsonl"):
        for line in path.read_text(encoding="utf-8").splitlines():
            record = json.loads(line)
            if record.get("type") == "user":
                return record["message"]["content"]
    return ""
'''


class Backend:
    """作り物の backend。 口ごとの答え (= status) は `answers`、 タブの一覧は `tabs`、 呼ばれた口は `calls`。"""

    def __init__(self):
        self.calls: list[dict] = []
        self.answers: dict[str, object] = {}
        self.tabs: list[dict] = []
        self.local_tabs: list[dict] = []
        # `GET /agent-messages/peers` の `peers` (= None なら、 その口を持たない古い backend の 404)
        self.peers: list[dict] | None = None
        # 子のタブの id → 区切りから外している理由 (= `GET /sessions/{親}/children`)。 無い子は区切りに居る (= [])
        self.holds: dict[str, list[str] | None] = {}
        # `GET /deck/items/<帳面>/<行>` の行の状態 ((帳面, 行) → 状態)。 無い行は帳面から消えた行 (= 404 `deck_not_found`)
        self.deck_rows: dict[tuple[str, int], str] = {}
        # called when a message arrives, before the answer (= what a test looks at while the sender waits)
        self.on_send = None
        backend = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def reply(self, status: int, body: object) -> None:
                data = json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def handle_any(self, method: str) -> None:
                length = int(self.headers.get("Content-Length") or 0)
                form = dict(parse_qsl(self.rfile.read(length).decode())) if length else {}
                backend.calls.append({"method": method, "path": self.path, "form": form})
                if method == "GET" and self.path == "/sessions":
                    return self.reply(200, backend.tabs)
                if method == "GET" and self.path.startswith("/sessions/") and self.path.endswith("/children"):
                    if backend.answers.get("holds", 200) != 200:
                        return self.reply(backend.answers["holds"], {})
                    parent = self.path.split("/")[2]
                    return self.reply(200, {"children": [
                        {"id": t["id"], "blocked_by": backend.holds.get(t["id"], [])}
                        for t in backend.tabs if t.get("child") and t.get("parent_id") == parent]})
                if method == "GET" and self.path.startswith("/deck/items/"):
                    if backend.answers.get("deck", 200) != 200:
                        return self.reply(backend.answers["deck"], {"detail": {"code": "deck_local_only", "message": "no"}})
                    book, row = self.path.split("?")[0].split("/")[3:5]
                    if (book, int(row)) not in backend.deck_rows:
                        return self.reply(404, {"detail": {"code": "deck_not_found", "message": "その行はありません"}})
                    return self.reply(200, {"ok": True, "item": {"state": backend.deck_rows[(book, int(row))]}})
                if method == "GET" and self.path.startswith("/page-url?"):
                    if backend.answers.get("page-url", 200) != 200:
                        return self.reply(backend.answers["page-url"], {"detail": {
                            "code": "page_not_on_tailnet", "message": "not served"}})
                    return self.reply(200, {"url": "https://mac.tailnet.ts.net:8776/agent/page.html"})
                if method == "GET" and self.path.split("?")[0] == "/capacity":
                    return self.reply(200, {"machine": "test"})
                if method == "GET" and self.path == "/agent-messages/local-tabs":
                    return self.reply(200, {"tabs": backend.local_tabs})
                if method == "GET" and self.path.split("?")[0] == "/agent-messages/peers" and backend.peers is not None:
                    return self.reply(200, {"peers": backend.peers})
                if method == "POST" and self.path == "/tier-tabs":
                    if backend.answers.get("tier-tabs", 200) != 200:
                        return self.reply(backend.answers["tier-tabs"], {"detail": {"code": "tier_tab_exists", "message": "has one"}})
                    return self.reply(200, {"id": "ses_tier", "title": "B", "child": False, "tier_tab": "tiers/B"})
                if method == "POST" and self.path.endswith("/title"):
                    if backend.answers.get("title", 200) != 200:
                        return self.reply(backend.answers["title"], {"detail": {
                            "code": "child_session_not_a_child", "message": "not a child"}})
                    return self.reply(200, {"ok": True, "title": "Index the people"})
                if method == "POST" and self.path.endswith("/sleep"):
                    if backend.answers.get("sleep", 200) != 200:
                        return self.reply(backend.answers["sleep"], {"detail": {
                            "code": "child_sleep_refused", "message": "no",
                            "params": {"reasons": "voice_call,wakeup_scheduled"}}})
                    return self.reply(200, {"ok": True, "already": False})
                if method == "POST" and self.path.endswith("/children"):
                    if backend.answers.get("children", 200) != 200:
                        return self.reply(backend.answers["children"], {"detail": {"code": "child_session_limit", "message": "full"}})
                    return self.reply(200, {"id": "ses_new", "child": True, "parent_id": "ses_parent", "started": True})
                if method == "POST" and self.path == "/agent-messages":
                    if backend.on_send is not None:
                        backend.on_send()
                    if "send-raw" in backend.answers:       # (status, body) as it is, or None to drop the connection
                        raw = backend.answers["send-raw"]
                        if raw is None:
                            self.close_connection = True
                            return None
                        return self.reply(*raw)
                    if backend.answers.get("send", 200) != 200:
                        return self.reply(backend.answers["send"], {"detail": {"code": "agent_message_refused", "message": "no"}})
                    return self.reply(200, {"ok": True, "to": form.get("to"), **backend.answers.get("send-body", {})})
                if method == "POST" and self.path.endswith("/rollover") and "rollover" in backend.answers:
                    return self.reply(*backend.answers["rollover"])          # (status, body)
                if method == "DELETE":
                    return self.reply(200, {"ok": True})
                return self.reply(404, {})

            def do_GET(self):
                self.handle_any("GET")

            def do_POST(self):
                self.handle_any("POST")

            def do_DELETE(self):
                self.handle_any("DELETE")

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.server.server_port
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()

    def called(self, method: str, path: str) -> list[dict]:
        return [c for c in self.calls if c["method"] == method and c["path"] == path]


class Tabs:
    """作り物の HOME とエージェントの folder と backend に向けて `tabs` を打つ。"""

    def __init__(self, work: Path, backend: Backend):
        self.work, self.backend = work, backend
        self.home, self.agent = work / "home", work / "agent"
        (self.home / ".claude/projects/-agent").mkdir(parents=True)
        (self.agent / ".tooling/lib").mkdir(parents=True)
        (self.agent / "pages").mkdir()
        (self.agent / ".tooling/lib/claude-launch.py").write_text(LAUNCHER, encoding="utf-8")
        self.record = self.home / f".claude/projects/-agent/{SESSION}.jsonl"
        # where the command keeps what the backend did not answer (`cli_spool/`), and the other places `paths` makes at import
        self.data = work / "data"
        self.out = self.err = ""

    def env(self, **extra: str) -> dict[str, str]:
        base = {"PATH": os.environ["PATH"], "HOME": str(self.home), "AGENT_ROOT": str(self.agent), "PWA_SID": "ses_parent",
                "PWA_PORT": str(self.backend.port), "AGENT_TIER": "normal", "CLAUDE_CODE_SESSION_ID": SESSION,
                "PYTHONDONTWRITEBYTECODE": "1", "CPC_DATA_DIR": str(self.data), "CPC_LOGS_DIR": str(self.work / "logs"),
                "CPC_SECRETS_DIR": str(self.work / "secrets")}
        return {**base, **extra}

    def run(self, *args: str, **extra: str) -> int:
        """`tabs` を打つ。 呼ばれた口の記録は打つごとに空にする。 値が空の `extra` はその環境変数を外す。"""
        self.backend.calls.clear()
        env = {k: v for k, v in self.env(**extra).items() if v != ""}
        done = subprocess.run([sys.executable, str(TABS), *args], capture_output=True, text=True, timeout=60, env=env)
        self.out, self.err = done.stdout, done.stderr
        return done.returncode

    def note(self, name: str, text: str) -> Path:
        path = self.agent / "pages" / name / "memo.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def used(self, tool: str, path: Path) -> None:
        """会話の記録に、 その道具がその path を扱った行を足す。"""
        row = {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": tool, "input": {"file_path": str(path)}}]}}
        with self.record.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")


@pytest.fixture
def backend():
    server = Backend()
    yield server
    server.close()


@pytest.fixture
def tabs(tmp_path, backend):
    return Tabs(tmp_path.resolve(), backend)


@pytest.fixture
def family(tabs):
    tabs.backend.tabs = [
        {"id": "ses_parent", "title": "main", "child": False, "parent_id": None},
        {"id": "ses_a", "title": "A", "child": True, "parent_id": "ses_parent"},
        {"id": "ses_b", "title": "B", "child": True, "parent_id": "ses_parent"},
        {"id": "ses_fork", "title": "fork", "child": False, "parent_id": "ses_parent"},
        {"id": "ses_other", "title": "other's", "child": True, "parent_id": "ses_someone"},
    ]
    tabs.note("ses_a", "# A\n\n- 状態: 作業中\n")
    tabs.note("ses_b", "# B\n\n- 状態: 完了\n")
    return tabs


def running_claude(family, tab: str, status: str, number: int = 1) -> None:
    """A claude of the given status runs in the tab (= the record Claude Code keeps for a live claude)."""
    sessions = family.home / ".claude/sessions"
    sessions.mkdir(exist_ok=True)
    (sessions / f"{number}.json").write_text(
        json.dumps({"sessionId": f"s-{tab}", "pid": os.getpid(), "tmux": f"pwa-{tab}:0", "status": status}), encoding="utf-8")


def lines_by_tab(family) -> dict[str, str]:
    family.run("children")
    return {line.split()[0]: line for line in family.out.splitlines()}
