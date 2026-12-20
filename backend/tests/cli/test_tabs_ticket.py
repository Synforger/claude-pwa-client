"""`tabs ticket`: the words it takes, what it sends, what it prints, and a run of the real command against a stand-in backend."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

import pytest

from backend.cli import ticket

REPO_ROOT = Path(__file__).resolve().parents[3]
TABS = REPO_ROOT / "backend" / "cli" / "tabs.py"


@pytest.fixture
def tab(monkeypatch):
    monkeypatch.setenv("PWA_SID", "ses_a")


class _Calls:
    """A stand-in for the backend's call: what was called, and what it answers."""

    def __init__(self, status=200, body=None) -> None:
        self.status, self.body, self.made = status, body if body is not None else {"ok": True, "id": "home-261119-01", "status": "open"}, []

    def __call__(self, path, form=None, method=None, timeout=None):
        self.made.append((path, form, method, timeout))
        return self.status, self.body


def _file(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return str(path)


def test_show_of_a_ticket_of_the_other_machine_says_whose_it_is(tab, capsys):
    body = {"ok": True, "id": "company-261119-03", "status": "open", "home": "company", "holder": "company:ses_x", "entries": []}
    assert ticket.run(["show", "company-261119-03"], _Calls(body=body)) == 0
    assert capsys.readouterr().out.splitlines()[0] == "票 company-261119-03 (open) (company の機械の票) 持ち主: company:ses_x"


def test_show_reads_with_the_tab_as_the_reader_and_prints_every_line(tab, capsys):
    body = {"ok": True, "id": "home-261119-01", "status": "waiting-operator", "wants": "decide", "holder": "ses_a", "entries": [
        {"kind": "opened", "at": "t1", "tab_title": "client work", "tier": "tiers/AP", "title": "Title", "text": "Request"},
        {"kind": "operator", "at": "t1", "tab_title": "client work", "tier": "tiers/AP", "text": "please"},
        {"kind": "added", "at": "t2", "hidden": True, "text": "読めない境界の書き足し"},
        {"kind": "asked", "at": "t3", "tab_title": "notes", "tier": "", "ask_kind": "decide", "text": "A or B?", "recommend": "A"},
        {"kind": "passed", "at": "t4", "tab_title": "notes", "tier": "", "to": "ses_c", "text": ""}]}
    calls = _Calls(body=body)
    assert ticket.run(["show", "home-261119-01"], calls) == 0
    assert calls.made == [("/tickets/home-261119-01?reader=ses_a", None, "GET", None)]
    out = capsys.readouterr().out
    assert out.startswith("票 home-261119-01 (waiting-operator / 求める物: decide) 持ち主: ses_a")
    assert "--- t1 opened client work (tiers/AP) 「Title」\nRequest" in out
    assert "--- t1 operator 操作者\nplease" in out
    assert "--- t2 読めない境界の書き足し" in out
    assert "--- t3 asked [decide] notes (-)\nA or B?\n\n推奨: A" in out
    assert "--- t4 passed → ses_c notes (-)" in out


@pytest.mark.parametrize("words", [
    [], ["unknown"], ["show"], ["show", "a", "b"],
])
def test_words_that_are_not_a_form_print_the_usage_and_call_nothing(tab, capsys, words):
    calls = _Calls()
    assert ticket.run(words, calls) == 2
    assert calls.made == [] and "tabs ticket show" in capsys.readouterr().err


@pytest.mark.parametrize(("words", "path"), [
    (["new", "Title", "body.txt", "--operator-said"], "/tickets"),
    (["new"], "/tickets"),
    (["add", "home-261119-01", "a.txt", "--waiting", "--due", "2026-12-01"], "/tickets/home-261119-01/entries"),
    (["add"], "/tickets/_/entries"),
    (["withdraw", "home-261119-01", "w.txt"], "/tickets/home-261119-01/withdraw"),
    (["withdraw"], "/tickets/_/withdraw"),
    (["close", "home-261119-01", "c.txt"], "/tickets/home-261119-01/close"),
    (["close"], "/tickets/_/close"),
    (["ask", "home-261119-01", "--kind", "decide", "q.txt", "--urgent"], "/tickets/home-261119-01/asks"),
    (["ask"], "/tickets/_/asks"),
    (["pass", "home-261119-01", "client work"], "/tickets/home-261119-01/pass"),
    (["pass"], "/tickets/_/pass"),
])
def test_the_words_that_wrote_call_the_backend_with_the_sender_only_and_print_what_it_refuses_with(tab, capsys, words, path):
    refused = _Calls(status=410, body={"detail": {"code": "ticket_moved_to_deck", "message": "`tabs deck add` を使ってください"}})
    assert ticket.run(words, refused) == 1
    assert refused.made == [(path, {"from": "ses_a"}, None, None)]
    err = capsys.readouterr().err
    assert err.endswith("[ticket_moved_to_deck]: `tabs deck add` を使ってください\n")
    assert err.startswith(f"tabs: {ticket.HEADINGS[words[0]]} ")


def test_without_a_tab_id_nothing_is_called(monkeypatch, capsys):
    monkeypatch.delenv("PWA_SID", raising=False)
    calls = _Calls()
    assert ticket.run(["show", "home-261119-01"], calls) == 1
    assert calls.made == [] and "PWA_SID" in capsys.readouterr().err


@pytest.mark.parametrize(("word", "heading"), [
    (["show", "id"], "票を読めませんでした"), (["mine"], "持っている票を読めませんでした"),
    (["stays"], "移さずに残した票を読めませんでした"),
])
def test_a_failure_goes_to_stderr_with_the_heading_and_the_code_and_ends_with_1(tab, tmp_path, capsys, word, heading):
    body = {"detail": {"code": "ticket_closed", "message": "その票は閉じています"}}
    words = [str(_file(tmp_path, "f.txt", "x")) if w == "{f}" else w for w in word]
    assert ticket.run(words, _Calls(status=409, body=body)) == 1
    captured = capsys.readouterr()
    assert captured.out == "" and captured.err == f"tabs: {heading} [ticket_closed]: その票は閉じています\n"


@pytest.mark.parametrize("words", [["show", "id"], ["mine"], ["mine", "--unsettled"]])
@pytest.mark.parametrize(("status", "body"), [
    (0, {"detail": {"message": "refused", "may_have_arrived": False}}),
    (0, {"detail": {"message": "timed out", "may_have_arrived": True}}),
    (500, {}),
])
def test_a_command_that_only_reads_never_says_a_ticket_may_have_been_written(tab, capsys, words, status, body):
    """The incident: `tabs ticket mine` was cut by a stop of the backend and printed `[ticket_unconfirmed] HTTP 500 {}`, which
    says a line may be in a ticket; a read changed nothing, and sending it again is what to do."""
    ticket.run(words, _Calls(status=status, body=body))
    err = capsys.readouterr().err
    assert f"[{ticket.NOT_READ_CODE}]" in err and "何も変わっていません" in err and "もう一度打って" in err
    assert "書けている" not in err


@pytest.mark.parametrize(("words", "code"), [
    (["show", "id"], "ticket_backend_stopping"), (["mine"], "ticket_backend_stopping"),
])
def test_the_code_the_backend_answers_at_a_stop_is_printed_as_it_is_with_its_sentence(tab, tmp_path, capsys, words, code):
    body = {"detail": {"code": code, "message": "backend が止まる所です", "params": {"reason": "backend_stopping"}}}
    words = [str(_file(tmp_path, "f.txt", "x")) if w == "{f}" else w for w in words]
    assert ticket.run(words, _Calls(status=503, body=body)) == 1
    assert f"[{code}]: backend が止まる所です\n" in capsys.readouterr().err


# --- mine ---


def _held(*tickets: dict, unreachable=()) -> dict:
    return {"ok": True, "tab": "ses_a", "tickets": list(tickets), "peer_unreachable": list(unreachable)}


def _item(ticket: str = "home-261119-01", **fields) -> dict:
    return {"id": ticket, "title": "Move the title", "status": "open", "source": "self", "due": None, "marks": [], "next": "",
            "last_at": "2026-11-19T01:00:00.000+00:00", "written_since": False, "writable": True, **fields}


def _record(tmp_path, *rows: dict):
    path = tmp_path / "record.jsonl"
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    return path


def test_mine_asks_for_the_tab_with_the_start_of_its_conversation_and_prints_a_line_for_each_moving_ticket(tab, tmp_path, capsys):
    calls = _Calls(body=_held(
        _item(source="operator", marks=["overdue", "idle"], due="2026-11-01", next="plan the move"),
        _item("home-261119-02", status="waiting-operator", source="tab", title=None),
        _item("home-261119-03", status="waiting"), _item("home-261119-04", status="waiting")))
    record = _record(tmp_path, {"type": "summary"}, {"type": "user", "timestamp": "2026-11-21T01:00:00.000Z"},
                     {"type": "assistant", "timestamp": "2026-11-21T02:00:00.000Z"})
    assert ticket.run(["mine"], calls, lambda: record) == 0
    assert calls.made == [("/tickets/held?tab=ses_a&since=2026-11-21T01%3A00%3A00.000Z", None, "GET", None)]
    assert capsys.readouterr().out.splitlines() == [
        "home-261119-01  open  操作者  [overdue idle 期限 2026-11-01]  Move the title — plan the move",
        "home-261119-02  waiting-operator  別のタブ  (題を読めません)",
        "待ち 2 枚: home-261119-03 home-261119-04"]


def test_mine_without_a_record_asks_without_since_and_says_so_when_there_is_nothing(tab, capsys):
    calls = _Calls(body=_held())
    assert ticket.run(["mine"], calls, lambda: None) == 0
    assert calls.made == [("/tickets/held?tab=ses_a", None, "GET", None)]
    assert capsys.readouterr().out == "持っている票はありません\n"


def test_mine_names_a_machine_that_did_not_answer_on_a_line_of_its_own(tab, capsys):
    assert ticket.run(["mine"], _Calls(body=_held(_item(), unreachable=["company"]))) == 0
    assert capsys.readouterr().out.splitlines()[-1] == "company の機械が答えません (= その機械の票は出ていません)"


def test_mine_with_json_prints_what_the_backend_answered(tab, capsys):
    body = _held(_item())
    assert ticket.run(["mine", "--json"], _Calls(body=body)) == 0
    assert json.loads(capsys.readouterr().out) == body


def test_mine_that_fails_goes_to_stderr_with_its_heading_and_ends_with_1(tab, capsys):
    body = {"detail": {"code": "ticket_unknown_sender", "message": "タブが見つかりません"}}
    assert ticket.run(["mine"], _Calls(status=400, body=body)) == 1
    assert capsys.readouterr().err == "tabs: 持っている票を読めませんでした [ticket_unknown_sender]: タブが見つかりません\n"


def test_mine_needs_the_tabs_id(monkeypatch, capsys):
    monkeypatch.delenv("PWA_SID", raising=False)
    calls = _Calls()
    assert ticket.run(["mine"], calls) == 1 and calls.made == [] and "PWA_SID" in capsys.readouterr().err


# --- mine --unsettled ---


def test_unsettled_ends_with_0_and_prints_nothing_when_there_is_none(tab, capsys):
    body = _held(_item(written_since=True), _item("home-261119-02", status="waiting"), _item("home-261119-03", written_since=None),
                 _item("home-261119-04", writable=False), _item("home-261119-05", status="waiting-operator"))
    assert ticket.run(["mine", "--unsettled"], _Calls(body=body)) == 0
    assert capsys.readouterr().out == ""


def test_unsettled_lists_the_open_writable_tickets_the_tab_has_not_written_to_and_ends_with_1(tab, capsys):
    body = _held(_item("home-261119-01", title="Move the title"), _item("home-261119-02", written_since=True),
                 _item("home-261119-03", title=None))
    assert ticket.run(["mine", "--unsettled"], _Calls(body=body)) == 1
    out = capsys.readouterr().out
    assert "  home-261119-01  Move the title\n" in out and "  home-261119-03  (題を読めません)\n" in out
    assert "home-261119-02" not in out and "tabs deck add" in out and "tabs deck set" in out and "tabs ticket show" in out


def test_unsettled_ends_with_3_when_it_could_not_look(tab, capsys):
    assert ticket.run(["mine", "--unsettled"], _Calls(status=0, body={"detail": {"message": "refused"}})) == 3
    assert "[ticket_not_read]" in capsys.readouterr().err


def test_the_start_of_a_conversation_is_the_time_of_the_first_line_that_has_one(tmp_path, capsys):
    record = tmp_path / "record.jsonl"
    record.write_text('{"type": "summary"}\nnot json\n[1]\n{"timestamp": ""}\n{"timestamp": "T1"}\n{"timestamp": "T2"}\n', encoding="utf-8")
    assert ticket.conversation_start(record) == "T1"
    assert ticket.conversation_start(None) is None
    assert ticket.conversation_start(tmp_path / "missing.jsonl") is None
    assert "この会話の記録を読めません" in capsys.readouterr().err


class _Backend:
    """A stand-in backend that answers a read with `{"ok": true, ...}`, a write with `ticket_moved_to_deck`, and remembers each call."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str, dict]] = []
        backend = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _answer(self, form):
                backend.calls.append((self.command, self.path, form))
                moved = self.command == "POST"
                body = json.dumps({"detail": {"code": "ticket_moved_to_deck", "message": "Deck の行に書いてください"}} if moved else
                                  {"ok": True, "id": "home-261119-01", "status": "open", "entries": []}).encode()
                self.send_response(410 if moved else 200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_POST(self):
                length = int(self.headers.get("Content-Length") or 0)
                self._answer(dict(parse_qsl(self.rfile.read(length).decode())))

            def do_GET(self):
                self._answer(dict(parse_qsl(urlsplit(self.path).query)))

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()


def test_the_real_command_reaches_the_backend_through_tabs(tmp_path):
    backend = _Backend()
    try:
        env = {"PATH": os.environ["PATH"], "HOME": str(tmp_path), "PWA_PORT": str(backend.server.server_port),
               "PWA_SID": "ses_a", "PYTHONDONTWRITEBYTECODE": "1"}
        refused = subprocess.run([sys.executable, str(TABS), "ticket", "add", "home-261119-01", "--waiting"], capture_output=True,
                                 text=True, timeout=60, env=env)
        shown = subprocess.run([sys.executable, str(TABS), "ticket", "show", "home-261119-01"], capture_output=True, text=True,
                               timeout=60, env=env)
        misused = subprocess.run([sys.executable, str(TABS), "ticket", "show"], capture_output=True, text=True, timeout=60, env=env)
    finally:
        backend.close()
    assert refused.returncode == 1 and "[ticket_moved_to_deck]: Deck の行に書いてください" in refused.stderr
    assert shown.returncode == 0, shown.stderr
    assert misused.returncode == 2 and "tabs ticket show" in misused.stderr
    assert backend.calls == [("POST", "/tickets/home-261119-01/entries", {"from": "ses_a"}),
                             ("GET", "/tickets/home-261119-01?reader=ses_a", {"reader": "ses_a"})]


def _long_ticket() -> dict:
    """A ticket this tab (ses_a) wrote to twice, with lines of other tabs before and after."""
    line = lambda kind, at, tab, text: {"kind": kind, "at": at, "tab": tab, "tab_title": tab, "tier": "", "text": text}  # noqa: E731
    return {"ok": True, "id": "home-261121-07", "status": "open", "holder": "ses_a", "entries": [
        line("opened", "t1", "ses_b", "The request"), {"kind": "operator", "at": "t1", "text": "please"},
        line("passed", "t2", "ses_b", ""), line("added", "t3", "ses_a", "mine 1"), line("added", "t4", "ses_c", "theirs 1"),
        line("added", "t5", "ses_a", "mine 2"), line("added", "t6", "ses_c", "theirs 2"), line("passed", "t7", "ses_c", "")]}


def test_show_since_mine_keeps_the_request_the_operator_and_what_came_after_this_tab_s_last_line(tab, capsys):
    calls = _Calls(body=_long_ticket())
    assert ticket.run(["show", "home-261121-07", "--since-mine"], calls) == 0
    assert calls.made == [("/tickets/home-261121-07?reader=ses_a", None, "GET", None)]
    out = capsys.readouterr().out
    assert [line.split()[1] for line in out.splitlines() if line.startswith("--- ")] == ["t1", "t1", "t6", "t7"]
    assert "The request" in out and "please" in out and "theirs 2" in out
    assert "mine 2" not in out and "theirs 1" not in out
    assert "4 件は省いています" in out


def test_show_since_mine_of_a_ticket_this_tab_never_wrote_to_is_all_of_it(tab, capsys, monkeypatch):
    monkeypatch.setenv("PWA_SID", "ses_new")
    assert ticket.run(["show", "home-261121-07", "--since-mine"], _Calls(body=_long_ticket())) == 0
    out = capsys.readouterr().out
    assert len([line for line in out.splitlines() if line.startswith("--- ")]) == 8 and "省いています" not in out


def test_stays_reads_what_the_start_left_and_prints_one_line_for_each_ticket_by_code_with_its_status(capsys):
    body = {"ok": True, "judged_at": 1.0,
            "stays": {"outside_boundary": [{"id": "home-1", "status": "closed"}, {"id": "home-2", "status": None}],
                      "opener_removed": [{"id": "home-3", "status": "open"}]}}
    calls = _Calls(body=body)
    assert ticket.run(["stays"], calls) == 0
    assert calls.made == [("/tickets/relocate-stays", None, "GET", None)]
    captured = capsys.readouterr()
    assert captured.out == "opener_removed  home-3  open\noutside_boundary  home-1  closed\noutside_boundary  home-2  -\n"
    assert captured.err == ""


def test_stays_prints_nothing_to_read_when_there_is_none_and_the_whole_answer_with_json(capsys):
    empty = {"ok": True, "stays": {}, "judged_at": None}
    assert ticket.run(["stays"], _Calls(body=empty)) == 0
    captured = capsys.readouterr()
    assert captured.out == "" and "ありません" in captured.err
    assert ticket.run(["stays", "--json"], _Calls(body=empty)) == 0
    assert json.loads(capsys.readouterr().out) == empty


@pytest.mark.parametrize("words", [["stays", "extra"], ["stays", "--other"], ["stays", "--json", "--json"]])
def test_stays_words_that_are_not_a_form_print_the_usage_and_call_nothing(capsys, words):
    calls = _Calls()
    assert ticket.run(words, calls) == 2
    assert calls.made == [] and "tabs ticket stays" in capsys.readouterr().err
