"""エージェントどうしの連絡 (= あるタブの claude から、 別のタブの claude へ)。

タブの中の claude が `POST /agent-messages` を叩くと、 backend が本文に「誰から」 の封筒を付けて
宛先のタブへ届ける。 アカウントが違うタブどうしでも届く (= backend は全部のタブを知っている)。
受けるのは同じ機械の中からの呼び出しだけ。

別の機械のタブへも送れる (= `config.json` の `agent_message_peers` に相手の backend を書いた時だけ)。
宛先を `<相手の名前>:<タブ>` と書くと、 こちらの backend が検査を済ませてから相手の backend へ渡し
(= `POST /agent-messages/relayed`)、 相手の backend が自分の検査を通して自分のタブへ届ける。 封筒を
書くのは届ける側の backend で、 どの機械から来たかは、 呼び出しの接続元を設定の相手と突き合わせて
決める (= 送り主の言い分では決まらない)。 相手の機械のタブの一覧は `GET /agent-messages/peers`。

相手の機械が答えない時 (= 眠っている・電源か網が落ちている) は、 連絡を失敗にせず、 こちらの backend が預かって、
相手が戻った回に古い順に届ける (= `backend/peers/`。 応答は `outbox: true`)。 連絡には id (= `message_id`) が付き、
相手が同じ id を 2 回受けても 1 回しか打たない (= 送り直しが重なっても二重にならない)。

別の機械から届いた連絡は、 1 行目が別の文になる (= `REMOTE_OPENING`)。 受け取った側の claude と、
端末の入力を読む外の道具が、 「この機械の外から来た」 を 1 行目だけで見分けられる。 **人の発話は、
送る側の backend が送り主の記録から読んで連絡に添え、 受ける側の backend が相手に問い返して確かめ、
検査し直してから封筒に入れる**: 連絡に添えられた発話は、 それだけではこちらで確かめられない (= 相手の機械のタブが
受け口へ直に打った連絡も、 この機械のタブが接続元を偽って打った連絡も、 同じ形に見える)。 だから受ける側は、
相手を信じる設定 (= `agent_message_peers.<名前>.operator_said`。 既定は true) が true の時だけ、 相手の backend に
その連絡の id で問い返し (`GET /agent-messages/peer-said/<id>`)、 宛先・送り主・本文・発話が全部一致した時だけ、
同じ機械の発話と同じ検査 (= `agent_message_operator_check`) を宛先の会話に掛け直し、 通った物だけを封筒に入れる。
送る側は、 送り主が頼んだ時 (= `operator_said`) だけ、 同じ検査を `<相手の名前>:<タブ>` の宛先で通した発話を連絡の
`operator_said_text` に入れ (= `send_to_peer`)、 載せた物を問い返しに答えるために控える (= `backend/peers/said_store.py`)。

人が打つ送信口 (= `/pty/{sid}/send`) とは別の口にしてある。 宛先の claude から見ると、 どちらも
端末に打たれた文として届くので、 区別は本文の 1 行目 (= `OPENING`) でしか付かない。 この口を通った
連絡には必ずその行が付き、 人の送信には付かない。

送り主が頼んだ時だけ (= `operator_said`)、 送り主のタブで人が最後に打った発話も封筒に入れて届ける
(= `<operator-said>`)。 宛先の claude は、 連絡が人の指示から出た物かを、 送り主の言い分ではなく人の
言葉そのもので判断できる。 送り主が決められるのは付けるかどうかだけで、 中身は backend が記録から読む。
頼まれなければ付けない ― 人の最後の発話は、 その連絡の用件と関係が無いことの方が多い (= 用件と無関係な
発話が、 宛先のタブへの指示として届く)。 送り主の今の作業が別のタブからの連絡で始まっていた時は、
頼まれても付けない。

A receiving tab may name the senders it takes (`agent_message_receivers`, `message_guards/sender_gate.py`): a message
from any other tab is refused before the receiver is woken. A sender that wakes many tabs within a short time leaves one
line in the log and is not stopped (`message_guards/wake_watch.py`).

届ける前の検査は外へ任せる。 `config.json` の `agent_message_check` にコマンドを書くと、 連絡ごとに
それを走らせ、 終了コード 0 の時だけ届ける (= 0 以外は拒否して、 標準エラーの最後の行を理由として返す)。
書いていなければ検査なしで届ける。 人の発話を付けてよいかは `agent_message_operator_check` が別に決める
(= 0 以外なら発話を付けずに本文だけ届ける)。

backend が止まる合図を受けた時 (= `_internal/stop_signal.py`)、 届ける途中の連絡はその場で終わり、 送り主へは、 何も打つ前なら
`agent_message_not_sent`、 打った後なら `agent_message_unconfirmed` が返る (= `params.reason` は `backend_stopping`)。 止まる猶予
(= 数秒) を越えて待つと切られ、 送り主は理由の無い切断しか受け取れない。

親が自分の子へ届けた連絡は、 送り主が仕事を渡さない連絡と言わない限り (= `hands_work`)、 子への次の仕事として数える: 報告済み (= `完了` / `詰まり`) の子のメモの状態の行を
`作業中` に戻す (= `child_watch/child_work.py`)。 そうしないと、 次の仕事の途中で止まった子を、 止まった子の見回り
も `tabs children` も 「仕事の無い子」 と見る。
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import re
import subprocess
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import NoReturn

from fastapi import APIRouter, Body, Form, HTTPException, Query, Request

from backend._common.local_door import require_this_machine
from backend._internal.check_process import run_check_process
from backend._internal.stop_signal import BackendStopping, until_stop
from backend.jsonl.jsonl_predicates import (
    AGENT_MESSAGE_OPENING as OPENING,
    agent_envelope as _envelope,
    AGENT_MESSAGE_REMOTE_OPENING as REMOTE_OPENING,
    blocks_text,
    is_human_origin,
    is_terminal_command,
    is_user_prompt,
    operator_words_in,
    queued_prompt_text,
)
from backend import api_tabs
from backend.cli.claude_sessions import running_claudes, status_of
from backend._common.errors import raise_error
from backend.child_watch.child_work import hand_work
from backend._common.state import sessions_meta
from backend.message_guards.sender_gate import refuse_unlisted_sender
from backend.message_guards.wake_watch import count_wake
from backend.peers import peer_send, said_store
from backend.peers.peer_call import (  # noqa: F401 (= re-exported: the tests and the other routes read them here)
    PEER_LIST_TIMEOUT_SEC,
    PEER_TABS_PATH,
    RELAY_TIMEOUT_SEC,
    RELAYED_PATH,
    call_peer,
)
from backend.peers import seen_message_ids
from backend.peers.seen_message_ids import delivering, release
from backend.routes import e2e_wake
from backend.terminal import input_ready
from backend.terminal.first_message import LAUNCH_DISCOVER_SEC
from backend.terminal.pane_order import deciding_launch, in_typing_order
from backend.terminal.pty_discover import PaneState, claude_in_pane, register_claude_when_ready, scan_panes
from backend.terminal.receipt import (
    NOTHING_TYPED_REASONS, SCREEN_WAIT_SEC, Stage, StoppedBeforeTyping, deliver_to_woken, type_and_confirm,
    wait_for_claude_screen,
)
from backend.terminal.runner import has_tmux_session, jsonl_path_for_session, tmux_send_keys
from backend.terminal.session_resolver import (
    ensure_pty_session_for,
    move_before_reopening,
    resolve_launch_alias,
    resume_command_for,
    uses_launcher,
)
from backend.terminal.tab_memo import tier_folder

logger = logging.getLogger(__name__)
router = APIRouter()

# 連絡の 1 行目 (= `OPENING` / `REMOTE_OPENING`) と封筒の組み方は、 記録を読む側も使うので
# core/jsonl_predicates.py に置く。
# 記録を末尾から読む時の 1 回分。 1 行がこれより長くても読める (= 足りなければ前へ継ぎ足す)。
_TAIL_CHUNK = 256 * 1024
# 検査コマンドを待つ上限。 外の検査が自分で持つ上限より長く取る (= 先に切ると理由が失われる)。
CHECK_TIMEOUT_SEC = 200.0
# 検査が「どこが当たったか」 として出した行のうち、 送り主へ返す数と 1 行の長さ
HIT_LINES = 20
HIT_LINE_CHARS = 300
# 人の発話を頼まれたのに封筒に入れられなかった理由 (= 返事の `operator_said_left_out`)。
OPERATOR_SAID_NONE = "no_operator_words"
OPERATOR_SAID_REFUSED = "refused"
OPERATOR_SAID_BOUNDARY_NOT_READ = "boundary_not_read"
OPERATOR_SAID_CHECK_FAILED = "check_failed"
OPERATOR_SAID_RECEIVER_UNKNOWN = "receiver_unknown"
OPERATOR_SAID_OTHER_MACHINE = "other_machine"
OPERATOR_SAID_PEER_NOT_TRUSTED = "peer_not_trusted"
OPERATOR_SAID_PEER_UNVERIFIED = "peer_unverified"
OPERATOR_SAID_BAD = "bad_operator_said"
# The longest operator's words a relayed message may carry (= characters). A longer one is `bad_operator_said`.
OPERATOR_SAID_MAX_CHARS = 20000
# How long to wait for the sending machine to confirm the words (= it only reads what it wrote down, no check runs).
PEER_SAID_TIMEOUT_SEC = PEER_LIST_TIMEOUT_SEC
# The door that says what a machine carried for a message id: `GET <this>/<message id>` (= this machine answers it for what it
# sent, and asks it of the sending machine before it puts the words it received in a tab).
PEER_SAID_PATH = "/agent-messages/peer-said"
# A check refuses with an exit status alone, so only its line tells a refusal made whatever the words say (= the
# receiver has not read what the sender has read) from one made because of what they say.
BOUNDARY_NOT_READ_PHRASE = "what the operator typed in a session that has read inside"
# The exit status by which a check says it could not judge the words (= the guard's scan did not run or did not finish in
# time), apart from 1, by which it refused them.
CHECK_UNJUDGED_STATUS = 2
# 連絡の id (= `peers/seen_message_ids.py`)。 送り手の backend が付ける uuid4 の 32 桁
MESSAGE_ID_RE = re.compile(r"^[0-9a-f]{32}$")
LOCAL_TABS_PATH = "/agent-messages/local-tabs"
# The two answers for a failure nobody foresaw. They differ in the one thing the sender needs to know: whether the
# message may have reached the receiver, since sending it again then can put it there twice.
NOT_SENT_CODE = "agent_message_not_sent"
NOT_SENT_MESSAGE = ("連絡を打つ前に、 backend で想定外のエラーが起きました。 宛先には何も届いていません。 もう一度送ってください。 "
                    "繰り返す時は、 この code と時刻を client のタブへ不具合として送ってください")
UNCONFIRMED_CODE = "agent_message_unconfirmed"
# What `pty_send` adds to its answer for the check of the record (`receipt.confirm_taken`), left out of the sender's.
TYPING_POSITION = ("pos", "record")
UNCONFIRMED_MESSAGE = ("宛先の端末へ打った後で、 届いたかを確かめられませんでした。 届いているかもしれません。 もう一度送る前に、 "
                       "宛先の会話に届いているかを確かめてください (= 2 通届くのを避けるため)。 繰り返す時は、 この code と時刻を "
                       "client のタブへ不具合として送ってください")
# The answers for a stop of the backend (= `params.reason` says so). The responses get 3 seconds to end when the process
# stops, and a message waits for minutes, so the stop ends the wait and the sender is told which of the two is true.
STOPPING_REASON = "backend_stopping"
NOT_SENT_BY_STOP_MESSAGE = ("backend が止まる所です。 宛先には何も届いていません。 backend が起動し直してから、 もう一度送ってください")
UNCONFIRMED_BY_STOP_MESSAGE = ("backend が止まる所なので、 宛先に届いたかを待てません。 届いているかもしれません。 もう一度送る前に、 "
                               "宛先の会話に届いているかを確かめてください (= 2 通届くのを避けるため)")


def refuse_by_stop(code: str) -> NoReturn:
    """Refuse a message that the stop of the backend ended: `code` is `NOT_SENT_CODE` when nothing was typed, and anything
    else (= `UNCONFIRMED_CODE`) when the text may have been."""
    logger.info("agent message: the backend is stopping; answered %s", code)
    if code == NOT_SENT_CODE:
        raise_error(503, NOT_SENT_CODE, NOT_SENT_BY_STOP_MESSAGE, reason=STOPPING_REASON)
    raise_error(500, UNCONFIRMED_CODE, UNCONFIRMED_BY_STOP_MESSAGE, reason=STOPPING_REASON)
    raise AssertionError("unreachable")


@contextmanager
def failing_as(code: str, message: str) -> Iterator[None]:
    """Turn what the door did not foresee (an exception, or an HTTP error that carries no code) into `code`, so the
    sender is told what happened and what to do next, not a bare 500. Errors that already carry a code pass through.
    A stop of the backend is not unforeseen: it is `code` as well, with the words of the stop (`refuse_by_stop`), except
    that one that came before the text was typed (`StoppedBeforeTyping`) is `NOT_SENT_CODE` whatever `code` is."""
    try:
        yield
    except HTTPException as error:
        if isinstance(error.detail, dict) and error.detail.get("code"):
            raise
        logger.warning("agent message: an error with no code became %s: %s %s", code, error.status_code, error.detail)
        raise_error(500, code, message)
    except StoppedBeforeTyping:
        refuse_by_stop(NOT_SENT_CODE)
    except BackendStopping:
        refuse_by_stop(code)
    except Exception:
        logger.exception("agent message: an unexpected error became %s", code)
        raise_error(500, code, message)


def resolve_receiver(to: str) -> str:
    """宛先 (= タブの id か、 タブの名前) をタブの id にする。
    An API tab (`backend/api_tabs/`) has no Claude Code to read the message, so it is refused with
    `agent_message_api_tab`; the local send and the relay from another machine both pass here."""
    to = to.strip()
    if to in sessions_meta:
        return to
    named = [m.id for m in sessions_meta.values() if m.title == to]
    if len(named) == 1:
        return named[0]
    if not named and (api_tab := api_tabs.current_table().find(to)) is not None:
        # An API tab has no Claude Code that could read the message: say so, instead of `unknown_receiver`.
        raise_error(409, "agent_message_api_tab",
                    f"宛先は API のタブで、 Claude が居ないので連絡を読む者がいません: {api_tab.id}", to=to, id=api_tab.id)
    if not named:
        raise_error(404, "agent_message_unknown_receiver", f"宛先のタブが見つかりません: {to}", to=to)
    raise_error(409, "agent_message_ambiguous_receiver",
                f"同じ名前のタブが {len(named)} 個あります。 id で指定してください: {', '.join(named)}",
                to=to, ids=", ".join(named))
    raise AssertionError("unreachable")


#: 受け手が、 送り主の読んだ境界を知らない時に封筒へ出す名前 (= タブ名は送り主の働く場所を言う)。
HIDDEN_SENDER = "別の境界のタブ"


def envelope(sender_id: str, text: str, operator_said: str | None = None, title: str | None = None) -> str:
    """本文に「誰から」 を付ける。 中身の側の、 封筒のタグと同じ形の文字列は潰す (= 本文から封筒を
    閉じて外へ文を足すことも、 人の発話を装うことも出来ない)。 `title` は封筒に出す送り主の名前
    (= 省くとタブ名)。"""
    return _envelope(OPENING, sessions_meta[sender_id].title if title is None else title, sender_id, text,
                     operator_said)


def relayed_envelope(peer: str, title: str, session: str, text: str, operator_said: str | None = None) -> str:
    """別の機械から届いた連絡の封筒。 1 行目は `REMOTE_OPENING`、 `session` は `<相手の名前>:<送り主の
    タブの id>` (= そのまま返事の宛先に書ける)。 相手の名前はこちらの設定の物で、 届いた中身からは
    取らない。 `operator_said` は、 `relayed_operator_said` が確かめて通した発話だけ (= 中の封筒の形の文字列は `envelope` と同じく潰す)。"""
    return _envelope(REMOTE_OPENING, f"{title} @{peer}", f"{peer}:{session}", text, operator_said)


def lines_from_the_end(path: Path):
    """記録の行を新しい順に返す。 file を丸ごと読まない (= 記録は 10MB を超える)。"""
    with path.open("rb") as fh:
        fh.seek(0, os.SEEK_END)
        pos, rest = fh.tell(), b""
        while pos > 0:
            step = min(_TAIL_CHUNK, pos)
            pos -= step
            fh.seek(pos)
            parts = (fh.read(step) + rest).split(b"\n")
            rest = parts[0]
            for line in reversed(parts[1:]):
                if line.strip():
                    yield line
        if rest.strip():
            yield rest


def entered_text(row: dict) -> str | None:
    """端末から入った発話ならその本文。 会話を始めた発話か、 claude の作業中に打たれて積まれた発話。"""
    if is_human_origin(row.get("origin")) and is_user_prompt(row):
        return blocks_text((row.get("message") or {}).get("content"))
    return queued_prompt_text(row)


def last_operator_text(record: Path | None) -> str | None:
    """そのタブで人が最後に打った発話。 今の作業を始めた発話が別のタブからの連絡か自動の入れ替えの
    発話なら None (= 今の作業を始めたのは人ではない)。 記録が読めない時も None。

    作業の途中に積まれた連絡 (= `queued_command`) は、 その作業を始めた人の発話を隠さない。 人の発話の
    すぐ後に別のタブの連絡が同じ作業へ積まれても、 送り主が答えているのは人の発話だからだ。 何を人の言葉と
    読むかは `operator_words_in` (= 頭の封筒の後ろの言葉と票の答え)。 `!` で打った端末の命令は作業を始めないので飛ばす。"""
    if record is None:
        return None
    try:
        for raw in lines_from_the_end(record):
            if b'"user"' not in raw and b"queued_command" not in raw:
                continue
            try:
                row = json.loads(raw)
            except ValueError:
                continue
            text = entered_text(row) if isinstance(row, dict) else None
            if text is None or not text.strip() or is_terminal_command(text):
                continue
            words = operator_words_in(text)
            if words:
                return words
            if queued_prompt_text(row) is None:
                return None
    except OSError:
        logger.warning("agent message: sender's record could not be read: %s", record)
    return None


def _write_private(text: str) -> Path:
    from backend._common.config import UPLOADS_TMP  # noqa: PLC0415
    UPLOADS_TMP.mkdir(parents=True, exist_ok=True)
    path = UPLOADS_TMP / f"agent-message-{uuid.uuid4().hex}.txt"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(text)
    return path


async def _run_check(command: list[str], text: str, names: dict[str, str]) -> tuple[int | None, str, list[str]]:
    """検査コマンドを 1 回走らせて (終了コード、 理由の 1 行、 当たった箇所の行) を返す。 実行できなければ
    終了コードは None。 語の中の `{file}` は text を書いた file に、 names の `{名前}` はその値に置き換わる。

    理由は標準エラーの最後の 1 行。 その前に在る字下げされた行 (= 空白 4 つ以上で始まる行) は、 検査が
    「本文のどこが当たったか」 を言っている行として、 字下げを外して返す (= 送り主が直す場所を取り違えない)。"""
    path = _write_private(text)
    names = {**names, "file": str(path)}
    argv = _filled(command, names)
    try:
        done = await until_stop(run_check_process(argv, CHECK_TIMEOUT_SEC))
    except BackendStopping:
        # The stop killed the check: nothing is delivered on one that did not finish.
        return None, "the backend is stopping", []
    except subprocess.TimeoutExpired:
        return None, "the check did not finish in time", []
    except OSError as error:
        logger.warning("agent message check could not run: %s", error)
        return None, "the check could not run", []
    finally:
        path.unlink(missing_ok=True)
    lines = [line for line in done.stderr.splitlines() if line.strip()]      # 先頭の行の字下げを落とさない
    return done.returncode, (lines or ["the check refused the message"])[-1].strip(), hits_of(lines)


def _filled(command: list[str], names: dict[str, str | None]) -> list[str]:
    """The words of a check with `{name}` replaced by its value. A name whose value is None (= not known for this
    receiver, as the tier folder of a tab on another machine) drops its word, and the option word just before it when
    that starts with `-`, so the check runs as it did before the name existed."""
    argv: list[str] = []
    for word in command:
        missing = [name for name, value in names.items() if value is None and "{" + name + "}" in word]
        if missing:
            if argv and argv[-1].startswith("-"):
                argv.pop()
            continue
        for name, value in names.items():
            if value is not None:
                word = word.replace("{" + name + "}", value)
        argv.append(os.path.expanduser(word))
    return argv


def hits_of(lines: list[str]) -> list[str]:
    """The lines a check wrote before its last one that are indented (= 4 spaces or more): where in the text it hit,
    without the indent, so that the sender fixes the right place. Used for messages and for the tickets' checks."""
    return [line.strip()[:HIT_LINE_CHARS] for line in lines[:-1] if line.startswith("    ")][:HIT_LINES]


