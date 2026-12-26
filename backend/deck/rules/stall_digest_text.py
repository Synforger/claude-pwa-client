"""The words of a digest of what stands still: the head with the book and the day, then for each kind its rows (`#12 期日 12-24`, never a title) and
one line of what the reader does. Pure. Used by `service/stall_digest_service.py`; the envelope around it is `doors/notice_sender.py`.
"""
from __future__ import annotations

from datetime import date

from backend.deck.rules.dates import parse_date
from backend.deck.rules.stall_digest import Digest, Finding, Section

_HEADINGS = {
    Section.OVERDUE: "期日を過ぎたまま開いている (担当はあなたの段)",
    Section.LATE_REQUEST: "あなたが頼んだ行が、期日から 2 日以上過ぎた",
    Section.DONE_REQUEST: "あなたが頼んだ行が済になった",
    Section.DONE_READY: "下が全部済んだ PJ (持ち主はあなたの段)",
    Section.GIVEN_UP: "担当を渡した知らせが 1 週間届かなかった",
}
_ACTIONS = {
    Section.OVERDUE: "済ませて `tabs deck done <番号> --evidence <証拠> --book {book}`、日が違えば `tabs deck set <番号> --due <日> --book {book}`",
    Section.LATE_REQUEST: "担当の段に当て直し、日が違えば `tabs deck set <番号> --due <日> --book {book}`、要らなければ `tabs deck cancel <番号> --reason <理由> --book {book}`",
    Section.DONE_REQUEST: "`tabs deck show <番号> --book {book}` で証拠を読み、自分の行の残りを進める",
    Section.DONE_READY: "中身を確かめて `tabs deck done <番号> --evidence <証拠> --book {book}`、残りがあれば下にタスクを足す",
    Section.GIVEN_UP: "担当の段が働いているか確かめ、`tabs send` で知らせるか `tabs deck set <番号> --assignee <段> --book {book}` で渡し直す",
}


def digest_body(digest: Digest, book: str, today: date) -> str:
    """The text of `digest` of the book `book` on `today`."""
    lines = [f"Deck の止まっている物のまとめ (帳面 {book}、{today.isoformat()})"]
    for section in Section:
        rows = [finding for finding in digest.listed if finding.section is section]
        if not rows:
            continue
        lines.append(f"## {_HEADINGS[section]}")
        lines += [_row_line(finding) for finding in rows]
        if rest := digest.rest.get(section):
            lines.append(f"ほか {rest} 件")
        lines.append(f"打つ手: {_ACTIONS[section].format(book=book)}")
    return "\n".join(lines)


def _row_line(finding: Finding) -> str:
    due = parse_date(finding.due)
    return f"#{finding.item_id} 期日 {due:%m-%d}" if due else f"#{finding.item_id}"
