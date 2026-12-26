"""What `tabs deck <word> ...` asks of the backend: the words after `deck` turned into one call (a method, a path, a query or a JSON
body) or a refusal that says what is wrong with them. No call is made here and nothing is read but the files an option names
(`@file`). The doors are those of `routes/deck.py`; the words and the forms are in `docs/reference/deck.md`. Used by
`cli/deck.py`.
"""
from __future__ import annotations

import urllib.parse
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from backend.cli.body_file import BodyFileUnreadable, read_body_file
from backend.deck.item import ACTUAL_FIELDS, EDITABLE_FIELDS, ESTIMATE_FIELDS
from backend.deck.rules.dates import parse_date
from backend.deck.vocabulary import LinkKind

# What an option may be given: the fields of a row (their names with `-`), written as `--due 2026-12-24`; `--needs-human` takes none.
# The option that names a field is the name of the field with `-`, except the check a request is done by, which is `--check` (`--check` of `proposals` is a switch of its own).
FIELD_OPTION_NAMES = {"done_check": "check"}
FIELD_OPTIONS = {FIELD_OPTION_NAMES.get(name, name.replace("_", "-")): name for name in EDITABLE_FIELDS | {"state"}}
NUMBER_FIELDS = {*ESTIMATE_FIELDS, *ACTUAL_FIELDS}
# The values `start` (the estimates) and `done` (the actuals) take with them: the option is the name of the field with `-`, and the
# key is the one the call writes them under (an actual goes to the door of the actuals, which names it without `actual_`).
ESTIMATE_OPTIONS = {f"--{name.replace('_', '-')}": name for name in ESTIMATE_FIELDS}
ACTUAL_OPTIONS = {f"--{name.replace('_', '-')}": name.removeprefix("actual_") for name in ACTUAL_FIELDS}
# What `wait` writes with the move, in the one call: the day the row is looked at next, whom it waits on and the condition (the key of each is the field's).
WAIT_OPTIONS = {"--next-check": "next_check", "--waiting-on": "waiting_on", "--wait-condition": "wait_condition"}
# The rows `wait` draws a `depends` line to in the same call (`--depends 12,13`), and why there is no row to draw one to.
DEPENDS_OPTION = "--depends"
NO_ROW_OPTION = "--no-row"
# `actual` takes its two amounts in % of the 7-day window under these names.
ACTUAL_NOW_OPTIONS = ("--head-pct", "--children-pct")
# What an option that counted dollars (before the amounts became %) is told to write instead: the option that takes its place.
RENAMED_DOLLAR_OPTIONS = {
    "--estimate-head-usd": "--estimate-head-pct", "--estimate-children-usd": "--estimate-children-pct",
    "--actual-head-usd": "--actual-head-pct", "--actual-children-usd": "--actual-children-pct",
    "--head": "--head-pct", "--children": "--children-pct",
}
SWITCH_FIELDS = {"needs_human"}
# `add` takes the first words of a request (the field `request_text`, which no later write changes); `ask` takes `--box3`, which
# stands the question as one only a human answers (`needs_human`).
SAID_OPTION = "--operator-said"
QUOTE_OPTION = "--operator-quote"
REQUEST_OPTION = "--request"
PROPOSAL_OPTION = "--proposal"
LABEL_OPTION = "--label"
COUNT_MISSING_SUMMARY = "--count-missing-summary"
CHECK_OPTION = "--check"
# What a bundle says about itself, written with the command that makes it (the second row put into a bundle needs none of them again).
PROPOSAL_WORDS = ("--reason", "--summary", "--context", "--since-last", "--now", "--if-passed")
PROPOSAL_FIELDS = {"reason": "--reason", "summary": "--summary", "context": "--context", "since_last": "--since-last", "now_state": "--now", "if_passed": "--if-passed"}
# What `ask` takes besides the fields of a row: the sentences it is asked with, the switch that writes a question again, and `--outcome` (once for each candidate).
OUTCOME_OPTION = "--outcome"
REWRITE_SWITCH = "--rewrite"
BOX3_SWITCH = "--box3"
LIST_FIELDS = {"candidates"}
STATE_WORDS = {"todo": "todo", "wait": "waiting", "someday": "someday", "done": "done", "cancel": "cancelled"}
# Where a command that names no `--book` leaves the book in a path: `cli/deck.py` fills it with the tab's default book, which the
# backend names (`GET /deck/books`). No book of a declaration is spelled so.
BOOK_HOLE = "{book}"


@dataclass(frozen=True, slots=True)
class Plan:
    """One call: `method`, `path` (with its query) and the JSON `body`. `first` is a call made before it, which writes the values
    the command carries (the estimates of a `start`, the actuals of a `done`): the call goes only when `first` was answered."""

    method: str
    path: str
    body: dict[str, Any] | None = None
    first: Plan | None = None


class BadWords(Exception):
    """The words are not one of the forms; `str(error)` says which part."""


def plan_of(word: str, rest: list[str], tab: str, session: str | None) -> Plan:
    """The call for `word` and its arguments. Raises `BadWords`."""
    handler = _HANDLERS.get(word)
    if handler is None:
        raise BadWords(f"deck の命令にない語です: {word or '(なし)'}")
    return handler(rest, tab, session)


