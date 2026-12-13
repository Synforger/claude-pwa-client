"""`tabs` (= backend/cli/tabs.py) の確認: エージェントの folder の決め方、 子のタブの口、 起動し直しの口、 一覧の伏せ方。

作り物の HOME・エージェントの folder (= 階層の決め方だけを持つ作り物の起動 script 付き)・backend (= 呼ばれた口と中身を
記録し、 決めた答えを返す) を立てて、 別 process で打つ。
"""
import importlib.util
import json
import os
import re
import socket
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, parse_qsl, urlsplit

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
        self.out = self.err = ""

    def env(self, **extra: str) -> dict[str, str]:
        base = {"PATH": os.environ["PATH"], "HOME": str(self.home), "AGENT_ROOT": str(self.agent), "PWA_SID": "ses_parent",
                "PWA_PORT": str(self.backend.port), "AGENT_TIER": "normal", "CLAUDE_CODE_SESSION_ID": SESSION,
                "PYTHONDONTWRITEBYTECODE": "1"}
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


# --- エージェントの folder の場所 -------------------------------------------------------

def where(env: dict[str, str], *argv: str, cwd: Path = REPO_ROOT) -> subprocess.CompletedProcess:
    """新しい process で、 tabs が決めたエージェントの folder と印の置き場を JSON で出させる (= 器の根と HOME は import の時に読まれる)。"""
    script = ("import json, sys; from backend.cli import tabs; tabs.main(sys.argv[1:]); "
              "print(json.dumps({'agent': str(tabs.agent_dir()), 'marks': str(tabs.MARKS)}))")
    return subprocess.run([sys.executable, "-c", script, *argv], cwd=cwd, capture_output=True, text=True, timeout=60,
                          env={"PATH": os.environ["PATH"], "PYTHONPATH": str(REPO_ROOT), "PYTHONDONTWRITEBYTECODE": "1", **env})


def placed(done: subprocess.CompletedProcess) -> dict[str, str]:
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.strip().splitlines()[-1])


def add_launcher(root: Path, name: str) -> Path:
    """器の根の `agents/<name>/` に、 起動 script を持つエージェントの folder を作る。"""
    folder = root / "agents" / name
    (folder / ".tooling/lib").mkdir(parents=True)
    (folder / ".tooling/lib/claude-launch.py").write_text(LAUNCHER, encoding="utf-8")
    return folder


def test_without_a_root_the_marks_keep_their_old_place_and_the_agent_must_be_named(tmp_path):
    done = where({"HOME": str(tmp_path)})
    assert done.returncode == 1 and "エージェントの folder が分かりません" in done.stderr
    done = where({"HOME": str(tmp_path)}, "--agent-dir", str(tmp_path / "agent"), "nothing")
    assert placed(done) == {"agent": str(tmp_path / "agent"), "marks": str(tmp_path / ".cache/area-guard")}


def test_a_root_gives_the_only_agent_and_the_marks_place(tmp_path):
    root = tmp_path / "platform"
    agent = add_launcher(root, "main")
    done = where({"HOME": str(tmp_path), "AGENT_PLATFORM_ROOT": str(root)})
    assert placed(done) == {"agent": str(agent), "marks": str(root / "state/guard/marks")}


def test_a_root_with_several_agents_asks_for_one_outside_them(tmp_path):
    root = tmp_path / "platform"
    add_launcher(root, "one")
    add_launcher(root, "two")
    done = where({"HOME": str(tmp_path), "AGENT_PLATFORM_ROOT": str(root)})
    assert done.returncode == 1 and "2個あります" in done.stderr and "--agent-dir" in done.stderr
    (root / "agents/three").mkdir()
    done = where({"HOME": str(tmp_path), "AGENT_PLATFORM_ROOT": str(root)}, "nothing", cwd=root / "agents/three")
    assert done.returncode == 1 and "2個あります" in done.stderr


def test_a_root_with_several_agents_gives_the_one_the_tab_works_in(tmp_path):
    root = tmp_path / "platform"
    add_launcher(root, "one")
    two = add_launcher(root, "two")
    env = {"HOME": str(tmp_path), "AGENT_PLATFORM_ROOT": str(root)}
    assert placed(where(env, "nothing", cwd=two))["agent"] == str(two)
    tier = two / "tiers/P/tiers/S"
    tier.mkdir(parents=True)
    assert placed(where(env, "nothing", cwd=tier))["agent"] == str(two)


def test_a_root_with_several_agents_finds_the_tab_s_one_through_a_link(tmp_path):
    root = tmp_path / "platform"
    add_launcher(root, "one")
    two = add_launcher(root, "two")
    link = tmp_path / "linked-platform"
    link.symlink_to(root)
    done = where({"HOME": str(tmp_path), "AGENT_PLATFORM_ROOT": str(link)}, "nothing", cwd=two)
    assert placed(done)["agent"] == str(link / "agents/two")


def test_the_agent_comes_from_the_strongest_of_the_option_the_variable_and_the_root(tmp_path):
    root = tmp_path / "platform"
    add_launcher(root, "main")
    env = {"HOME": str(tmp_path), "AGENT_PLATFORM_ROOT": str(root),
           "AGENT_ROOT": str(tmp_path / "from-variable"), "AREA_GUARD_STATE": str(tmp_path / "marks")}
    assert placed(where(env))["agent"] == str(tmp_path / "from-variable")
    assert placed(where(env, "--agent-dir", str(tmp_path / "from-option"), "nothing"))["agent"] == str(tmp_path / "from-option")
    assert placed(where(env))["marks"] == str(tmp_path / "marks")


def test_a_missing_launcher_is_named_with_the_places_to_pass_it(tabs):
    assert tabs.run("new", "x", str(tabs.work / "none"), AGENT_ROOT=str(tabs.work / "nowhere")) != 0
    assert "エージェントの起動 script が見つかりません" in tabs.err and "--agent-dir" in tabs.err


def test_the_shim_hands_everything_to_the_script(tabs):
    done = subprocess.run([str(SHIM), "--agent-dir", str(tabs.agent), "children", "--summary"], capture_output=True, text=True,
                          timeout=60, env=tabs.env(PWA_SID=""))
    assert done.returncode == 0 and "children: UNKNOWN" in done.stdout


def test_the_shim_through_a_link_still_finds_the_script(tabs, tmp_path):
    link = tmp_path / "tabs"
    link.symlink_to(SHIM)
    done = subprocess.run([str(link)], capture_output=True, text=True, timeout=60, env=tabs.env())
    assert done.returncode == 2 and "tabs [--agent-dir" in done.stderr


# --- 子のタブを立てる -------------------------------------------------------------------

def test_new_opens_a_child_and_keeps_the_task_in_its_note(tabs, tmp_path):
    task = tmp_path / "task.txt"
    task.write_text("parser を直して\n\n終わったら report done\n", encoding="utf-8")
    assert tabs.run("new", "SUB: parser", str(task)) == 0
    assert "立てました: ses_new (SUB: parser)" in tabs.out
    [call] = tabs.backend.called("POST", "/sessions/ses_parent/children")
    assert call["form"]["text"].startswith("<child-start>\ntier=normal\n</child-start>\n\nparser を直して")
    assert call["form"]["title"] == "SUB: parser"
    note = (tabs.agent / "pages/ses_new/memo.md").read_text(encoding="utf-8")
    assert "- 状態: 作業中" in note and "- 親のタブ: ses_parent" in note and "parser を直して" in note and "\n## 引き継ぎ" in note


def test_new_writes_the_model_and_the_effort_the_parent_chose(tabs, tmp_path):
    task = tmp_path / "task.txt"
    task.write_text("read the design\n", encoding="utf-8")
    assert tabs.run("new", "SUB: reader", str(task), "--model", "haiku", "--effort", "low") == 0
    [call] = tabs.backend.called("POST", "/sessions/ses_parent/children")
    assert call["form"]["text"].startswith("<child-start>\ntier=normal\nmodel=haiku\neffort=low\n</child-start>\n\nread the design")


