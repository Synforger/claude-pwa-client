"""What `tabs deck` prints of an answer of the backend: the rows one to a line, one row in full, the review with its marks said
in words, the outlook of each account, what a write did, and a book of the other machine that could not be reached. Pure. Used by `cli/deck.py`.
"""
from __future__ import annotations

from typing import Any

# The marks of a row said in words (the codes are those of `backend/deck/vocabulary.py`).
MARK_WORDS = {
    "late_start": "開始が遅れている", "overdue": "期限を過ぎた", "due_passed": "due を過ぎた", "date_soon": "期限が 3 日以内",
    "deadline_soon": "締切が 3 日以内", "due_after_deadline": "due が deadline より後", "due_after_parent_due": "due が親の due より後", "due_slipping": "due が延び続け",
    "too_many_goals": "開いているテーマが 7 つを超えた", "open_too_long": "開いて 3 日を超えた", "size_off_guide": "大きさが目安の外",
    "wait_has_condition": "待ちの条件が書いてある", "waits_on_operator": "待っている相手が操作者の答え待ち", "next_check_passed": "次に当てる日を過ぎた", "wait_stale": "待ちが 5 日動いていない", "someday_stale": "「いつか」が 14 日動いていない",
}
HOLDING_WORDS = {"assignee": "担当", "owner": "持ち主", "reviewer": "レビューの相手"}
STATE_WORDS = {"provisional": "仮", "todo": "未着手", "doing": "進行中", "waiting": "待ち", "review": "レビュー待ち", "someday": "いつか", "done": "済", "cancelled": "取りやめ"}
# What `tabs deck answer` says it did (`cli/deck.py` `WROTE`): the one write whose `log.md` entry is the question and its answer.
ANSWER_VERB = "答えを書きました"
# What a row put back to provisional is told by in `mine`: it is shown in the state it was put back from, and only its shape waits for the operator.
BACK_MARK_WORD = "仮へ戻した行"
BACK_MARK = f"  [{BACK_MARK_WORD}: 形の確定待ち]"
# Why a row is made, said in `show` (the names are those of the `why` of a row), and what is said of one that is the row above's and of the operator in a book of their own.
WHY_LABELS = {"origin": "出どころ", "purpose": "目的", "for_whom": "誰のため"}
FROM_ABOVE = " (上の行から)"
OPERATOR_WORD = "操作者"
# What a due day is fitted to, said in a line of `show`.
FOLLOW_WORDS = {"deadline": "締切", "event": "予定の時刻", "after": "先の行の期日", "operator": "操作者の言葉"}
LEVEL_WORDS = {"goal": "テーマ", "project": "プロジェクト", "task": "タスク", "subtask": "依頼"}


def row_line(row: dict[str, Any]) -> str:
    """`book#id  level  state  holder  title  [due ...]  (marks)` for a row as the doors answer it."""
    due = f"  期限 {row['deadline']}" if row.get("deadline") else (f"  due {row['due']}" if row.get("due") else "")
    due += f"  次に当てる日 {row['next_check']}" if row.get("next_check") and row.get("state") == "waiting" else ""
    due += "  (目安)" if row.get("due_kind") == "estimate" and not row.get("deadline") else ""
    marks = f"  ({', '.join(_mark_words(row, mark) for mark in row.get('marks') or [])})" if row.get("marks") else ""
    holder = row.get("assignee") or row.get("owner") or "-"
    held = f"  [{'・'.join(HOLDING_WORDS.get(kind, kind) for kind in row['held_by'])}]" if row.get("held_by") else ""
    return (f"{row['book']}#{row['id']}  {LEVEL_WORDS.get(row['level'], row['level'])}  {STATE_WORDS.get(row['state'], row['state'])}"
            f"  {holder}  {row['title']}{due}{marks}{held}")


def _mark_words(row: dict[str, Any], mark: str) -> str:
    """A mark of a row in words; a row that waits behind the operator says which rows it waits for."""
    if mark == "waits_on_operator" and row.get("operator_waits"):
        behind = ", ".join(f"{row['book']}#{number}" for number in row["operator_waits"])
        return f"待っている相手 {behind} が操作者の答え待ち"
    return MARK_WORDS.get(mark, mark)