def _options(words: list[str], valued: set[str], switches: set[str] = frozenset()) -> tuple[list[str], dict[str, str], set[str]]:
    """`words` as (the plain words, the valued options, the switches given), the options in any order. Raises `BadWords` for an
    option that is not known, given twice, or left without its value."""
    plain: list[str] = []
    given: dict[str, str] = {}
    on: set[str] = set()
    index = 0
    while index < len(words):
        word = words[index]
        index += 1
        if word in switches and word not in on:
            on.add(word)
        elif word in valued and word not in given:
            if index >= len(words):
                raise BadWords(f"{word} の値がありません")
            given[word], index = _text(words[index]), index + 1
        elif word in RENAMED_DOLLAR_OPTIONS and RENAMED_DOLLAR_OPTIONS[word] in valued:
            raise BadWords(f"{word} は使えません (量はその口座の 7 日枠の % で書きます)。 % の引数 {RENAMED_DOLLAR_OPTIONS[word]} で書いてください")
        elif word.startswith("--"):
            raise BadWords(f"使えない・重複した・値の足りない指定です: {word}")
        else:
            plain.append(word)
    return plain, given, on


def _text(value: str) -> str:
    """A value, or the text of the file when it is written `@<file>`."""
    if not value.startswith("@"):
        return value
    try:
        return read_body_file(Path(value[1:])).rstrip("\n")
    except BodyFileUnreadable as error:
        raise BadWords(str(error)) from error


def _real(text: str, name: str) -> float:
    try:
        return float(text)
    except ValueError as error:
        raise BadWords(f"{name} は数で書いてください: {text}") from error


def _field_values(given: dict[str, str], on: set[str]) -> dict[str, Any]:
    """The fields of a row the field options name, with each value of its kind."""
    fields: dict[str, Any] = {}
    for option, text in given.items():
        name = FIELD_OPTIONS.get(option[2:])
        if name is None:
            continue
        if name in NUMBER_FIELDS:
            fields[name] = _real(text, option)
        elif name in LIST_FIELDS:
            fields[name] = [part.strip() for part in text.split(",") if part.strip()]
        else:
            fields[name] = text
    for switch in on:
        if (name := switch[2:].replace("-", "_")) in SWITCH_FIELDS:
            fields[name] = True
    return fields


def _field_flags(creating: bool) -> tuple[set[str], set[str]]:
    """The valued options and the switches that name a field of a row (`state` only when a row is made)."""
    names = {name for name in FIELD_OPTIONS.values() if creating or name != "state"}
    valued = {f"--{option}" for option, name in FIELD_OPTIONS.items() if name in names and name not in SWITCH_FIELDS}
    switches = {f"--{option}" for option, name in FIELD_OPTIONS.items() if name in SWITCH_FIELDS}
    return valued, switches


def _rows(given: dict[str, str], *texts: str, name: str = "行の番号") -> tuple[dict[str, str], list[int]]:
    """The numbers of the rows a command names, and its options with the book filled in from them. A row is written `12` (its book is
    `--book`, else the tab's own) or `personal#12` (its book is before the `#`). One command works in one book: a row whose book
    differs from `--book`, or from the book of an earlier row of the command, is refused with both books named."""
    book, numbers = given.get("--book"), []
    for text in texts:
        named, mark, digits = text.partition("#")
        digits = digits if mark else text
        if not digits.isascii() or not digits.isdigit() or (mark and not named):
            raise BadWords(f"{name} は整数で書いてください: {text}")
        if mark and book is not None and named != book:
            raise BadWords(f"{name} {text} の帳面は {named} ですが、 もう 1 つの指定 ({book}) と違います (= 1 つの命令で書く帳面は 1 つです)")
        book = named if mark else book
        numbers.append(int(digits))
    return ({**given, "--book": book} if book is not None else given), numbers


def _book_segment(given: dict[str, str]) -> str:
    """The book of a path: the one `--book` names, else the hole `cli/deck.py` fills with the default book."""
    return urllib.parse.quote(given["--book"], safe="") if "--book" in given else BOOK_HOLE


def _item_path(item: int, given: dict[str, str], tail: str = "") -> str:
    """`/deck/items/<book>/<id>`."""
    return f"/deck/items/{_book_segment(given)}/{item}{tail}"


# --- the words ---


def _read(path: str, rest: list[str], tab: str, valued: set[str]) -> Plan:
    plain, given, _ = _options(rest, {"--book", *valued})
    if plain:
        raise BadWords(f"余計な語があります: {' '.join(plain)}")
    if "--parent" in given:
        given, (parent,) = _rows(given, given["--parent"], name="--parent")
        given = {**given, "--parent": str(parent)}
    query = {"tab": tab, **({"book": given["--book"]} if "--book" in given else {}),
             **{name[2:]: given[name] for name in valued if name in given}}
    return Plan("GET", f"{path}?{urllib.parse.urlencode(query)}")