def test_new_sends_the_named_account_with_the_request(tabs, tmp_path):
    task = tmp_path / "task.txt"
    task.write_text("use the tool\n", encoding="utf-8")
    assert tabs.run("new", "SUB: tool", str(task), "--account", "work") == 0
    [named] = tabs.backend.called("POST", "/sessions/ses_parent/children")
    assert named["form"]["account"] == "work" and "account" not in named["form"]["text"].split("</child-start>")[0]
    assert tabs.run("new", "SUB: plain", str(task)) == 0
    [plain] = tabs.backend.called("POST", "/sessions/ses_parent/children")
    assert "account" not in plain["form"] and "口座=" in tabs.out


def test_new_refuses_a_value_that_could_break_the_block(tabs, tmp_path):
    task = tmp_path / "task.txt"
    task.write_text("x\n", encoding="utf-8")
    assert tabs.run("new", "SUB", str(task), "--model", "a b") == 1
    assert "--model" in tabs.err and tabs.backend.called("POST", "/sessions/ses_parent/children") == []


def test_a_child_does_not_open_a_child(tabs, tmp_path):
    task = tmp_path / "task.txt"
    task.write_text("x", encoding="utf-8")
    assert tabs.run("new", "x", str(task), AGENT_CHILD="1") == 1
    assert "子のタブからは" in tabs.err and tabs.backend.calls == []


def test_a_refused_new_says_why_and_leaves_no_note(tabs, tmp_path):
    task = tmp_path / "task.txt"
    task.write_text("x", encoding="utf-8")
    tabs.backend.answers["children"] = 409
    assert tabs.run("new", "x", str(task)) == 1
    assert "child_session_limit" in tabs.err and not (tabs.agent / "pages/ses_new/memo.md").exists()


# --- 子の一覧・報告・閉じる -------------------------------------------------------------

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


def test_children_counts_only_my_children_by_state(family):
    running_claude(family, "ses_a", "idle")
    assert family.run("children", "--summary") == 0
    assert "children: 2 (作業中 1 / 完了 1 / 詰まり 0 / 静か 1)" in family.out
    family.run("children")
    assert "ses_a  作業中" in family.out and "ses_b  完了" in family.out and "ses_other" not in family.out


def test_the_claude_column_says_answering_waiting_asleep_or_no_claude(family):
    family.backend.tabs.insert(3, {"id": "ses_c", "title": "C", "child": True, "parent_id": "ses_parent"})
    family.backend.tabs.insert(4, {"id": "ses_d", "title": "D", "child": True, "parent_id": "ses_parent", "asleep": True})
    for tab in ("ses_c", "ses_d"):
        family.note(tab, f"# {tab}\n\n- 状態: 作業中\n")
    running_claude(family, "ses_a", "busy", 1)
    running_claude(family, "ses_c", "idle", 2)
    lines = lines_by_tab(family)
    assert lines["ses_a"].split("  ")[2] == "作業中"
    assert lines["ses_c"].split("  ")[2] == "入力待ち"
    assert lines["ses_d"].split("  ")[2] == "眠り"
    assert lines["ses_b"].split("  ")[2] == "Claude なし"


def test_a_working_child_whose_claude_waits_is_marked_as_stopped_without_a_report(family):
    running_claude(family, "ses_a", "idle")
    lines = lines_by_tab(family)
    assert "入力待ち" in lines["ses_a"] and "← 報告なしで止まっている" in lines["ses_a"]
    assert "静か" not in family.out


def test_a_child_waiting_for_its_background_command_is_not_marked_as_stopped(family):
    """Claude Code wakes a child itself when a command it started in the background ends: such a child holds work."""
    running_claude(family, "ses_a", "idle")
    family.backend.holds["ses_a"] = ["processes_running"]
    lines = lines_by_tab(family)
    assert lines["ses_a"].split("  ")[2] == "裏の仕事待ち" and "報告なしで" not in lines["ses_a"]
    family.run("children", "--summary")
    assert "静か 0" in family.out


def test_the_judgement_saying_a_turn_is_open_reads_as_answering(family):
    running_claude(family, "ses_a", "idle")
    family.backend.holds["ses_a"] = ["turn_open"]
    assert lines_by_tab(family)["ses_a"].split("  ")[2] == "作業中"


def test_without_the_backends_judgement_a_quiet_claude_is_not_called_stopped(family):
    running_claude(family, "ses_a", "idle")
    family.backend.answers["holds"] = 500
    lines = lines_by_tab(family)
    assert lines["ses_a"].split("  ")[2] == "裏の仕事待ち" and "報告なしで" not in lines["ses_a"]


def test_only_a_waiting_claude_of_a_working_memo_is_marked(family):
    """Asleep, no claude, answering, and a child that has reported are not stopped without a report."""
    family.backend.tabs[1]["asleep"] = True
    assert "報告なしで" not in lines_by_tab(family)["ses_a"]                  # asleep, memo working
    family.backend.tabs[1]["asleep"] = False
    assert "報告なしで" not in lines_by_tab(family)["ses_a"]                  # no claude, memo working
    running_claude(family, "ses_a", "busy")
    assert "報告なしで" not in lines_by_tab(family)["ses_a"]                  # answering
    running_claude(family, "ses_b", "idle", 2)
    assert "報告なしで" not in lines_by_tab(family)["ses_b"]                  # waiting, but its memo says done


def test_a_working_child_with_claude_answering_is_not_counted_as_quiet(family):
    running_claude(family, "ses_a", "busy")
    family.run("children", "--summary")
    assert "children: 2 (作業中 1 / 完了 1 / 詰まり 0 / 静か 0)" in family.out


def test_a_working_child_without_claude_is_not_counted_as_quiet(family):
    family.run("children", "--summary")
    assert "children: 2 (作業中 1 / 完了 1 / 詰まり 0 / 静か 0)" in family.out


def test_outside_a_pwa_tab_children_says_unknown(family):
    assert family.run("children", "--summary", PWA_SID="") == 0
    assert "children: UNKNOWN" in family.out


def test_report_is_only_for_children_and_changes_the_note_only_when_it_arrives(family, tmp_path):
    result = tmp_path / "result.txt"
    result.write_text("直しました。 branch は feature/parser\n", encoding="utf-8")
    note = family.agent / "pages/ses_a/memo.md"
    assert family.run("report", "done", str(result)) == 1 and "子のタブ" in family.err

    family.backend.answers["send"] = 403
    assert family.run("report", "done", str(result), PWA_SID="ses_a", AGENT_CHILD="1", PWA_NOTE=str(note)) == 1
    assert "- 状態: 作業中" in note.read_text(encoding="utf-8")

    family.backend.answers.clear()
    assert family.run("report", "done", str(result), PWA_SID="ses_a", AGENT_CHILD="1", PWA_NOTE=str(note)) == 0
    [call] = family.backend.called("POST", "/agent-messages")
    assert call["form"]["to"] == "ses_parent" and call["form"]["from"] == "ses_a"
    assert "(完了)" in call["form"]["text"] and "feature/parser" in call["form"]["text"]
    assert "- 状態: 完了" in note.read_text(encoding="utf-8")


def test_a_report_marks_the_memo_before_it_is_sent_so_the_parent_s_next_work_is_not_overwritten(family, tmp_path):
    result = tmp_path / "result.txt"
    result.write_text("done\n", encoding="utf-8")
    note = family.agent / "pages/ses_a/memo.md"
    seen: list[str] = []

    def parent_answers_at_once() -> None:
        seen.append(note.read_text(encoding="utf-8"))
        note.write_text(seen[0].replace("- 状態: 完了", "- 状態: 作業中"), encoding="utf-8")    # what the backend does
    family.backend.on_send = parent_answers_at_once
    assert family.run("report", "done", str(result), PWA_SID="ses_a", AGENT_CHILD="1", PWA_NOTE=str(note)) == 0
    assert "- 状態: 完了" in seen[0]
    assert "- 状態: 作業中" in note.read_text(encoding="utf-8")