def rows_text(rows: list[dict[str, Any]], empty: str) -> str:
    return "\n".join(row_line(row) for row in rows) if rows else empty


def missing_summary_line(bundle: dict[str, Any]) -> str:
    """One line for a bundle of the tab that says in no sentence what it does: its path, how many rows it holds and the commands that mend it."""
    path = f"{bundle['book']}/{bundle['id']}"
    return (f"要約の無い束 {path}  {bundle['name']}  ({bundle['entry_count']} 行)  直し方: `tabs deck withdraw {path}` で取り下げ、同じ行を "
            "`--proposal <名> --summary <何をする提案かの 1 文> --reason <なぜ> --context <会話の要点> --since-last <その後の流れ> --now <今どうなっているか> --if-passed <通すと何が起きるか>` つきで出し直す")


def waiting_rows_text(body: dict[str, Any], empty: str) -> str:
    """`rows_text` of the rows, then one line for each bundle of the tab with no summary (only `mine` has them, and they are said even when no
    row is held), then one last line `仮 N 件` for the provisional rows left out (they wait for the operator to confirm, and nobody takes them
    up); no such line when there are none."""
    marked = {(row["book"], row["id"]): row["back_to"] for row in body.get("back_marked") or []}
    shown = [row_line({**row, "state": marked[(row["book"], row["id"])]}) + BACK_MARK if (row["book"], row["id"]) in marked else row_line(row)
             for row in body["items"]]
    lines = [*(shown or [empty]), *(missing_summary_line(bundle) for bundle in body.get("missing_summary") or [])]
    count = body.get("provisional_count") or 0
    if count:
        lines.append(f"仮 {count} 件 (操作者の確定待ち。 着手しない)")
    lines += [f"Deck の変更 [{note['id']}] {note['title']}\n  何が変わったか: {note['what']}\n  あなたがする事: {note['do']}" for note in body.get("changes") or []]
    off = body.get("off_rule") or []
    if off:
        lines.append(f"決まりに合わない行 {len(off)} 本 (今の決まりだと断られます。 `tabs deck show <番号>` で読んで直します。 直るまで出続けます):")
        lines += [_off_rule_line(one) for one in off]
    if marked:
        lines.append(f"仮へ戻した行 {len(marked)} 件 (上の行の [{BACK_MARK_WORD}] の印。 形を操作者が確定していないだけで、 着手・待ち・済・取りやめ・欄の直しは今まで通り)")
    return "\n".join(lines)


def _off_rule_line(found: dict[str, Any]) -> str:
    """One row of `mine` that the rules would refuse now: its book and number, where it stands when it is an entry of a proposal, and the codes."""
    where = f" ({found['where']})" if found.get("where") else ""
    return f"  {found['book']}#{found['id']}{where}: {', '.join(found['codes'])}"


def _field_text(row: dict[str, Any], name: str, value: Any) -> str:
    """A field of `one_text` as words: a list is joined with commas, each item as text, and a list of row numbers (`theme_ids`,
    `milestone_ids`) names each row with the row's book (`personal#321`), the form the operator's screen turns into the row's title."""
    if not isinstance(value, list):
        return str(value)
    if name.endswith("_ids"):
        return ", ".join(f"{row['book']}#{item}" for item in value)
    return ", ".join(str(item) for item in value)


def one_text(body: dict[str, Any]) -> str:
    """One row in full: the way from the goal, the fields it holds, its lines and its totals."""
    row = body["item"]
    way = " › ".join(step["title"] for step in body.get("path") or [])
    lines = [row_line(row), *([f"道筋: {way}"] if way else [])]
    for name, value in row.items():
        if name in ("id", "book", "level", "title", "marks", "labels", "rank", "created_at", "updated_at", "why", "state_at", "due_kind", "due_follow", "operator_waits", *WHY_LABELS) or value in (None, "", [], False):
            continue
        lines.append(f"  {name}: {_field_text(row, name, value)}")
    lines += _why_lines(row.get("why") or {})
    lines += _day_lines(row)
    if row.get("labels"):
        lines.append(f"  labels: {', '.join(row['labels'])}")
    for link in body.get("links") or []:
        other = f"#{link['other_id']}" if link.get("other_id") is not None else f"別の帳面 {link.get('external_db')}"
        lines.append(f"  線 {link['id']}: #{link['item_id']} {link['kind']} {other}")
    lines += _totals_lines(body.get("totals") or {})
    return "\n".join(lines)