async def check(receiver_id: str, text: str, sender: str | None = None) -> None:
    """`agent_message_check` を走らせる。 通れば戻り、 拒否と実行不能は HTTP エラーにする。

    コマンドの語の中の `{file}` は本文を書いた file、 `{session}` は宛先の claude の session id
    (= その会話の記録 file の名前)、 `{folder}` は宛先のタブの段の folder に置き換わる。 `sender` は
    この機械の送り主のタブで、 `{sender_session}` と `{sender_folder}` になる (`_sender_names`)。
    """
    from backend._common.config import AGENT_MESSAGE_CHECK  # noqa: PLC0415
    if not AGENT_MESSAGE_CHECK:
        return
    record = jsonl_path_for_session(receiver_id)
    if record is None and await _message_starts_claude(receiver_id):
        # まだ始まっていない会話: 何も読んでいない相手として通す (= この連絡で始まる会話)
        await judge(f"tier-tab:{receiver_id}", text, receiver_id, sender)
        return
    if record is None:
        raise_error(409, "agent_message_receiver_not_ready",
                    "宛先の会話がまだ始まっていないため、 検査できません")
    await judge(record.stem, text, receiver_id, sender)


def _sender_names(sender: str | None) -> dict[str, str | None]:
    """`{sender_session}` and `{sender_folder}` of the checks: the sender's claude session id and the folder of the tier
    it works in, so that the guard keeps what it relays as words of the area it works for. Both None when there is no
    sender of this machine with a conversation (a message from another machine, a notice of the client), which drops
    the words and the option before each, as the check ran before the names existed."""
    record = jsonl_path_for_session(sender) if sender is not None and sender in sessions_meta else None
    if record is None:
        return {"sender_session": None, "sender_folder": None}
    return {"sender_session": record.stem, "sender_folder": str(tier_folder(sender))}