def _proposals(rest: list[str], tab: str, session: str | None) -> Plan:
    """`tabs deck proposals`: the proposals of the tab's tier (with `--check` only the entries the operator's confirming would refuse now, and why), or with
    `--count-missing-summary` only the number of open proposals of all tiers that have no summary (it takes no other word)."""
    if COUNT_MISSING_SUMMARY not in rest:
        checking = CHECK_OPTION in rest
        plan = _read("/deck/proposals", [word for word in rest if word != CHECK_OPTION], tab, set())
        return Plan(plan.method, f"{plan.path}&check=1") if checking else plan
    if len(rest) != 1:
        raise BadWords(f"{COUNT_MISSING_SUMMARY} は、 ほかの語と一緒には使えません")
    return Plan("GET", f"/deck/proposals/missing-summary-count?{urllib.parse.urlencode({'tab': tab})}")


def _list(rest: list[str], tab: str, session: str | None) -> Plan:
    return _read("/deck/items", rest, tab, {"--assignee", "--level", "--state", "--parent", "--label"})


def _milestone(rest: list[str], tab: str, session: str | None) -> Plan:
    """`milestone add <題> --due <日> --done-condition <...> [--owner <段>] ...` makes a milestone (the words of `add`, the level fixed); `milestone [--state S] [--book B]` lists them."""
    if rest[:1] == ["add"]:
        return _add(["milestone", *rest[1:]], tab, session)
    return _read("/deck/items", ["--level", "milestone", *rest], tab, {"--level", "--assignee", "--state", "--label"})


def _one(path_tail: str, rest: list[str], tab: str) -> Plan:
    plain, given, _ = _options(rest, {"--book"})
    if len(plain) != 1:
        raise BadWords("行の番号を 1 つ書いてください")
    given, (item,) = _rows(given, plain[0])
    return Plan("GET", f"{_item_path(item, given, path_tail)}?tab={urllib.parse.quote(tab)}")


def _add(rest: list[str], tab: str, session: str | None) -> Plan:
    valued, switches = _field_flags(creating=True)
    plain, given, on = _options(rest, {"--book", "--source", "--at", "--parent", REQUEST_OPTION, QUOTE_OPTION, PROPOSAL_OPTION, LABEL_OPTION, *PROPOSAL_WORDS, *valued}, {*switches, SAID_OPTION})
    if len(plain) != 2 or plain[0] not in ("goal", "project", "task", "subtask", "milestone"):
        raise BadWords("使い方: tabs deck add <goal|project|task|subtask|milestone> <題> [--parent <番号>] [--request <頼みの原文>] [--book <名>] [--overview <テーマの概要>] "
                       "[--label <名>[,<名>...]] "
                       "[--proposal <束の名> --summary <何をする提案か> --reason <なぜ> --context <会話の要点> --since-last <その後の流れ> --now <今どうなっているか> --if-passed <通すと何が起きるか>] ...")
    _proposal_only(given, *PROPOSAL_WORDS)
    parent = {}
    if "--parent" in given:
        given, (parent_id,) = _rows(given, given["--parent"], name="--parent")
        parent = {"parent_id": parent_id}
    request = {"request_text": given[REQUEST_OPTION]} if REQUEST_OPTION in given else {}
    fields = {"level": plain[0], "title": plain[1], **parent, **request, **_field_values(given, on)}
    if PROPOSAL_OPTION in given:
        if LABEL_OPTION in given:
            raise BadWords("提案の行にはラベルを付けられません。確定した後に `tabs deck label <番号> <名>` で付けてください")
        _no_words(given, on)
        return Plan("POST", f"/deck/proposals/{_book_segment(given)}/rows",
                    {"tab": tab, "proposal": given[PROPOSAL_OPTION], "fields": fields, **_given(given, **PROPOSAL_FIELDS, at="--at")})
    labels = {"labels": [name.strip() for name in given[LABEL_OPTION].split(",")]} if LABEL_OPTION in given else {}
    return Plan("POST", "/deck/items", {"tab": tab, **_given(given, book="--book", source="--source", at="--at"), **_words(given, on), **labels, "fields": fields})


def _set(rest: list[str], tab: str, session: str | None) -> Plan:
    valued, switches = _field_flags(creating=False)
    plain, given, on = _options(rest, {"--book", "--at", QUOTE_OPTION, PROPOSAL_OPTION, *PROPOSAL_WORDS, "--parent", *valued}, {*switches, SAID_OPTION})
    if len(plain) != 1:
        raise BadWords("使い方: tabs deck set <番号> [--book <名>] --<欄> <値> ... (--overview <テーマの概要>) "
                       "[--proposal <束の名> --summary <何をする提案か> --reason <なぜ> --context <会話の要点> --since-last <その後の流れ> --now <今どうなっているか> --if-passed <通すと何が起きるか>]")
    changes = _field_values(given, on)
    if PROPOSAL_OPTION not in given and "--parent" in given:
        raise BadWords("親の付け替えは提案 (--proposal) でだけ出せます")
    _proposal_only(given, *PROPOSAL_WORDS)
    if "--parent" in given:
        given, (parent,) = _rows(given, given["--parent"], name="--parent")
        changes["parent_id"] = parent
    if not changes:
        raise BadWords("直す欄がありません (--due、--assignee など)")
    given, (item,) = _rows(given, plain[0])
    if PROPOSAL_OPTION in given:
        _no_words(given, on)
        return Plan("POST", f"/deck/proposals/{_book_segment(given)}/changes",
                    {"tab": tab, "item_id": item, "changes": changes, "proposal": given[PROPOSAL_OPTION], **_given(given, **PROPOSAL_FIELDS, at="--at")})
    return Plan("PATCH", _item_path(item, given),
                {"tab": tab, "changes": changes, **_given(given, at="--at"), **_words(given, on)})


