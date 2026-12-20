"""`tabs ticket`: read the requests that crossed tabs before Deck took them over, each kept as one ticket (`docs/reference/tickets.md`).

    tabs ticket show <id> [--since-mine]
                                read the whole ticket by time; a line the guard does not let this tab read is one line saying so.
                                --since-mine leaves out what this tab already wrote and what came before it (= only the lines
                                after this tab's last line, with the first line (the request) and the operator's words always
                                kept), and says how many it left out. A tab that never wrote to the ticket gets all of it
    tabs ticket mine [--json] [--unsettled]
                                the tickets this tab holds that are not closed, one line each (id, state, where it came from,
                                marks, title, next step), the waiting ones counted on one line, and a machine that did not answer
                                named. --json prints what the backend answered. --unsettled lists the open tickets this tab has
                                not written to since its conversation began and that it may write to: it ends with 1 when there
                                are any, 0 and nothing printed when there are none, 3 when it could not look

    tabs ticket stays [--json]  the tickets the backend's start left where they are, for a person to decide (= the tickets it moves
                                at start out of the place outside every boundary, and could not), one line each: the code of the
                                judgement (`outside_boundary`, `opener_removed`, `place_split`, `not_fit`), the id and the
                                ticket's status (`open`, `closed`; `-` when the index has no row of it), two spaces apart.
                                Nothing is printed when there is none (= the words say so on stderr). --json prints what the
                                backend answered

    tabs ticket new | add | ask | pass | withdraw | close ...
                                refused: the backend answers `ticket_moved_to_deck` and names the Deck command that does it now
                                (`tabs deck add`, `tabs deck set`, `tabs deck ask`, `tabs deck answer`, `tabs deck done`), and this
                                prints its sentence as it was given. Nothing else of the line is read

A ticket kept on the other machine (= the machine named at the head of its id) is read with the same commands: this machine's
backend carries `show` to it. A machine that does not answer is `ticket_peer_down` (= try again when it is back).

A backend that is asked to stop answers a command that reads `ticket_backend_stopping`. When no answer with a code came at all,
the command says so: a read changed nothing (`ticket_not_read`).

`tabs.py` reads the command word and hands the rest here with its way of calling the backend and of finding this tab's
conversation record. The sender is the tab's `PWA_SID`. A failure goes to stderr as `tabs: <heading> [<code>]: <reason>` and
the command ends with 1 (`mine --unsettled` ends with 3, since 1 says it found tickets).
"""
from __future__ import annotations

import json
import os
import sys
import urllib.parse
from collections.abc import Callable
from pathlib import Path

from backend.tickets import ticket_headline

#: The words whose door is refused (`ticket_moved_to_deck`): the call carries the sender only, and the backend's sentence is printed
MOVED_WORDS = ("new", "add", "ask", "pass", "withdraw", "close")
#: What `mine --unsettled` ends with when it found open tickets the tab has not written to, and when it could not look
UNSETTLED_FOUND = 1
UNSETTLED_NOT_LOOKED = 3
#: A ticket's state that is set aside (= `mine` counts these on one line) and the one `--unsettled` looks for
WAITING = "waiting"
OPEN = "open"
#: The switch of `show` that leaves out what this tab already wrote and what came before it
SINCE_MINE = "--since-mine"
#: The lines `--since-mine` always keeps: the request and the operator's words
ALWAYS_SHOWN = ("opened", "operator")
#: How `mine` names where a ticket came from, by the backend's `source`
SOURCES = {"operator": "操作者", "tab": "別のタブ", "self": "自分"}
NOT_READ_CODE = "ticket_not_read"
USAGE = (
    "tabs ticket show <id> [--since-mine]\n"
    "       tabs ticket mine [--json] [--unsettled]\n"
    "       tabs ticket stays [--json]"
)
#: The sentence at the head of a failure, per word
HEADINGS = {"show": "票を読めませんでした", "mine": "持っている票を読めませんでした", "stays": "移さずに残した票を読めませんでした", "new": "票を開けませんでした",
            "add": "票に書き足せませんでした", "ask": "票を操作者の前に出せませんでした",
            "withdraw": "操作者への問いを下ろせませんでした", "close": "票を閉じられませんでした", "pass": "票を渡せませんでした"}