def _receiver_folder(receiver: str) -> str | None:
    """`{folder}` of the check: the folder of the tier the receiving tab works in (the agent's folder when its tier is
    not known), so the guard judges the receiver by what that tier may read and not only by what its conversation has
    read so far. None for a tab of another machine."""
    if receiver not in sessions_meta:
        return None
    return str(tier_folder(receiver))


async def judge(session: str, text: str, receiver: str, sender: str | None = None) -> None:
    """検査コマンドを、 宛先を `session` として走らせる (= 設定が在る前提)。 通れば戻る。 `sender` は
    この機械の送り主のタブ (= client が書く知らせと別の機械からの連絡は None)。"""
    from backend._common.config import AGENT_MESSAGE_CHECK  # noqa: PLC0415
    status, reason, hits = await _run_check(AGENT_MESSAGE_CHECK, text,
                                            {"session": session, "folder": _receiver_folder(receiver),
                                             **_sender_names(sender)})
    if status is None:
        raise_error(503, "agent_message_check_failed", f"連絡の検査を実行できませんでした: {reason}")
    if status != 0:
        logger.info("agent message refused receiver=%s exit=%s", receiver, status)
        where = "".join(f"\n  {hit}" for hit in hits)
        raise_error(403, "agent_message_refused", f"連絡は届けられませんでした: {reason}{where}",
                    reason=reason, **({"hits": hits} if hits else {}))