def _state(word: str, rest: list[str], tab: str, session: str | None) -> Plan:
    values = set(ACTUAL_OPTIONS) if word == "done" else {*WAIT_OPTIONS, DEPENDS_OPTION, NO_ROW_OPTION} if word == "wait" else set()
    proposable = {PROPOSAL_OPTION, "--summary", "--context", "--since-last", "--now", "--if-passed"} if word == "cancel" else set()
    plain, given, on = _options(rest, {"--book", "--at", "--reason", "--evidence", "--due", QUOTE_OPTION, *proposable, *values}, {SAID_OPTION})
    if len(plain) != 1:
        raise BadWords(f"使い方: tabs deck {word} <番号> [--book <名>] [--due <日>]"
                       + (" --next-check <次に当てる日> [--waiting-on <待つ相手>] [--wait-condition <待ちの条件>] [--depends <待つ行の番号>[,<番号>...]] [--no-row <相手の行が無い理由>]" if word == "wait" else "")
                       + (" [--reason <取りやめの理由> --proposal <束の名> --summary <何をする提案か> --context <会話の要点> --since-last <その後の流れ> --now <今どうなっているか> --if-passed <通すと何が起きるか>]" if word == "cancel" else "")
                       + (" --evidence <文か @file> [--actual-head-pct <%>] [--actual-children-pct <%>] [--actual-hours <時間>]"
                          if word == "done" else ""))
    depends = [part.strip() for part in given.get(DEPENDS_OPTION, "").split(",") if part.strip()]
    given, (item, *needed) = _rows(given, plain[0], *depends)
    _proposal_only(given, "--summary", "--context", "--since-last", "--now", "--if-passed")
    if PROPOSAL_OPTION in given:
        _no_words(given, on)
        if "--reason" not in given:
            raise BadWords("取りやめの提案には --reason (取りやめの理由。 新しい束ではその束の理由にもなります) が要ります")
        return Plan("POST", f"/deck/proposals/{_book_segment(given)}/changes",
                    {"tab": tab, "item_id": item, "changes": {"cancel": given["--reason"]}, "proposal": given[PROPOSAL_OPTION],
                     **_given(given, **PROPOSAL_FIELDS, at="--at")})
    body = {"tab": tab, "to": STATE_WORDS[word], **_given(given, reason="--reason", evidence="--evidence", due="--due", at="--at"), **_words(given, on)}
    actuals = {key: _real(given[option], option) for option, key in ACTUAL_OPTIONS.items() if option in given}
    first = Plan("POST", _item_path(item, given, "/actual"), {"tab": tab, **actuals, **_given(given, at="--at")}) if actuals else None
    body.update({WAIT_OPTIONS[option]: given[option] for option in WAIT_OPTIONS if option in given})
    if needed:
        body["depends"] = needed
    if NO_ROW_OPTION in given:
        body["no_row"] = given[NO_ROW_OPTION]
    return Plan("POST", _item_path(item, given, "/state"), body, first)


def _wait(rest: list[str], tab: str, session: str | None) -> Plan:
    return _state("wait", rest, tab, session)


def _submit(rest: list[str], tab: str, session: str | None) -> Plan:
    """`submit <番号> [--reviewer <相手>] --show "<1 文とリンク>"`: put the row out to its reviewer (a missing `--show` is for the backend to refuse)."""
    plain, given, _ = _options(rest, {"--book", "--at", "--reviewer", "--show"})
    if len(plain) != 1:
        raise BadWords('使い方: tabs deck submit <番号> [--reviewer <段|operator>] --show "<見てほしい事の 1 文とリンク>" [--book <名>]')
    given, (item,) = _rows(given, plain[0])
    return Plan("POST", _item_path(item, given, "/submit"), {"tab": tab, **_given(given, reviewer="--reviewer", show="--show", at="--at")})


def _verdict(word: str, rest: list[str], tab: str) -> Plan:
    """`pass <番号>` and `fix <番号> --reason "<1 文>"`: the reviewer's answer, with the operator's words when a tab writes it for them."""
    valued = {"--book", "--at", QUOTE_OPTION, *(("--reason",) if word == "fix" else ())}
    plain, given, on = _options(rest, valued, {SAID_OPTION})
    if len(plain) != 1:
        reason = " --reason <直してほしい事の 1 文>" if word == "fix" else ""
        raise BadWords(f"使い方: tabs deck {word} <番号>{reason} [--operator-said | --operator-quote <原文>] [--book <名>]")
    given, (item,) = _rows(given, plain[0])
    return Plan("POST", _item_path(item, given, "/review"), {"tab": tab, "verdict": word, **_given(given, reason="--reason", at="--at"), **_words(given, on)})