#: The backend's call: (path, form, method, timeout) → (HTTP status, JSON body); status 0 when nothing answered
Call = Callable[..., tuple[int, object]]
#: How `tabs.py` finds this tab's conversation record (= the file `mine` reads the start of the conversation from), or None
FindRecord = Callable[[], Path | None]


def run(argv: list[str], call: Call, find_record: FindRecord | None = None) -> int:
    """Run `tabs ticket <word> ...`. → 0, or 1 on a failure, or 2 when the words are not one of the forms above."""
    word, rest = (argv[0], argv[1:]) if argv else ("", [])
    if word == "mine":
        return _mine(rest, call, find_record)
    if word == "stays":
        return _stays(rest, call)
    since_mine = word == "show" and SINCE_MINE in rest
    rest = [w for w in rest if w != SINCE_MINE] if since_mine else rest
    if word != "show" and word not in MOVED_WORDS or word == "show" and len(rest) != 1:
        print(f"使い方: {USAGE}", file=sys.stderr)
        return 2
    sender = os.environ.get("PWA_SID")
    if not sender:
        print("tabs: このタブの id (= PWA_SID) がありません。 PWA のタブの中から打ってください", file=sys.stderr)
        return 1
    if word == "show":
        status, body = call(f"/tickets/{urllib.parse.quote(rest[0], safe='')}?reader={urllib.parse.quote(sender, safe='')}", None, "GET")
    else:
        status, body = call(_moved_path(word, rest), {"from": sender})
    if status == 200 and isinstance(body, dict) and body.get("ok"):
        body = {**body, "now": ticket_headline.headline(body.get("entries") or [], str(body.get("status")))}
        print(_ticket_text(since_mine_of(body, sender) if since_mine else body))
        return 0
    code, message = failure(status, body)
    print(f"tabs: {HEADINGS[word]} [{code}]: {message}", file=sys.stderr)
    return 1


def _moved_path(word: str, rest: list[str]) -> str:
    """The door of a refused word, with the id as typed (any, since the backend refuses before it looks)."""
    ticket = urllib.parse.quote(rest[0], safe="") if rest else "_"
    return {"new": "/tickets", "add": f"/tickets/{ticket}/entries", "ask": f"/tickets/{ticket}/asks", "pass": f"/tickets/{ticket}/pass",
            "withdraw": f"/tickets/{ticket}/withdraw", "close": f"/tickets/{ticket}/close"}[word]


def _split(words: list[str], switches: tuple[str, ...]) -> tuple[list[str], set[str]] | None:
    """`words` as (the words that are no option, the `switches` given), the options in any order. None for an option that is not
    one of them or one given twice."""
    plain: list[str] = []
    on: set[str] = set()
    for word in words:
        if word in switches and word not in on:
            on.add(word)
        elif word.startswith("--"):
            return None
        else:
            plain.append(word)
    return plain, on


def conversation_start(record: Path | None) -> str | None:
    """The time of the first line of this tab's conversation record that has one (= when the conversation began), as the record
    writes it; None when there is no record or no line with a time. `mine` gives it as `since`."""
    if record is None:
        return None
    try:
        with record.open(encoding="utf-8") as lines:
            for line in lines:
                try:
                    stamp = json.loads(line).get("timestamp")
                except (ValueError, AttributeError):
                    continue
                if isinstance(stamp, str) and stamp:
                    return stamp
    except OSError as error:
        print(f"tabs: この会話の記録を読めません ({record}): {error.strerror}", file=sys.stderr)
    return None