def test_a_report_that_was_not_sent_puts_the_state_back_unless_it_was_set_meanwhile(family, tmp_path):
    result = tmp_path / "result.txt"
    result.write_text("done\n", encoding="utf-8")
    note = family.agent / "pages/ses_a/memo.md"
    before = note.read_text(encoding="utf-8")
    family.backend.answers["send"] = 403
    assert family.run("report", "stuck", str(result), PWA_SID="ses_a", AGENT_CHILD="1", PWA_NOTE=str(note)) == 1
    assert note.read_text(encoding="utf-8") == before

    # a state set by someone else meanwhile is left alone
    family.backend.on_send = lambda: note.write_text(before + "\n- 追記\n", encoding="utf-8")
    assert family.run("report", "stuck", str(result), PWA_SID="ses_a", AGENT_CHILD="1", PWA_NOTE=str(note)) == 1
    assert note.read_text(encoding="utf-8") == before + "\n- 追記\n"

    # a line added to the memo meanwhile is kept when the state is put back
    note.write_text(before, encoding="utf-8")
    family.backend.on_send = lambda: note.write_text(note.read_text(encoding="utf-8") + "\n- 追記\n", encoding="utf-8")
    assert family.run("report", "stuck", str(result), PWA_SID="ses_a", AGENT_CHILD="1", PWA_NOTE=str(note)) == 1
    assert note.read_text(encoding="utf-8") == before + "\n- 追記\n"


def test_a_child_started_before_memos_moved_reports_into_the_memo_children_reads(family, tmp_path):
    """A child started with the old `PWA_NOTE` (whose memo has since moved to `pages/`) still marks the memo that
    `children` and `close` read."""
    result = tmp_path / "result.txt"
    result.write_text("done\n", encoding="utf-8")
    stale = family.agent / "notes/ses_a.md"
    assert family.run("report", "done", str(result), PWA_SID="ses_a", AGENT_CHILD="1", PWA_NOTE=str(stale)) == 0
    assert "- 状態: 完了" in (family.agent / "pages/ses_a/memo.md").read_text(encoding="utf-8")
    assert not stale.exists()
    family.run("children")
    assert "完了" in family.out


def test_close_closes_only_my_finished_children_unless_forced(family):
    assert family.run("close", "ses_other") == 1 and "このタブが立てた子ではありません" in family.err
    assert family.backend.called("DELETE", "/sessions/ses_other") == []
    assert family.run("close", "ses_a") == 1 and "まだ作業中" in family.err
    assert family.backend.called("DELETE", "/sessions/ses_a") == []
    assert family.run("close", "ses_b") == 0
    # the backend clears the memo when it closes a child (= `terminal/child_folder.py`); the command only asks it to
    assert family.backend.called("DELETE", "/sessions/ses_b")
    assert family.run("close", "ses_a", "--force") == 0 and family.backend.called("DELETE", "/sessions/ses_a")


def test_a_deck_fork_mark_is_split_as_the_backend_splits_it():
    from backend.deck.doors import fork_door, refusal
    spec = importlib.util.spec_from_file_location("tabs_cli", TABS)
    tabs_cli = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tabs_cli)
    for mark in ("personal:116", "a:b:7", "personal:", ":7", "personal", "personal:x", fork_door.fork_mark("book", 3)):
        assert tabs_cli.split_fork_mark(mark) == fork_door.split_fork_mark(mark), mark
    assert set(tabs_cli.CLOSED_ROW_STATES) == {state.value for state in fork_door.CLOSED_STATES}
    assert tabs_cli.ROW_GONE_CODE == refusal._NOT_FOUND["not_found"]


@pytest.fixture
def forks(family):
    """Forks of this tab, each holding one row of the book `personal`: 11 done, 12 cancelled, 13 doing, 14 gone from the book.
    `ses_fork` has no mark (= not made by Deck); `ses_other_fork` is another tab's."""
    family.backend.tabs += [
        {"id": f"ses_fork_{row}", "title": "fork", "child": False, "parent_id": "ses_parent", "deck_fork": f"personal:{row}"}
        for row in (11, 12, 13, 14)]
    family.backend.tabs.append({"id": "ses_other_fork", "title": "fork", "child": False, "parent_id": "ses_someone",
                                "deck_fork": "personal:11"})
    family.backend.tabs.append({"id": "ses_fork", "title": "fork", "child": False, "parent_id": "ses_parent"})
    family.backend.deck_rows = {("personal", 11): "done", ("personal", 12): "cancelled", ("personal", 13): "doing"}
    return family


def test_close_closes_a_deck_fork_whose_row_is_closed_or_gone(forks):
    for fork in ("ses_fork_11", "ses_fork_12", "ses_fork_14"):
        assert forks.run("close", fork) == 0 and forks.backend.called("DELETE", f"/sessions/{fork}"), fork
    assert forks.run("close", "ses_fork_11") == 0 and "(fork: 行 personal#11 done)" in forks.out


def test_close_refuses_a_deck_fork_whose_row_is_open_unless_forced(forks):
    assert forks.run("close", "ses_fork_13") == 1
    assert "personal#13" in forks.err and "答えを受け取ってから閉じるか、 --force" in forks.err
    assert forks.backend.called("DELETE", "/sessions/ses_fork_13") == []
    assert forks.run("close", "ses_fork_13", "--force") == 0 and forks.backend.called("DELETE", "/sessions/ses_fork_13")


def test_close_keeps_a_deck_fork_whose_row_cannot_be_read_unless_forced(forks):
    forks.backend.answers["deck"] = 403
    assert forks.run("close", "ses_fork_11") == 1 and "personal#11" in forks.err and "--force" in forks.err
    assert forks.backend.called("DELETE", "/sessions/ses_fork_11") == []
    assert forks.run("close", "ses_fork_11", "--force") == 0 and forks.backend.called("DELETE", "/sessions/ses_fork_11")


def test_close_refuses_the_fork_of_another_tab_and_a_tab_that_is_neither_a_child_nor_a_deck_fork(forks):
    for tab in ("ses_other_fork", "ses_fork"):
        assert forks.run("close", tab, "--force") == 1 and "このタブが立てた子ではありません" in forks.err, tab
        assert forks.backend.called("DELETE", f"/sessions/{tab}") == []


def test_close_still_holds_a_working_child_when_the_tab_also_has_forks(forks):
    assert forks.run("close", "ses_a") == 1 and "まだ作業中" in forks.err
    assert forks.run("close", "ses_b") == 0 and "(完了)" in forks.out


def test_sleep_puts_only_my_own_children_to_sleep(family):
    assert family.run("sleep", "ses_other") == 1 and "このタブが立てた子ではありません" in family.err
    assert not [c for c in family.backend.calls if c["path"].endswith("/sleep")]
    assert family.run("sleep", "ses_b") == 0 and "眠らせました: ses_b" in family.out
    assert family.backend.called("POST", "/sessions/ses_parent/children/ses_b/sleep")


def test_sleep_names_why_a_child_was_left_awake(family):
    family.backend.answers["sleep"] = 409
    assert family.run("sleep", "ses_b") == 1
    assert "ses_b を眠らせられません: 声の通話の最中です / 起こす予約があります" in family.err


def test_rename_asks_the_parents_own_door(family):
    assert family.run("rename", "ses_b", "Index the people") == 0 and "renamed: ses_b  Index the people" in family.out
    assert family.backend.called("POST", "/sessions/ses_parent/children/ses_b/title")


def test_a_refused_rename_says_why(family):
    family.backend.answers["title"] = 404
    assert family.run("rename", "ses_other", "mine") == 1 and "child_session_not_a_child" in family.err


def test_children_shows_a_sleeping_child_as_asleep(family):
    family.backend.tabs[2]["asleep"] = True
    family.run("children")
    lines = {line.split()[0]: line for line in family.out.splitlines()}
    assert "眠り" in lines["ses_b"] and "Claude なし" in lines["ses_a"]


# --- 起動し直し -------------------------------------------------------------------------

def test_a_child_rolls_over_only_after_writing_what_the_next_conversation_continues_from(family):
    note = family.note("ses_c", "# C\n\n- 状態: 作業中\n\n## 渡された仕事\n\nx\n\n## 引き継ぎ\n\n(まだ無し)\n")
    roll = lambda: family.run("rollover", "continue", PWA_SID="ses_c", AGENT_CHILD="1", PWA_NOTE=str(note))  # noqa: E731
    family.record.write_text("", encoding="utf-8")

    assert roll() == 1 and "タブのメモ" in family.err
    family.used("Edit", note)
    assert roll() == 1 and "が空です" in family.err
    assert not family.backend.called("POST", "/sessions/ses_c/rollover")

    note.write_text("# C\n\n- 状態: 作業中\n\n## 渡された仕事\n\nx\n\n## 引き継ぎ\n\n- test を 3 本足した所まで\n", encoding="utf-8")
    roll()
    [call] = family.backend.called("POST", "/sessions/ses_c/rollover")
    assert "tier=normal" in call["form"]["text"]


