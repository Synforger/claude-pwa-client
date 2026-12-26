"""Telling the tab that holds a row after a write that named it: a wait that ended (the tier that holds the row), a question of
the operator's that was answered (the tab that holds the question), or a row given to a tier (the tab of that tier). The notice is kept in the book first
(`pending_notices`, the mark of what is owed), then sent as one message with `deliver_or_keep` (which wakes a sleeping tab, and keeps the line
for a tab the account hold stops), and marked delivered when that took it. A notice that could not be sent stays owed: the
patrol of `loops.py` sends it again, at the start of the backend and every few minutes, for a week. The message carries
the book and the row's id only, no title or answer: the tab reads those with `tabs deck show`, which judges what it may
read (a notice that the operator saw or put back a change, or did a thing, names the card or the thing in its detail). Used by `routes/deck.py`, `routes/deck_operator.py` and `loops.py`.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Sequence

from fastapi import HTTPException

from backend._common import config as _config
from backend._common.state import sessions_meta
from backend._internal.stop_signal import BackendStopping
from backend.deck.doors.notice_relay import notice_route
from backend.deck.doors.notice_relay.notice_carry import Carried, carry
from backend.deck.doors.notice_relay.notice_route import NoticeRoute
from backend.deck.doors.open_books import database_of
from backend.deck.doors.tier_id import make_tier_id, split_tier_id
from backend.deck.notice import NOTE_BREAK, Notice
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
    NoticeKind.DECIDED: "あなたが出した提案 {detail} (帳面 {book}) を操作者が決めました",
    NoticeKind.WITHDRAWN: "あなたが出した提案 {detail} (帳面 {book}) を操作者が取り下げました",
    NoticeKind.OFF_RULE: "",
    NoticeKind.DIGEST: "",
    NoticeKind.SEEN: "操作者があなたの変更『{detail}』(帳面 {book}) を見ました",
    NoticeKind.REVERTED: "操作者があなたの変更『{detail}』(帳面 {book}) を元へ戻しました",
    NoticeKind.CHECKED: "あなたが操作者に出した依頼 {item} (帳面 {book}) は、 確かめが当たったので機械が済にしました。 証拠: {detail}",
    NoticeKind.DID: "操作者が『{detail}』をやったと押しました",
    NoticeKind.REVIEW_ASKED: ("Deck の行 {item} (帳面 {book}) があなたの段にレビューを頼んでいます。 見てから `tabs deck pass {item}` で通すか、 "
                              "`tabs deck fix {item} --reason \"<直してほしい事>\"` で返してください"),
    NoticeKind.REVIEW_PASSED: "Deck の行 {item} (帳面 {book}) のレビューが通りました。 進行中に戻っていて、 済にできます",
    NoticeKind.REVIEW_FIX: "Deck の行 {item} (帳面 {book}) のレビューが直してで返り、 進行中に戻りました。 理由: {detail}",
    NoticeKind.NEXT_CHECK: ("あなたの段が持つ Deck の行 {item} (帳面 {book}) は待ちのままで、 次に当てる日 {detail} を過ぎました。 待っている相手に当て直し、 `tabs deck set <番号> --next-check <次の日>` で日を直すか、 "
                            "待ちが済んだなら `tabs deck todo <番号>` か `done` で動かしてください"),
    NoticeKind.DUE_FOLLOW: ("あなたの段が持つ Deck の行 {item} (帳面 {book}) の期日は、 合わせた先が動きました: {detail}。 期日を合わせ直すか (`tabs deck set <番号> --due <日>`)、 "
                            "合わせた先を直してください (`--due-follows`)"),
    NoticeKind.RECHECK: ("あなたが操作者に出した依頼 {item} (帳面 {book}) は、 期日 {detail} の翌日になっても開いたままです。 まだ要りますか。 "
                         "要らなければ閉じ (済か取りやめ)、 要るなら期日を直してください。 直るまで操作者の画面の札には「作った側が当て直し中」と出ます"),
}

_tasks: set[asyncio.Task] = set()
_in_flight: set[tuple[str, int]] = set()


# What the notice of a decision says when the operator wrote a sentence with it: the proposal (or, for the changes a tab wrote on its own, the day and how many), then the sentence.
NOTED_SENTENCES = {
    NoticeKind.DECIDED: "操作者が提案『{detail}』を通した: {note}",
    NoticeKind.WITHDRAWN: "操作者が提案『{detail}』を取り下げた: {note}",
    NoticeKind.SEEN: "操作者が変更『{detail}』を見た: {note}",
    NoticeKind.REVERTED: "操作者が変更『{detail}』を戻した: {note}",
    NoticeKind.DID: "操作者が『{detail}』をやったと押しました: {note}",
}
# What a `review_fix` with no reason says: the reviewer was taken off while the row was in review.
REVIEW_DROPPED_SENTENCE = "Deck の行 {item} (帳面 {book}) はレビューの相手が外れ、 進行中に戻りました"


def _off_rule_text(notice: Notice, book: str) -> str:
    """The message of rows that no longer fit the rules: the lines (`#<row> : <codes>`) and how each kind of code is mended."""
    return (f'{CLIENT_NOTICE_OPENING}\n<{TAG} kind="{notice.kind.value}" book="{book}" item="{notice.item_id}">\n'
            f"Deck の決まりに合わなくなった行があります (帳面 {book})。 行と、 断られる理由のコードです:\n{notice.detail}\n"
            f"直し方: `tabs deck show <番号> --book {book}` で読み、 `missing_field:<欄>` は `tabs deck set <番号> --<欄> <値>` で欄を埋めてください。 "
            "`parent_must_be:*` と `parent_closed:*` は付け先の親が合いません: 本物の親を決め直すか、 その項目を取り下げて出し直してください。 "
            "行の後ろが (問い) の行は、 操作者を待っている問いが今の形でない物です。 `missing_field:since_last|now_state|outcomes|conclusion` は欄が無く、 "
            "`unreadable_words:<欄>:<語>` は行の番号・commit の hash・棚卸しの番号・票の名前が入っています。 番号を使わない普通の文で、 `tabs deck ask <問い> --under <番号> --rewrite "
            "--since-last <その後の流れ> --now <今どうなっているか> --outcome \"<候補>: <選ぶと起きる事>\" (候補の数だけ) --recommendation <推奨> --conclusion <理由> --candidates <a,b> --due <日>` で書き直します。 "
            "直るまで、 `tabs deck mine` の末尾に「決まりに合わない行」と出ます\n</" + TAG + ">")


def _digest_text(notice: Notice, book: str) -> str:
    """The message of a digest of what stands still: its words are made when it is kept (`rules/stall_digest_text.py`)."""
    return (f'{CLIENT_NOTICE_OPENING}\n<{TAG} kind="{notice.kind.value}" book="{book}" item="{notice.item_id}">\n'
            f"{notice.detail}\n中身は `tabs deck show <番号> --book {book}` で読めます\n</{TAG}>")


def notice_text(notice: Notice, book: str) -> str:
    """The message a notice is sent as: the client's opening line, then a block that names the kind, the book and the row. A decision of a proposal
    that carries the operator's sentence (after `NOTE_BREAK` in the detail) says the proposal and the sentence."""
    if notice.kind is NoticeKind.OFF_RULE:
        return _off_rule_text(notice, book)
    if notice.kind is NoticeKind.DIGEST:
        return _digest_text(notice, book)
    detail, has_note, note = notice.detail.partition(NOTE_BREAK)
    if notice.kind is NoticeKind.REVIEW_FIX and not notice.detail:
        sentence = REVIEW_DROPPED_SENTENCE.format(item=notice.item_id, book=book)
    elif notice.kind is NoticeKind.REVIEW_FIX:
        # the whole reason, whatever lines it has
        sentence = SENTENCES[notice.kind].format(item=notice.item_id, book=book, detail=notice.detail)
    elif has_note and notice.kind in NOTED_SENTENCES:
        sentence = NOTED_SENTENCES[notice.kind].format(detail=detail, note=note)
    else:
        sentence = SENTENCES[notice.kind].format(item=notice.item_id, book=book, detail=detail)
    if notice.kind in (NoticeKind.DECIDED, NoticeKind.WITHDRAWN):
        return (f'{CLIENT_NOTICE_OPENING}\n<{TAG} kind="{notice.kind.value}" book="{book}" item="{notice.item_id}">\n'
                f"{sentence}。 中身は `tabs deck proposals --book {book}` で読めます\n</{TAG}>")
    return (f'{CLIENT_NOTICE_OPENING}\n<{TAG} kind="{notice.kind.value}" book="{book}" item="{notice.item_id}">\n'
            f"{sentence}。 中身は `tabs deck show {notice.item_id} --book {book}` で読めます\n</{TAG}>")