def _held_path(sender: str, since: str | None) -> str:
    query = f"tab={urllib.parse.quote(sender, safe='')}" + (f"&since={urllib.parse.quote(since, safe='')}" if since else "")
    return f"/tickets/held?{query}"


def unsettled_of(body: dict) -> list[dict]:
    """The tickets of an answer of `/tickets/held` that a restart would drop: open, not written to by this tab since its
    conversation began (`written_since` false; null, no `since`, is not false) and writable by it."""
    return [ticket for ticket in body.get("tickets") or []
            if ticket.get("status") == OPEN and ticket.get("written_since") is False and ticket.get("writable") is True]


def unsettled_text(tickets: list[dict]) -> str:
    """What is said of tickets this tab has not written to: each one's id and title, and where its work goes now."""
    lines = [f"  {ticket['id']}  {ticket.get('title') or '(題を読めません)'}" for ticket in tickets]
    return "\n".join([
        "この会話がまだ書き足していない、 動いている票があります (= 票は読むだけの記録になり、 書く口は畳みました):", *lines,
        "続きは Deck の行に書いてください (`tabs deck add` で行を作り、 `tabs deck set` で進みを書きます)。 票は `tabs ticket show <id>` で読めます"])


def _mine(rest: list[str], call: Call, find_record: FindRecord | None) -> int:
    """`tabs ticket mine [--json] [--unsettled]` (see the head of this file)."""
    split = _split(rest, ("--json", "--unsettled"))
    if split is None or split[0]:
        print(f"使い方: {USAGE}", file=sys.stderr)
        return 2
    _plain, on = split
    sender = os.environ.get("PWA_SID")
    if not sender:
        print("tabs: このタブの id (= PWA_SID) がありません。 PWA のタブの中から打ってください", file=sys.stderr)
        return 1
    since = conversation_start(find_record() if find_record else None)
    status, body = call(_held_path(sender, since), None, "GET")
    if status != 200 or not isinstance(body, dict) or not body.get("ok"):
        code, message = failure(status, body)
        print(f"tabs: {HEADINGS['mine']} [{code}]: {message}", file=sys.stderr)
        return UNSETTLED_NOT_LOOKED if "--unsettled" in on else 1
    if "--unsettled" in on:
        found = unsettled_of(body)
        if found:
            print(unsettled_text(found))
        return UNSETTLED_FOUND if found else 0
    print(json.dumps(body, ensure_ascii=False, indent=1) if "--json" in on else _mine_text(body))
    return 0


def _stays(rest: list[str], call: Call) -> int:
    """`tabs ticket stays [--json]` (see the head of this file)."""
    split = _split(rest, ("--json",))
    if split is None or split[0]:
        print(f"使い方: {USAGE}", file=sys.stderr)
        return 2
    status, body = call("/tickets/relocate-stays", None, "GET")
    if status != 200 or not isinstance(body, dict) or not body.get("ok"):
        code, message = failure(status, body)
        print(f"tabs: {HEADINGS['stays']} [{code}]: {message}", file=sys.stderr)
        return 1
    if "--json" in split[1]:
        print(json.dumps(body, ensure_ascii=False, indent=1))
        return 0
    stays = body.get("stays") or {}
    lines = [f"{code}  {entry.get('id')}  {entry.get('status') or '-'}" for code in sorted(stays) for entry in stays[code]]
    if lines:
        print("\n".join(lines))
    else:
        print("移さずに残した票はありません", file=sys.stderr)
    return 0


def _mine_line(ticket: dict) -> str:
    """`id  state  where it came from  [marks, due]  title — next step`."""
    marks = [*(ticket.get("marks") or []), *([f"期限 {ticket['due']}"] if ticket.get("due") else [])]
    parts = [str(ticket.get("id")), str(ticket.get("status")), SOURCES.get(str(ticket.get("source")), "?"),
             *([f"[{' '.join(marks)}]"] if marks else []), ticket.get("title") or "(題を読めません)"]
    step = f" — {ticket['next']}" if ticket.get("next") else ""
    return "  ".join(parts) + step