# claude の代わりの process: 道具の shell の形 (= Claude Code の shell の snapshot を読む) の子を 1 つ持つ
FAKE_CLAUDE = """
import subprocess, sys, time
shell = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)",
                          "/h/.claude/shell-snapshots/snapshot-zsh-1.sh", "eval 'bash r94-full.sh' < /dev/null"])
print(shell.pid, flush=True)
time.sleep(60)
"""


def test_a_conversation_whose_tools_still_run_commands_is_not_rolled_over(family):
    """会話が終わると Claude Code が道具の裏の命令を止めるので、 走っている間は頼まない。"""
    note = family.note("ses_c", "# C\n\n- 状態: 作業中\n\n## 渡された仕事\n\nx\n\n## 引き継ぎ\n\n- ここまで\n")
    family.record.write_text("", encoding="utf-8")
    family.used("Edit", note)
    claude = subprocess.Popen([sys.executable, "-c", FAKE_CLAUDE], stdout=subprocess.PIPE, text=True)
    try:
        shell = int(claude.stdout.readline())
        roll = lambda pid: family.run("rollover", "continue", PWA_SID="ses_c", AGENT_CHILD="1",  # noqa: E731
                                      PWA_NOTE=str(note), CLAUDE_PID=str(pid))
        assert roll(claude.pid) == 1
        assert not family.backend.called("POST", "/sessions/ses_c/rollover")
        assert "受け付けました" not in family.out
        assert f"pid {shell} (" in family.err and "bash r94-full.sh" in family.err
        assert "nohup <命令> > <log> 2>&1 &" in family.err and "KillShell" in family.err
        # 道具の shell を持たない claude (= 裏の命令が終わった) なら頼む
        roll(shell)
        assert family.backend.called("POST", "/sessions/ses_c/rollover"), family.err
    finally:
        subprocess.run(["pkill", "-P", str(claude.pid)], check=False)
        claude.kill()
        claude.wait()


def test_a_child_started_before_memos_moved_rolls_over_from_the_moved_memo(family):
    note = family.note("ses_c", "# C\n\n- 状態: 作業中\n\n## 渡された仕事\n\nx\n\n## 引き継ぎ\n\n- ここまで\n")
    stale = family.agent / "notes/ses_c.md"
    family.record.write_text("", encoding="utf-8")
    family.used("Edit", note)
    family.run("rollover", "continue", PWA_SID="ses_c", AGENT_CHILD="1", PWA_NOTE=str(stale))
    assert family.backend.called("POST", "/sessions/ses_c/rollover"), family.err


def git(folder: Path, *args: str) -> None:
    # この機械の git の設定 (= 全体の hook の入口) を読まない
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com",
           "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}
    subprocess.run(["git", "-C", str(folder), *args], check=True, capture_output=True, env=env)


def test_a_conversation_rolls_over_once_its_journal_is_written_and_committed(tabs):
    tabs.backend.answers.clear()
    # 繋がらない port の backend: 締めが済んだ時は、 頼みに行く所まで進んで接続で止まる
    run = lambda: tabs.run("rollover", "continue", "--tier", "normal", PWA_PORT="1")  # noqa: E731
    git(tabs.agent.parent, "init", "-q", "--bare", "remote.git")
    git(tabs.agent, "init", "-q", "-b", "master")
    git(tabs.agent, "remote", "add", "origin", str(tabs.agent.parent / "remote.git"))
    journals = tabs.agent / "journal/2026-01-01"
    journals.mkdir(parents=True)
    old, new = journals / "session-01.md", journals / "session-02.md"
    old.write_text("# 前の会話\n\n## 入れ替えの時点\n\n- 前の会話の物\n", encoding="utf-8")
    git(tabs.agent, "add", "-A")
    git(tabs.agent, "commit", "-qm", "init")
    tabs.record.write_text("", encoding="utf-8")

    assert run() == 1 and "まだ起動し直せません" in tabs.err and "journal をまだ書いていない" in tabs.err
    tabs.used("Read", old)
    assert run() == 1 and "journal をまだ書いていない" in tabs.err

    new.write_text("# この会話\n\n## やったこと\n", encoding="utf-8")
    tabs.used("Write", new)
    assert run() == 1 and "## 今の状態と次の 1 手" in tabs.err and "session-02.md" in tabs.err

    new.write_text(new.read_text(encoding="utf-8") + "\n## 入れ替えの時点\n\n- 引き金: 60%\n", encoding="utf-8")
    tabs.used("Edit", new)
    assert run() == 1 and "commit していません" in tabs.err

    git(tabs.agent, "add", str(new))
    git(tabs.agent, "commit", "-qm", "journal")
    # push していなくても、 commit 済みなら backend へ頼みに行く (= push は次の会話の締めが運ぶ)
    assert run() == 1 and "まだ起動し直せません" not in tabs.err and "起動し直せません" in tabs.err

    # 別のタブの書きかけには止められない
    (journals / "session-03.md").write_text("another tab is writing this\n", encoding="utf-8")
    assert run() == 1 and "まだ起動し直せません" not in tabs.err and "起動し直せません" in tabs.err


def test_a_journal_in_a_repo_without_a_remote_needs_only_the_commit(tabs):
    local = tabs.agent / "tiers/local-tier"
    (local / "journal/2026-01-01").mkdir(parents=True)
    git(local, "init", "-q", "-b", "master")
    journal = local / "journal/2026-01-01/session-01.md"
    journal.write_text("# この会話\n\n## 入れ替えの時点\n\n- 引き金: 60%\n", encoding="utf-8")
    tabs.record.write_text("", encoding="utf-8")
    tabs.used("Write", journal)
    run = lambda: tabs.run("rollover", "continue", "--tier", "normal", PWA_PORT="1")  # noqa: E731
    assert run() == 1 and "commit していません" in tabs.err
    git(local, "add", "-A")
    git(local, "commit", "-qm", "journal")
    assert run() == 1 and "まだ起動し直せません" not in tabs.err and "起動し直せません" in tabs.err
    git(local, "remote", "add", "origin", str(tabs.work / "remote.git"))
    assert run() == 1 and "まだ起動し直せません" not in tabs.err and "起動し直せません" in tabs.err


# --- 一覧の伏せ方 -----------------------------------------------------------------------

GUARD_SCAN = Path.home() / ".git-hooks/scanners/corpus-scan.py"


@pytest.mark.skipif(not GUARD_SCAN.is_file(), reason="番人の corpus-scan.py が無い機械")
def test_the_listing_hides_a_tab_working_in_a_boundary_this_tab_does_not_know(tmp_path, monkeypatch):
    home = tmp_path / "home"
    (home / ".git-hooks/scanners").mkdir(parents=True)
    guard, marks = tmp_path / "guard", tmp_path / "marks"
    for folder in (guard, marks, tmp_path / "company/client-a/work", tmp_path / "company/hub", tmp_path / "agent"):
        folder.mkdir(parents=True, exist_ok=True)
    # 照合は自分の実体の在処から部品 (= 置き場の表) を辿るので、 写さずに本物への link を張る (= この機械の
    # `~/.git-hooks/scanners/` と同じ形)。
    (home / ".git-hooks/scanners" / GUARD_SCAN.name).symlink_to(GUARD_SCAN.resolve())
    (guard / "areas.txt").write_text(f"company {tmp_path}/company\nclient-a {tmp_path}/company/client-a\n", encoding="utf-8")
    (marks / "s-client.json").write_text('{"areas": ["client-a"]}', encoding="utf-8")
    (marks / "s-normal.json").write_text('{"areas": []}', encoding="utf-8")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("GUARD_CONFIG_DIR", str(guard))
    monkeypatch.setenv("AREA_GUARD_STATE", str(marks))

    spec = importlib.util.spec_from_file_location("hidden_tabs_listing", HIDDEN_TABS)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    work = tmp_path
    assert module.works_unknown("s-normal", work / "company/client-a/work") is True
    assert module.works_unknown("s-normal", work / "agent") is False
    assert module.works_unknown("s-client", work / "company/client-a/work") is False
    assert module.works_unknown("s-client", work / "company/hub") is False
    assert module.works_unknown(None, work / "agent") is True
    assert module.works_unknown("s-normal", None) is False