async def sender_title(sender_id: str, receiver_id: str) -> str:
    """封筒に出す送り主の名前。 `agent_message_sender_check` が通した時だけタブ名、 通さない時と実行
    できない時は HIDDEN_SENDER。 設定が無ければタブ名。 語の `{session}` は宛先、 `{sender_session}`
    は送り主の claude の session id。"""
    from backend._common.config import AGENT_MESSAGE_SENDER_CHECK  # noqa: PLC0415
    title = sessions_meta[sender_id].title
    if not AGENT_MESSAGE_SENDER_CHECK:
        return title
    sender_record, receiver_record = jsonl_path_for_session(sender_id), jsonl_path_for_session(receiver_id)
    if sender_record is None or receiver_record is None:
        return HIDDEN_SENDER
    status, reason, _hits = await _run_check(AGENT_MESSAGE_SENDER_CHECK, "",
                                             {"session": receiver_record.stem, "sender_session": sender_record.stem})
    if status != 0:
        logger.info("agent message: sender's name left out sender=%s receiver=%s (%s)", sender_id, receiver_id,
                    reason if status is None else f"exit {status}")
        return HIDDEN_SENDER
    return title


async def operator_said_for(sender_id: str, receiver_id: str) -> tuple[str | None, str | None]:
    """封筒に入れる人の発話と、 入れられない時の理由 (= 送り主へ返す)。 → (発話, None) か (None, 理由)。
    理由は `no_operator_words` (= 今の作業を始めたのが人の発話でない)、 `receiver_unknown` (= 宛先の会話の記録が
    まだ無い)、 `check_failed` (= `agent_message_operator_check` が判定できなかった。 走らない・時間切れ・exit 2)、 `boundary_not_read` (=
    検査の理由の行が `BOUNDARY_NOT_READ_PHRASE` を含む)、 `refused` (= それ以外で検査が通さなかった)。
    語の `{sender_session}` は送り主の claude の session id、 `{sender_folder}` は送り主の段の folder。"""
    receiver_record = jsonl_path_for_session(receiver_id)
    return await _judged_operator_said(sender_id, receiver_id, receiver_record.stem if receiver_record else None)


async def operator_said_for_peer(sender_id: str, peer_name: str, tab: str) -> tuple[str | None, str | None]:
    """別の機械のタブへ付ける人の発話と、 付けられない時の理由 (= `operator_said_for` と同じ語)。 宛先は
    `<相手の名前>:<タブ>` の名前で検査する (= この機械のどの会話でもないので、 番人は何も読んでいない会話として判定する。
    境界の語や資料の写しを含む発話はここで落ちる)。 受け取る側の機械も、 届いた発話を自分で検査し直す。"""
    return await _judged_operator_said(sender_id, f"{peer_name}:{tab}", f"{peer_name}:{tab}")


async def _judged_operator_said(sender_id: str, receiver: str, session: str | None) -> tuple[str | None, str | None]:
    """`operator_said_for` の本体。 `session` は検査の語 `{session}` (= 宛先の会話。 まだ無ければ None)、 `receiver` は log の宛先。"""
    from backend._common.config import AGENT_MESSAGE_OPERATOR_CHECK  # noqa: PLC0415
    said = last_operator_text(jsonl_path_for_session(sender_id))
    if said is None:
        return None, OPERATOR_SAID_NONE
    if not AGENT_MESSAGE_OPERATOR_CHECK:
        return said, None
    if session is None:
        return None, OPERATOR_SAID_RECEIVER_UNKNOWN
    status, reason, _hits = await _run_check(AGENT_MESSAGE_OPERATOR_CHECK, said,
                                             {"session": session, **_sender_names(sender_id)})
    if status == 0:
        return said, None
    logger.info("agent message: operator's words left out sender=%s receiver=%s (%s)", sender_id, receiver, reason)
    if status is None or status == CHECK_UNJUDGED_STATUS:
        return None, OPERATOR_SAID_CHECK_FAILED
    if BOUNDARY_NOT_READ_PHRASE in reason:
        return None, OPERATOR_SAID_BOUNDARY_NOT_READ
    return None, OPERATOR_SAID_REFUSED


# --- 別の機械の backend ----------------------------------------------------------


def split_peer(to: str) -> tuple[str | None, str]:
    """宛先が `<相手の名前>:<タブ>` で、 その名前の相手が設定に在れば (名前, タブ)。 でなければ (None, to)。"""
    from backend._common.config import AGENT_MESSAGE_PEERS  # noqa: PLC0415
    name, colon, tab = to.strip().partition(":")
    if colon and tab.strip() and name in AGENT_MESSAGE_PEERS:
        return name, tab.strip()
    return None, to


def allowed_for_peer(peer: dict, tab_id: str) -> bool:
    """そのタブが、 この相手と連絡してよいか (= 相手の設定の accounts。 書いていなければ全部のタブ)。 子のタブは、
    自分の本来の口座と、 立てた時の親の本来の口座 (= `parent_home`) の両方が相手の accounts に在る時だけ。"""
    from backend._common.config import default_account_id  # noqa: PLC0415
    accounts = peer.get("accounts")
    if accounts is None:
        return True
    meta = sessions_meta[tab_id]
    # the account the tab belongs to, not the one it runs on for now: a tab the account fallback moved is not let
    # through to a machine its own account may not talk to. A child carries its parent's work, so it is let through
    # only where its parent's account is too.
    own = meta.fallback_from or meta.account_id or default_account_id()
    return own in accounts and (meta.parent_home is None or meta.parent_home in accounts)


def peer_refusal_message(peer_name: str, tab_id: str) -> str:
    """Why a tab may not talk to that machine, for the refusal and for `tabs list`. It names the account the tab
    belongs to, which is what is judged: the one it runs on for now is the one the listing shows."""
    from backend._common.config import default_account_id  # noqa: PLC0415
    meta = sessions_meta[tab_id]
    running_on = meta.account_id or default_account_id()
    own = meta.fallback_from or running_on
    for_now = f"。 今 {running_on} で動いているのは一時の移しで、 判定には使いません" if own != running_on else ""
    parents = (f"。 子のタブは親の本来の口座={meta.parent_home} でも判定します"
               if meta.parent_home and meta.parent_home != own else "")
    return f"このタブは {peer_name} の機械と連絡できません (本来の口座={own}{for_now}{parents})"


def peer_of_caller(request: Request) -> tuple[str, dict] | None:
    """呼び出しの接続元が、 設定された相手の物ならその (名前, 設定)。"""
    from backend._common.config import AGENT_MESSAGE_PEERS  # noqa: PLC0415
    host = request.client.host if request.client else None
    for name, peer in AGENT_MESSAGE_PEERS.items():
        if host is not None and host == peer["address"]:
            return name, peer
    return None


async def relayed_operator_said(relay: RelaySource, to: str, text: str, message_id: str | None,
                                receiver_id: str) -> tuple[str | None, str | None]:
    """別の機械が運んできた人の発話 (`relay.operator_said`) と、 封筒に入れられない時の理由。 → (発話, None) か (None, 理由)。
    発話が無い連絡は (None, None) (= 頼まれていない)。 理由は `bad_operator_said` (= 発話の項目が文字列でない・空白だけ・長すぎる)、
    `peer_not_trusted` (= 相手の設定 `operator_said` が false)、 `peer_unverified` (= 相手が、 その連絡で自分がその発話を運んだと
    認めなかった)、 `receiver_unknown` / `check_failed` / `boundary_not_read` / `refused` (= `operator_said_for` と同じ語と同じ検査。
    検査は宛先の会話を `{session}` にして、 送り主の名前は付けずに流す。 検査が設定に無い機械では通す)。

    順は、 形・設定・問い返し・検査。 問い返しは、 相手の設定の `url` へ `GET /agent-messages/peer-said/<message_id>` を打ち、 答えの
    宛先・送り主・本文の sha256・発話が届いた物と全部一致した時だけ通す (= 接続元の住所だけでは、 相手の機械のタブが直に
    打った連絡や、 この機械のタブが接続元を偽って打った連絡と見分けられない)。"""
    from backend._common.config import AGENT_MESSAGE_OPERATOR_CHECK  # noqa: PLC0415
    said = relay.operator_said
    if relay.operator_said_bad:
        return None, OPERATOR_SAID_BAD
    if said is None:
        return None, None
    if not relay.peer["operator_said"]:
        return None, OPERATOR_SAID_PEER_NOT_TRUSTED
    if message_id is None or not await _peer_confirms(relay, to, text, message_id):
        return None, OPERATOR_SAID_PEER_UNVERIFIED
    if not AGENT_MESSAGE_OPERATOR_CHECK:
        return said, None
    session = await _words_session(receiver_id)
    if session is None:
        return None, OPERATOR_SAID_RECEIVER_UNKNOWN
    status, reason, _hits = await _run_check(AGENT_MESSAGE_OPERATOR_CHECK, said, {"session": session, **_sender_names(None)})
    if status == 0:
        return said, None
    logger.info("agent message: operator's words of a peer left out peer=%s receiver=%s (%s)", relay.peer_name, receiver_id, reason)
    if status is None or status == CHECK_UNJUDGED_STATUS:
        return None, OPERATOR_SAID_CHECK_FAILED
    if BOUNDARY_NOT_READ_PHRASE in reason:
        return None, OPERATOR_SAID_BOUNDARY_NOT_READ
    return None, OPERATOR_SAID_REFUSED