def is_remote_tab(text: str) -> bool:
    """Whether `text` names a tab of the other machine, written `<machine>:<tab id>` (how a row written through that machine records its tab)."""
    return notice_route.remote_tab_of(text, _config.AGENT_MESSAGE_PEERS) is not None


def tab_for(to: str) -> str | None:
    """The tab a notice goes to (a tier written with the other machine's name is read as this machine's tier, for when that machine has no tab of it): `to` when it is a tab's id of this machine or a tab of the other machine (`is_remote_tab`), else the tab of the tier `to` names (a tier tab before any other;
    a child tab or a fork is not the tier's tab). None when no tab works there."""
    if to in sessions_meta or is_remote_tab(to):
        return to
    if (named := notice_route.remote_tier_of(to, _config.AGENT_MESSAGE_PEERS)) is not None:
        to = named[1]
    if split_tier_id(to) is None:
        return None
    holders = [(tab_id, meta) for tab_id, meta in sessions_meta.items()
               if not meta.child and meta.parent_id is None and make_tier_id(meta.agent_id, tab_tier(tab_id)) == to]
    holders.sort(key=lambda held: (held[1].tier_tab is None, -held[1].created_at))
    return holders[0][0] if holders else None


async def route_of(database: DeckDatabase, pending: PendingNotice) -> NoticeRoute:
    """Where the owed notice goes: to the other machine for a tab of it, or for a tier whose row that machine's tab wrote last; else to this machine."""
    machines = _config.AGENT_MESSAGE_PEERS
    to = pending.notice.to
    if not machines or to in sessions_meta:
        return NoticeRoute()
    last_writer = None
    # a digest names its machine when it is made: who wrote its row last says nothing of where it goes
    if pending.notice.kind is not NoticeKind.DIGEST and notice_route.remote_tab_of(to, machines) is None and split_tier_id(to) is not None:
        last_writer = notice_route.last_tab_writer(await asyncio.to_thread(read_service.events_of, database, pending.notice.item_id))
    return notice_route.route_of(to, last_writer, machines)