# --- 階層のタブ -----------------------------------------------------------------------------------------

def test_open_asks_the_backend_for_the_tier_s_tab_of_this_agent(tabs):
    assert tabs.run("open", "tiers/B") == 0
    [call] = tabs.backend.called("POST", "/tier-tabs")
    assert call["form"] == {"agent_dir": str(tabs.agent), "tier": "tiers/B"}
    assert "置きました: ses_tier (B)" in tabs.out


def test_open_names_the_backend_s_refusal(tabs):
    tabs.backend.answers["tier-tabs"] = 409
    assert tabs.run("open", "tiers/B") == 1
    assert "tier_tab_exists" in tabs.err


def test_the_listing_shows_a_placed_tier_tab_before_its_claude_starts(tabs):
    tabs.backend.tabs = [
        {"id": "ses_parent", "title": "main", "agent_id": "agent_a", "child": False, "parent_id": None},
        {"id": "ses_placed", "title": "P", "agent_id": "agent_a", "child": False, "parent_id": None,
         "tier_tab": "tiers/P"},
        {"id": "ses_theirs", "title": "Q", "agent_id": "agent_b", "child": False, "parent_id": None,
         "tier_tab": "normal"},
        {"id": "ses_hand", "title": "hand", "agent_id": "agent_a", "child": False, "parent_id": None,
         "tier": "tiers/P"},
        {"id": "ses_fresh", "title": "desk", "agent_id": "agent_a", "child": False, "parent_id": None},
    ]
    tabs.backend.local_tabs = [
        {"id": "ses_placed", "reachable": True, "conversation": None},
        {"id": "ses_theirs", "reachable": True, "conversation": None},
        {"id": "ses_hand", "reachable": True, "conversation": "conv-hand"},
        {"id": "ses_fresh", "reachable": False, "conversation": None},
    ]
    assert tabs.run("list") == 0
    lines = {line.split()[0]: line for line in tabs.out.splitlines() if line.strip()}
    assert lines["ses_placed"].split("  ") == ["ses_placed", "tiers/P", "口座=personal", "未起動", "境界=なし", "P"]
    assert lines["ses_theirs"].split("  ")[1] == "別の agent"
    # a tab the operator opened, with no claude right now, is told apart from a tab that does not exist
    assert lines["ses_hand"].split("  ") == ["ses_hand", "tiers/P", "口座=personal", "未起動", "境界=なし", "hand"]
    # no tier: where it works cannot be checked, so its name stays hidden
    assert lines["ses_fresh"].split("  ") == ["ses_fresh", "別の境界", "口座=personal", "起こせない", "境界=なし", "(別の境界のタブ)"]


def test_the_listing_tells_a_tab_put_to_sleep_from_one_that_never_started(tabs):
    tabs.backend.tabs = [
        {"id": "ses_parent", "title": "main", "agent_id": "agent_a", "child": False, "parent_id": None},
        {"id": "ses_nap", "title": "nap", "agent_id": "agent_a", "child": False, "parent_id": None, "tier": "tiers/P"},
        {"id": "ses_new", "title": "new", "agent_id": "agent_a", "child": False, "parent_id": None, "tier": "tiers/P"},
    ]
    tabs.backend.local_tabs = [
        {"id": "ses_nap", "reachable": True, "conversation": "conv-nap", "asleep": True},
        {"id": "ses_new", "reachable": True, "conversation": None, "asleep": False},
    ]
    assert tabs.run("list") == 0
    lines = {line.split()[0]: line for line in tabs.out.splitlines() if line.strip()}
    assert lines["ses_nap"].split("  ")[3] == "眠り"
    assert lines["ses_new"].split("  ")[3] == "未起動"


def test_the_listing_shows_the_tabs_of_another_machine_with_their_state_whether_or_not_claude_runs(tabs):
    tabs.backend.tabs = [{"id": "ses_parent", "title": "main", "agent_id": "agent_a", "child": False, "parent_id": None}]
    tabs.backend.peers = [{"name": "company", "error": None, "tabs": [
        {"id": "ses_busy", "title": "builder", "running": True, "status": "busy", "asleep": False},
        {"id": "ses_nap", "title": "番人", "running": True, "status": None, "asleep": True},
        {"id": "ses_new", "title": "fresh", "running": True, "status": None, "asleep": False},
        {"id": "ses_dead", "title": "stuck", "running": False, "status": None, "asleep": False}]}]
    assert tabs.run("list") == 0
    other = [line.split("  ") for line in tabs.out.splitlines() if line.startswith("company:")]
    assert other == [["company:ses_busy", "別の機械", "busy", "builder"], ["company:ses_nap", "別の機械", "眠り", "番人"],
                     ["company:ses_new", "別の機械", "未起動", "fresh"], ["company:ses_dead", "別の機械", "起こせない", "stuck"]]


def test_the_listing_puts_the_reason_ahead_of_a_machine_this_tab_may_not_message(tabs):
    tabs.backend.tabs = [{"id": "ses_parent", "title": "main", "agent_id": "agent_a", "child": False, "parent_id": None}]
    tabs.backend.peers = [{"name": "home", "error": None, "refusal": "why", "tabs": [
        {"id": "ses_far", "title": "notes", "running": True, "status": "busy", "asleep": False}]}]
    assert tabs.run("list") == 0
    other = [line for line in tabs.out.splitlines() if line.startswith("home:")]
    assert other == ["home:  別の機械  why", "home:ses_far  別の機械  busy  notes"]


def test_the_listing_shows_an_api_tab_with_the_state_api_no_tier_and_its_name_as_it_is(tabs):
    tabs.backend.tabs = [
        {"id": "ses_parent", "title": "main", "agent_id": "agent_a", "child": False, "parent_id": None},
        {"id": "api_support-bot", "title": "Support bot", "agent_id": "agent_a", "kind": "api", "account_id": "api",
         "child": False, "parent_id": None, "tier": None, "asleep": False, "context_tokens": 12300},
    ]
    assert tabs.run("list") == 0
    lines = {line.split()[0]: line for line in tabs.out.splitlines() if line.strip()}
    # no tier means no hiding of its name, and no "cannot be woken": it has no Claude to wake
    assert lines["api_support-bot"].split("  ") == ["api_support-bot", "-", "口座=api", "API", "境界=なし", "Support bot"]
    assert tabs.backend.called("GET", "/agent-messages/local-tabs")          # the list of the other tabs is read as before


def test_the_listing_shows_only_the_account_a_sleeping_tab_wakes_on(tabs):
    asleep = {"agent_id": "agent_a", "child": False, "parent_id": None, "tier": "tiers/P"}
    tabs.backend.tabs = [
        {"id": "ses_parent", "title": "main", "agent_id": "agent_a", "child": False, "parent_id": None},
        {**asleep, "id": "ses_back", "title": "back", "account_id": "personal", "account_on_wake": "work"},
        {**asleep, "id": "ses_same", "title": "same", "account_id": "work", "account_on_wake": "work"},
        {**asleep, "id": "ses_awake", "title": "awake", "account_id": "personal", "account_on_wake": None},
        {**asleep, "id": "ses_old", "title": "old", "account_id": "personal"},
    ]
    assert tabs.run("list") == 0
    cells = {line.split()[0]: line.split("  ")[2] for line in tabs.out.splitlines() if line.strip()}
    assert cells["ses_back"] == "口座=work"                 # not the account it last ran on
    assert cells["ses_same"] == "口座=work"
    assert cells["ses_awake"] == "口座=personal"
    assert cells["ses_old"] == "口座=personal"              # a backend that does not say: as before


# --- 外向きの名前 (= 番人が見せてよいと答えた、 伏せたタブの階層の名前) ---------------------------------------------

FAKE_GUARD = '''
import json
import sys
import time
from pathlib import Path

here = Path(__file__).parent
with (here / "calls.log").open("a", encoding="utf-8") as log:
    log.write(json.dumps(sys.argv[1:]) + "\\n")
if "--roles" not in sys.argv:
    sys.exit(2)
config = json.loads((here / "roles.json").read_text(encoding="utf-8"))
time.sleep(config.get("sleep_sec", 0))
if config.get("exit_code"):
    sys.exit(config["exit_code"])
for name, folder in config["roles"].items():
    print(f"{name}\\t{folder}")
if config.get("junk"):
    print("a line without a tab")
'''