def _start(rest: list[str], tab: str, session: str | None) -> Plan:
    plain, given, _ = _options(rest, {"--book", "--at", "--session", *ESTIMATE_OPTIONS})
    if len(plain) != 1:
        raise BadWords("使い方: tabs deck start <番号> [--book <名>] [--session <会話の id>] "
                       "[--estimate-head-pct <%>] [--estimate-children-pct <%>] [--estimate-hours <時間>]")
    conversation = given.get("--session") or session
    if not conversation:
        raise BadWords("この会話の id (CLAUDE_CODE_SESSION_ID) が分かりません。 --session で渡してください")
    given, (item,) = _rows(given, plain[0])
    estimates = {name: _real(given[option], option) for option, name in ESTIMATE_OPTIONS.items() if option in given}
    first = Plan("PATCH", _item_path(item, given), {"tab": tab, "changes": estimates, **_given(given, at="--at")}) if estimates else None
    return Plan("POST", _item_path(item, given, "/start"),
                {"tab": tab, "session_id": conversation, **_given(given, at="--at")}, first)


def _actual(rest: list[str], tab: str, session: str | None) -> Plan:
    plain, given, _ = _options(rest, {"--book", "--at", *ACTUAL_NOW_OPTIONS, "--hours"})
    if len(plain) != 1 or not {*ACTUAL_NOW_OPTIONS, "--hours"} & given.keys():
        raise BadWords("使い方: tabs deck actual <番号> [--book <名>] [--head-pct <%>] [--children-pct <%>] [--hours <時間>]")
    given, (item,) = _rows(given, plain[0])
    body = {"tab": tab, **{key: _real(given[name], name) for key, name in
                           (("head_pct", "--head-pct"), ("children_pct", "--children-pct"), ("hours", "--hours")) if name in given},
            **_given(given, at="--at")}
    return Plan("POST", _item_path(item, given, "/actual"), body)


# What `answer` takes to make the do the operator will do after the answer, in the same write: the do's title and, with it, the day and what makes it done.
DOES_OPTION = "--operator-does"
DOES_FIELDS = {"operator_does": DOES_OPTION, "does_due": "--due", "does_done_condition": "--done-condition", "does_check": CHECK_OPTION}


def _answer(rest: list[str], tab: str, session: str | None) -> Plan:
    plain, given, on = _options(rest, {"--book", "--at", QUOTE_OPTION, *DOES_FIELDS.values()}, {SAID_OPTION})
    if len(plain) != 2:
        raise BadWords("使い方: tabs deck answer <番号> <答えの文か @file> [--operator-said | --operator-quote <原文 か @file>] [--book <名>] "
                       "[--operator-does <やる事の題> --due <日> --done-condition <済の条件> [--check \"<種類> <引数>\"]]")
    if DOES_OPTION not in given and any(option in given for option in DOES_FIELDS.values() if option != DOES_OPTION):
        raise BadWords(f"--due・--done-condition・--check は {DOES_OPTION} と一緒にだけ付けます (答えと一緒に操作者の手を作る時の指定です)")
    missing = [option for option in ("--due", "--done-condition") if DOES_OPTION in given and option not in given]
    if missing:
        raise BadWords(f"{DOES_OPTION} には {' と '.join(missing)} も要ります (操作者の手は、期日と済の条件を持ちます)")
    given, (item,) = _rows(given, plain[0])
    return Plan("POST", _item_path(item, given, "/answer"),
                {"tab": tab, "answer": _text(plain[1]), **_words(given, on), **_given(given, at="--at", **DOES_FIELDS)})


ASK_UNDER_MISSING = "ask_under_missing"


def _take_outcomes(words: list[str]) -> tuple[list[str], list[str]]:
    """`words` without the `--outcome <text>` pairs, and the texts of the pairs in the order they stand (the option is given once for each candidate)."""
    kept: list[str] = []
    found: list[str] = []
    index = 0
    while index < len(words):
        if words[index] == OUTCOME_OPTION:
            if index + 1 >= len(words):
                raise BadWords(f"{OUTCOME_OPTION} の値がありません")
            found.append(_text(words[index + 1]))
            index += 2
        else:
            kept.append(words[index])
            index += 1
    return kept, found


def _outcomes_of(found: list[str], candidates: list[str]) -> list[str]:
    """What each candidate would do, in the order of `candidates`: the part after `<candidate>:` of the `--outcome` texts. An `--outcome` that begins with none of the
    candidates is refused here; a candidate left with none is for the backend to refuse (`outcomes_per_candidate:<given>/<candidates>`)."""
    by_candidate: dict[str, str] = {}
    for text in found:
        head = next((name for name in candidates if name not in by_candidate and text.strip().startswith(name) and text.strip()[len(name):].lstrip()[:1] in (":", "：")), None)
        if head is None:
            raise BadWords(f"{OUTCOME_OPTION} は \"<候補>: <選ぶと起きる事>\" の形で、 候補 ({' / '.join(candidates)}) のどれかで始め、 候補ごとに 1 つ書きます: {text}")
        by_candidate[head] = text.strip()[len(head):].lstrip()[1:].strip()
    return [by_candidate[name] for name in candidates if name in by_candidate]