def tell(book: str, database: DeckDatabase, notices: Sequence[Notice]) -> list[str]:
    """Keep the notices as owed and send each in the background (a send may wake a tab, which takes a while). → who they name
    (the `to` of each). Called from the event loop."""
    kept = pending_notice_service.keep_notices(database, notices)
    for pending in kept:
        task = asyncio.get_running_loop().create_task(send_one(book, database, pending))
        _tasks.add(task)
        task.add_done_callback(_tasks.discard)
    return [pending.notice.to for pending in kept]


async def send_one(book: str, database: DeckDatabase, pending: PendingNotice, *, unreachable: set[str] | None = None) -> bool:
    """Send one owed notice. → True when the tab took it (it is marked delivered), or took it maybe (typed, its row did not
    show: marked delivered too). A notice with no tab to go to is left owed and not counted; one that failed is counted and
    left owed. A notice for the other machine is carried there (`unreachable` holds the machines that did not answer in this pass of the patrol: they are not called again, and a machine that
    does not answer now is added)."""
    key = (str(database.path), pending.id)
    if key in _in_flight:
        return False
    _in_flight.add(key)
    try:
        route = await route_of(database, pending)
        if route.machine is not None:
            return await _carry_one(book, database, pending, route, unreachable)
        return await _send_here(book, database, pending)
    finally:
        _in_flight.discard(key)


