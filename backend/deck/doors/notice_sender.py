"""Telling the tab that holds a row after a write that named it: a wait that ended (the tier that holds the row), a question of
the operator's that was answered (the tab that holds the question), a row given to a tier (the tab of that tier), or a fork made
to hold a question of the operator's (the fork). The notice is kept in the book first (`pending_notices`,
the mark of what is owed), then sent as one message with `deliver_or_keep` (which wakes a sleeping tab, and keeps the line
for a tab the account hold stops), and marked delivered when that took it. A notice that could not be sent stays owed: the
patrol of `loops.py` sends it again, at the start of the backend and every few minutes, for a week. The message carries
the book and the row's id only, no title or answer: the tab reads those with `tabs deck show`, which judges what it may
read. Used by `routes/deck.py`, `routes/deck_operator.py` and `loops.py`.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Sequence

from fastapi import HTTPException

from backend._common.state import sessions_meta
from backend._internal.stop_signal import BackendStopping
from backend.deck.doors.open_books import database_of
from backend.deck.doors.tier_id import make_tier_id, split_tier_id
from backend.deck.item import Item
from backend.deck.notice import Notice
from backend.deck.pending_notice import PendingNotice
from backend.deck.service import pending_notice_service, read_service
from backend.deck.store.book_declarations import read_declarations
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import NoticeKind
from backend.jsonl.jsonl_predicates import CLIENT_NOTICE_OPENING
from backend.routes.agent_messages import UNCONFIRMED_CODE, deliver_or_keep
from backend.terminal.tab_tier import tab_tier

logger = logging.getLogger(__name__)

TAG = "deck-notice"
SENTENCES = {
    NoticeKind.UNBLOCKED: "Deck の行 {item} (帳面 {book}) が待っていた物が全部済みました。 続けてよい状態です",
    NoticeKind.ANSWERED: "Deck の行 {item} (帳面 {book}) に操作者の答えが入りました",
    NoticeKind.ASSIGNED: "Deck の行 {item} (帳面 {book}) があなたの段の担当になりました",
    NoticeKind.FORKED: ("あなたは元のタブの会話から分かれたフォークで、 Deck の行 {item} (帳面 {book}) の操作者との会話を持ちます。 この会話の話題はこの問い 1 つだけです。 "
                        "元のタブは別の用事を続けています"),
    NoticeKind.DECIDED: "あなたが出した提案 {detail} (帳面 {book}) を操作者が決めました",
    NoticeKind.ASKING: ("操作者が Deck の行 {item} (帳面 {book}) の問いについて話しに来ました。 その問いを出したタブはもう無いので、 "
                        "あなたの段の担当としてこの行を引き継ぎ、 操作者と話して、 答えが決まったら記録して済にしてください"),
    NoticeKind.PROPOSAL_ASKING: ("操作者が Deck の提案 {detail} (帳面 {book}) について話しに来ました。 その提案を出したタブはもう無いので、 "
                                 "あなたの段の提案として引き継ぎます。 提案を読み、 操作者と話して、 決まらなければ取り下げるか出し直してください"),
}

_tasks: set[asyncio.Task] = set()
_in_flight: set[tuple[str, int]] = set()


def notice_text(notice: Notice, book: str, content: str = "") -> str:
    """The message a notice is sent as: the client's opening line, then a block that names the kind, the book and the row. `content` is the
    question as the fork's conversation with the operator is to open with it (`question_content`), for a `forked` notice."""
    sentence = SENTENCES[notice.kind].format(item=notice.item_id, book=book, detail=notice.detail)
    if notice.kind in (NoticeKind.DECIDED, NoticeKind.PROPOSAL_ASKING):
        return (f'{CLIENT_NOTICE_OPENING}\n<{TAG} kind="{notice.kind.value}" book="{book}" item="{notice.item_id}">\n'
                f"{sentence}。 中身は `tabs deck proposals --book {book}` で読めます\n</{TAG}>")
    if notice.kind is NoticeKind.FORKED:
        return (f'{CLIENT_NOTICE_OPENING}\n<{TAG} kind="{notice.kind.value}" book="{book}" item="{notice.item_id}">\n'
                f"{sentence}。\n{content}\n全文は `tabs deck show {notice.item_id} --book {book}` で読めます。 "
                f"操作者と話し、 答えが決まったら記録して済にしてください\n</{TAG}>")
    return (f'{CLIENT_NOTICE_OPENING}\n<{TAG} kind="{notice.kind.value}" book="{book}" item="{notice.item_id}">\n'
            f"{sentence}。 中身は `tabs deck show {notice.item_id} --book {book}` で読めます\n</{TAG}>")


def _line(label: str, text: str | None) -> str:
    return f"{label}: {text.strip()}\n" if text and text.strip() else ""