def _day_lines(row: dict[str, Any]) -> list[str]:
    """The lines that say when the state of the row was last written and whether its due day is sure (fitted to something: what) or an estimate."""
    lines = [f"  状態の時刻: {row['state_at']}"] if row.get("state_at") else []
    if row.get("due_kind") == "sure":
        follow = row.get("due_follow") or {}
        target = FOLLOW_WORDS.get(follow.get("kind"), follow.get("kind") or "")
        titled = f" 『{follow['title']}』" if follow.get("title") else ""
        number = f" ({follow['target']})" if follow.get("target") else ""
        lines.append(f"  期日の種類: 確か (合わせた先: {target}{titled}{number})")
    elif row.get("due_kind") == "estimate":
        lines.append("  期日の種類: 目安")
    return lines


def _why_lines(why: dict[str, Any]) -> list[str]:
    """The lines that say why the row is made: its origin, its purpose and whom it is for, each marked `(上の行から)` when it is the row above's, and the operator for a book of their own that names no one."""
    lines: list[str] = []
    for name, label in WHY_LABELS.items():
        value = why.get(name) or (OPERATOR_WORD if name == "for_whom" and why.get("for_whom_is_operator") else None)
        if value:
            lines.append(f"  {label}: {value}{FROM_ABOVE if name in (why.get('from_above') or []) else ''}")
    return lines


def _totals_lines(totals: dict[str, Any]) -> list[str]:
    lines: list[str] = []
    for name, label in (("estimate", "見積もり"), ("actual", "実績")):
        found = totals.get(name)
        if found:
            lines.append(f"  {label}: 頭 {found['head_pct']:.2f}% / 子 {found['children_pct']:.2f}% / {found['hours']:.1f} 時間")
    return lines


def totals_text(body: dict[str, Any]) -> str:
    lines = _totals_lines(body)
    return "\n".join(lines) if lines else "見積もりも実績もまだありません"


def record_text(body: dict[str, Any]) -> str:
    lines = [f"{event['at']}  {event['writer_kind']}:{event['writer_id']}  {event['kind']}  {event['payload']}" for event in body.get("events") or [] if event["kind"] != "logged"]
    for note in body.get("notes") or []:
        said = [f"{label}: {note[name]}" for name, label in (("what", "起きた事"), ("decided", "決め"), ("next", "次の 1 手")) if note.get(name)]
        lines.append(f"{note['at']}  作業の記録  {note['writer_id']}  {' / '.join(said)}")
    for entry in body.get("work_log") or []:
        said = [f"{label}: {entry[name]}" for name, label in (("what", "起きた事"), ("decided", "決め"), ("next", "次の 1 手"), ("body", "本文")) if entry.get(name)]
        lines.append(f"{entry['at'] or '(時刻なし)'}  log.md  {' / '.join(said)}")
    return "\n".join(lines) or "記録はありません"


def review_text(body: dict[str, Any]) -> str:
    lines = [f"{row_line(entry['item'])}\n    → " + ", ".join(MARK_WORDS.get(mark, mark) for mark in entry["marks"])
             for entry in body.get("items") or []]
    return "\n".join(lines) if lines else "見直す行はありません"