async def _send_here(book: str, database: DeckDatabase, pending: PendingNotice) -> bool:
    """Send an owed notice to a tab of this machine: the tab it names, or the tab of the tier it names (False, owed and not counted, when there is none)."""
    tab_id = tab_for(pending.notice.to)
    if tab_id is None:
        return False
    try:
        await deliver_or_keep(tab_id, notice_text(pending.notice, book))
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
    await _mark_delivered_for_sure(database, pending.id)
    logger.info("deck notice delivered book=%s notice=%s kind=%s to=%s", book, pending.id, pending.notice.kind.value, tab_id)
    return True


async def _carry_one(book: str, database: DeckDatabase, pending: PendingNotice, route: NoticeRoute, unreachable: set[str] | None) -> bool:
    """Carry an owed notice to the other machine (`notice_relay/notice_carry.py`): delivered there → marked delivered; refused → counted and owed; no answer → owed, and the machine is left alone for the rest of this pass; a tier the other machine has no tab for → sent to this machine's tab of the tier."""
    machine = route.machine or ""
    if unreachable is not None and machine in unreachable:
        return False
    try:
        carried = await carry(book, pending, route, notice_text(pending.notice, book))
    except BackendStopping:
        return False
    if carried is Carried.UNREACHABLE:
        logger.info("deck notice stays owed, %s does not answer book=%s notice=%s", machine, book, pending.id)
        if unreachable is not None:
            unreachable.add(machine)
        await asyncio.to_thread(pending_notice_service.count_failed_try, database, pending.id)
        return False
    if carried is Carried.NO_TAB and route.tier is not None:
        # a tier whose tab is on neither machine is told by whoever has one: this machine's tab of the tier, and owed (not counted) when it has none either
        return await _send_here(book, database, pending)
    if carried is Carried.FAILED or carried is Carried.NO_TAB:
        logger.warning("deck notice not delivered book=%s notice=%s to=%s on %s", book, pending.id, route.tab or route.tier, machine)
        await asyncio.to_thread(pending_notice_service.count_failed_try, database, pending.id)
        return False
    await _mark_delivered_for_sure(database, pending.id)
    logger.info("deck notice delivered book=%s notice=%s kind=%s to=%s on %s", book, pending.id, pending.notice.kind.value, route.tab or route.tier, machine)
    return True


async def _mark_delivered_for_sure(database: DeckDatabase, notice_id: int) -> None:
    """Mark a notice delivered so that the end of the loop (the end of a pass of `asyncio.run`, the stop of the backend) cannot drop the mark of a message that is in the tab.
    The mark is put to the pool at once, with no wait before it, and shielded: a cancel that comes while it is queued or running leaves it to go on, and the notice is
    not owed again (and typed a second time) by the next pass."""
    await asyncio.shield(asyncio.get_running_loop().run_in_executor(None, pending_notice_service.mark_delivered, database, notice_id))


def _may_have_arrived(error: Exception) -> bool:
    """Whether the refusal of the delivery says the notice may be in the tab (`agent_message_unconfirmed`)."""
    return (isinstance(error, HTTPException) and isinstance(error.detail, dict)
            and error.detail.get("code") == UNCONFIRMED_CODE)


async def resend_owed() -> int:
    """Send again what is owed in every declared book whose file is there, after giving up what is a week old. → how many
    were delivered. Called at the start of the backend and by the patrol."""
    delivered = 0
    unreachable: set[str] = set()
    for declaration in read_declarations().books:
        if not declaration.database_file.is_file():
            continue
        database = await asyncio.to_thread(database_of, declaration)
        for gone in await asyncio.to_thread(pending_notice_service.give_up_old, database):
            logger.warning("deck notice given up book=%s notice=%s to=%s", declaration.name, gone.id, gone.notice.to)
        for pending in await asyncio.to_thread(pending_notice_service.owed_notices, database):
            delivered += await send_one(declaration.name, database, pending, unreachable=unreachable)
    return delivered
