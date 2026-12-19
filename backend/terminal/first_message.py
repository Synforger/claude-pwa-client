"""launcher の agent で、 最初の発話を渡して claude を起動する。

launcher (= agent cfg `launcher: true`) の新しい会話は、 最初の発話が来るまで claude を起動しない
(= `session_resolver.resolve_launch_alias` が何も打たない)。 送信が来た時、 その pane に claude が
まだ居なければ、 本文を file に書いて `<alias> --first-message-file <file>` を打つ。 launcher が
発話を見て起動の仕方を決め、 本文を最初のメッセージとして claude に渡す (= 打鍵ではなく引数なので
複数行でも崩れない)。

階層のタブとして置いたタブ (= `SessionDef.tier_tab`、 `backend/tier_tabs/`) と、 別のタブからの連絡で始まる
会話 (= 連絡の本文からは階層が決まらないので、 タブが覚えている階層 `SessionDef.tier`、 覚えていなければ `normal`) は、 最初の発話の代わりに
その階層の封筒で起動し、 送られた本文は claude が打鍵を受け取れるようになってから次の発話として打つ
(= 本文を封筒に足すと 1 行目が client の文になり、 人が打った発話として数えられなくなる)。 自動の入れ替えの
発話は自分の階層を運ぶので、 そのまま最初の発話にする。 子のタブの新しい会話は、 仕事を渡す最初の発話と入れ替えの
ほかは、 誰の発話で始まっても封筒で起動し、 封筒に子の行 (= `backend/_common/child_role.py`) を持たせる (= 無いと、
子が親と同じ起動をして親の仕事を進める)。

claude の居ない pane に届いた発話は、 そのタブに開き直せる最後の会話があれば、 新しい会話を始めずにそれを開き直して
から打つ (= 眠らせ損ねて後から終わった claude、 落ちた claude。 新しい会話で始めると、 タブの会話が黙って消える)。 新しい
会話で始めるのは、 自動の入れ替えの発話、 会話をまだ持たないタブ (= 置いたばかりの階層のタブ、 立てたばかりの子)、 ⟳ の
やり直し (= `request_fresh`) の後だけ。

「claude がまだ居ない」 は pane のプロセスで決める (= backend の記憶に頼ると、 再起動を跨いだ時に
本文が zsh へコマンドとして打たれる)。 起動を打った後は `input_ready` の旗で次の送信を待たせる
(= 起動途中の wrapper へ打鍵が流れ込まない)。

A launch stays in flight until its claude announces itself (`input_ready.launching`), however long the machine takes
to start it. While it is in flight no second launch is typed, and every message that arrives for the tab (the one the
launch was typed for included) is held here and typed in order once the claude's screen is up, each checked for
receipt (`receipt.deliver_to_woken`). Nothing is typed into a pane whose claude has not announced itself. A held
message from the screen carries the screen's send id; when it is not taken in the end, the screen is told
(`send_failed`), so the bubble says it was not delivered and the text goes back into the input.

Each held message has an id (`hold_id`), which the answer `launched` carries, so that the sender that waits for the
message can ask whether it is still held (`still_held`) or went on to a window's keeping (`moved_to_window`). A stop of
the backend ends the hold and keeps nothing: `give_back_held` tells the screens of what was not handed to the typing,
and the senders that wait are told by the same asking. A launch typed before a stop leaves a mark in a file
(`input_ready.note_launch_typed`), which the backend reads back when it starts (`settle_restored_launches` looks at the
panes afterwards).
"""
from __future__ import annotations