def _ask(rest: list[str], tab: str, session: str | None) -> Plan:
    rest, outcome_texts = _take_outcomes(rest)
    plain, given, on = _options(rest, {"--book", "--at", "--under", "--due", "--recommendation", "--candidates", "--conclusion", "--since-last", "--now"},
                                {BOX3_SWITCH, REWRITE_SWITCH})
    if len(plain) != 1:
        raise BadWords("使い方: tabs deck ask <問い> --under <タスクの番号> --due <日> --since-last <その後の流れ> --now <今どうなっているか> "
                       "--outcome \"<候補>: <選ぶと起きる事>\" (候補の数だけ) --recommendation <推奨> --conclusion <推奨の理由> --candidates <a,b> "
                       "[--rewrite] [--box3] [--book <名>]")
    if "--under" not in given:
        raise BadWords(f"{ASK_UNDER_MISSING}: この問いがどのタスクの判断かを --under <タスクの番号> で指してください。 問いはそのタスクの「操作者待ち」"
                       "になります。 どのタスクにも属さない問いは、先にそのタスクを `tabs deck add task <題>` で作り (テーマか PJ が無ければ親なしで置けます)、その番号を --under で名指します")
    given, (task,) = _rows(given, given["--under"], name="--under")
    candidates = _field_values(given, on).get("candidates", [])
    # What the question lacks is refused by the backend (`missing_field:<name>`), as for every other write.
    body = {"tab": tab, "question": plain[0], "recommendation": given.get("--recommendation", ""), "due": given.get("--due", ""),
            "candidates": candidates, "needs_human": BOX3_SWITCH in on, "rewrite": REWRITE_SWITCH in on,
            **_given(given, conclusion="--conclusion", since_last="--since-last", now_state="--now", at="--at"),
            **({"outcomes": _outcomes_of(outcome_texts, candidates)} if outcome_texts else {})}
    return Plan("POST", _item_path(task, given, "/ask"), body)


def _work(rest: list[str], tab: str, session: str | None) -> Plan:
    plain, given, _ = _options(rest, {"--book", "--name"})
    if len(plain) != 1:
        raise BadWords("使い方: tabs deck work <プロジェクトかタスクの番号> [--name <英小文字と数字を - でつないだ短い名前>] [--book <名>]")
    given, (item,) = _rows(given, plain[0])
    return Plan("POST", _item_path(item, given, "/work"), {"tab": tab, **_given(given, name="--name")})


def _log(rest: list[str], tab: str, session: str | None) -> Plan:
    plain, given, _ = _options(rest, {"--book", "--what", "--decided", "--next", "--name", "--at"})
    if len(plain) != 1 or not given.get("--what", "").strip():
        raise BadWords("使い方: tabs deck log <番号> --what <何が起きたか> [--decided <決め>] [--next <次の 1 手>] [--name <置き場の短い名前>] [--at <起きた時刻>] [--book <名>] "
                       "(値は @file でも渡せます)")
    given, (item,) = _rows(given, plain[0])
    return Plan("POST", _item_path(item, given, "/log"), {"tab": tab, **_given(given, what="--what", decided="--decided", next="--next", name="--name", at="--at")})


def _link(rest: list[str], tab: str, session: str | None) -> Plan:
    plain, given, _ = _options(rest, {"--book", "--at", "--external"})
    kinds = {kind.value for kind in LinkKind}
    if len(plain) != 2 + ("--external" not in given) or plain[1] not in kinds:
        raise BadWords("使い方: tabs deck link <番号> <depends|related|duplicate> <相手の番号 | --external <別の帳面の名>> [--book <名>]  /  "
                       "tabs deck link <プロジェクトかマイルストーンの番号> milestone <上のマイルストーンの番号> [--book <名>]  /  "
                       "tabs deck link <テーマかプロジェクトかマイルストーンの番号> theme <テーマの番号> [--book <名>]")
    given, (item, *others) = _rows(given, plain[0], *plain[2:])
    other = {"external_db": given["--external"]} if "--external" in given else {"other_id": others[0]}
    return Plan("POST", "/deck/links", {"tab": tab, "item_id": item, "kind": plain[1], **other, **_given(given, book="--book", at="--at")})


def _unlink(rest: list[str], tab: str, session: str | None) -> Plan:
    plain, given, _ = _options(rest, {"--book", "--at"})
    if len(plain) != 1:
        raise BadWords("使い方: tabs deck unlink <線の番号> [--book <名>]")
    query = {"tab": tab, **({"at": given["--at"]} if "--at" in given else {})}
    given, (line,) = _rows(given, plain[0])
    return Plan("DELETE", f"/deck/links/{_book_segment(given)}/{line}?{urllib.parse.urlencode(query)}")


def _label(word: str, rest: list[str], tab: str, session: str | None) -> Plan:
    plain, given, _ = _options(rest, {"--book", "--at"})
    if len(plain) != 2:
        raise BadWords(f"使い方: tabs deck {word} <番号> <名> [--book <名>]")
    given, (item,) = _rows(given, plain[0])
    path = _item_path(item, given, "/labels")
    if word == "label":
        return Plan("POST", path, {"tab": tab, "name": plain[1], **_given(given, at="--at")})
    query = {"tab": tab, **({"at": given["--at"]} if "--at" in given else {})}
    return Plan("DELETE", f"{path}/{urllib.parse.quote(plain[1], safe='')}?{urllib.parse.urlencode(query)}")