def _mine_text(body: dict) -> str:
    """What `mine` prints: the tickets that are moving (one line each), the waiting ones counted with their ids on one line, and
    each machine that did not answer on one line."""
    tickets = body.get("tickets") or []
    moving = [ticket for ticket in tickets if ticket.get("status") != WAITING]
    waiting = [str(ticket.get("id")) for ticket in tickets if ticket.get("status") == WAITING]
    lines = [_mine_line(ticket) for ticket in moving]
    if waiting:
        lines.append(f"待ち {len(waiting)} 枚: {' '.join(waiting)}")
    lines += [f"{machine} の機械が答えません (= その機械の票は出ていません)" for machine in body.get("peer_unreachable") or []]
    return "\n".join(lines) if lines else "持っている票はありません"


def since_mine_of(body: dict, me: str) -> dict:
    """The ticket with the lines up to this tab's last one left out, the request and the operator's words kept, and the
    number left out in `left_out`. Unchanged when this tab wrote no line."""
    entries = body.get("entries") or []
    last = max((index for index, entry in enumerate(entries) if entry.get("tab") == me), default=None)
    if last is None:
        return body
    kept = [entry for index, entry in enumerate(entries) if index > last or entry.get("kind") in ALWAYS_SHOWN]
    return {**body, "entries": kept, "left_out": len(entries) - len(kept)}


def _ticket_text(body: dict) -> str:
    wants = f" / 求める物: {body['wants']}" if body.get("wants") else ""
    home = f" ({body['home']} の機械の票)" if body.get("home") else ""
    lines = [f"票 {body.get('id')} ({body.get('status')}{wants}){home} 持ち主: {body.get('holder')}"]
    if body.get("now"):
        lines.append(f"今: {body['now']}")
    lines.append("")
    if body.get("left_out"):
        lines += [f"(このタブが最後に書いた件までの {body['left_out']} 件は省いています。 全部は {SINCE_MINE} を外して読む)", ""]
    for entry in body.get("entries") or []:
        if entry.get("hidden"):
            lines += [f"--- {entry.get('at')} {entry.get('text')}", ""]
            continue
        title = f" 「{entry['title']}」" if entry.get("title") else ""
        asked = f" [{entry['ask_kind']}]" if entry.get("ask_kind") else (" [decided]" if entry.get("decided") else "")
        passed = f" → {entry['to']}" if entry.get("to") else ""
        who = "操作者" if entry.get("kind") == "operator" else f"{entry.get('tab_title')} ({entry.get('tier') or '-'})"
        lines += [f"--- {entry.get('at')} {entry.get('kind')}{asked}{passed} {who}{title}", str(entry.get("text", "")).rstrip()]
        if entry.get("recommend"):
            lines += ["", f"推奨: {entry['recommend'].rstrip()}"]
        lines.append("")
    return "\n".join(lines).rstrip()


def failure(status: int, body: object) -> tuple[str, str]:
    """The code and the sentence of an answer that is not a success: the backend's own, or one made from the call. What could not
    be told changed nothing, since every word that is not refused only reads."""
    detail = body.get("detail") if isinstance(body, dict) else None
    if isinstance(detail, dict) and detail.get("code"):
        return str(detail["code"]), str(detail.get("message", ""))
    raw = str(detail.get("message")) if isinstance(detail, dict) and detail.get("message") else str(body)[:200]
    said = f"{raw}" if status == 0 else f"backend から答えを受け取れませんでした (HTTP {status}): {raw}"
    return NOT_READ_CODE, (f"{said}。 読むだけの命令なので、 何も変わっていません。 backend が起動し直している間かもしれません。 "
                           "少し待って、 同じ命令をもう一度打ってください")