def question_content(item: Item | None, source_title: str) -> str:
    """What a question of the operator's says, as the first message of the fork that holds it: the title, the conclusion, the recommendation, the
    candidates, the due and deadline, who asked (the tab the fork was made from, and the tier that owns the row) and why."""
    if item is None:
        return ""
    candidates = " / ".join(candidate for candidate in item.candidates if candidate.strip())
    when = " ".join(part for part in (f"due {item.due}" if item.due else "", f"締切 {item.deadline}" if item.deadline else "") if part)
    return (_line("問い", item.title) + _line("結論", item.conclusion) + _line("推奨", item.recommendation) + _line("候補", candidates)
            + _line("期限", when) + _line("訊いたのは", " / ".join(part for part in (source_title, item.owner) if part))
            + _line("訊いた理由", item.description or item.purpose)).rstrip("\n")


def tab_for(to: str) -> str | None:
    """The tab a notice goes to: `to` when it is a tab's id, else the tab of the tier `to` names (a tier tab before any other;
    a child tab or a fork is not the tier's tab). None when no tab works there."""
    if to in sessions_meta:
        return to
    if split_tier_id(to) is None:
        return None
    holders = [(tab_id, meta) for tab_id, meta in sessions_meta.items()
               if not meta.child and meta.parent_id is None and make_tier_id(meta.agent_id, tab_tier(tab_id)) == to]
    holders.sort(key=lambda held: (held[1].tier_tab is None, -held[1].created_at))
    return holders[0][0] if holders else None


def tell(book: str, database: DeckDatabase, notices: Sequence[Notice]) -> list[str]:
    """Keep the notices as owed and send each in the background (a send may wake a tab, which takes a while). → who they name
    (the `to` of each). Called from the event loop."""
    kept = pending_notice_service.keep_notices(database, notices)
    for pending in kept:
        task = asyncio.get_running_loop().create_task(send_one(book, database, pending))
        _tasks.add(task)
        task.add_done_callback(_tasks.discard)
    return [pending.notice.to for pending in kept]


async def send_one(book: str, database: DeckDatabase, pending: PendingNotice) -> bool:
    """Send one owed notice. → True when the tab took it (it is marked delivered), or took it maybe (typed, its row did not
    show: marked delivered too). A notice with no tab to go to is left owed and not counted; one that failed is counted and
    left owed."""
    key = (str(database.path), pending.id)
    if key in _in_flight:
        return False
    tab_id = tab_for(pending.notice.to)
    if tab_id is None:
        return False
    _in_flight.add(key)
    try:
        await deliver_or_keep(tab_id, notice_text(pending.notice, book, await _content_of(database, pending.notice, tab_id)))
    except BackendStopping:
        return False
    except Exception as error:  # noqa: BLE001 (a failed send is counted and tried again by the patrol, whatever it was)
        if not _may_have_arrived(error):
            logger.warning("deck notice not delivered book=%s notice=%s to=%s: %s", book, pending.id, tab_id, error)
            await asyncio.to_thread(pending_notice_service.count_failed_try, database, pending.id)
            return False
        # Typed, and its row did not show: it may be in the tab, and a notice sent again would be read twice, while one
        # that did not arrive is made up for by the next notice or the tab's own reading of the row.
        logger.warning("deck notice typed but its arrival was not confirmed, counted as delivered book=%s notice=%s to=%s",
                       book, pending.id, tab_id)
    finally:
        _in_flight.discard(key)
    await asyncio.to_thread(pending_notice_service.mark_delivered, database, pending.id)
    logger.info("deck notice delivered book=%s notice=%s kind=%s to=%s", book, pending.id, pending.notice.kind.value, tab_id)
    return True


def _may_have_arrived(error: Exception) -> bool:
    """Whether the refusal of the delivery says the notice may be in the tab (`agent_message_unconfirmed`)."""
    return (isinstance(error, HTTPException) and isinstance(error.detail, dict)
            and error.detail.get("code") == UNCONFIRMED_CODE)


async def _content_of(database: DeckDatabase, notice: Notice, tab_id: str) -> str:
    """What the fork's first message says of its question (empty for a kind that carries none), read when it is sent."""
    if notice.kind is NoticeKind.FORKED:
        parent = sessions_meta.get(tab_id)
        source = sessions_meta.get(parent.parent_id or "") if parent is not None else None
        return question_content(await asyncio.to_thread(read_service.get_item, database, notice.item_id), source.title if source is not None else "")
    return ""


async def resend_owed() -> int:
    """Send again what is owed in every declared book whose file is there, after giving up what is a week old. → how many
    were delivered. Called at the start of the backend and by the patrol."""
    delivered = 0
    for declaration in read_declarations().books:
        if not declaration.database_file.is_file():
            continue
        database = await asyncio.to_thread(database_of, declaration)
        for gone in await asyncio.to_thread(pending_notice_service.give_up_old, database):
            logger.warning("deck notice given up book=%s notice=%s to=%s", declaration.name, gone.id, gone.notice.to)
        for pending in await asyncio.to_thread(pending_notice_service.owed_notices, database):
            delivered += await send_one(declaration.name, database, pending)
    return delivered