def proposals_text(body: dict[str, Any]) -> str:
    """The proposals of the tab, one bundle after another: its number, name and summary (a bundle made before it was kept: what it holds), its
    reason and context, then each row put forward (`+`) or change (`~`), each with the number of its entry (`項目 43`, the value
    `decide --entry` takes; a provisional row in no bundle has none). The answer of `--count-missing-summary` is the one number, said in a line."""
    if "count" in body:
        return f"要約の無い束: {body['count']}"
    lines: list[str] = []
    blocked = 0
    for bundle in body.get("proposals") or []:
        lines.append(f"束 {bundle['book']}/{bundle['id']}  {bundle['name']}  {bundle.get('summary') or _holds(bundle['entries'])}")
        if bundle.get("reason"):
            lines.append(f"  理由: {bundle['reason']}")
        if bundle.get("context"):
            lines += [f"  会話: {line}" for line in bundle["context"].splitlines()]
        for entry in bundle["entries"]:
            number = f"項目 {entry['id']}  " if entry.get("id") is not None else ""
            row = f"{number}{entry['item']['book']}#{entry['item']['id']}  {LEVEL_WORDS.get(entry['item']['level'], entry['item']['level'])}  {entry['item']['title']}"
            if entry["kind"] == "add":
                lines.append(f"  + {row}")
            else:
                lines.append(f"  ~ {row}")
                lines += [f"      {name}: {_side(value['from'])} → {_side(value['to'])}" for name, value in entry["changes"].items()]
                if entry.get("cancel"):
                    lines.append(f"      取りやめ: {entry['cancel']}")
            if entry.get("problems"):
                blocked += 1
                lines.append(f"      ! 通らない項目: {', '.join(entry['problems'])}  (直すか、 `tabs deck withdraw {bundle['book']}/{bundle['id']}` で取り下げて出し直す)")
    if blocked:
        lines.append(f"通らない項目 {blocked} 件: 操作者が押しても断られます。 出したタブが直すまで、 この束は操作者の「あなたの番」の数に入りません")
    if body.get("check") and not blocked:
        return "通らない項目はありません"
    return "\n".join(lines) if lines else "決まっていない提案はありません"


def _holds(entries: list[dict[str, Any]]) -> str:
    """What a bundle with no summary holds, in a few words: how many rows it adds, changes and cancels."""
    added = sum(entry["kind"] == "add" for entry in entries)
    cancelled = sum(entry["kind"] != "add" and bool(entry.get("cancel")) for entry in entries)
    return f"(足す {added}・直す {len(entries) - added - cancelled}・取りやめ {cancelled})"


def _side(value: Any) -> str:
    """One side of a change: a parent as its title, nothing as `なし`."""
    if isinstance(value, dict):
        return str(value.get("title"))
    return "なし" if value in (None, "") else str(value)


def marks_text(body: dict[str, Any]) -> str:
    lines = [f"{entry['book']}#{entry['item_id']}  " + ", ".join(MARK_WORDS.get(mark, mark) for mark in entry["marks"])
             for entry in body.get("marks") or []]
    return "\n".join(lines) if lines else "印の付いた行はありません"


def books_text(body: dict[str, Any]) -> str:
    lines = [f"{book['name']}{'  (既定)' if book['name'] == body.get('default') else ''}"
             f"{'  境界 ' + book['boundary'] if book.get('boundary') else ''}" for book in body.get("books") or []]
    lines += [f"宣言の誤り: {problem}" for problem in body.get("problems") or []]
    return "\n".join(lines)


def outlook_text(body: dict[str, Any]) -> str:
    lines: list[str] = []
    for account in body.get("accounts") or []:
        window = f"{account['window_start'][:10]} → {account['window_end'][:10]}" if account.get("window_end") else "窓の終わりが分かりません"
        left = f"残り {account['remaining_pct']:.2f}%" if account.get("remaining_pct") is not None else "残り不明"
        over = "  ⚠ 予定が残りを超えています" if account.get("over") else ""
        lines.append(f"{account['account']}  {window}  {left}{over}")
        for name, label in (("planned", "予定"), ("planned_open", "これから"), ("actual", "実績")):
            found = account[name]
            lines.append(f"    {label}: 合計 {found['pct']:.2f}% (頭 {found['head_pct']:.2f}% / 子 {found['children_pct']:.2f}%) / {found['hours']:.1f} 時間")
        lines.append(f"    数えた行: {account['rows']}")
    return "\n".join(lines) if lines else "口座の窓がありません"