# 番人の境界の照合の作り物: 秘密の境界の中で働くタブを、 このタブの知らない境界のタブにする
FAKE_SCAN = '''
from pathlib import Path


def load_areas():
    return {"secret": [Path(root) for root in %r]}


def unknown_areas(read, areas):
    return ["secret"]
'''


class OutwardNamesWorld:
    """外向きの名前の試験の舞台: 見る側のタブ (= 動いている claude 付き) と、 秘密の境界の folder 2 つ、 見える folder 2 つ。"""

    def __init__(self, tabs: Tabs):
        self.tabs = tabs
        self.folder = {name: tabs.agent / "tiers" / name for name in ("B", "C", "D", "Open")}
        for folder in self.folder.values():
            folder.mkdir(parents=True)
        sessions = tabs.home / ".claude/sessions"
        sessions.mkdir(parents=True)
        (sessions / "1.json").write_text(json.dumps({
            "tmux": "pwa-ses_parent:0", "sessionId": "viewer-conv", "pid": os.getpid(), "cwd": str(tabs.agent), "status": "idle"}),
            encoding="utf-8")
        self.guard = tabs.home / ".git-hooks/agent-hooks/claude-code"
        scanners = tabs.home / ".git-hooks/scanners"
        scanners.mkdir(parents=True)
        (scanners / "corpus-scan.py").write_text(FAKE_SCAN % [str(self.folder["B"]), str(self.folder["C"])], encoding="utf-8")
        self.put()

    def put(self, *rows: dict) -> None:
        """backend の一覧に、 見る側のタブと `rows` を並べる。 row は {"id", "title", "tier_tab" か "tier"}。"""
        base = {"child": False, "parent_id": None, "agent_id": "agent_a"}
        self.tabs.backend.tabs = [{**base, "id": "ses_parent", "title": "main"}, *({**base, **row} for row in rows)]
        self.tabs.backend.local_tabs = [{"id": row["id"], "reachable": True, "conversation": None} for row in rows]

    def install_guard(self, roles: dict[str, str], **config: object) -> None:
        """作り物の番人を置く。 `roles` は外向きの名前 → folder (= 番人の `--roles` の答え)。 `config` は sleep_sec・exit_code・junk。"""
        self.guard.mkdir(parents=True, exist_ok=True)
        (self.guard / "peers.py").write_text(FAKE_GUARD, encoding="utf-8")
        (self.guard / "roles.json").write_text(json.dumps({"roles": roles, **config}), encoding="utf-8")

    def asked(self) -> list[list[str]]:
        log = self.guard / "calls.log"
        return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()] if log.is_file() else []

    def roles_asked(self) -> list[list[str]]:
        return [call for call in self.asked() if "--roles" in call]


@pytest.fixture
def world(tabs):
    return OutwardNamesWorld(tabs)


def listed(tabs: Tabs) -> dict[str, list[str]]:
    assert tabs.run("list") == 0, tabs.err
    return {line.split("  ")[0]: line.split("  ") for line in tabs.out.splitlines() if line.strip()}


def test_the_listing_names_a_hidden_tab_by_its_outward_name_only_when_its_folder_is_that_name_s(world):
    world.put({"id": "ses_b", "title": "client B", "tier_tab": "tiers/B"},
              {"id": "ses_c", "title": "client C", "tier_tab": "tiers/C"},
              {"id": "ses_open", "title": "Open", "tier_tab": "tiers/Open"})
    world.install_guard({"role-b": str(world.folder["B"]), "role-open": str(world.folder["Open"])})
    lines = listed(world.tabs)
    # a hidden tab keeps the hidden tier; its name cell is the outward name itself
    assert lines["ses_b"][1:] == ["別の境界", "口座=personal", "未起動", "境界=なし", "role-b"]
    # another folder: the name does not apply
    assert lines["ses_c"][1:] == ["別の境界", "口座=personal", "未起動", "境界=なし", "(別の境界のタブ)"]
    # a tab that is not hidden shows its own name, even in the folder of an outward name
    assert lines["ses_open"][1:] == ["tiers/Open", "口座=personal", "未起動", "境界=なし", "Open"]
    # the guard is asked once, with the viewer's folder and claude session
    assert world.roles_asked() == [["--roles", "--folder", str(world.tabs.agent), "--session", "viewer-conv"]]


def test_the_listing_keeps_a_running_tab_in_the_folder_the_backend_remembers_when_its_conversation_names_a_gone_one(world):
    """A folder renamed after a conversation began (= `cpc retier`) leaves the old name in the conversation's first
    message, which is never rewritten: the backend's tier is the one that moved."""
    tabs = world.tabs
    for number, (tab, handed) in enumerate((("ses_renamed", "tiers/old/tiers/Open"), ("ses_kept", "tiers/D")), start=2):
        conversation = f"conv-{tab}"
        (tabs.home / f".claude/sessions/{number}.json").write_text(json.dumps({
            "tmux": f"pwa-{tab}:0", "sessionId": conversation, "pid": os.getpid(), "cwd": str(tabs.agent),
            "status": "idle"}), encoding="utf-8")
        first = {"type": "user", "message": {"content": f"<child-start>\ntier={handed}\n</child-start>"}}
        (tabs.home / f".claude/projects/-agent/{conversation}.jsonl").write_text(json.dumps(first) + "\n", encoding="utf-8")
    world.put({"id": "ses_renamed", "title": "R", "tier": "tiers/Open"}, {"id": "ses_kept", "title": "K", "tier": "tiers/Open"})
    lines = listed(tabs)
    assert lines["ses_renamed"][1:] == ["tiers/Open", "口座=personal", "idle", "境界=なし", "R"]
    # a conversation whose folder is still there keeps what it names, even when the backend remembers another
    assert lines["ses_kept"][1] == "tiers/D"
    assert "引き継いだ階層が見つかりません" not in tabs.err


def test_capacity_hides_the_heavy_bundles_of_the_tabs_the_listing_hides_with_the_same_cells(world):
    world.put({"id": "ses_b", "title": "client B", "tier_tab": "tiers/B"},
              {"id": "ses_c", "title": "client C", "tier_tab": "tiers/C"},
              {"id": "ses_open", "title": "Open", "tier_tab": "tiers/Open"})
    world.install_guard({"role-b": str(world.folder["B"])})
    busy = [{"pid": 500 + index, "parent_pid": 1, "group_id": 500 + index, "cpu_percent": 90.0 - index,
             "rss_kb": 1024, "elapsed_seconds": 600, "name": "python3", "command": f"python3 {tab}-secret-run.py",
             "tab": tab, "parent_tab": None} for index, tab in enumerate(("ses_b", "ses_c", "ses_open"))]
    sample = world.tabs.work / "sample.json"
    sample.write_text(json.dumps({"load": [1.0, 1.0, 1.0], "cores": 8, "processes": busy,
                                  "cwds": {"500": str(world.folder["B"]), "501": str(world.folder["C"]),
                                           "502": str(world.folder["Open"])}}), encoding="utf-8")
    lines = listed(world.tabs)
    assert world.tabs.run("capacity", "--json", CPC_LOAD_SAMPLE_FILE=str(sample),
                          CPC_DATA_DIR=str(world.tabs.work)) == 0, world.tabs.err
    top = {entry["tab"]: entry for entry in json.loads(world.tabs.out)["machine_load"]["top"]}
    for tab in ("ses_b", "ses_c"):
        assert [top[tab]["tier"], top[tab]["name"]] == [lines[tab][1], lines[tab][-1]]
        assert top[tab]["cwd"] is None and top[tab]["command"] is None
    assert top["ses_b"]["name"] == "role-b" and top["ses_c"]["name"] == "(別の境界のタブ)"
    assert top["ses_open"]["command"] == "python3 ses_open-secret-run.py" and top["ses_open"]["tier"] != "別の境界"


def test_the_listing_compares_the_outward_name_folder_by_its_real_path(world):
    world.put({"id": "ses_b", "title": "client B", "tier_tab": "tiers/B"})
    (world.tabs.work / "link").symlink_to(world.folder["B"])
    world.install_guard({"role-b": str(world.tabs.work / "link")})
    assert listed(world.tabs)["ses_b"][-1] == "role-b"