def _labels(rest: list[str], tab: str, session: str | None) -> Plan:
    """`tabs deck labels [add ...]`: made in `cli/deck_labels.py` (which takes this module's option reading, so it is read when this word is used)."""
    from backend.cli.deck_labels import labels_plan
    return labels_plan(rest, tab, session)


def _reorder(rest: list[str], tab: str, session: str | None) -> Plan:
    plain, given, on = _options(rest, {"--book", "--at", QUOTE_OPTION}, {SAID_OPTION})
    if len(plain) < 2:
        raise BadWords("使い方: tabs deck reorder <親の番号 | root> <子の番号を新しい順に全部> [--book <名>]")
    root = plain[0] == "root"
    given, numbers = _rows(given, *plain[1:] if root else plain)
    parent, ids = (None, numbers) if root else (numbers[0], numbers[1:])
    return Plan("POST", f"/deck/items/{_book_segment(given)}/reorder", {"tab": tab, "parent_id": parent, "ids": ids, **_given(given, at="--at"), **_words(given, on)})


def _proposal_only(given: dict[str, str], *options: str) -> None:
    """Refuse the options that mean something only with `--proposal` (the texts of the bundle) when it is left out."""
    if PROPOSAL_OPTION not in given and (left := [option for option in options if option in given]):
        raise BadWords(f"{'・'.join(left)} は --proposal と一緒に書きます")


def _no_words(given: dict[str, str], on: set[str]) -> None:
    """A proposal rests on no word of the operator's: it asks them."""
    if SAID_OPTION in on or QUOTE_OPTION in given:
        raise BadWords("提案 (--proposal) に --operator-said と --operator-quote は要りません (提案はあなたの決めを待つ物です)")


def _bundle_path(plain: list[str], given: dict[str, str], usage: str) -> tuple[str, int]:
    """The book segment and the number of the bundle a command names: `2`, or `personal/2` as `tabs deck proposals` prints it. A book written
    in both places must be the same one."""
    if len(plain) != 1:
        raise BadWords(usage)
    book, slash, number = plain[0].rpartition("/")
    if not number.isascii() or not number.isdigit() or (slash and not book):
        raise BadWords(usage)
    if book and given.get("--book", book) != book:
        raise BadWords(f"束の名の帳面 ({book}) と --book ({given['--book']}) が違います。 {usage}")
    return _book_segment({"--book": book} if book else given), int(number)


def _withdraw(rest: list[str], tab: str, session: str | None) -> Plan:
    plain, given, _ = _options(rest, {"--book", "--at"})
    book, number = _bundle_path(plain, given, "使い方: tabs deck withdraw <束の番号 | 帳面/番号> [--book <名>] (束は tabs deck proposals に出ます)")
    return Plan("POST", f"/deck/proposals/{book}/{number}/withdraw", {"tab": tab, **_given(given, at="--at")})


def _decide(rest: list[str], tab: str, session: str | None) -> Plan:
    usage = ("使い方: tabs deck decide <束の番号 | 帳面/番号> [--entry <項目の番号>] [--book <名>] (--operator-said | --operator-quote <原文>) "
             "(束は tabs deck proposals に出ます)")
    plain, given, on = _options(rest, {"--book", "--at", "--entry", QUOTE_OPTION}, {SAID_OPTION})
    book, number = _bundle_path(plain, given, usage)
    if SAID_OPTION not in on and QUOTE_OPTION not in given:
        raise BadWords(f"束を決めるには操作者の言葉が要ります。 {usage}")
    entry = given.get("--entry")
    if entry is not None and not (entry.isascii() and entry.isdigit()):
        raise BadWords(usage)
    door = "decide" if entry is None else f"entries/{int(entry)}/confirm"
    return Plan("POST", f"/deck/proposals/{book}/{number}/{door}", {"tab": tab, **_given(given, at="--at"), **_words(given, on)})


def _provisional(rest: list[str], tab: str, session: str | None) -> Plan:
    """`tabs deck provisional <id>... --proposal <name> --summary .. --reason .. --context .. (--operator-said | --operator-quote <words>)`: open rows
    back to provisional, many at once, into one bundle."""
    usage = ("使い方: tabs deck provisional <番号>... [--book <名>] --proposal <束の名> --summary <何をする提案かの 1 文> --reason <なぜ> --context <会話の要点> "
             "--since-last <その後の流れ> --now <今どうなっているか> --if-passed <通すと何が起きるか> (--operator-said | --operator-quote <原文>) (番号は帳面/番号の形でもよい。 数百本を 1 回で打てる)")
    plain, given, on = _options(rest, {"--book", "--at", QUOTE_OPTION, PROPOSAL_OPTION, *PROPOSAL_WORDS}, {SAID_OPTION})
    if not plain:
        raise BadWords(usage)
    if SAID_OPTION not in on and QUOTE_OPTION not in given:
        raise BadWords(f"確定した行を仮へ戻すには操作者の言葉が要ります。 {usage}")
    given, numbers = _rows(given, *plain)
    return Plan("POST", f"/deck/proposals/{_book_segment(given)}/provisional",
                {"tab": tab, "item_ids": numbers, **_given(given, at="--at", proposal=PROPOSAL_OPTION, **PROPOSAL_FIELDS), **_words(given, on)})