def calendar_text(body: dict[str, Any]) -> str:
    lines = [f"{event['start']} → {event['end']}  {event['title']}" for event in body.get("events") or []]
    if body.get("unread_calendars"):
        lines.append(f"読めなかった暦: {body['unread_calendars']}")
    return "\n".join(lines) if lines else "予定はありません"


def _put_back_text(body: dict[str, Any]) -> str:
    """What `provisional` did: how many rows went back into which bundles (one for each tier that holds rows), and the rows it left as they were."""
    bundles = body.get("proposals") or ([body["proposal"]] if body.get("proposal") else [])
    lines = [f"仮へ戻しました: {len(body['moved'])} 件 ({f'束 {bundles[0]}' if len(bundles) == 1 else f'持ち主の段ごとの束 {len(bundles)} 本: ' + ', '.join(str(number) for number in bundles)}。 操作者が決めるまで着手しません。 確定すると元の状態へ戻ります)"
             if body["moved"] else "仮へ戻した行はありません"]
    if body.get("already"):
        lines.append(f"すでに仮の行 (そのまま): {', '.join(f'#{number}' for number in body['already'])}")
    if body.get("kept"):
        lines.append(f"操作者の問い (あなたの番に出たまま。 戻していません): {', '.join(f'#{number}' for number in body['kept'])}")
    return "\n".join(lines)


def wrote_text(body: dict[str, Any], verb: str) -> str:
    """The line a write prints: what was done, to which row, and whom the backend tells."""
    told = f"  (知らせる相手: {', '.join(body['told'])})" if body.get("told") else ""
    if "moved" in body:
        return _put_back_text(body)
    if "proposal" in body and "item" in body:
        return f"提案しました: {row_line(body['item'])}  (束 {body['proposal']}。 操作者が決めるまで着手しません)"
    if "proposal" in body:
        return f"提案しました  (束 {body['proposal']}。 操作者が決めるまで書き換わりません)"
    if "settled" in body:
        return f"{verb}  (書いた項目: {body['settled']}、 まだ決まっていない項目: {body['left']}){told}"
    if "taken" in body:
        return f"{verb}  (取り下げた項目: {body['taken']})"
    if body.get("moved_from"):
        return f"置き場の名前を直しました: {body['moved_from']} → {body['work_path']}  ({row_line(body['item'])})"
    if body.get("work_path"):
        return f"{verb}: {body['work_path']}  ({row_line(body['item'])})"
    if "item" in body:
        logged = f"  (置き場の log.md に「{'問いと答え' if verb == ANSWER_VERB else '済'}」の 1 件を足しました)" if body.get("log_written") else ""
        return f"{verb}: {row_line(body['item'])}{told}{logged}"
    if "event" in body:
        event = body["event"]
        return f"{verb}: {event['start']} → {event['end']}  {event['title']}  ({event['id']})"
    if "link" in body:
        return f"{verb}: 線 {body['link']['id']} ({body['link']['kind']})"
    return f"{verb}{told}"


# Why a machine does not answer (`why` of `deck_book_unreachable` and of `unreachable_books`), said in words.
WHY_WORDS = {"asleep": "眠っています", "backend_stopped": "backend が止まっています", "not_given": "版が古く、 この読み書きの口がありません"}


def unreachable_line(book: str, machine: str, why: object, last_seen: object) -> str:
    """The one line that says a book kept on the other machine could not be reached: which machine, why, when it was last seen."""
    seen = f"、 最後に見た時刻 {last_seen}" if last_seen else ""
    return f"帳面 {book} は {machine} の機械に在り、 {WHY_WORDS.get(str(why), str(why))}{seen}"


def unreachable_books_text(body: dict[str, Any]) -> str:
    """The lines under a read that left out the books of a machine that did not answer (none when every book was read)."""
    return "".join(f"\n{unreachable_line(found['book'], found['machine'], found.get('why'), found.get('last_seen'))}。 手元の分だけを出しました" for found in body.get("unreachable_books") or [])