import asyncio
import logging
import os
import re
import uuid
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from backend._common import child_role
from backend._internal.stop_signal import BackendStopping, is_stopping, until_stop
from backend._common.state import SessionDef, jsonl_event_broadcaster, sessions_meta
from backend.jsonl.jsonl_predicates import AGENT_MESSAGE_OPENINGS, ROLLOVER_OPENING, is_client_message, unwrap_pasted
from backend.terminal import input_ready
from backend.terminal.prompt_detector import claude_tui_owns_screen
from backend.terminal.pane_order import deciding_launch, in_typing_order, is_deciding_launch, run_to_end
from backend.terminal.pty_discover import claude_in_pane, register_claude_when_ready, scan_panes
from backend.terminal.runner import tmux_send_keys, wait_until_typeable
from backend.terminal.session_resolver import (
    ensure_pty_session_for,
    first_message_command,
    move_before_reopening,
    resume_command_for,
    uses_launcher,
)
from backend.terminal.tier import DEFAULT_TIER
from backend.tier_tabs.envelope import envelope

logger = logging.getLogger(__name__)

# launcher が claude を起動するまでの上限 (= binding 登録の探索)。 封筒で起動した後に本文を打つ前の待ちにも使う
# (= launcher は起動の前にエージェントを pull するので、 送信口の待ちの上限より長くかかる)。
LAUNCH_DISCOVER_SEC = 60.0

# The block a child tab's first message carries its tier in (= written by `tabs new`, read by the launcher).
CHILD_START = re.compile(r"^<child-start>$", re.M)

# What `pty_send` answers when the backend stops at the end of a launch's typing: the launch is typed, and the text that
# was to be kept for it is not (= told to the screen as it is, and `deliver_to_woken` raises `BackendStopping`).
STOPPED_REASON = "stopped"

# How many ids of held messages that went on to a window's keeping are remembered, for the senders that still wait.
MOVED_TO_WINDOW_KEPT = 256


@dataclass
class _Held:
    """A message kept for a tab's launch: the text, the screen's id of the send (`send_id`) and the tab that sent it
    (`sender_tab`) to tell if it does not arrive, and the id the sender asks about (`hold_id`)."""
    text: str
    send_id: str | None
    sender_tab: str | None
    hold_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    screen_told: bool = False
    # Handed to the typing while it stays in `_held` (= a launch given up sends it again): it may be typed by now.
    handed: bool = False


@dataclass(frozen=True)
class _LaunchTyped:
    """A launch that went into the pane: the id of the message kept for it (None when the launch carries the text
    itself), and whether the backend was stopping by then, which kept nothing."""
    hold_id: str | None = None
    stopped: bool = False


# Messages held for a tab while its launch is in flight, in the order they arrived, and the one task per tab that types
# them (= kept referenced, or it may be collected before it ends).
_held: dict[str, list[_Held]] = {}
_typers: dict[str, asyncio.Task] = {}
# The ids of held messages a window kept in the end (= the typing answered `held`), newest last.
_moved_to_window: deque[str] = deque(maxlen=MOVED_TO_WINDOW_KEPT)

# ⟳ のやり直しで、 次の発話を新しい会話で始めるタブ (= backend の再起動を跨ぐと消え、 その時は開き直す側に倒れる)。
_fresh_requested: set[str] = set()


def holds_messages(session_id: str) -> bool:
    """Whether messages for the tab wait for its launch to finish (= they are typed once its claude can read them)."""
    return bool(_held.get(session_id))


def operator_held_count(session_id: str) -> int:
    """How many of the messages waiting for the tab's launch the operator sent (= no other tab sent them, and they are
    not the client's own envelopes, which `pty_send` takes as a sender of none too)."""
    return sum(item.sender_tab is None and not is_client_message(item.text) for item in _held.get(session_id, []))


def still_held(hold_id: str | None) -> bool:
    """Whether the message of `hold_id` is still kept for a launch, not yet handed to the typing: nothing of it was typed.
    One that a launch given up is sending again is handed (`_Held.handed`), though it stays in the table."""
    return hold_id is not None and any(
        item.hold_id == hold_id and not item.handed for items in _held.values() for item in items)


def moved_to_window(hold_id: str | None) -> bool:
    """Whether the message of `hold_id` was typed to the tab and a window kept it (= it comes when the window is gone)."""
    return hold_id is not None and hold_id in _moved_to_window