@pytest.mark.parametrize("guard", ["missing", "old", "failing", "junk"])
def test_without_an_answer_from_the_guard_the_listing_stays_as_it_was(world, guard):
    world.put({"id": "ses_b", "title": "client B", "tier_tab": "tiers/B"})
    if guard == "old":
        world.install_guard({}, exit_code=2)
    elif guard == "failing":
        world.install_guard({"role-b": str(world.folder["B"])}, exit_code=1)
    elif guard == "junk":
        world.install_guard({}, junk=True)
    lines = listed(world.tabs)
    assert lines["ses_b"][1:] == ["別の境界", "口座=personal", "未起動", "境界=なし", "(別の境界のタブ)"]


def load_hidden_tabs_module():
    spec = importlib.util.spec_from_file_location("hidden_tabs_outward_names", HIDDEN_TABS)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_a_guard_that_does_not_answer_in_time_gives_no_outward_names(world, monkeypatch):
    world.install_guard({"role-b": str(world.folder["B"])}, sleep_sec=30)
    monkeypatch.setenv("HOME", str(world.tabs.home))
    module = load_hidden_tabs_module()
    monkeypatch.setattr(module, "OUTWARD_NAMES_TIMEOUT_SEC", 1)
    assert module.ask_outward_names(world.tabs.agent, "viewer-conv") == {}


def test_the_outward_names_come_back_by_name_with_real_folders_and_without_a_session_when_it_is_unknown(world, monkeypatch):
    world.install_guard({"role-b": str(world.folder["B"])}, junk=True)
    monkeypatch.setenv("HOME", str(world.tabs.home))
    module = load_hidden_tabs_module()
    assert module.ask_outward_names(world.tabs.agent, None) == {"role-b": str(world.folder["B"])}
    assert world.roles_asked() == [["--roles", "--folder", str(world.tabs.agent)]]
    assert module.ask_outward_names(None, "viewer-conv") == {}


def sent_to(tabs: Tabs) -> list[str]:
    return [call["form"]["to"] for call in tabs.backend.called("POST", "/agent-messages")]


def send(tabs: Tabs, to: str) -> int:
    body = tabs.work / "body.md"
    body.write_text("hello", encoding="utf-8")
    return tabs.run("send", to, str(body))


def test_a_tab_id_is_sent_as_it_is_without_asking_the_guard(world):
    world.put({"id": "ses_b", "title": "role-b", "tier_tab": "tiers/B"})
    world.install_guard({"role-b": str(world.folder["B"])})
    assert send(world.tabs, "ses_b") == 0
    assert sent_to(world.tabs) == ["ses_b"]
    assert world.roles_asked() == []


def test_a_message_kept_for_a_stopped_tab_says_so_instead_of_delivered(world):
    world.put({"id": "ses_b", "title": "role-b", "tier_tab": "tiers/B"})
    world.tabs.backend.answers["send-body"] = {"kept": True}
    assert send(world.tabs, "ses_b") == 0
    assert "預かりました: ses_b" in world.tabs.out and "届きました" not in world.tabs.out


def test_a_message_put_behind_the_kept_ones_of_a_tab_that_may_run_does_not_blame_the_account_line(world):
    world.put({"id": "ses_b", "title": "role-b", "tier_tab": "tiers/B"})
    world.tabs.backend.answers["send-body"] = {"queued": True}
    assert send(world.tabs, "ses_b") == 0
    assert "預かりました: ses_b" in world.tabs.out and "その後ろに付けました" in world.tabs.out
    assert "口座の線" not in world.tabs.out and "届きました" not in world.tabs.out


def test_a_message_kept_while_a_window_is_open_says_so_instead_of_delivered(world):
    world.put({"id": "ses_b", "title": "role-b", "tier_tab": "tiers/B"})
    world.tabs.backend.answers["send-body"] = {"held": "window"}
    assert send(world.tabs, "ses_b") == 0
    assert "預かりました: ses_b" in world.tabs.out and "窓が閉じたら届けます" in world.tabs.out
    assert "届きました" not in world.tabs.out


def test_a_message_kept_for_a_machine_that_does_not_answer_says_so_with_the_reason(world):
    world.put({"id": "ses_b", "title": "role-b", "tier_tab": "tiers/B"})
    world.tabs.backend.answers["send-body"] = {
        "outbox": True, "reason": "peer_offline", "message": "home の機械は tailnet に出ていません。 眠っているか、 電源か網が落ちています"}
    assert send(world.tabs, "ses_b") == 0
    assert "預かりました: ses_b" in world.tabs.out
    assert "相手の機械が戻ったら届けます: home の機械は tailnet に出ていません" in world.tabs.out
    assert "届きました" not in world.tabs.out and "口座の線" not in world.tabs.out


def test_a_message_the_other_machine_had_already_says_it_was_not_typed_again(world):
    world.put({"id": "ses_b", "title": "role-b", "tier_tab": "tiers/B"})
    world.tabs.backend.answers["send-body"] = {"duplicate": True}
    assert send(world.tabs, "ses_b") == 0
    assert "届きました: ses_b" in world.tabs.out and "既に届いていた" in world.tabs.out


def test_each_run_of_send_gives_the_message_a_new_id_of_32_hex_digits(world):
    world.put({"id": "ses_b", "title": "role-b", "tier_tab": "tiers/B"})
    ids = []
    for _ in range(2):
        assert send(world.tabs, "ses_b") == 0
        [call] = world.tabs.backend.called("POST", "/agent-messages")   # the log is emptied at each run
        ids.append(call["form"]["message_id"])
    first, second = ids
    assert re.fullmatch(r"[0-9a-f]{32}", first) and first != second


def test_an_outward_name_goes_to_the_only_tab_working_in_its_folder(world):
    world.put({"id": "ses_b", "title": "client B", "tier_tab": "tiers/B"}, {"id": "ses_c", "title": "client C", "tier_tab": "tiers/C"})
    world.install_guard({"role-b": str(world.folder["B"])})
    assert send(world.tabs, "role-b") == 0
    assert sent_to(world.tabs) == ["ses_b"]
    assert "届きました: ses_b" in world.tabs.out
    assert len(world.roles_asked()) == 1


def test_an_outward_name_with_several_tabs_goes_to_the_tab_placed_for_its_tier(world):
    world.put({"id": "ses_hand", "title": "hand", "tier": "tiers/B"},
              {"id": "ses_placed", "title": "placed", "tier_tab": "tiers/B"},
              {"id": "ses_child", "title": "child", "tier": "tiers/B", "child": True, "parent_id": "ses_placed"})
    world.install_guard({"role-b": str(world.folder["B"])})
    assert send(world.tabs, "role-b") == 0
    assert sent_to(world.tabs) == ["ses_placed"]


@pytest.mark.parametrize("rows", [
    [{"id": "ses_x", "title": "x", "tier": "tiers/B"}, {"id": "ses_y", "title": "y", "tier": "tiers/B"}],
    [{"id": "ses_x", "title": "x", "tier_tab": "tiers/B"}, {"id": "ses_y", "title": "y", "tier_tab": "tiers/B"}],
], ids=["no placed tab", "two placed tabs"])
def test_an_outward_name_with_several_tabs_and_no_single_placed_one_asks_for_an_id(world, rows):
    world.put(*rows)
    world.install_guard({"role-b": str(world.folder["B"])})
    assert send(world.tabs, "role-b") == 1
    assert "agent_message_ambiguous_receiver" in world.tabs.err
    assert "id で指定してください: ses_x, ses_y" in world.tabs.err
    assert sent_to(world.tabs) == []


def test_an_outward_name_without_a_placed_tab_goes_to_the_only_tab_that_is_not_a_child(world):
    world.put({"id": "ses_hand", "title": "hand", "tier": "tiers/B"},
              {"id": "ses_child", "title": "child", "tier": "tiers/B", "child": True, "parent_id": "ses_hand"})
    world.install_guard({"role-b": str(world.folder["B"])})
    assert send(world.tabs, "role-b") == 0
    assert sent_to(world.tabs) == ["ses_hand"]