def _given(given: dict[str, str], **names: str) -> dict[str, str]:
    """The options named in `names` (`field=option`) that were given, as `field: value`."""
    return {field: given[option] for field, option in names.items() if option in given}


def _words(given: dict[str, str], on: set[str]) -> dict[str, Any]:
    """The operator's own words a write rests on: `--operator-said` (the last thing they typed here) and `--operator-quote <words>` (a
    part of what they said in this conversation). The backend reads or finds both in the record of the conversation."""
    return {**({"operator_said": True} if SAID_OPTION in on else {}), **_given(given, operator_quote=QUOTE_OPTION)}


def _calendar(rest: list[str], tab: str, session: str | None) -> Plan:
    if rest[:1] == ["add"]:
        return _calendar_add(rest[1:], tab)
    plain, given, _ = _options(rest, {"--book"})
    if len(plain) != 2:
        raise BadWords("使い方: tabs deck calendar <from の ISO 時刻> <to の ISO 時刻> [--book <名>] / tabs deck calendar add <題> <開始> <終わり> [--all-day] [--book <名>]")
    query = {"tab": tab, "from": plain[0], "to": plain[1], **_given(given, book="--book")}
    return Plan("GET", f"/deck/calendar?{urllib.parse.urlencode(query)}")


def _calendar_add(rest: list[str], tab: str) -> Plan:
    plain, given, on = _options(rest, {"--book"}, {"--all-day"})
    if len(plain) != 3:
        raise BadWords("使い方: tabs deck calendar add <題> <開始> <終わり> [--all-day] [--book <名>] "
                       "(開始と終わりは offset つきの ISO 8601 の時刻。 --all-day の時は YYYY-MM-DD で、 終わりは最後の日の翌日)")
    title, starts_at, ends_at = plain
    all_day = "--all-day" in on
    for name, text in (("開始", starts_at), ("終わり", ends_at)):
        if all_day and parse_date(text) is None:
            raise BadWords(f"--all-day の{name}は YYYY-MM-DD で書いてください: {text}")
        if not all_day and not _has_offset(text):
            raise BadWords(f"{name}は offset つきの ISO 8601 の時刻で書いてください (例 2026-12-15T15:00:00+09:00。 終日なら --all-day と YYYY-MM-DD): {text}")
    return Plan("POST", "/deck/calendar", {"tab": tab, "title": title, "starts_at": starts_at, "ends_at": ends_at, "all_day": all_day,
                                           **_given(given, book="--book")})


def _has_offset(text: str) -> bool:
    """Whether `text` is an ISO 8601 time that names its offset (the backend reads one with no offset as UTC)."""
    try:
        return datetime.fromisoformat(text).tzinfo is not None
    except ValueError:
        return False


_HANDLERS = {
    "books": lambda rest, tab, session: _books(rest, tab),
    "mine": lambda rest, tab, session: _read("/deck/mine", rest, tab, set()),
    "order": lambda rest, tab, session: _read("/deck/order", rest, tab, set()),
    "review": lambda rest, tab, session: _read("/deck/review", rest, tab, set()),
    "proposals": _proposals,
    "withdraw": _withdraw,
    "decide": _decide,
    "provisional": _provisional,
    "marks": lambda rest, tab, session: _read("/deck/marks", rest, tab, set()),
    "outlook": lambda rest, tab, session: _read("/deck/outlook", rest, tab, set()),
    "list": _list,
    "show": lambda rest, tab, session: _one("", rest, tab),
    "record": lambda rest, tab, session: _one("/record", rest, tab),
    "totals": lambda rest, tab, session: _one("/totals", rest, tab),
    "add": _add,
    "milestone": _milestone,
    "set": _set,
    "start": _start,
    "submit": _submit,
    "pass": lambda rest, tab, session: _verdict("pass", rest, tab),
    "fix": lambda rest, tab, session: _verdict("fix", rest, tab),
    "actual": _actual,
    "answer": _answer,
    "ask": _ask,
    "work": _work,
    "log": _log,
    "link": _link,
    "unlink": _unlink,
    "label": lambda rest, tab, session: _label("label", rest, tab, session),
    "unlabel": lambda rest, tab, session: _label("unlabel", rest, tab, session),
    "labels": lambda rest, tab, session: _labels(rest, tab, session),
    "reorder": _reorder,
    "calendar": _calendar,
    "wait": _wait,
    **{word: (lambda word: lambda rest, tab, session: _state(word, rest, tab, session))(word)
       for word in STATE_WORDS if word != "wait"},
}


def _books(rest: list[str], tab: str) -> Plan:
    if rest:
        raise BadWords(f"余計な語があります: {' '.join(rest)}")
    return Plan("GET", f"/deck/books?{urllib.parse.urlencode({'tab': tab})}")