def give_back_held(put_in_streams: Callable[[str, dict], object]) -> None:
    """The backend is stopping: tell each screen whose message is still kept for a launch, and not handed to the typing,
    that it was not delivered (`send_failed`). `put_in_streams(session_id, event)` puts the event into the queue of each
    open stream of the tab, ahead of the end of the stream (= a publish would come after it). Nothing is kept for a
    restart; the senders that wait ask `still_held`."""
    for session_id, items in list(_held.items()):
        for item in items:
            if item.send_id is not None and not item.screen_told and not item.handed:
                item.screen_told = True
                put_in_streams(session_id, {"type": "send_failed", "sid": session_id, "send_id": item.send_id})


async def settle_restored_launches(session_ids: list[str]) -> None:
    """Look once at the panes of the launches that `input_ready.restore_launch_marks` put back at the start, and end the
    ones that are not on their way: the tab has no pane, or its pane shows Claude's input (= its announcement did not
    reach the backend while it was down). A pane that holds a shell, or a claude still drawing, is left to the launch."""
    from backend.terminal import receipt  # noqa: PLC0415  (= receipt imports this module)
    panes = await asyncio.to_thread(scan_panes, session_ids)
    for session_id in session_ids:
        pane = panes.get(session_id)
        if pane is None or not pane.has_session:
            logger.info("launch marks: the pane is gone, the launch is dropped session=%s", session_id)
            input_ready.mark_ready(session_id)
        elif pane.runs_claude and claude_tui_owns_screen(await asyncio.to_thread(receipt.pane_text, session_id)):
            logger.info("launch marks: the claude shows its input, the launch is over session=%s", session_id)
            input_ready.mark_ready(session_id)


def request_fresh(session_id: str) -> None:
    """Start the tab's next conversation anew instead of reopening its last one (= the ⟳ restart resets the context)."""
    _fresh_requested.add(session_id)


def _uploads_dir() -> Path:
    from backend._common.config import UPLOADS_TMP  # noqa: PLC0415
    return UPLOADS_TMP


def _message_file(session_id: str, text: str) -> Path:
    """本文を本人だけが読める file に書く (= launcher が読んだら消す)。"""
    folder = _uploads_dir()
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"first-message-{session_id}-{uuid.uuid4().hex}.txt"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(text)
    return path


async def _typeable(session_id: str) -> bool:
    """Whether the tab's pane takes keys within `INPUT_READY_TIMEOUT_SEC`. False too when the backend stops first, which
    leaves nothing typed (= the launch fails as it does when the pane does not come up)."""
    try:
        return await until_stop(wait_until_typeable(session_id, input_ready.INPUT_READY_TIMEOUT_SEC))
    except BackendStopping:
        return False


async def launch_with_first_message(session_id: str, text: str, send_id: str | None = None, sender: str | None = None,
                                    hold_id: str | None = None) -> dict | None:
    """claude がまだ居ない launcher の pane なら、 text を最初の発話として起動して結果を返す。
    対象外 (= launcher でない / 起動中 / 既に claude が居る) は None (= 呼び手は通常の送信へ)。
    `send_id` is the screen's id of the send and `sender` the tab that sent it, told back when a text held to be typed
    later is not taken; `hold_id` is the id of a held text that is sent again after its launch was given up."""
    if not uses_launcher(session_id):
        return None
    # A tab with no claude that has a conversation to reopen is put on the account it may run on first: the move opens
    # the tab again itself, so it is made outside `deciding_launch`. A message of another tab was refused by
    # `agent_messages._wake` when the move was not made; what comes here is opened where the tab is.
    await move_before_reopening(session_id, with_shell=True)
    await ensure_pty_session_for(session_id)
    async with deciding_launch(session_id) as waited:
        # what came while another's launch was being typed waits behind that launch
        if waited and (held := _hold_behind_launch(session_id, text, send_id, sender, hold_id)) is not None:
            return held
        if not input_ready.is_ready(session_id) or await asyncio.to_thread(claude_in_pane, session_id):
            return None
        # read again: a launch may have started, or the tab closed, during the look
        if not input_ready.is_ready(session_id) or not uses_launcher(session_id):
            return None
        return await _launch(session_id, text, send_id, sender, hold_id)


