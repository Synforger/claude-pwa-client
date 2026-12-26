"""`tabs deck`: the tasks and the calendar of the tabs and the operator, kept in books (`docs/reference/deck.md`).

    tabs deck books                          the books this tab may read, and its default one
    tabs deck mine [--book a,b]              the rows held by this tab's tier that are not done, in the one order of what to do: the rows
                                             assigned to it and the tasks under a project it owns (each says which: 担当 / 持ち主). The
                                             provisional rows wait for the operator and are left out; the last line says how many (仮 N 件), and the ones put
                                             back from `doing` are named after it (仮へ戻した進行中の行)
                                             a bundle of this tier that is open and has no summary gets one line of its own (要約の無い束 <book>/<N>, its
                                             rows, how to withdraw it and put it forward again with a summary); nothing is said when there is none
    tabs deck order | review | marks [--book a,b]
                                             the open rows in the one order (the provisional ones are left out and counted on the last line, 仮 N 件) / those with a mark of the review / the marks
    tabs deck list [--book a,b] [--assignee me|operator|<tier>] [--level L] [--state open|all|<state>] [--parent N] [--label X]
    tabs deck show|record|totals <id> [--book B]    one row in full / its record / its totals
    tabs deck add <goal|project|task|subtask> <title> [--parent N] [--book B] [--source <name>:<id>] [--at <time>] [--label <name>[,<name>...]] [--<field> <value>]...
                                             make a row (or mend the row of an outside list with --source). A `subtask` is a request: a step of a task that
                                             another tab takes (the word is kept in the command; the screens and the answers say 依頼). A task sits under a
                                             project, a theme or a milestone (--parent is required: no parent, or a parent that is none of them, is refused with
                                             `missing_field:parent` / `parent_must_be:project_or_goal_or_milestone`; a task with a deliverable goes under a project, a task of upkeep
                                             or operation with no end goes straight under a theme, a task with a day and no deliverable (an application) goes straight under the milestone
                                             that holds the day, and its due day may not be after the milestone's: `task_after_milestone`). A project is made under a theme or a milestone (--parent is required: none is refused
                                             `missing_field:parent`, any other row `parent_must_be:goal_or_milestone`); its later themes and milestones go by `link <id> theme <theme>` /
                                             `link <id> milestone <milestone>`. A theme and a milestone take their first theme as --parent (none is allowed). A theme is made with an owner (--owner me|operator|<tier>: none is refused `missing_field:owner`; an old theme with none may still be written and moved). A project, task or request
                                             under a theme holds a due day (--due; only a theme holds none), and under a row that holds a start, a due day or a deadline it holds a start
                                             (--start-planned) and a due day inside the span above it. An
                                             estimate on a row that has rows with estimates under it is their sum, written by itself, and is not set by
                                             hand (`estimate_from_children`). A field is its name with `-`:
                                             --assignee me|operator|<tier>|<tab>, --owner, --due, --deadline, --done-condition,
                                             --candidates a,b, --needs-human ... A value `@file` is the file's text.
                                             --overview <text> on a goal (a theme) is its overview (概要: what there is under it and what it was put up to aim at); a theme holds no due
                                             day or deadline to be made
                                             --request <text|@file> keeps the first words of a request as they were said (written
                                             once, with the row; no later write changes it). A row made (add) with --request (or on the operator's words) is given its origin by
                                             Deck: the link to this conversation and the time. A row made from a meeting or a thread takes --origin <URL>, and so does a row that is
                                             there already (set gives none, even on the operator's words); a project is refused
                                             without an origin (`missing_field:origin`) and, in a book of a company, without --for-whom <who receives it> (`missing_field:for_whom`).
                                             A row with a due day says whether it is sure or an estimate (`show`: 期日の種類): a due day written on the operator's words is sure (`--due-follows operator`
                                             is put by Deck), a day fitted to something names it: --due-follows deadline:<row> | event:<id of an event> | after:<row> | operator. A due day with none is an estimate,
                                             drawn dotted or faint on the screens; when what a sure day follows moves, the tier that holds the row is told. `show` also says when the state was last written
                                             (状態の時刻). A task and a request show the origin, purpose and for-whom of the row above, and write their own only when they differ. A project's
                                             purpose that only says its title, deliverable or done condition again is refused (these refusals are for a tab's writes only: what the operator writes on the screen is not refused) (`purpose_restates:<fields>`), and so is a done
                                             condition that is only a form ("the operator says it is done", "everything below is done": `done_condition_formal`; say what is put where
                                             and who receives it). Rows made before these rules are never refused for them: `mine` lists them under 決まりに合わない行
                                             What the operator does with their own hands (a request made for them) is made with no --recommendation and no --candidates
                                             (`operator_request_is_a_do`): `add subtask <title> --parent <task> --assignee operator --done-condition C --due D [--check ...]`.
                                             It stays on their your turn under "do" until they press "did it", the --check holds, or you close it with `done <id>`
                                             and the operator's words (--operator-said | --operator-quote); a decision to put to them is `ask`
    tabs deck set <id> [--book B] --<field> <value>...    change fields
    ... --check "<kind> <arguments>"          on a request made for the operator (`add subtask --assignee operator`, `set`): how the machine sees it is done, so that
                                             Deck closes it by itself when it holds and tells you (read, never run as a command; a line that is not one of the kinds is
                                             refused, `invalid_check:<reason>`): `vm_stopped <name or UUID>` (`utmctl status` says stopped), `process_gone <pid file>` (no file, or no
                                             such process), `port_closed <port>` (nothing listens), `branch_gone <repo path> <branch>` (no such branch in the repo's own references, local or origin's trace).
                                             Put an argument that has a space in quotes. The backend of the machine that holds the book looks every ten minutes. A request that is
                                             still open the day after its due is asked about once in a message to its maker (`recheck`): close it or move its due
    tabs deck add ... | set <id> --<field> ... | cancel <id> --reason <text>   each with  --proposal <name> --summary <text> --reason <text> --context <text|@file>
                                             put it forward as a proposal for the operator to decide instead of writing it. A bundle that is
                                             not there yet is made only with all six: --summary (one sentence: what the proposal does, which
                                             is the heading the operator reads), --reason (one line: why), --context (the gist of the
                                             conversation it came out of: the operator's words quoted when there are some, else why you saw it
                                             was needed, 2-3 lines), --since-last (what happened since the operator last touched it and why it
                                             comes now), --now (how things stand now), --if-passed (what they would see happen if they pass it);
                                             without one the command is refused (proposal_summary_missing, proposal_reason_missing,
                                             proposal_context_missing, proposal_since_last_missing, proposal_now_state_missing,
                                             proposal_if_passed_missing), and so is a word they cannot read (unreadable_words:<field>:<words>). A row put into a bundle that is there needs none.
                                             For `cancel`, --reason is the reason of the cancel and, in a new bundle, of the bundle too
    The words of the approval line: `add`, `set`, `reorder` and the moves (`cancel` …) take --operator-said (the last thing the operator typed in
                                             this conversation, which Deck reads from the record) or --operator-quote <text|@file> (a part of what
                                             the operator said here, which Deck finds in the record or in the words `tabs send --operator-said` carried
                                             to this tab). Without them a tab is refused what waits for the operator (a deadline, the title, condition
                                             or cancel of a row the operator asked for or made, a goal or a project made, a goal's words, the order of goals); the
                                             other words and cancels it writes and the operator is told: put the first kind forward with `ask`
    tabs deck start <id> [--session S] [--estimate-head-pct %] [--estimate-children-pct %] [--estimate-hours H]
                                             take a row up (this conversation is written in the record). A task or request is taken
                                             up only with its three estimates: written before with `set`, or given here
    tabs deck done <id> --evidence <text|@file> [--actual-head-pct %] [--actual-children-pct %] [--actual-hours H]
                                             close a task or request (the proof of a task names a place: a URL, a path, the hash of a commit or the number of a pull request,
                                             `evidence_without_place`), only with its three actuals: written before with `actual`, given here, or left out, when
                                             they are counted from the cost records of the tab that took the row up; a row (a request: its task) that has a
                                             folder gets the entry `済: <the first line of the proof>` in its `log.md`
    tabs deck submit <id> [--reviewer <tier>|operator] --show "<one sentence and a link>"
                                             put a task or request out to its reviewer: only the tier that holds it, from `doing`, into `review` (`missing_field:reviewer`
                                             without one, `reviewer_is_assignee` for the tier itself; `missing_field:review_note` without --show, `review_note_without_link` /
                                             `review_note_without_sentence` for words that hold no link or nothing but one). --reviewer is also given with `add` and `set`
                                             (only the operator, the reviewer or the tier that asked for the row takes one off or changes it: `reviewer_locked`)
    tabs deck pass <id>  /  fix <id> --reason "<one sentence>"    each with  [--operator-said | --operator-quote <text|@file>]
                                             the reviewer's answer: the row goes back to `doing`; `pass` lets it be done (a row with a reviewer and no pass is not:
                                             `review_not_passed`; it may be cancelled), `fix` keeps the reason in the record. Only the reviewer's tier and the operator
                                             (`not_the_reviewer`); a tab writes a pass of the operator's with their words. `start` draws back a row put out (no pass)
    tabs deck wait <id> --next-check D [--waiting-on W] [--wait-condition C] [--depends N[,N]] [--no-row R]
                                             put a project, task or request to wait: it says on which day it is looked at again (`missing_field:next_check` without it; a question put to the operator
                                             with `ask` has its own day). When the day has passed and the row still waits, its holder is told once for that day and `mine` and `review` mark it
                                             (`next_check_passed`); the day is emptied when the row leaves `waiting`. A row that waits made before the rule is listed under 決まりに合わない行
                                             A wait keeps the line to the row it waits on: `--depends` draws it in the same write. It is refused when an open row named by its
                                             number (`#12`) has no line (`wait_line_missing:12`), or when `--waiting-on` is another tier or tab and there is no line to any open
                                             row (`wait_line_missing`); `--no-row "<why>"` when there is no such row (the reason is kept in the record)
    tabs deck todo <id> | someday <id> | cancel <id> --reason <text>   move the state
    tabs deck work <id> [--name <short name>]
                                             make the folder of a project or a task (`work/<number>-<short name>/` in the folder of the tier that
                                             holds it, or inside its project's folder) with its `log.md`, and keep the path in the row (`work_path`);
                                             a row that has one is answered with it and nothing is made, unless --name is given: the folder is then moved to
                                             that name (with its `log.md` and the folders inside it) and the paths are written again. Only the tab of the
                                             tier that holds the row (a task's assignee, a project's owner) may; another is refused (`not_your_row`). The
                                             short name (lower case letters and digits joined with `-`) is made from a title that is plain ASCII; a title
                                             with Japanese words asks for --name
    tabs deck log <id> --what <what happened> [--decided <decision>] [--next <next step>] [--name <short name>]
                                             write one entry of the work done (what happened, what was decided, the next step): always as a line of the row's record, which the sheet shows
                                             as 作業の記録, newest first, whether the row has a folder or not; a row that has a folder (or is given --name, which makes it) also gets it at the end
                                             of its `log.md`, a request's in its task's, headed with its number. A row with no folder and no --name makes none (no short name is asked of a title)
    tabs deck ask <title> --under <task id> --due D --since-last S --now N --outcome "<candidate>: <what happens>" (once for each candidate)
                    --recommendation R --conclusion C --candidates a,b [--rewrite] [--box3]
                                             put a decision in front of the operator (it shows on their `your turn`) under the task it is a
                                             decision of; --under is required (`ask_under_missing`), and a decision of no task is put under a task
                                             made for it (`add task --parent <a project>`). --box3 stands a
                                             question about what reaches people or outside, cannot be undone, money, keys or sudo:
                                             only a human's answer closes it. The four things the operator reads, in plain sentences with no number of a row, hash of
                                             a commit, number of a stocktaking or name of a slip (`unreadable_words:<field>:<words>`): --since-last (what happened since
                                             they last touched it, and why it is asked again now: 1 to 3 lines), --now (how things stand now), --outcome (for each candidate,
                                             what they would see happen if they chose it) and --recommendation with --conclusion (what you recommend, and why); a missing one
                                             is refused (`missing_field:<name>`). --rewrite writes a question the task asks now again in this form
    tabs deck answer <id> <text|@file> [--operator-said | --operator-quote <text|@file>] [--operator-does <title> --due D --done-condition C [--check "<kind> ..."]]
                                             write the answer the operator gave you in this conversation; the task goes back to work (a request
                                             made for the operator in the old form of a question is closed). With --operator-does the same write also makes, under the
                                             task, the do the operator said they will do later (a request assigned to the operator with no recommendation, you as its counterpart);
                                             it needs --due and --done-condition, and the task is not left waiting for it. A question that only a human answers (--box3) takes it only with
                                             --operator-quote <the words they answered with>: Deck finds them in the record of the conversation
                                             (you cannot make them up) and keeps them with the row as the proof. Use it when the operator
                                             decided something other than the recommendation
    tabs deck decide <proposal id> [--entry N] [--book B] --operator-said | --operator-quote <text|@file>
                                             decide a proposal by what it recommends (one entry of it with --entry), when the operator said in this
                                             conversation to go with the recommendation: its rows are confirmed and its changes written (a re-parent
                                             included), in one transaction. Without the operator's words it is refused, here and at the door
    tabs deck provisional <id>... [--book B] --proposal <name> --summary <text> --reason <text> --context <text|@file> --operator-said | --operator-quote <text|@file>
                                             put open rows (todo, doing, waiting, someday) back to provisional, many in one call (hundreds, one
                                             transaction), into one bundle of the tier that the operator decides as one or an entry at a time: only the
                                             state moves (the number, the parent, the title, the condition, the dates, the assignee and the record stay), and
                                             the entry keeps the state the row was in, which confirming writes back (a `doing` row does not fall to `todo`);
                                             withdrawing the bundle restores it. It runs only on the operator's words (without them it is refused as
                                             needs_approval:back_to_provisional). A tab that carries the operator's words puts back the rows of any tier
                                             whose book it reads, each into the bundle of the tier that holds it (same name and texts); a done or cancelled row and a standing row refuse the
                                             whole call, naming every row and code. A row that is provisional already and a question put by `ask` (it stays on the operator's turn
                                             with its due day) are left as they are and told; a request assigned to the operator goes back
    tabs deck actual <id> [--head-pct %] [--children-pct %] [--hours H]
    tabs deck link <id> depends|related|duplicate <other id> | --external <book>   /   unlink <line id>
                                             a dependency joins rows of the same level only (a task or a request to a task or a request, a project to a project: `depends_same_level` otherwise);
                                             a row that waits on a project waits until it is done, as it does for a task
    tabs deck link <project id|milestone id> milestone <milestone id>
                                             tie a project to a milestone it works toward, or a milestone to the milestone above it (to any number of them; the lower day may not be
                                             after the upper day: `milestone_after_upper`, and no loop: `milestone_cycle`). Only the operator closes a milestone (`operator_only:milestone`): when
                                             every project tied to it and every task directly under it is done or cancelled, Deck asks the operator whether to close it. A task is never tied by a line (`milestone_line_project_or_milestone_to_milestone`): its one parent is the milestone
    tabs deck link <theme id|project id|milestone id> theme <theme id>
                                             sit the row under one more theme (its first theme is its --parent). A task and a request take no such line (`theme_link_not_for_task`);
                                             a theme never ends up under itself (`theme_cycle`). A theme has no state: only the operator's screen moves it (`operator_only:goal`)
    tabs deck milestone add <title> --due D --done-condition C [--owner <tier>] [--proposal <name> --summary S --reason R --context C | --operator-said]
                                             make a milestone: a day by which something is to be done, on an axis of its own (held by no goal). When several projects work toward
                                             one dated event, make a milestone and tie each project to it with `link <project> milestone <milestone>`. A tab makes it as a proposal
                                             (or with the operator's words), as a project is made
    tabs deck milestone [--state S] [--book B]   the milestones, with their due days
    tabs deck labels [--book B]  /  labels add <name> --note <what it gathers> [--on <row>]   the labels the book lists (a label is tied to a row only when it is on
                                             the list: `label_not_listed:<name>`) / put one on the list (`--on` names a row to tell the operator on, as a change: the project it is for)
    tabs deck label <id> <name>  /  unlabel <id> <name>  /  reorder <parent id|root> <child ids in the new order>
    tabs deck proposals [--book a,b]         the proposals of this tab's tier that are still to decide, with their rows
    tabs deck proposals --count-missing-summary
                                             only the number of open proposals with no summary, over all tiers of the books this tab may read
                                             (no title, no text); it takes no other word
    tabs deck outlook [--book a,b]           each account's 7-day window: what is due in it, what it costs, what is left
    tabs deck calendar <from> <to> [--book B]   the events of the book (this tier's by default) between two ISO 8601 times
    tabs deck calendar add <title> <start> <end> [--all-day] [--book B]
                                             keep an event only Deck has in the book (a meeting no calendar holds; nothing is written to a
                                             calendar outside). Times carry their offset; with --all-day they are dates and the end is the day after the last one
    Every word that reads takes --json (what the backend answered). A row of another book than the default is named with --book or as `book#12`.

`tabs.py` reads the command word and hands the rest here with its way of calling the backend. The caller is the tab's
`PWA_SID`; the backend finds its tier and writes who wrote. A failure goes to stderr as `tabs: <heading> [<code>]: <reason>` and
the command ends with 1; words that are not one of the forms end it with 2.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.parse
from collections.abc import Callable
from typing import Any

from backend.cli import deck_labels, deck_text
from backend.cli.deck_plan import BOOK_HOLE, BadWords, Plan, plan_of

#: The calls that change a book wait as long as a send that wakes a tab can take
LONG_TIMEOUT_SEC = 300.0
READING = {"books", "mine", "order", "review", "proposals", "marks", "list", "milestone", "show", "record", "totals", "outlook", "calendar", "labels"}
JSON_SWITCH = "--json"
#: What a write says it did, by word
WROTE = {"add": "書きました", "milestone": "マイルストーンを書きました", "set": "直しました", "start": "着手しました", "done": "済にしました", "wait": "待ちにしました",
         "todo": "未着手にしました", "someday": "いつかにしました", "cancel": "取りやめにしました", "withdraw": "提案を取り下げました", "provisional": "仮へ戻しました", "decide": "提案を決めました", "answer": deck_text.ANSWER_VERB,
         "ask": "操作者に訊きました", "actual": "実績を書きました", "label": "ラベルを付けました", "work": "置き場を用意しました", "log": "経緯に 1 件足しました", "unlabel": "ラベルを外しました",
         "link": "線を引きました", "unlink": "線を切りました", "reorder": "並べ替えました", "calendar": "予定を足しました",
         "submit": "レビューに出しました", "pass": "通しました", "fix": "直してで返しました"}
READERS: dict[str, Callable[[dict[str, Any]], str]] = {
    "books": deck_text.books_text,
    "mine": lambda body: deck_text.waiting_rows_text(body, "担当の行はありません"),
    "order": lambda body: deck_text.waiting_rows_text(body, "順に並べる行はありません"),
    "list": lambda body: deck_text.rows_text(body["items"], "行はありません"),
    "milestone": lambda body: deck_text.rows_text(body["items"], "マイルストーンはありません"),
    "review": deck_text.review_text, "proposals": deck_text.proposals_text, "marks": deck_text.marks_text, "show": deck_text.one_text,
    "record": deck_text.record_text, "totals": deck_text.totals_text, "outlook": deck_text.outlook_text,
    "calendar": deck_text.calendar_text, "labels": deck_labels.labels_text,
}
USAGE = "tabs deck <books|mine|order|review|proposals|marks|list|show|record|totals|add|milestone|set|start|submit|pass|fix|done|wait|todo|someday|cancel|withdraw|decide|provisional|ask|answer|actual|link|unlink|label|unlabel|labels|reorder|work|log|outlook|calendar|provisional> ... (使い方の全部: backend/cli/deck.py)"

#: The backend's call: (path, form, method, timeout, body) → (HTTP status, JSON body); status 0 when nothing answered
Call = Callable[..., tuple[int, object]]


def run(argv: list[str], call: Call) -> int:
    """Run `tabs deck <word> ...`. → 0, or 1 on a failure, or 2 when the words are not one of the forms."""
    word, rest = (argv[0], argv[1:]) if argv else ("", [])
    as_json = JSON_SWITCH in rest
    rest = [part for part in rest if part != JSON_SWITCH]
    tab = os.environ.get("PWA_SID")
    if not tab:
        print("tabs: このタブの id (= PWA_SID) がありません。 PWA のタブの中から打ってください", file=sys.stderr)
        return 1
    try:
        plan = plan_of(word, rest, tab, os.environ.get("CLAUDE_CODE_SESSION_ID"))
    except BadWords as error:
        print(f"tabs: {error}\n使い方: {USAGE}", file=sys.stderr)
        return 2
    reads = word in READING and plan.method == "GET"
    if as_json and not reads:
        as_json = False
    plan = _with_default_book(plan, tab, call)
    if isinstance(plan, str):
        print(plan, file=sys.stderr)
        return 1
    if plan.first is not None:
        status, body = _send(plan.first, reads, call)
        if not _answered(status, body):
            print(_failure(f"{word} (値の書き込み)", status, body), file=sys.stderr)
            return 1
    status, body = _send(plan, reads, call)
    if _answered(status, body):
        print(json.dumps(body, ensure_ascii=False, indent=1) if as_json else _printed(word, body, reads))
        return 0
    print(_failure(word, status, body), file=sys.stderr)
    return 1


def _send(plan: Plan, reads: bool, call: Call) -> tuple[int, object]:
    return call(plan.path, None, plan.method, **_timeout(reads), **({"body": plan.body} if plan.body is not None else {}))


def _answered(status: int, body: object) -> bool:
    return status == 200 and isinstance(body, dict) and bool(body.get("ok", True))


def _timeout(reads: bool) -> dict[str, float]:
    return {} if reads else {"timeout": LONG_TIMEOUT_SEC}


def _with_default_book(plan: Plan, tab: str, call: Call) -> Plan | str:
    """The plan with its book filled in (also in the call it makes first, which names the same book): a command that names no
    `--book` is for the tab's default book, which the backend says."""
    if BOOK_HOLE not in plan.path:
        return plan
    status, body = call(f"/deck/books?tab={urllib.parse.quote(tab, safe='')}", None, "GET")
    if status != 200 or not isinstance(body, dict) or not body.get("default"):
        return f"tabs: 既定の帳面を読めませんでした: {_failure('books', status, body)}"
    book = urllib.parse.quote(str(body["default"]), safe="")
    first = Plan(plan.first.method, plan.first.path.replace(BOOK_HOLE, book), plan.first.body) if plan.first else None
    return Plan(plan.method, plan.path.replace(BOOK_HOLE, book), plan.body, first)