def test_two_tabs_that_are_not_children_and_no_placed_tab_say_why_and_leave_out_the_children(world):
    world.put({"id": "ses_x", "title": "x", "tier": "tiers/B"}, {"id": "ses_y", "title": "y", "tier": "tiers/B"},
              {"id": "ses_child", "title": "child", "tier": "tiers/B", "child": True, "parent_id": "ses_x"})
    world.install_guard({"role-b": str(world.folder["B"])})
    assert send(world.tabs, "role-b") == 1
    assert "その階層に置かれたタブがありません" in world.tabs.err
    assert "id で指定してください: ses_x, ses_y" in world.tabs.err
    assert sent_to(world.tabs) == []


def test_an_outward_name_without_a_tab_is_refused_without_the_hint_to_open_one(world):
    world.put({"id": "ses_b", "title": "client B", "tier_tab": "tiers/B"})
    world.install_guard({"role-d": str(world.folder["D"])})
    assert send(world.tabs, "role-d") == 1
    assert "その名前のタブが見つかりません" in world.tabs.err
    assert "tabs open" not in world.tabs.err
    assert sent_to(world.tabs) == []


def test_an_outward_name_that_is_also_the_name_of_a_visible_tab_goes_to_neither(world):
    world.put({"id": "ses_b", "title": "client B", "tier_tab": "tiers/B"},
              {"id": "ses_open", "title": "role-b", "tier_tab": "tiers/Open"})
    world.install_guard({"role-b": str(world.folder["B"])})
    assert send(world.tabs, "role-b") == 1
    assert "agent_message_ambiguous_receiver" in world.tabs.err
    assert "ses_b" in world.tabs.err and "ses_open" in world.tabs.err
    assert sent_to(world.tabs) == []


def test_the_name_of_a_hidden_tab_does_not_stand_in_the_way_of_an_outward_name(world):
    world.put({"id": "ses_b", "title": "client B", "tier_tab": "tiers/B"},
              {"id": "ses_c", "title": "role-b", "tier_tab": "tiers/C"})
    world.install_guard({"role-b": str(world.folder["B"])})
    assert send(world.tabs, "role-b") == 0
    assert sent_to(world.tabs) == ["ses_b"]


def test_a_name_that_is_not_an_outward_name_is_left_to_the_backend(world):
    world.put({"id": "ses_open", "title": "Open", "tier_tab": "tiers/Open"})
    world.install_guard({"role-b": str(world.folder["B"])})
    assert send(world.tabs, "Open") == 0
    assert sent_to(world.tabs) == ["Open"]


def test_without_a_guard_that_knows_outward_names_a_name_is_left_to_the_backend(world):
    world.put({"id": "ses_b", "title": "client B", "tier_tab": "tiers/B"})
    assert send(world.tabs, "role-b") == 0
    assert sent_to(world.tabs) == ["role-b"]
    world.install_guard({}, exit_code=2)
    assert send(world.tabs, "role-b") == 0
    assert sent_to(world.tabs) == ["role-b"]


# --- 仕事を渡さない連絡 ----------------------------------------------------------------

@pytest.mark.parametrize("flags, hands_work, operator_said", [
    ([], None, None),
    (["--no-work"], "false", None),
    (["--operator-said", "--no-work"], "false", "true"),
    (["--no-work", "--operator-said"], "false", "true"),
])
def test_send_says_whether_the_message_hands_work(family, flags, hands_work, operator_said):
    body = family.work / "body.md"
    body.write_text("got it, no reply needed", encoding="utf-8")
    assert family.run("send", "ses_a", str(body), *flags) == 0
    [call] = family.backend.called("POST", "/agent-messages")
    assert call["form"].get("hands_work") == hands_work and call["form"].get("operator_said") == operator_said


@pytest.mark.parametrize("reason, says", [
    ("no_operator_words", "今の作業を始めたのが操作者の発話ではありません"),
    ("other_machine", "別の機械への連絡には付けません"),
    ("boundary_not_read", "送ったタブが読んだ境界を宛先が読んでいないため (本文は届きました)"),
    ("refused", "宛先の境界の語か資料の写しに当たったため (本文は届きました)"),
    ("check_failed", "検査が判定できなかったため (本文は届きました)"),
    ("receiver_unknown", "宛先の会話がまだ始まっていないため (本文は届きました)"),
    # a word this command does not know, as a newer backend may answer, is printed as it is
    ("a_newer_reason", "操作者の発話は付きませんでした: a_newer_reason。"),
])
def test_send_says_why_the_operator_s_words_did_not_go(family, reason, says):
    family.backend.answers["send-body"] = {"operator_said": False, "operator_said_left_out": reason}
    body = family.work / "body.md"
    body.write_text("the title wraps", encoding="utf-8")
    assert family.run("send", "ses_a", str(body), "--operator-said") == 0
    assert "操作者の発話は付きませんでした" in family.out and says in family.out


@pytest.mark.parametrize("flags", [["--no-work", "--no-work"], ["--quiet"]])
def test_send_refuses_a_flag_it_does_not_know_or_one_given_twice(family, flags):
    body = family.work / "body.md"
    body.write_text("x", encoding="utf-8")
    assert family.run("send", "ses_a", str(body), *flags) == 2
    assert family.backend.called("POST", "/agent-messages") == []


# --- failures that carried no code --------------------------------------------------------------------------------


def send_body(family) -> Path:
    body = family.work / "body.md"
    body.write_text("please look", encoding="utf-8")
    return body


@pytest.mark.parametrize("raw", [(500, {}), (502, {"detail": "bad gateway"}), (200, {"ok": False, "reason": "not_ready"}), None])
def test_a_failure_the_backend_gave_no_code_for_says_the_message_may_have_arrived(family, raw):
    family.backend.answers["send-raw"] = raw
    assert family.run("send", "ses_a", str(send_body(family))) == 1
    assert "届いたか確かめられていません [agent_message_unconfirmed]" in family.err
    assert "もう一度送る前に" in family.err
    assert "届いていません" not in family.err.replace("届いたか確かめられていません", "")


def test_a_request_the_backend_turned_down_with_no_code_says_nothing_was_sent(family):
    family.backend.answers["send-raw"] = (422, {"detail": [{"loc": ["body", "to"], "msg": "field required"}]})
    assert family.run("send", "ses_a", str(send_body(family))) == 1
    assert "届いていません [agent_message_not_sent]" in family.err and "何も送っていません" in family.err


def test_a_backend_that_is_not_listening_says_nothing_was_sent(family):
    probe = socket.socket()
    probe.bind(("127.0.0.1", 0))
    closed_port = probe.getsockname()[1]
    probe.close()
    assert family.run("send", "ses_a", str(send_body(family)), PWA_PORT=str(closed_port)) == 1
    assert "届いていません [agent_message_not_sent]" in family.err and "何も送っていません" in family.err


def test_the_backend_s_own_code_is_printed_as_it_is(family):
    family.backend.answers["send"] = 409
    assert family.run("send", "ses_a", str(send_body(family))) == 1
    assert "届いていません [agent_message_refused]: no" in family.err


def test_a_report_the_backend_gave_no_code_for_is_not_a_bare_number(family):
    family.backend.answers["send-raw"] = (500, {})
    family.backend.tabs = [{"id": "ses_parent", "title": "main", "child": True, "parent_id": "ses_up"}]
    report = family.work / "report.md"
    report.write_text("done", encoding="utf-8")
    assert family.run("report", "done", str(report), AGENT_CHILD="1") == 1
    assert "[agent_message_unconfirmed]" in family.err and "[500]" not in family.err


# --- ページの tailnet の URL -----------------------------------------------------------------------------


def test_page_url_prints_the_url_the_backend_makes_for_the_absolute_path(tabs):
    page = tabs.work / "page.html"
    page.write_text("x", encoding="utf-8")
    assert tabs.run("page-url", str(page)) == 0, tabs.err
    assert tabs.out == "https://mac.tailnet.ts.net:8776/agent/page.html\n"
    [asked] = [call for call in tabs.backend.calls if call["path"].startswith("/page-url?")]
    assert parse_qs(urlsplit(asked["path"]).query) == {"path": [str(page)]}


def test_page_url_stops_with_the_backend_s_reason(tabs):
    tabs.backend.answers["page-url"] = 409
    assert tabs.run("page-url", str(tabs.work / "page.html")) == 1
    assert tabs.out == ""
    assert "[page_not_on_tailnet]: not served" in tabs.err