async def _launch(session_id: str, text: str, send_id: str | None, sender: str | None, hold_id: str | None) -> dict:
    """Start the claude of a pane that holds a shell, with `text`. The answer carries the id of the message kept for the
    launch (`hold_id`), when it keeps one."""
    meta = sessions_meta.get(session_id)
    if meta is not None and meta.sleeping_claude_sid() is not None:
        return await _reopen_then_send(session_id, text, send_id, sender, hold_id)
    fresh = session_id in _fresh_requested
    _fresh_requested.discard(session_id)
    if meta is not None and not fresh and not _opens_a_conversation(meta, text) and resume_command_for(session_id):
        logger.info("tab without a claude: reopening its last conversation instead of starting a new one session=%s",
                    session_id)
        return await _reopen_then_send(session_id, text, send_id, sender, hold_id)
    tier = _placed_tier(session_id, text)
    first = envelope(tier, _child_lines(meta)) if tier is not None else text
    command = first_message_command(session_id, _message_file(session_id, first))
    input_ready.mark_starting(session_id)
    # 立て直した直後の pane (= 自動の入れ替え) は、 tmux が session を作り終えるまで打鍵を受けない。
    # 入力行に残った打ちかけ (= 前の失敗の残り) を消してから打つ。
    held = _Held(text, send_id, sender, hold_id or uuid.uuid4().hex) if tier is not None else None
    typed = await run_to_end(_type_launch(session_id, command, held)) if await _typeable(session_id) else None
    if typed is None:
        input_ready.mark_ready(session_id)
        logger.warning("first message launch failed session=%s", session_id)
        return {"ok": False, "reason": "launch_failed"}
    logger.info("first message launch session=%s tier_tab=%s", session_id, tier)
    return _launched_answer(typed)


def _launched_answer(typed: _LaunchTyped) -> dict:
    """What `pty_send` answers for a launch that was typed: `launched` with the id of the kept message, or `stopped` when
    the backend was stopping and the message was not kept."""
    if typed.stopped:
        return {"ok": False, "reason": STOPPED_REASON}
    return {"ok": True, "launched": True, **({"hold_id": typed.hold_id} if typed.hold_id is not None else {})}


async def _type_launch(session_id: str, command: str, held: _Held | None) -> _LaunchTyped | None:
    """Type `command` into the shell and, once it is typed, keep `held` for the claude it starts (not when the backend
    is stopping: nothing outlives it, and the sender is told so). → None when it was not typed. A caller that is
    cancelled does not stop this half way (`run_to_end`): a launch typed without its message would lose the message."""
    if not await in_typing_order(
            session_id,
            lambda: tmux_send_keys(session_id, key="C-u") and tmux_send_keys(session_id, text=command, enter=True)):
        return None
    input_ready.note_launch_typed(session_id)
    asyncio.create_task(register_claude_when_ready(session_id, max_wait=LAUNCH_DISCOVER_SEC))
    if held is None:
        return _LaunchTyped()
    if is_stopping():
        return _LaunchTyped(stopped=True)
    return _LaunchTyped(hold_id=_hold(session_id, held))


def hold_while_launching(session_id: str, text: str, send_id: str | None = None, sender: str | None = None,
                         hold_id: str | None = None) -> dict | None:
    """Keep `text` for the tab while a launch typed into its pane is still starting, to be typed once that claude takes
    input. `send_id` is the screen's id of the send and `sender` the tab that sent it, told back when the text is not
    taken. → the send's answer, or None when no launch is in flight (= the caller sends as usual), or when a launcher's
    launch is still being typed (= `launch_with_first_message` then waits for it, so that this text comes after the one
    that launches)."""
    if is_deciding_launch(session_id) and uses_launcher(session_id):
        return None
    return _hold_behind_launch(session_id, text, send_id, sender, hold_id)