async def _peer_confirms(relay: RelaySource, to: str, text: str, message_id: str) -> bool:
    """Whether the sending machine says it carried exactly these words for exactly this message: its answer to `GET
    /agent-messages/peer-said/<message_id>` names the same receiver (`to`), sender (`from_session`), text (`text_sha256`) and words.
    No answer, a refusal or a different message is False."""
    reply = await call_peer(relay.peer_name, relay.peer, f"{PEER_SAID_PATH}/{message_id}", timeout=PEER_SAID_TIMEOUT_SEC)
    body = reply.body
    wanted = {"message_id": message_id, "to": to, "from_session": relay.session,
              "text_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(), "operator_said_text": relay.operator_said}
    confirmed = reply.status == 200 and all(body.get(key) == value for key, value in wanted.items())
    if not confirmed:
        logger.warning("agent message: the words of peer=%s were not confirmed by it message_id=%s status=%s",
                       relay.peer_name, message_id, reply.status)
    return confirmed


async def _words_session(receiver_id: str) -> str | None:
    """The `{session}` of the operator check for the receiving tab: its conversation, or `tier-tab:<id>` for one that this message
    starts (= as `check` names it for the body), None for a tab whose conversation neither exists nor can start."""
    record = jsonl_path_for_session(receiver_id)
    if record is not None:
        return record.stem
    return f"tier-tab:{receiver_id}" if await _message_starts_claude(receiver_id) else None


def tab_needs_wake(tab_id: str) -> bool:
    """Whether `wake_tab` has something to start for the tab: its claude sleeps, or none runs in its pane. Blocks (it looks at the panes)."""
    meta = sessions_meta.get(tab_id)
    return meta is not None and (meta.sleep is not None or not _tab_running(tab_id))


def _tab_running(tab_id: str) -> bool:
    # e2e (= CPC_E2E=1) には本物の claude が居ない。 送信口と同じく、 端末の代わりに記録へ行を足す。
    return os.environ.get("CPC_E2E") == "1" or claude_in_pane(tab_id)


async def _message_starts_claude(tab_id: str) -> bool:
    """Whether a message can start the claude of this tab, which has none running. A message does what the
    operator's own action on the tab would do, so the two never differ:

    - without a tmux session, the start the screen makes when it opens the tab (= the last conversation is reopened)
    - with a shell left in the pane, a new conversation (`terminal/first_message.py`) in the tier the tab remembers,
      or `normal` when it remembers none (= what the operator's words start when they name no tier)
    - a child, or an agent without a launcher, with a shell left in the pane: its last conversation is reopened, since
      a child keeps the task its parent gave it and an agent without a launcher cannot start from a first message

    Only an agent without a launcher and with no conversation to reopen is left with no way to start."""
    if tab_id not in sessions_meta or await asyncio.to_thread(_tab_running, tab_id):
        return False
    return _can_start(tab_id, await asyncio.to_thread(has_tmux_session, tab_id))


def _can_start(tab_id: str, has_session: bool) -> bool:
    """The judgement of `_message_starts_claude` on a tab with no claude, from what was read of its pane."""
    if sessions_meta.get(tab_id) is None:
        return False
    if not input_ready.is_ready(tab_id):  # already starting: the message waits for it
        return True
    if not has_session:
        return resolve_launch_alias(tab_id) is not None or uses_launcher(tab_id)
    return uses_launcher(tab_id) or resume_command_for(tab_id) is not None


async def tab_reachable(tab_id: str) -> bool:
    """Whether a message reaches this tab (= its claude runs, or the message can start it)."""
    if await asyncio.to_thread(_tab_running, tab_id):
        return True
    return _can_start(tab_id, await asyncio.to_thread(has_tmux_session, tab_id))


def _read_panes(tab_ids: list[str]) -> dict[str, PaneState]:
    """What `_tab_running` and `has_tmux_session` tell, for a list of tabs, from one look."""
    if os.environ.get("CPC_E2E") == "1":
        return {tab_id: PaneState(has_session=True, runs_claude=True) for tab_id in tab_ids}
    return scan_panes(tab_ids)


def _reachable_in(panes: dict[str, PaneState], tab_id: str) -> bool:
    pane = panes.get(tab_id, PaneState(has_session=False, runs_claude=False))
    return pane.runs_claude or _can_start(tab_id, pane.has_session)


def _reopens_in_its_shell(tab_id: str) -> bool:
    """Whether a shell left in the pane is given back the tab's last conversation, not a new one (= a child, an
    agent without a launcher, or a tab put to sleep, whose conversation must come back)."""
    meta = sessions_meta.get(tab_id)
    return meta is not None and (meta.child or not uses_launcher(tab_id) or meta.sleeping_claude_sid() is not None)


async def wake_tab(tab_id: str) -> bool:
    """Start the tab's claude the way the operator's action would, and wait until it takes input. The sender learns
    here when it did not start, and nothing is typed into a pane that is not listening. A new conversation is left to
    the first message (`pty_send`), which starts it with the message: nothing is started here and no screen is waited
    for, since the pane holds a shell. → True when the tab had no claude running (= the message is then typed by
    `deliver_message`, which makes sure it was taken); False when it was running already.

    A claude that was started or reopened is also waited for until its pane shows Claude's screen: its hooks say it is
    ready before it has read the conversation and drawn the input, and what is typed in between is lost. A tab that is
    being put to sleep is waited for first: what is typed while its claude ends is lost, so the message goes to the
    sleeping tab.

    A stop of the backend ends the wait with `BackendStopping`: nothing of the message was typed."""
    return await until_stop(_wake(tab_id))


async def _wake(tab_id: str) -> bool:
    """The work of `wake_tab`, which it ends at a stop of the backend."""
    # Imported here: the sleep package reads the rollover, which reads this module.
    from backend.sleep.sleeper import wait_until_asleep  # noqa: PLC0415
    await wait_until_asleep(tab_id)
    if await e2e_wake.simulate(tab_id):
        return True
    if await asyncio.to_thread(_tab_running, tab_id):
        return False
    # A tab that is to be reopened (asleep, or with no claude and a conversation) is put on the account it may run on
    # first, outside the locks of the openers: the move reopens it itself. A tab that should have moved and did not is
    # not opened on the account that is at its line (the message kept for it stays kept).
    if not await move_before_reopening(tab_id, with_shell=True):
        raise_error(409, "agent_message_receiver_not_ready",
                    "宛先のタブを、 動ける口座へ移せませんでした。 開き直していません。 もう一度送ってください")
    # A launch still starting is waited for, not typed a second time (= `input_ready.launching`).
    shell_left = (await asyncio.to_thread(has_tmux_session, tab_id)
                  and input_ready.is_ready(tab_id) and not input_ready.launching(tab_id))
    await ensure_pty_session_for(tab_id)
    reopened = shell_left and _reopens_in_its_shell(tab_id) and await _reopen_in_shell(tab_id)
    starting = reopened or input_ready.launching(tab_id)
    if not await input_ready.wait_ready(tab_id, LAUNCH_DISCOVER_SEC):
        raise_error(409, "agent_message_receiver_not_ready",
                    f"宛先の claude が {LAUNCH_DISCOVER_SEC:.0f} 秒以内に起動しませんでした。 もう一度送ってください")
    if not starting and not await asyncio.to_thread(claude_in_pane, tab_id):
        return True  # nothing started: the pane holds a shell, and the message's own typing starts the conversation
    if not await wait_for_claude_screen(tab_id):
        # The screen is recognised by Claude's status bar, which not every installation shows: typing anyway is safe,
        # since what is typed to a woken tab is checked for receipt and put right once (`deliver_to_woken`).
        logger.warning("agent message: the screen of session=%s did not look like Claude's within %.0fs; typing anyway",
                       tab_id, SCREEN_WAIT_SEC)
    return True


async def _reopen_in_shell(tab_id: str) -> bool:
    """Type the command that reopens the tab's last conversation into the shell of its pane. → whether it was typed:
    not when there is none to reopen, or when another request started the tab's claude since it was looked at."""
    def is_launch_under_way() -> bool:
        return not input_ready.is_ready(tab_id) or input_ready.launching(tab_id)

    async with deciding_launch(tab_id):
        if is_launch_under_way() or await asyncio.to_thread(claude_in_pane, tab_id) or is_launch_under_way():
            return False
        command = resume_command_for(tab_id)
        if command is None:
            return False
        input_ready.mark_starting(tab_id)
        if not await in_typing_order(
                tab_id, lambda: tmux_send_keys(tab_id, key="C-u") and tmux_send_keys(tab_id, text=command, enter=True)):
            input_ready.mark_ready(tab_id)
            raise_error(409, "agent_message_receiver_not_ready", "宛先の claude を起動できませんでした。 もう一度送ってください")
        input_ready.note_launch_typed(tab_id)
        logger.info("agent message: reopened the last conversation in the shell session=%s", tab_id)
        asyncio.create_task(register_claude_when_ready(tab_id, max_wait=LAUNCH_DISCOVER_SEC))
        return True


@dataclass(frozen=True)
class Delivery:
    """How far a typing got (`Stage`), with what it answered: `result` when the tab took it, else `error` (the
    status, code and words `deliver_message` raises) or `stop` (the stop of the backend that ended the wait)."""
    stage: Stage
    result: dict | None = None
    error: tuple[int, str, str] | None = None
    stop: BackendStopping | None = None


async def deliver_staged(tab_id: str, text: str, woke: bool, *, hold: bool = False, sender: str | None = None,
                         confirm: bool = True) -> Delivery:
    """Type `text` as `deliver_message` does, and answer how far it got instead of raising for it: the stage (`Stage`) is
    what a sender that keeps the message and tries again needs, since an error code does not tell whether the text may
    be in the tab. A tab that was running and a tab that `wake_tab` started take the same check (`terminal/receipt.py`),
    the second after its launch. `NOT_TYPED` when nothing was typed (a typing refused for a reason that typed nothing, a
    launch given up, a stop of the backend before the typing, a text wiped from the input); `MAYBE_TYPED` when the text
    may have arrived (a typing that stopped part way, a row that did not show, a stop of the backend after the typing).
    `confirm` false answers `DELIVERED` once the text is typed (`tabs ask`, whose answer tells it arrived). What
    `pty_send` raises is not caught."""
    try:
        if woke:
            taken = await deliver_to_woken(tab_id, text, hold=hold, sender=sender, confirm=confirm)
        else:
            taken = await type_and_confirm(tab_id, text, hold=hold, sender=sender, confirm=confirm)
    except StoppedBeforeTyping as stop:
        return Delivery(Stage.NOT_TYPED, stop=stop)
    except BackendStopping as stop:
        return Delivery(Stage.MAYBE_TYPED, stop=stop)
    if taken.stage:
        return Delivery(Stage.DELIVERED, {key: value for key, value in taken.result.items() if key not in TYPING_POSITION})
    if not taken.result.get("ok"):
        return Delivery(taken.stage, error=untyped_refusal(taken.result))
    return Delivery(taken.stage, error=not_confirmed_refusal(taken.stage))


async def deliver_message(tab_id: str, text: str, woke: bool, *, hold: bool = False, sender: str | None = None,
                          confirm: bool = True) -> dict:
    """Type `text` (= a message already in its envelope) into the tab and press Enter. A tab that was running and a tab
    that `wake_tab` started (`woke`) take the same check (`terminal/receipt.py`): it is only said to have taken the message
    when its record shows it. Otherwise the refusal says whether the message may have arrived: 500
    `agent_message_unconfirmed` (it may be in the tab), 409 `agent_message_receiver_not_ready` (nothing is in the tab: it
    was not typed, or the text left in the input was wiped). `confirm` false (an ask) does not check.

    A tab with a window open (a permission, a question, a plan approval) answers `held: "window"` for a message of
    another tab (`hold`): it is kept and typed when the window closes (`permission_window/window_hold.py`), also for a tab
    just started, and is returned as it is so that the sender is told it was kept, not delivered (`sender` is the tab to tell
    if it never arrives). A command of the client (`hold` false: a notice, an ask) is refused, and counts as not typed.

    A stop of the backend ends the waits for the record (`terminal/receipt.py`): `BackendStopping` when the text may have
    been typed, `StoppedBeforeTyping` when it was not. The same delivery that answers a stage is `deliver_staged`."""
    delivery = await deliver_staged(tab_id, text, woke, hold=hold, sender=sender, confirm=confirm)
    if delivery.stop is not None:
        raise delivery.stop
    if delivery.error is not None:
        raise_error(*delivery.error)
    return delivery.result


def not_confirmed_refusal(stage: Stage) -> tuple[int, str, str]:
    """The refusal of a typing whose row was not seen (`receipt.confirm_taken`): `NOT_TYPED` (the text was wiped from the
    input, which was seen empty) is `agent_message_receiver_not_ready`, so that the sender may send again; any other stage
    is `agent_message_unconfirmed`, the one code of every door for a text that may be in the tab."""
    if stage is Stage.NOT_TYPED:
        return (409, "agent_message_receiver_not_ready",
                "宛先の入力欄に連絡が残っていたので消して空けました。 何も届いていません。 もう一度送ってください")
    return (500, UNCONFIRMED_CODE, UNCONFIRMED_MESSAGE)


def untyped_refusal(result: dict) -> tuple[int, str, str]:
    """The refusal of a delivery whose `pty_send` answered `ok: False`: a claude that was not listening, or a launch
    that could not be typed, means nothing reached the receiver (409 `agent_message_receiver_not_ready`: send again). An
    answer with no reason is a typing that stopped part way, which may have left the message in the receiver's input
    (500 `agent_message_unconfirmed`: check before sending again)."""
    if result.get("reason") in NOTHING_TYPED_REASONS:
        return (409, "agent_message_receiver_not_ready",
                "宛先の claude が入力を受け付ける状態になりませんでした。 何も打っていません。 もう一度送ってください")
    return (500, UNCONFIRMED_CODE, UNCONFIRMED_MESSAGE)


def _forget_if_not_delivered(message_id: str | None, result: dict) -> None:
    """A delivery that answered `ok: false` without raising leaves `delivering` taking the id for delivered: forget it,
    or the sender's next try with the same id would be dropped as a duplicate and the message lost."""
    if message_id is not None and not result.get("ok"):
        release(message_id)


async def deliver_or_keep(tab_id: str, text: str, *, sender: str | None = None) -> dict:
    """Deliver `text` (= a message of another tab, or of a ticket, in its envelope), or keep it without waking the tab when
    the account hold has the tab stopped and no account is clear for it to run on (`account_hold/hold_mail.py`): the hold
    hands it over once one is. A tab with messages kept already has the new one put after them, whether or not an account
    is clear, so that it does not pass them. → the answer of the delivery (`held: "window"` when a window is open on the
    tab, `sender` being told if it never arrives), `{"ok": True, "kept": True}` when the message stays kept, or
    `{"ok": True, "queued": True}` when it only waits for the ones kept before it (the tab may run)."""
    # Imported here: the account hold imports the account fallback, which sends its messages through this module.
    from backend.account_hold import hold_mail  # noqa: PLC0415
    # Up to the typing of the message nothing reached the receiver, so an error there says so; from the typing on it
    # may have.
    with failing_as(NOT_SENT_CODE, NOT_SENT_MESSAGE):
        if await asyncio.to_thread(hold_mail.must_keep, tab_id):
            return await hold_mail.keep_and_deliver(tab_id, text, sender)
        woke = await wake_tab(tab_id)
    with failing_as(UNCONFIRMED_CODE, UNCONFIRMED_MESSAGE):
        return await deliver_message(tab_id, text, woke, hold=True, sender=sender)


async def send_to_peer(peer_name: str, tab: str, sender: str, text: str, operator_said: bool = False) -> dict:
    """別の機械のタブへの連絡。 こちらの検査を通してから相手の backend へ渡す (= `peers/peer_send.py`)。
    相手が答えない時は、 失敗にせず預かる (= 戻った時に届ける。 答えは `outbox: true`)。

    検査には、 宛先の session id の代わりに `<相手の名前>:<タブ>` を渡す (= この機械のどの会話でもない
    名前)。 `operator_said` の時は、 送り主の記録から人の発話を読んでこの名前で検査し (`operator_said_for_peer`)、
    通った時だけ連絡に付ける。 落ちた時は発話なしで送り、 答えの `operator_said_left_out` に理由を書く。
    """
    from backend._common.config import AGENT_MESSAGE_CHECK, AGENT_MESSAGE_PEERS  # noqa: PLC0415
    peer = AGENT_MESSAGE_PEERS[peer_name]
    name = f"{peer_name}:{tab}"
    if not allowed_for_peer(peer, sender):
        raise_error(403, "agent_message_peer_not_allowed", peer_refusal_message(peer_name, sender), peer=peer_name)
    if AGENT_MESSAGE_CHECK:
        await judge(name, text, name)
    said, left_out = await operator_said_for_peer(sender, peer_name, tab) if operator_said else (None, None)
    # From the call on, the other machine may have delivered the message whatever happens to the answer.
    with failing_as(UNCONFIRMED_CODE, UNCONFIRMED_MESSAGE):
        answer = await until_stop(peer_send.send(peer_name, peer, tab=tab, sender=sender,
                                                 title=sessions_meta[sender].title, text=text, operator_said_text=said))
    logger.info("agent message sender=%s receiver=%s chars=%d operator_said=%s ok=%s outbox=%s",
                sender, name, len(text), said is not None, answer.get("ok"), answer.get("outbox", False))
    count_wake(sender, str(answer.get("to") or name), answer)
    return {**answer, "operator_said_left_out": left_out} if left_out is not None else answer


@router.post("/agent-messages")
async def post_agent_message(
    request: Request,
    to: str = Form(...),
    sender: str = Form(..., alias="from"),
    text: str = Form(...),
    operator_said: bool = Form(False),
    hands_work: str | None = Form(None),
    message_id: str | None = Form(None),
) -> dict:
    """タブの中の claude が、 別のタブの claude へ連絡を送る。

    form:
        to            (str):  宛先のタブの id、 またはタブの名前 (= 同じ名前が複数あれば id で)
        from          (str):  送り主のタブの id (= そのタブの環境変数 `PWA_SID`)
        text          (str):  本文
        operator_said (bool): 送り主のタブで人が最後に打った発話を封筒に入れるか (= 既定は入れない)
        hands_work    (str):  宛先が送り主の子の時、 次の仕事を渡す連絡か。 `false` の時だけ渡さない (= 受け取りの知らせ
                              など)。 真偽の欄にしないのは、 form で送られなかった真偽の欄を FastAPI が既定によらず
                              false として受けるため
        message_id    (str):  連絡の id (= uuid4 の 32 桁。 `tabs send` が 1 回の起動ごとに付ける)。 同じ id が 2 回目に
                              来たら、 打たずに `{"ok": true, "duplicate": true}` を返す (= `peers/seen_message_ids.py`)。
                              別の機械宛ての連絡には使わない (= 送り手の backend が自分で付ける)
    """
    require_this_machine(request, "agent_message_local_only")
    if sender not in sessions_meta:
        raise_error(400, "agent_message_unknown_sender", f"送り主のタブが見つかりません: {sender}", sender=sender)
    if not text.strip():
        raise_error(400, "agent_message_empty", "本文が空です")
    if message_id is not None and not MESSAGE_ID_RE.match(message_id):
        raise_error(400, "agent_message_bad_id", "連絡の id は uuid4 の 32 桁 (小文字の 16 進) で書いてください")
    return await deliver_agent_message(
        to, text, message_id=message_id, sender=sender, operator_said=operator_said,
        hands_work=(hands_work or "").strip().lower() != "false")


@dataclass(frozen=True)
class RelaySource:
    """The tab of another machine that a relayed message comes from: the peer (its name and its entry of
    `agent_message_peers`) and the sender's name and id on that machine."""
    peer_name: str
    peer: dict
    title: str
    session: str
    operator_said: str | None = None      # what the peer says the operator typed (= not taken until `relayed_operator_said`)
    operator_said_bad: bool = False       # the message carried something as the operator's words that is no usable text


def _guard_receiver(to: str, sender: str | None, relay: RelaySource | None) -> str:
    """The id of the tab `to` names, once the tab may be written to by this sender: a tab of this machine that is not the
    receiver itself and has not shut the sender out, or, for a relayed message, a tab the peer may talk to."""
    receiver_id = resolve_receiver(to)
    if relay is None:
        if receiver_id == sender:
            raise_error(400, "agent_message_to_self", "自分のタブへは送れません")
        refuse_unlisted_sender(receiver_id, sender)
        return receiver_id
    if not allowed_for_peer(relay.peer, receiver_id):
        raise_error(403, "agent_message_peer_not_allowed",
                    f"宛先のタブは {relay.peer_name} の機械と連絡できません", peer=relay.peer_name)
    refuse_unlisted_sender(receiver_id, relay.session, machine=relay.peer_name)
    return receiver_id


async def deliver_agent_message(to: str, text: str, *, message_id: str | None, sender: str | None = None,
                                relay: RelaySource | None = None, operator_said: bool = False,
                                hands_work: bool = True) -> dict:
    """Deliver one message of a tab to the tab `to` names: resolve the receiver, ask the guard, put the message in its
    envelope, and type it or keep it (`deliver_or_keep`), once for each `message_id` (`peers/seen_message_ids.py`). A
    receiver on another machine (`<peer>:<tab>`) is handed to that machine (`send_to_peer`). The door `POST
    /agent-messages` and the door of another machine's backend (`relay`) call this, and so does the redelivery of what
    `tabs` kept while the backend was down (`backend/cli_spool/`). Errors are the HTTP errors the doors answer.

    `sender` is the sending tab of this machine (None for a relayed message, whose sender is `relay`). `operator_said`
    asks for the sender's last words from the operator, and `hands_work` for the receiver's memo to say working when the
    receiver is the sender's child; neither is for a relayed message."""
    if relay is None:
        peer_name, tab = split_peer(to)
        if peer_name is not None:
            return await send_to_peer(peer_name, tab, sender, text, operator_said)
    with failing_as(NOT_SENT_CODE, NOT_SENT_MESSAGE):
        receiver_id = _guard_receiver(to, sender, relay)
    said, left_out = None, None
    with delivering(message_id) as first:
        if not first:
            if relay is not None:
                logger.info("agent message peer=%s message_id=%s was delivered already", relay.peer_name, message_id)
            return {"ok": True, "duplicate": True, "to": receiver_id, **_words_answer(*seen_message_ids.words_of(message_id))}
        with failing_as(NOT_SENT_CODE, NOT_SENT_MESSAGE):
            if not await tab_reachable(receiver_id):
                raise_error(409, "agent_message_receiver_not_running", "宛先のタブで claude が動いておらず、 起動できません")
            await check(receiver_id, text, sender)
            if relay is None:
                said, left_out = await operator_said_for(sender, receiver_id) if operator_said else (None, None)
                message = envelope(sender, text, said, await sender_title(sender, receiver_id))
            else:
                said, left_out = await relayed_operator_said(relay, to, text, message_id, receiver_id)
                if message_id is not None and (said is not None or left_out is not None):
                    seen_message_ids.note_words(message_id, said is not None, left_out)
                message = relayed_envelope(relay.peer_name, relay.title, relay.session, text, said)
        # A relayed message has no sender of this machine to tell when it never arrives (its sender is told by its own machine).
        result = await (deliver_or_keep(receiver_id, message) if relay is not None
                        else deliver_or_keep(receiver_id, message, sender=sender))
    _forget_if_not_delivered(message_id, result)
    _log_delivered(sender, relay, receiver_id, text, said, result, left_out)
    count_wake(sender if relay is None else f"{relay.peer_name}:{relay.session}", receiver_id, result)
    if relay is None and hands_work:
        await hand_over_work(sender, receiver_id)
    return {**result, "to": receiver_id, **_words_answer(said is not None, left_out)}


def _words_answer(went: bool, left_out: str | None) -> dict:
    """The part of an answer that says whether the operator's words went into the envelope, and why not."""
    return {"operator_said": went, **({"operator_said_left_out": left_out} if left_out is not None else {})}


def _log_delivered(sender: str | None, relay: RelaySource | None, receiver_id: str, text: str, said: str | None,
                   result: dict, left_out: str | None = None) -> None:
    kept, queued = result.get("kept", False), result.get("queued", False)
    if relay is None:
        logger.info("agent message sender=%s receiver=%s chars=%d operator_said=%s ok=%s kept=%s queued=%s",
                    sender, receiver_id, len(text), said is not None, result.get("ok"), kept, queued)
        return
    why = f" left_out={left_out}" if left_out is not None else ""
    logger.info("agent message peer=%s sender=%s receiver=%s chars=%d operator_said=%s%s ok=%s kept=%s queued=%s",
                relay.peer_name, relay.session, receiver_id, len(text), said is not None, why, result.get("ok"), kept, queued)


async def hand_over_work(sender: str, receiver_id: str) -> None:
    """Count the message as the receiver's next work when the receiver is the sender's child. The message has been
    delivered by now, so a memo that cannot be written is logged and does not turn the delivery into a failure."""
    try:
        await asyncio.to_thread(hand_work, sender, receiver_id)
    except Exception:
        logger.exception("agent message: the child's memo could not be set back to working child=%s", receiver_id)


def require_peer(request: Request) -> tuple[str, dict]:
    caller = peer_of_caller(request)
    if caller is None:
        logger.warning("agent message rejected: client=%s is not a configured peer",
                       request.client.host if request.client else None)
        raise_error(403, "agent_message_unknown_peer", "この口は、 設定された相手の機械からだけ使えます")
    return caller


@router.post(RELAYED_PATH)
async def post_relayed_agent_message(request: Request, body: dict = Body(...)) -> dict:
    """別の機械の backend が、 自分のタブから預かった連絡をこの機械のタブへ届ける。

    受けるのは、 `agent_message_peers` に書いた相手の接続元からの呼び出しだけ。 届ける前に、 この機械の
    検査 (= `agent_message_check`) を本文に掛ける。 届ける封筒の 1 行目は `REMOTE_OPENING`。 人の発話
    (`operator_said`) は、 相手の設定 `operator_said` が false でなく、 この機械の `agent_message_operator_check` が
    宛先の会話に対して通し、 相手の backend が問い返しで認めた時だけ封筒に入れる (= 上の 6 つ以外の項目は読まない)。

    json:
        to            (str): 宛先のタブの id か名前 (= この機械のタブ)
        from_title    (str): 送り主のタブの名前
        from_session  (str): 送り主のタブの id (= 相手の機械での id)
        text          (str): 本文
        message_id    (str): 連絡の id (= 送り手の backend が付ける uuid4 の 32 桁。 無くてもよい: 古い backend の連絡)。
                             同じ id を既に届けていたら、 打たずに `{"ok": true, "duplicate": true}` を返す。 届けている
                             途中なら 409 `agent_message_in_flight` (= 送り手は預かりに残して次の回に送り直す)
        operator_said_text (str): 送り主のタブで人が最後に打った発話 (= 送り手の backend が記録から読んだ物。 無くてもよい)。
                             文字列でない物・空白だけの物・20000 字を超える物は、 400 にせず本文だけ届けて理由
                             `bad_operator_said` を返す。 答えの `operator_said` (bool) が封筒に入れたか、 入れなかった時は
                             `operator_said_left_out` が理由 (= `peer_not_trusted`・`peer_unverified` ほか)
    """
    peer_name, peer = require_peer(request)
    to, title, session, text = (body.get(k) for k in ("to", "from_title", "from_session", "text"))
    message_id = body.get("message_id")
    if not all(isinstance(v, str) and v.strip() for v in (to, title, session, text)) or not (
            message_id is None or (isinstance(message_id, str) and MESSAGE_ID_RE.match(message_id))):
        raise_error(400, "agent_message_bad_relay", "相手の機械から届いた連絡の形が正しくありません")
    said = body.get("operator_said_text")
    usable = isinstance(said, str) and bool(said.strip()) and len(said) <= OPERATOR_SAID_MAX_CHARS
    return await deliver_agent_message(
        to, text, message_id=message_id,
        relay=RelaySource(peer_name, peer, title, session, said if usable else None,
                          operator_said_bad=said is not None and not usable))


@router.get(PEER_SAID_PATH + "/{message_id}")
async def get_peer_said(request: Request, message_id: str) -> dict:
    """What this machine carried for the message `message_id` to the calling machine: its receiver (`to`), sender
    (`from_session`), text (`text_sha256`) and the operator's words (`operator_said_text`), as written down before the
    message went out or was kept (`peers/said_store.py`). The machine that got the message asks this before it puts the words
    in a tab, so that words nobody here sent are not taken for the operator's. Only a configured machine may ask, and only
    for a message that was handed to it (404 `agent_message_said_unknown` otherwise, whatever the reason)."""
    peer_name, _peer = require_peer(request)
    row = said_store.read(message_id)
    if row is None or row.get("peer") != peer_name:
        raise_error(404, "agent_message_said_unknown", "その連絡で運んだ発話の記録はありません")
    return {key: row[key] for key in said_store.ANSWER_FIELDS}


@router.get(PEER_TABS_PATH)
async def get_tabs_for_peer(request: Request) -> dict:
    """相手の機械へ、 この機械のタブの一覧を返す (= その相手と連絡してよいタブだけ。 眠っているタブ・claude の居ないタブも
    含める)。 `running` は連絡が届くか、 `status` は動いている claude の状態 (= 居なければ null)、 `asleep` は眠らせて
    あるか。 `status` と `asleep` で、 相手の `tabs list` はこの機械の `tabs list` と同じ状態の語を出す。"""
    _peer_name, peer = require_peer(request)
    claudes = await asyncio.to_thread(running_claudes)
    panes = await asyncio.to_thread(_read_panes, list(sessions_meta))
    return {"tabs": [{"id": m.id, "title": m.title, "running": _reachable_in(panes, m.id),
                      "status": status_of(claudes.get(m.id)), "asleep": m.sleep is not None}
                     for m in sessions_meta.values() if allowed_for_peer(peer, m.id)]}


@router.get(LOCAL_TABS_PATH)
async def get_local_tabs(request: Request) -> dict:
    """Whether each tab of this machine takes a message, the conversation it last ran, and whether it was put to sleep
    (= `backend/sleep/`), for `tabs list` (= a tab with no claude is not in Claude Code's own records). Callable only
    from this machine."""
    require_this_machine(request, "agent_message_local_only")
    tabs = []
    panes = await asyncio.to_thread(_read_panes, list(sessions_meta))
    for tab_id in list(sessions_meta):
        record = jsonl_path_for_session(tab_id)
        tabs.append({"id": tab_id, "reachable": _reachable_in(panes, tab_id), "conversation": record.stem if record else None,
                     "asleep": sessions_meta[tab_id].sleep is not None})
    return {"tabs": tabs}


@router.get("/agent-messages/peers")
async def get_peers(request: Request, caller: str | None = Query(None, alias="from")) -> dict:
    """設定された相手の機械と、 そこで連絡を受けられるタブの一覧 (= 同じ機械の中からだけ呼べる)。

    繋がらない相手は `tabs` が null で、 `error` に理由が入る。
    With `from` (= the tab that asks), a machine that tab may not talk to carries `refusal`, the sentence of the refusal.
    Its tabs are still listed: the listing also tells which tabs of the other machine exist.
    """
    from backend._common.config import AGENT_MESSAGE_PEERS  # noqa: PLC0415
    require_this_machine(request, "agent_message_local_only")
    peers = []
    for name, peer in AGENT_MESSAGE_PEERS.items():
        reply = await call_peer(name, peer, PEER_TABS_PATH, timeout=PEER_LIST_TIMEOUT_SEC)
        if reply.status == 200 and isinstance(reply.body.get("tabs"), list):
            peers.append({"name": name, "tabs": reply.body["tabs"], "error": None})
        else:
            detail = reply.body.get("detail") if isinstance(reply.body.get("detail"), dict) else {}
            peers.append({"name": name, "tabs": None,
                          "error": detail.get("code") or ("unreachable" if reply.status is None else f"http_{reply.status}")})
        if caller in sessions_meta and not allowed_for_peer(peer, caller):
            peers[-1]["refusal"] = peer_refusal_message(name, caller)
    return {"peers": peers}