def _printed(word: str, body: dict[str, Any], reads: bool) -> str:
    if reads and word in READERS:
        return READERS[word](body) + deck_text.unreachable_books_text(body)
    if word == "labels":
        return deck_labels.added_text(body)
    return deck_text.wrote_text(body, WROTE.get(word, "書きました"))


#: The code of the refusal that says a book is kept on a machine that does not answer (`backend/deck/relay/relay_send.py`).
UNREACHABLE = "deck_book_unreachable"


def _failure(word: str, status: int, body: object) -> str:
    """The sentence of an answer that is not a success: the backend's own code and message, with the codes of a refusal."""
    detail = body.get("detail") if isinstance(body, dict) else None
    if isinstance(detail, dict) and detail.get("code") == UNREACHABLE:
        found = detail.get("params") or {}
        return (f"tabs: Deck の {word} ができませんでした [{UNREACHABLE}]: "
                f"{deck_text.unreachable_line(found.get('book'), found.get('machine'), found.get('why'), found.get('last_seen'))}。 書いていません。 しばらくしてからもう一度打ち直してください")
    if isinstance(detail, dict) and detail.get("code"):
        hits = "".join(f"\n  {hit}" for hit in (detail.get("params") or {}).get("hits") or [])
        return f"tabs: Deck の {word} ができませんでした [{detail['code']}]: {detail.get('message', '')}{hits}"
    raw = str(detail.get("message")) if isinstance(detail, dict) and detail.get("message") else str(detail or body)[:300]
    if status == 0:
        return f"tabs: Deck の {word} ができませんでした [deck_not_sent]: {raw}。 書いたかもしれない場合は `tabs deck show` で確かめてください"
    return f"tabs: Deck の {word} ができませんでした [HTTP {status}]: {raw}"