def _hold_behind_launch(session_id: str, text: str, send_id: str | None, sender: str | None,
                        hold_id: str | None) -> dict | None:
    if not input_ready.launching(session_id):
        return None
    kept = _hold(session_id, _Held(text, send_id, sender, hold_id or uuid.uuid4().hex))
    logger.info("launch in flight: holding the message until its claude takes input session=%s", session_id)
    return {"ok": True, "launched": True, "hold_id": kept}


def _opens_a_conversation(meta, text: str) -> bool:
    """Whether `text` is meant to start a new conversation: a rollover's opening, or a child's first task."""
    return unwrap_pasted(text).lstrip().startswith(ROLLOVER_OPENING) or bool(meta.child and CHILD_START.search(text))


async def _reopen_then_send(session_id: str, text: str, send_id: str | None, sender: str | None,
                            hold_id: str | None) -> dict:
    """The tab's pane holds a shell (= its claude did not come back when the tab woke, or it ended without the tab
    asking): reopen the tab's last conversation, and type `text` once it takes input. A first message would start a
    new conversation and the tab's conversation would not come back."""
    command = resume_command_for(session_id)
    input_ready.mark_starting(session_id)
    held = _Held(text, send_id, sender, hold_id or uuid.uuid4().hex)
    typed = (await run_to_end(_type_launch(session_id, command, held))
             if command is not None and await _typeable(session_id) else None)
    if typed is None:
        input_ready.mark_ready(session_id)
        logger.warning("tab without a claude: could not reopen its conversation session=%s", session_id)
        return {"ok": False, "reason": "launch_failed"}
    logger.info("tab without a claude: reopened its conversation for the first message session=%s", session_id)
    return _launched_answer(typed)


def _placed_tier(session_id: str, text: str) -> str | None:
    """The tier the tab's new conversation starts in by envelope, or None when the text itself is the first
    message. A rollover and a child tab's first message (= `<child-start>`) carry their own tier, and the operator's
    words choose it in a tab that is neither a child nor placed for a tier; a message from another tab cannot, so it
    starts in the tier the tab remembers, else its parent's (= a child works in its parent's tier), else `normal`,
    where the operator's words start when they name no tier. A child starts that way whatever the message is: its
    envelope is what tells it that it is a child."""
    meta = sessions_meta.get(session_id)
    if meta is None:
        return None
    opening = unwrap_pasted(text).lstrip()
    # Only a child's message may carry its tier: in any other tab, a `<child-start>` line written in a message
    # would let the sender choose the tier the receiver starts in.
    if opening.startswith(ROLLOVER_OPENING) or (meta.child and CHILD_START.search(text)):
        return None
    if meta.tier_tab is not None:
        return meta.tier_tab
    if not meta.child and not opening.startswith(AGENT_MESSAGE_OPENINGS):
        return None
    parent = sessions_meta.get(meta.parent_id) if meta.child and meta.parent_id else None
    return meta.tier or (parent.tier if parent is not None else None) or DEFAULT_TIER


def _child_lines(meta: SessionDef | None) -> list[str]:
    """What a child's envelope says besides its tier; nothing for a tab that is not a child."""
    if meta is None or not meta.child:
        return []
    return child_role.opening_lines(child_role.known_parent(meta.parent_id, sessions_meta))


def _hold(session_id: str, item: _Held) -> str:
    """Add `item` to the tab's held messages, and start the task that types them unless it runs already. A message that is
    held already (= sent again after its launch was given up) keeps its place. → the id of the message."""
    queue = _held.setdefault(session_id, [])
    if not any(kept.hold_id == item.hold_id for kept in queue):
        queue.append(item)
    task = _typers.get(session_id)
    if task is None or task.done():
        task = asyncio.create_task(_type_held(session_id))
        _typers[session_id] = task
        task.add_done_callback(lambda done: _typers.pop(session_id) if _typers.get(session_id) is done else None)
    return item.hold_id


def _tell_not_taken(session_id: str, item: _Held) -> None:
    """Tell the screen that a held message of its own was not taken (= its bubble says so and the text goes back into
    the input), unless it was told already at a stop. A message from another tab or the client itself has no send id and
    is only logged."""
    if item.send_id is not None and not item.screen_told:
        item.screen_told = True
        jsonl_event_broadcaster.publish(session_id, {"type": "send_failed", "sid": session_id, "send_id": item.send_id})


async def _type_held(session_id: str) -> None:
    """Type the tab's held messages one by one, each once the launch in flight has ended and Claude's screen is up.
    A launch given up is followed by sending the held messages again, which launches anew with the first of them. A stop
    of the backend ends it where it is: what is still held is told back at the stop (`give_back_held`)."""
    # routes and receipt import this module.
    from backend.terminal import receipt, routes  # noqa: PLC0415
    while _held.get(session_id) and not is_stopping():
        if not await input_ready.wait_launched(session_id):
            logger.error("launch given up: no claude announced itself in %.0fs session=%s; sending the held messages "
                         "again", input_ready.LAUNCH_GIVE_UP_SEC, session_id)
            input_ready.abandon_launch(session_id)
            await _send_held_again(session_id, routes)
            continue
        if not await receipt.wait_for_claude_screen(session_id):
            logger.warning("held message: the screen of session=%s did not look like Claude's; typing anyway", session_id)
        if is_stopping():
            return
        item = _held[session_id].pop(0)
        try:
            taken = await receipt.deliver_to_woken(session_id, item.text, send_id=item.send_id, sender=item.sender_tab)
        except (receipt.StoppedBeforeTyping, BackendStopping):
            return      # the sender that waits is told by the stop; the screen of a message handed to the typing is not
        except Exception:
            # The tab may have been closed meanwhile; the next held message is still tried.
            logger.exception("a held message could not be typed session=%s", session_id)
            taken = None
        if taken is not None and taken.held:
            _moved_to_window.append(item.hold_id)
        elif taken is None or not taken.stage:
            logger.error("a held message was not taken session=%s", session_id)
            _tell_not_taken(session_id, item)
    if not is_stopping():
        _held.pop(session_id, None)


async def _send_held_again(session_id: str, routes) -> None:
    """Send the held messages again, one by one from the first, as a launch given up asks. A message stays in the table
    until its sending is over, marked handed while it is sent (= a stop in between does not call it undelivered, as it may
    be typed); one that the sending held again (= it launched anew, or came behind that launch) keeps its id and place,
    one that went in or was refused is removed, and one that the stop kept from being typed stays for its sender to ask."""
    from backend.terminal.receipt import NOTHING_TYPED_REASONS  # noqa: PLC0415  (= receipt imports this module)
    for item in list(_held.get(session_id, [])):
        if is_stopping():
            return
        item.handed = True
        result = await routes.pty_send(session_id, {"text": item.text, "enter": True}, None, hold=True,
                                       send_id=item.send_id, sender=item.sender_tab, hold_id=item.hold_id)
        if result.get("hold_id") == item.hold_id:
            item.handed = False          # held again behind a launch: nothing of it was typed
        elif is_stopping() and result.get("reason") in NOTHING_TYPED_REASONS:
            item.handed = False          # not typed because of the stop: it stays, and its sender is told so
            _tell_not_taken(session_id, item)
            return
        else:
            _held[session_id].remove(item)
        if result.get("held"):
            _moved_to_window.append(item.hold_id)
        elif not result.get("ok"):
            logger.error("a held message did not go in session=%s reason=%s", session_id, result.get("reason"))
            _tell_not_taken(session_id, item)
