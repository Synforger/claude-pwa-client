"""プロセス内で共有する状態 (シングルプロセス FastAPI 前提)。

`session_id` (= UI 上の 1 セッション = 1 議題) を一意キーとして、 全状態を保持する。
セッションは作成時に `agent_id` (config.json AGENTS の key) を 1 つ持ち、
それによって cwd / 通知タイトル既定値などの定義を引く。 同じ agent_id を持つ
セッションは複数同時に存在できる (= 同じ作業ディレクトリで複数議題を並行で持てる)。

- セッション定義 (`sessions_meta`): 永続化、 session_meta.json
- ストリームごとの状態 (`stream_states`)
- ステータスキャッシュ (`agent_status`)
- セッション単位の `SessionState` (= 2026-06-21、 backend-F-07): 上の dict 群
  を 1 sid あたり 1 instance に束ねた view。 `asyncio.Lock` も SessionState
  内に持つので、 副 path から `async with state.get_session(sid).lock:` で
  read-modify-write を atomic 化できる。 既存の module-level dict 群は
  破壊互換のためそのまま残してあり (= 副 path consumer 移行は別 round 担当)、
  両 view が**同一 object を参照**するよう register / unregister で同期する。

異なるモジュールから書き換えたい値は dict や dataclass にラップして
import 越しに mutate できる形にしている。
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any

import backend._common.config as _config
from backend._common.agent_roles import child_agent_ids, is_asked_by_program
from backend._common.kept_head_mark import KeptHeadMark
from backend._common.list_folder import parse_list_folder
from backend._common.prose_language import configured_language


def _agents() -> dict:
    """`backend._common.config.AGENTS` を都度 lookup (= config.py の遅延化 PEP 562
    `__getattr__` 経由)。 module 上端で bind すると test 中の `monkeypatch` で
    config を切り替えても古い dict を見続けてしまうため、 呼び出しごとに引く。
    test 側は `monkeypatch.setattr(backend._common.state, "_agents", lambda: {...})`
    で挙動を差し替えられる。"""
    return _config.AGENTS

logger = logging.getLogger(__name__)


def atomic_write_text(path: Path, content: str) -> None:
    """tmp ファイルに書いて os.replace で差し替える atomic write。
    書き込み途中に kill されても元ファイルは壊れない。 同一 FS 内のみ atomic。
    tmp の名前に pid と uuid を入れる (= 同じ path へ同時に書く 2 つの呼び出しが、 1 つの tmp を取り合わない)。
    書けなかった時は tmp を残さない。"""
    tmp = path.with_name(f"{path.name}.{os.getpid()}.{uuid.uuid4().hex}.tmp")
    try:
        tmp.write_text(content)
        os.replace(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise

# --- 永続化パス ---
from backend._common.paths import SESSION_META_PATH  # noqa: E402, F401

# SDK が ResultMessage.model_usage で contextWindow を返してくれない / agent_status にもまだ
# 入ってない初回の fallback 値。 Sonnet / Opus の最大コンテキスト相当 (= 1M tokens)。
# usage.py からも参照されるが、 依存方向は usage → state に固定する (= state は usage を import しない)
# ことで module init 時の循環 import を回避する。
DEFAULT_CTX_WINDOW = 1_000_000


# --- セッション定義 (= UI 上の 1 タブ) ---
# セッションごとの通知モード (= ⋯ メニューで切替)。 Web Push の制約上「音のみ (バナー無し)」 は
# 作れないので 3 値: both=音+バナー / banner=消音バナー / off=このセッションは通知しない。
#
# 2026-06-21 (crosscut-F-20): str ベースの Enum に昇格して typo を弾く。 旧来の
# `NOTIFY_MODES` tuple API は値 (= "both"/"banner"/"off") を返したまま温存し、
# 永続化形式 (= session_meta.json) も string の "both" / "banner" / "off" のまま
# (= frontend / sw.js consumer 修正は別 wave 担当のため、 wire format 不変)。
class NotifyMode(str, Enum):
    BOTH = "both"
    BANNER = "banner"
    OFF = "off"


NOTIFY_MODES: tuple[str, ...] = tuple(m.value for m in NotifyMode)


@dataclass
class SleepMark:
    """What a sleeping tab keeps so that the next start opens the same conversation (= `backend/sleep/`): the claude
    session id and the path of its record, the account the conversation belongs to (= it can be reopened only under
    that account's claude folder), and when the tab went to sleep (= unix seconds)."""
    claude_sid: str
    record: str
    slept_at: int
    account_id: str | None = None

    def to_dict(self) -> dict:
        return {"claude_sid": self.claude_sid, "record": self.record, "slept_at": self.slept_at,
                "account_id": self.account_id}

    @classmethod
    def from_dict(cls, raw: object) -> "SleepMark | None":
        """The mark stored in `session_meta.json`, None when the entry holds none or a malformed one."""
        if not isinstance(raw, dict):
            return None
        claude_sid, record, slept_at = raw.get("claude_sid"), raw.get("record"), raw.get("slept_at")
        if not (isinstance(claude_sid, str) and claude_sid and isinstance(record, str)):
            return None
        account_id = raw.get("account_id")
        return cls(claude_sid=claude_sid, record=record, slept_at=slept_at if isinstance(slept_at, int) else 0,
                   account_id=account_id if isinstance(account_id, str) else None)


@dataclass(frozen=True)
class ErrorResumeMark:
    """The client's message to carry on after an API error (`backend/error_resume/`) sent to a tab: the uuid of the error
    row it answered, when it was sent (epoch seconds) and how many times it was sent for that row."""
    stop: str
    sent_at: float
    sent_count: int = 1

    def to_dict(self) -> dict:
        return {"stop": self.stop, "sent_at": self.sent_at, "sent_count": self.sent_count}

    @classmethod
    def from_dict(cls, raw: object) -> "ErrorResumeMark | None":
        """The mark stored in `session_meta.json`, None when the entry holds none or a malformed one."""
        if not isinstance(raw, dict):
            return None
        stop, sent_at, sent_count = raw.get("stop"), _optional_number(raw.get("sent_at")), raw.get("sent_count")
        if not (isinstance(stop, str) and stop and sent_at is not None):
            return None
        return cls(stop=stop, sent_at=sent_at,
                   sent_count=sent_count if isinstance(sent_count, int) and sent_count > 0 else 1)


@dataclass
class SessionDef:
    id: str
    agent_id: str
    title: str
    created_at: int
    notify_mode: str = "both"
    # フォーク (= 会話分岐) で生まれたタブの出自。 分岐元の PWA session id を持つ。
    # ドロワで親の下にインデント表示するのに使う。 通常の新規タブは None。
    parent_id: str | None = None
    # フォークタブが初回 spawn 時に `claude --resume <id>` で開く claude session id。
    # build_forked_lineage で書き出した新 jsonl のファイル名 (= 新 claude session uuid)。
    # 通常タブ (= alias 起動) は None。
    resume_session_id: str | None = None
    # どの Claude OAuth プロファイルでこのタブを起動するか (= config.json accounts の key)。
    # spawn 時に accounts[account_id].env を CLAUDE_CONFIG_DIR 含む tmux env として注入する。
    # 既存タブとの互換性のため None = personal 相当 (= 通常 ~/.claude/) として扱う。
    account_id: str | None = None
    # 子のタブ (= 別のタブの claude が仕事を渡すために立てたタブ、 `routes/child_sessions.py`)。 親は
    # parent_id が持つ。 フォークのタブと通常のタブは False。
    child: bool = False
    # 階層のタブ (= `backend/tier_tabs/`) が、 どの階層のために置いたタブか。 新しい会話はこの階層で起動する
    # (= `terminal/first_message.py`)。 人や子の仕組みが立てたタブは None。
    tier_tab: str | None = None
    # The tier the tab's claude was last started in (`terminal/tab_tier.py`). Stored so that it survives a restart
    # of the backend or the machine, when the tab's claude is gone until its next message.
    tier: str | None = None
    # Set while the tab's claude is put to sleep (`backend/sleep/`): the conversation the next start reopens.
    # Cleared once that claude runs again.
    sleep: SleepMark | None = None
    # The account the tab belongs to while it runs on another one because that account's usage reached its line
    # (`backend/account_fallback/`); None for a tab on its own account. `account_id` is where it runs now.
    fallback_from: str | None = None
    # The record the client wrote into the other account's projects folder for that move. The client deletes it
    # when the tab leaves that account again.
    fallback_copy: str | None = None
    # The uuid of the usage-limit stop that the client already answered with a message to carry on
    # (`backend/limit_resume/`), so that the same stop is never answered twice, nor after a restart.
    limit_resumed: str | None = None
    # The client's message to carry on after an API error that was sent to this tab (`backend/error_resume/`), so that
    # the same error is answered once, nor again after a restart, unless the message never reached the tab.
    error_resumed: ErrorResumeMark | None = None
    # The uuid of the API error row the client gave up on after carrying the tab on in vain (`backend/error_resume/`),
    # so that it is told about once.
    error_gave_up: str | None = None
    # The operator keeps this tab on its own account: the account fallback never moves it, and brings it back at the
    # next break when it runs elsewhere. A child tab starts with its parent's mark when it belongs to the account its
    # parent belongs to, or with its own when it was opened on a named account (`accounts/child_account.py`).
    account_pinned: bool = False
    # The account the child tabs this tab opens start on, as the operator chose for this tab; None to follow the table
    # of accounts by tier (`accounts/tier_account_settings.py`).
    child_account: str | None = None
    # For a child tab (and a fork of one): the account its parent belonged to when it opened it, kept after the parent
    # is closed. Another machine is open to the tab only when it is open to this account too
    # (`routes/agent_messages.py`). None for every other tab.
    parent_home: str | None = None
    # For a child tab: its account was named by `tabs new --account` and kept, so a rewrite of the table of accounts by
    # tier leaves it (`accounts/tier_accounts.py`). A child opened before this was kept has no mark and is not rewritten.
    account_named: bool = False
    # When (epoch seconds) the account fallback asked this tab to come to a break because its account was at the
    # line while the tab kept answering (`backend/account_fallback/`). It is why no second request is sent during one
    # stay above the line, also after a restart; cleared when the usage is under the line or the tab has moved.
    pause_asked_at: float | None = None
    # When (epoch seconds) the account hold put this tab to sleep because the usage of the account it runs on was at the
    # line the operator set (`backend/account_hold/`). It stays until the operator continues the tab from the
    # settings screen, or a message from another tab wakes it; nothing continues it by itself.
    held_at: float | None = None
    # When (epoch seconds) the account hold asked this tab to come to a break because it kept answering above the line
    # (`backend/account_hold/`). It is why no second request is sent during one stay above the line, also after a
    # restart; cleared when the usage is under the line or the tab has been held.
    hold_asked_at: float | None = None
    # The messages from other tabs (each in its envelope) kept for this tab while the account hold has it stopped and
    # no account is clear for it, oldest first (`backend/account_hold/hold_mail.py`). They are handed over, and
    # removed, once it may take them.
    kept_messages: list[str] = field(default_factory=list)
    # What goes with each kept message, in the same order: the tab that sent it (None for the client's own notice) and
    # when it was kept (epoch seconds). A list shorter than `kept_messages` (an older version wrote none) is read as
    # no sender and the time of the reading.
    kept_senders: list[str | None] = field(default_factory=list)
    kept_times: list[float] = field(default_factory=list)
    # The mark written before the first kept message is typed (`kept_head_mark.py`); None when none is under way.
    kept_head_typed: KeptHeadMark | None = None
    # The client owes this tab one message to carry on: it asked the tab to come to a break (saying the rest would
    # follow), or a usage limit stopped the tab before it was moved or stopped. Cleared when that message reached the
    # tab, when the tab was woken by someone else, or when it was started again with a new conversation (= the
    # rollover's first message hands the work over); asking marks (`pause_asked_at`, `hold_asked_at`) leave it.
    owes_carry_on: bool = False
    # For a fork that Deck made to hold a row of the operator's: `<book>:<row id>` of that row. The fork sleeps while it
    # waits and is closed a week after the row was closed, or when the row is gone (`deck/doors/fork_patrol.py`). None for every
    # other tab, also a fork the operator made.
    deck_fork: str | None = None
    # The fingerprint (sha256, hex) of the top page an earlier version of the client wrote for a child tab (child tabs
    # get no page now, `terminal/tab_page.py`). Clearing that page compares it with this (`terminal/child_folder.py`).
    # None for every other tab.
    top_page_sha: str | None = None
    # For a child tab: the time (epoch seconds) of the last row of its conversation at the stop its parent was already
    # told about (`backend/child_watch/`), so that the same stop is never told twice, nor after a restart. A child that
    # works on and stops again has a later last row, and is told about again.
    stop_told_at: float | None = None
    # For a child tab: the biggest step of its consumption its parent was already told about
    # (`backend/child_watch/usage_judgement.py`). Step k is the line times 2^(k-1), in % of one 7-day window of the child's
    # account. 0 = none told. Written before the message is sent, so that a step is never told twice, nor after a restart.
    usage_told_step: int = 0
    # The folder of the conversation list this tab goes in (`<agent id>/<folder>/...`, `_common/list_folder.py`), ahead
    # of its agent's `list_folder`. Set by the program or tab that made it, so that tabs of one agent can sit in different
    # folders (one per world of a game, say). None for a tab placed by its agent.
    list_folder: str | None = None
    # Where the operator put the tab in the conversation list: True = in the folder "Other" at the bottom, False = in
    # the folders above it, None = as the screen decides by what the tab is (`session-drawer/folderTree.js`). A tab
    # under a parent tab goes where its parent is, whatever this says.
    list_in_other: bool | None = None
    # When (epoch seconds) the tab last landed: its turn ended (a warm's turn does not count), or the operator sent to it
    # (`_common/tab_landing.py`). The list orders the tabs of a folder by it. None for a tab that has not landed since this
    # was first kept, which the list places by `created_at`.
    landed_at: float | None = None
    # For a child tab: the settings its parent chose for it in `tabs new` (`model`, `effort`; `cli/child_start.py`),
    # read from the `<child-start>` block of its first message. The rollover writes them into the envelope of the
    # child's next conversation, so that it starts again with them. Empty for a tab that is not a child, and for a
    # child that was given none.
    child_settings: dict[str, str] = field(default_factory=dict)

    def working_tier(self) -> str | None:
        """The tier the tab works in: the one its claude was last started in, else the one it was placed for as a tier
        tab, else `None` (= read by `terminal/tab_tier.py` `tab_tier`)."""
        return self.tier if self.tier is not None else self.tier_tab

    def sleeping_claude_sid(self) -> str | None:
        """The conversation a sleeping tab reopens, None for a tab that is not asleep or whose account changed since
        (= a conversation of another account's folder cannot be reopened; one in a folder the two accounts share can)."""
        mark = self.sleep
        if mark is None:
            return None
        if mark.account_id == self.account_id or _config.projects_shared(mark.account_id, self.account_id):
            return mark.claude_sid
        return None

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "agent_id": self.agent_id,
            "title": self.title,
            "created_at": self.created_at,
            "notify_mode": self.notify_mode,
            "parent_id": self.parent_id,
            "resume_session_id": self.resume_session_id,
            "account_id": self.account_id,
            "child": self.child,
            "tier_tab": self.tier_tab,
            "tier": self.tier,
            "sleep": self.sleep.to_dict() if self.sleep is not None else None,
            "asleep": self.sleep is not None,
            "fallback_from": self.fallback_from,
            "fallback_copy": self.fallback_copy,
            "limit_resumed": self.limit_resumed,
            "error_resumed": self.error_resumed.to_dict() if self.error_resumed is not None else None,
            "error_gave_up": self.error_gave_up,
            "account_pinned": self.account_pinned,
            "child_account": self.child_account,
            "parent_home": self.parent_home,
            "account_named": self.account_named,
            "pause_asked_at": self.pause_asked_at,
            "held_at": self.held_at,
            "hold_asked_at": self.hold_asked_at,
            "kept_messages": list(self.kept_messages),
            "kept_senders": list(self.kept_senders),
            "kept_times": list(self.kept_times),
            "kept_head_typed": self.kept_head_typed.to_dict() if self.kept_head_typed is not None else None,
            "owes_carry_on": self.owes_carry_on,
            "deck_fork": self.deck_fork,
            "top_page_sha": self.top_page_sha,
            "stop_told_at": self.stop_told_at,
            "usage_told_step": self.usage_told_step,
            "list_folder": self.list_folder,
            "list_in_other": self.list_in_other,
            "landed_at": self.landed_at,
            "child_settings": dict(self.child_settings),
        }


def _optional_str(value: object) -> str | None:
    """A stored text, None when the entry holds none or something else."""
    return value if isinstance(value, str) and value else None


def _texts(value: object) -> list[str]:
    """Stored texts, empty when the entry holds none or something else (= a non-text item is left out)."""
    return [item for item in value if isinstance(item, str) and item] if isinstance(value, list) else []


def _kept_senders(entry: dict) -> list[str | None]:
    """The senders of the kept messages, one for each (None where none is stored)."""
    stored = entry.get("kept_senders") if isinstance(entry.get("kept_senders"), list) else []
    count = len(_texts(entry.get("kept_messages")))
    return [item if isinstance(item, str) and item else None for item in stored[:count]] + [None] * (count - len(stored))


def _kept_times(entry: dict) -> list[float]:
    """When the kept messages were kept, one for each (the time of the reading where none is stored)."""
    stored = entry.get("kept_times") if isinstance(entry.get("kept_times"), list) else []
    count = len(_texts(entry.get("kept_messages")))
    times = [_optional_number(item) for item in stored[:count]]
    return [kept if kept is not None else time.time() for kept in times] + [time.time()] * (count - len(times))


def _text_map(value: object) -> dict[str, str]:
    """A stored map of texts, empty when the entry holds none or something else (= a non-text pair is left out)."""
    if not isinstance(value, dict):
        return {}
    return {key: item for key, item in value.items() if isinstance(key, str) and isinstance(item, str) and item}


def _optional_bool(value: object) -> bool | None:
    """A stored choice of yes or no, None when the entry holds none or something else."""
    return value if isinstance(value, bool) else None


def _optional_number(value: object) -> float | None:
    """A stored time, None when the entry holds none or something else."""
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _whole_number(value: object) -> int:
    """A stored count of 0 or more, 0 when the entry holds none or something else."""
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else 0


def _default_title(agent_id: str, index: int) -> str:
    cfg = _agents().get(agent_id) or {}
    base = cfg.get("display_name") or agent_id.upper()
    return f"{base}-{index}"


def _new_session_id() -> str:
    return f"ses_{uuid.uuid4().hex[:12]}"


def _load_sessions_meta() -> dict[str, SessionDef]:
    """session_meta.json をロード。 ファイルが無い (= 初回起動) 場合は agent ごとに
    1 セッションを生成して永続化する。
    """
    meta_raw: list[dict] | None = None
    if SESSION_META_PATH.exists():
        try:
            meta_raw = json.loads(SESSION_META_PATH.read_text())
        except Exception:
            meta_raw = None

    sessions_meta: dict[str, SessionDef] = {}

    if isinstance(meta_raw, list):
        # 通常パス: session_meta.json に従う (空配列でもこちらに通す = 0 セッション起動 OK)
        for entry in meta_raw:
            if not isinstance(entry, dict):
                continue
            sid = entry.get("id")
            aid = entry.get("agent_id")
            title = entry.get("title") or aid or "session"
            created = entry.get("created_at") or int(time.time())
            if not sid or aid not in _agents():
                # agent_id が config から消えてる (= 過去 session のまま config 更新で消失)、
                # その session は UI に出せないので skip。 観測のため warn を残す。
                if sid:
                    logger.warning("session %s skipped: agent_id %r not in AGENTS", sid, aid)
                continue
            mode = entry.get("notify_mode")
            sessions_meta[sid] = SessionDef(
                id=sid, agent_id=aid, title=title, created_at=int(created),
                notify_mode=mode if mode in NOTIFY_MODES else "both",
                parent_id=entry.get("parent_id"),
                resume_session_id=entry.get("resume_session_id"),
                account_id=entry.get("account_id"),
                child=entry.get("child") is True,
                tier_tab=entry.get("tier_tab") if isinstance(entry.get("tier_tab"), str) else None,
                tier=entry.get("tier") if isinstance(entry.get("tier"), str) else None,
                sleep=SleepMark.from_dict(entry.get("sleep")),
                fallback_from=_optional_str(entry.get("fallback_from")),
                fallback_copy=_optional_str(entry.get("fallback_copy")),
                limit_resumed=_optional_str(entry.get("limit_resumed")),
                error_resumed=ErrorResumeMark.from_dict(entry.get("error_resumed")),
                error_gave_up=_optional_str(entry.get("error_gave_up")),
                account_pinned=entry.get("account_pinned") is True,
                child_account=_optional_str(entry.get("child_account")),
                parent_home=_optional_str(entry.get("parent_home")),
                account_named=entry.get("account_named") is True,
                pause_asked_at=_optional_number(entry.get("pause_asked_at")),
                held_at=_optional_number(entry.get("held_at")),
                hold_asked_at=_optional_number(entry.get("hold_asked_at")),
                kept_messages=_texts(entry.get("kept_messages")),
                kept_senders=_kept_senders(entry),
                kept_times=_kept_times(entry),
                kept_head_typed=KeptHeadMark.from_dict(entry.get("kept_head_typed")),
                owes_carry_on=entry.get("owes_carry_on") is True,
                deck_fork=_optional_str(entry.get("deck_fork")),
                top_page_sha=_optional_str(entry.get("top_page_sha")),
                stop_told_at=_optional_number(entry.get("stop_told_at")),
                usage_told_step=_whole_number(entry.get("usage_told_step")),
                list_folder=parse_list_folder(entry.get("list_folder")),
                list_in_other=_optional_bool(entry.get("list_in_other")),
                landed_at=_optional_number(entry.get("landed_at")),
                child_settings=_text_map(entry.get("child_settings")),
            )
    else:
        # 初期化: agent ごと 1 セッションを生成する
        per_agent_idx: dict[str, int] = {}
        now = int(time.time())
        for agent_id in _agents():
            sid = _new_session_id()
            per_agent_idx[agent_id] = per_agent_idx.get(agent_id, 0) + 1
            sessions_meta[sid] = SessionDef(
                id=sid,
                agent_id=agent_id,
                title=_default_title(agent_id, per_agent_idx[agent_id]),
                created_at=now,
            )
        # 永続化 (起動時 1 回のみ) — module 変数 sessions_meta はまだ未定義なので
        # 同じ payload を inline で書く (= save_sessions_meta() は module 変数 bind 後にのみ呼べる)
        atomic_write_text(
            SESSION_META_PATH,
            json.dumps(
                [m.to_dict() for m in sessions_meta.values()],
                ensure_ascii=False,
                indent=2,
            ),
        )

    return sessions_meta


def save_sessions_meta() -> None:
    """sessions_meta を session_meta.json に永続化する (= 唯一の write 経路)。

    旧版は `_persist_meta(meta)` と `save_sessions_meta()` の 2 関数が並走して
    実質同じ処理を 2 行で書き分けていた (= backend-F-39)。 引数違いで分けるほど
    の差は無く、 _persist_meta は _load_sessions_meta 内の初期化 1 回でしか
    呼ばれないので、 統合して 1 関数にした。
    """
    atomic_write_text(
        SESSION_META_PATH,
        json.dumps(
            [m.to_dict() for m in sessions_meta.values()],
            ensure_ascii=False,
            indent=2,
        ),
    )


sessions_meta = _load_sessions_meta()


# --- ストリーム状態 ---
@dataclass
class StreamState:
    agent_id: str = ""  # どの AGENTS 設定 (cwd / notification_title) を参照するか
    # 状態変化シグナル (= /status/{sid}/stream SSE が wait する event)。
    # current_tool 変化 / todos 更新等 (= hooks / jsonl 経路) で set、 SSE 受信側は
    # 現状 status JSON を yield して event.clear() する。 backend→frontend を即時 push。
    status_event: asyncio.Event = field(default_factory=asyncio.Event)
    # turn 進行中か (= 推論中なら True / 完了なら False)。 全 session の JSONL を tail する
    # monitor_all_sessions_loop が assistant の stop_reason / 素ユーザ発話から算出して更新する。
    # frontend の青丸 (処理中) / 赤丸 (完了未読) / 停止ボタンの **backend 権威ソース**。
    # JSONL を直接読むので、 chat SSE の result イベント取りこぼしに依存しない (= 非アクティブ
    # タブでも追従でき、 active タブの取りこぼしも backend が拾い直せる)。
    busy: bool = False
    # ユーザが Stop ボタンを押した「意思」 を sticky で持つ。 True の間は busy 計算結果が
    # 何であれ busy=False を強制する (= 停止押した後の JSONL 末尾 (tool_use 等) で busy=True
    # に戻ったり、 別 session の overview SSE 発火で停止 session が再評価されたりしても
    # 停止ボタンが復活しない)。 次の素ユーザ発話で False にリセット。
    user_stopped: bool = False
    # turn 実行中に送信されて claude の message queue に積まれた (= JSONL にまだ user 行が
    # 出ていない) 未処理送信の数。 送信時 busy=True + 送達確認 confirmed=False で +1 (= ただし
    # slash command は queue でなく TUI コマンドなので数えない)、 素ユーザ発話 (START) が JSONL
    # に 1 行出るたびに -1。 > 0 の間は turn 完了 (END) を見ても busy=True を維持する (= 「1 個目
    # の turn は終わったが queue の 2 個目をこれから処理する」 無言時間を推論中のまま繋ぐ)。
    # Stop 押下 / path 切替 / idle watchdog(= file 末尾が非 busy の時だけ) 解除で 0 にクリア。
    # queue が実際に処理中 (= file 末尾が busy) の間は維持され、 推論中表示が残り続ける
    # (= 「queue に積んだ 2 個目を処理中は推論中のままでいてほしい」 という要望どおりの挙動)。
    queued_sends: int = 0
    # 画面の実況 (= claude TUI の推論中スピナーが生きて回っているか)。 prompt_detector_loop が
    # 500ms poll で更新する。 overview の busy はこれと JSONL 由来 busy の OR (= 「推論中 =
    # claude が考えている時」 の直接真値。 JSONL 簿記が拾えない queue 消化中の無言時間を埋める)。
    pane_working: bool = False
    # When an Escape that took the text back last lowered the marks (= unix seconds, `None` before any). A starting row of the
    # record written before it belongs to the turn that was taken back, so the record's watcher does not raise `busy` for it.
    restored_at: float | None = None


@dataclass
class AgentStatus:
    """セッションごとの「ステータスキャッシュ」 を 1 instance に集約した dataclass
    (= 2026-06-21、 backend-F-16 / F-37 / F-38)。

    旧来の `_make_agent_status` は素 dict factory で、 field 名 typo / 不揃いの
    default が広い consumer (= routes / jsonl / hooks) に潜む構造だった。 dataclass
    化で **factory 1 箇所 / field 名 静的検査 / default 一元** を担保しつつ、
    既存の `agent_status[sid][key]` 経由 read/write 互換のために `to_dict()` で
    plain dict を吐き、 module-level `agent_status` には dict の方を入れる。
    副 path consumer (= routes/* / jsonl/*) の dataclass 直接化は round 2 担当。
    """
    ctx_pct: int = 0
    ctx_window: int = DEFAULT_CTX_WINDOW
    model: str = ""
    plan_mode: bool = False
    current_tool: dict | None = None
    todos: list | None = None
    subagent: dict | None = None
    # ExitPlanMode の承認待ち情報。 tool_use 発火で set / tool_result で clear。
    # frontend が PlanApprovalBubble を表示するためのソース。
    # {tool_use_id: str, plan: str, choices: [{key: str, label: str}, ...]} または None
    pending_plan: dict | None = None
    # The permission window Claude Code shows now, for the screen (= `permission_window/window_state.py`):
    # {number, tool_use_id, tool_name, input, record_input, index, count, opened_at} or None.
    pending_permission: dict | None = None
    # AskUserQuestion のライブ表示用。 claude は AskUserQuestion で停止中、 会話ログ
    # (JSONL) を回答までディスクに flush しないので、 JSONL tail では質問をライブ検出
    # できない。 そこで PreToolUse hook (= 質問表示時にリアルタイム発火) で立て、
    # 回答後 flush の JSONL tool_result で clear する。 tool_use_id は hook payload に
    # 無いので None で立て、 JSONL の AskUserQuestion tool_use 行で補完する。
    # {tool_use_id: str|None, questions: [...]} または None
    # Fable 5 系の jsonl が出す session-level メタ。 Opus 系 jsonl では出ないので
    # 空のまま (= 既存挙動と互換)。
    # mode: normal / plan 等
    # permission_mode: default / bypassPermissions / acceptEdits 等
    mode: str = ""
    permission_mode: str = ""
    # USD ベースの予算 (= /budget や課金ステータスで claude が記録)。 attachment
    # budget_usd 行で更新する。 None なら未記録。
    budget_used: float | None = None
    budget_total: float | None = None
    budget_remaining: float | None = None
    # このセッションの task list (= attachment task_reminder の content スナップショット)。
    # claude TUI が毎ターン現状を再掲してくるので、 最新値で上書きする運用。
    # 各 entry: { id, subject, description, activeForm, status, blocks, blockedBy }。
    # 📋 専用パネルで表示する。
    tasks: list = field(default_factory=list)

    @classmethod
    def for_agent(cls, agent_id: str) -> "AgentStatus":
        """AGENTS[agent_id].model を初期 model にして factory する。"""
        cfg = _agents().get(agent_id) or {}
        return cls(model=cfg.get("model", ""))

    def to_dict(self) -> dict[str, Any]:
        """`agent_status` dict store に格納する plain dict。 dict / list は
        参照を共有して欲しいので shallow copy せず元の field をそのまま渡す
        (= 旧来挙動と同じ。 mutate された list/dict は dataclass 経由でも見える)。"""
        return {
            "ctx_pct": self.ctx_pct,
            "ctx_window": self.ctx_window,
            "model": self.model,
            "plan_mode": self.plan_mode,
            "current_tool": self.current_tool,
            "todos": self.todos,
            "subagent": self.subagent,
            "pending_plan": self.pending_plan,
            "pending_permission": self.pending_permission,
            "mode": self.mode,
            "permission_mode": self.permission_mode,
            "budget_used": self.budget_used,
            "budget_total": self.budget_total,
            "budget_remaining": self.budget_remaining,
            "tasks": self.tasks,
        }


def _make_agent_status(agent_id: str) -> dict:
    """旧 factory 互換 wrapper。 内部は AgentStatus dataclass を経由するので
    field の追加 / default 変更は dataclass 1 箇所で済む。"""
    return AgentStatus.for_agent(agent_id).to_dict()


stream_states: dict[str, StreamState] = {
    sid: StreamState(agent_id=meta.agent_id) for sid, meta in sessions_meta.items()
}


# --- SessionState (= 1 sid を束ねた集約 view、 backend-F-07) ---
@dataclass
class SessionState:
    """1 sid 分の state を束ねる集約 dataclass。

    旧設計は `sessions_meta` / `stream_states` / `agent_status` /
    `session_tmp_files` / `session_last_seen_at` の 5 dict を sid で並走させ
    `asyncio.Lock` も無く、 read-modify-write race (= tasks 配列の lost update 等) が
    GIL 任せだった。 ここでは 1 sid あたり 1 SessionState
    を作って lock を所有させる。 既存 dict 群は同じ field object を共有する
    parallel view (= 副 path consumer 移行は別 round で扱う互換のため温存)。

    使い方 (round 2 で副 path 移行後の想定):
        async with state.get_session(sid).lock:
            status = state.get_session(sid).status  # dict 参照
            status["tasks"].append(...)

    今 wave 時点の利用者: round 2 sub-agent (= W1-A / W1-C / W1-D) が wrap する
    consumer。 backend 中央は本 round で wiring (= register/unregister 同期 +
    helper) だけを揃える。
    """
    meta: SessionDef
    stream: StreamState
    # `agent_status` dict と参照を共有する。 dataclass 化済の AgentStatus
    # field 名で field 名整合を担保したいが、 副 path consumer 互換のため
    # store は plain dict (= AgentStatus.to_dict()) のまま残す。
    status: dict[str, Any]
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    tmp_files: list[Path] = field(default_factory=list)
    # 最後にこの sid を「見た」 時刻 (= /views POST から更新)。 None は未閲覧。
    last_seen_at: float | None = None


# 実体は file 下部 (`_init_session_states` 呼び出し) で agent_status / sessions_meta /
# stream_states が出揃った後に埋める (= 評価順依存を回避)。
session_states: dict[str, SessionState] = {}


def get_session(session_id: str) -> SessionState | None:
    """SessionState を引く。 round 2 で副 path から
    `async with state.get_session(sid).lock:` する際の入口。"""
    return session_states.get(session_id)


def session_language(session_id: str) -> str:
    """そのタブの口座の Claude Code の設定の `language` (= 返事の地の文を畳むかの判定に使う。 無ければ空)。
    An API tab has no language setting, so its answer is always empty (= prose is never folded). A tab a program asks
    answers in the language that program asked for, so its answer is empty too."""
    from backend.api_tabs.api_tab_table import is_api_tab  # noqa: PLC0415 (= the package imports this module)
    if is_api_tab(session_id):
        return ""
    meta = sessions_meta.get(session_id)
    if meta is not None:
        agents = _agents()
        if is_asked_by_program(meta.agent_id, agents.get(meta.agent_id) or {}, child_agent_ids(agents)):
            return ""
    return configured_language(_config.projects_dir_for_account(meta.account_id if meta else None).parent)


def get_or_create_lock(session_id: str) -> asyncio.Lock:
    """既存 session の Lock を返す。 session_id が未登録なら ad-hoc Lock を作る
    (= test の monkeypatch ベース consumer がカウンタ操作で先走るケース保護)。"""
    s = session_states.get(session_id)
    return s.lock if s is not None else asyncio.Lock()

# /views/ws 接続ごとに「今その client が見ている session_id」 を保持。 接続切断 (TCP FIN /
# iOS が PWA bg 化時に socket を切る) で自動削除されるので stale 概念が発生しない。
# broadcast_push は session_id がこの set に含まれていれば送信スキップ (= ユーザが画面で
# 見ている session への通知を抑止)。 接続を connection id (= id(websocket)) で索引する。
views_by_conn: dict[str, str] = {}


def is_session_viewed(session_id: str) -> bool:
    """session_id を見ている WebSocket 接続が 1 つでもあるか。"""
    if not session_id:
        return False
    for v in views_by_conn.values():
        if v == session_id:
            return True
    return False


# iPhone の app の通話がつながっているタブ (= 通話の接続の id → タブの id)。 通話の process が終わると消える
# (= `routes/voice_call.py`)。 broadcast_push は、 通話で返事を声で聞いているタブへの通知を送らない。 backend を
# 再起動すると空になる (= 通知を送る側に倒れる)。
calls_by_conn: dict[str, str] = {}


def is_session_on_call(session_id: str) -> bool:
    """session_id のタブに、 つながっている通話が 1 つでもあるか。"""
    return bool(session_id) and session_id in calls_by_conn.values()


# 画面ごとに「会話を開いているタブ」 (= 統合 stream の接続の id → 🔊 か 🎙 が入っているタブの id の集合)。 画面が
# 宣言し (= `routes/unified_stream.py` の op=voice)、 接続が切れると消える (= views_by_conn と同じ寿命)。
voices_by_conn: dict[str, set[str]] = {}


def is_voice_open(session_id: str) -> bool:
    """session_id のタブの会話が、 どこかで開いているか (= どれかの画面で 🔊 か 🎙 が入っている / app の通話が
    つながっている)。 開いている間、 人が打った発話にも声で聞いている印が付く (= `terminal/routes.py`)。"""
    if not session_id:
        return False
    return is_session_on_call(session_id) or any(session_id in sids for sids in voices_by_conn.values())


class OverviewBroadcaster:
    """全 session の busy 変化を /sessions/overview/stream に push する
    fan-out。 複数接続 (= 複数デバイス / 複数タブ) が購読しても取りこぼさないよう、 1 個の
    共有 Event でなく**接続ごとの Event** を broadcaster が一括 notify する。

    旧実装は単一 asyncio.Event を全接続で共有しており、 1 接続の generator が clear() した
    瞬間に他接続の wait が起きそこねて push を落とす競合があった (= iPhone 2 台同時運用で
    「片方だけ停止ボタンが stuck」 の一因)。 接続ごとに Event を分けることで各接続が独立に
    確実に起こされる。"""

    def __init__(self) -> None:
        self._waiters: set[asyncio.Event] = set()

    def subscribe(self) -> asyncio.Event:
        ev = asyncio.Event()
        self._waiters.add(ev)
        return ev

    def unsubscribe(self, ev: asyncio.Event) -> None:
        self._waiters.discard(ev)

    def notify(self) -> None:
        """全購読接続を起こす。 同一イベントループ内からのみ呼ぶ (= asyncio.Event.set)。"""
        for ev in list(self._waiters):
            ev.set()


# 全 session の busy 変化を全接続へ fan-out する broadcaster。
# 個別 session の status_event とは別に、 全 session 横断の 1 接続 push を担う (= 非アクティブ
# タブの青丸/赤丸 + 停止ボタンを live 追従させる経路。 タブごとに SSE を張らずに済む)。
sessions_overview = OverviewBroadcaster()


# --- JSONL event broadcaster (= F-02 / F-06) ---------------------------------
# JSONL 1 行から jsonl_line_to_events で生成した event を全 SSE 接続へ fan-out する
# pub/sub。 monitor_all_sessions_loop が**単一経路で**event 生成 + mutator 適用 +
# publish を担う。 SSE consumer (= /jsonl/stream/{sid} / /jsonl/stream/all) は
# broadcaster の Queue を listen するだけで、 自前で mutator を呼ばない (= F-06 で
# dual-driver mutate を解消)。
#
# subscriber key:
#   - sid string  : その sid だけの event を受ける (= 旧 per-sid SSE 互換)
#   - "all"       : 全 sid の event を受ける (= F-15 一括接続)
#
# Queue は asyncio.Queue で容量無制限 (= 通常 burst で数十 event、 backend 内 producer
# のみ)。 切断時は SSE generator 側で unsubscribe する。
ALL_SUBSCRIBER_KEY = "all"


class JsonlEventBroadcaster:
    """JSONL event を sid / "all" subscriber に fan-out する pub/sub。

    publish(sid, event) で 1 event を流すと:
      - subscribers[sid] の全 Queue に event を put
      - subscribers["all"] の全 Queue にも (event + sid 同梱) を put

    publish 側で sid を event payload に重ねる責務は持たない (caller が event に
    sid を埋めるか、 "all" subscriber 側で sid を見たいなら別途 wrap が必要)。
    実装の単純さのため、 "all" 経路用に publish は sid を 2nd 引数として put する
    形 (= 内部 tuple) ではなく、 caller が event dict に "sid" field を埋めてから
    publish する規約とする。 caller (= monitor 経路) は jsonl_routes._process_new_lines
    が event dict に sid を埋めた上で publish する。
    """

    def __init__(self) -> None:
        self._subs: dict[str, set[asyncio.Queue]] = {}

    def subscribe(self, key: str) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue()
        self._subs.setdefault(key, set()).add(q)
        return q

    def unsubscribe(self, key: str, q: asyncio.Queue) -> None:
        s = self._subs.get(key)
        if s is None:
            return
        s.discard(q)
        if not s:
            self._subs.pop(key, None)

    def publish(self, sid: str, event: dict, pos: int | None = None) -> None:
        """1 event を sid + "all" subscriber へ fan-out。 同一 event 参照を全 Queue に
        put するので、 consumer は event を mutate しないこと (= read-only 扱い)。

        pos = この event を生成した JSONL 行を読み終えた byte 位置 (= SSE id 行で client
        offset を前進させる)。 file 由来でない ephemeral event (= prompt_state 等) は
        None のまま publish し、 SSE 側は id 行を省略する。 Queue には (event, pos) の
        tuple で積む (= payload に pos を混ぜない、 contract additionalProperties:false
        を汚さない)。"""
        item = (event, pos)
        for q in list(self._subs.get(sid, ())):
            try:
                q.put_nowait(item)
            except asyncio.QueueFull:
                # benign: subscriber is too slow; dropping events for that one consumer is
                # intentional (= broadcaster is fan-out best-effort, fast subscribers must
                # not be penalized). The consumer eventually reconnects + replays via file.
                pass
        for q in list(self._subs.get(ALL_SUBSCRIBER_KEY, ())):
            try:
                q.put_nowait(item)
            except asyncio.QueueFull:
                # benign: same as the per-sid branch above — drop for the slow consumer
                # only, let the rest receive the event.
                pass

    def subscriber_count(self, key: str) -> int:
        """test / debug 用 (= active subscriber 数)。"""
        return len(self._subs.get(key, ()))


jsonl_event_broadcaster = JsonlEventBroadcaster()

# 各 session を「最後に確認した時刻」 を全 client 共有で持つ。 ある端末でタブを開いた
# (= activeSid 化) 時に backend に POST → ここを更新 → sessions_overview.notify() で
# 全 client に broadcast → 他端末は自分の unreadDone を比較してマーク前の last_seen より
# 古い event なら赤丸を消す。 これで iPhone と Mac の未読同期が成立する。
session_last_seen_at: dict[str, float] = {}

# --- セッションごとの一時ファイル ---
session_tmp_files: dict[str, list[Path]] = {}

# --- ステータスキャッシュ ---
agent_status: dict[str, dict] = {
    sid: _make_agent_status(meta.agent_id) for sid, meta in sessions_meta.items()
}


def _build_session_state(sid: str) -> SessionState:
    """既存 dict 群 (= sessions_meta / stream_states / agent_status / session_tmp_files /
    session_last_seen_at) と field 参照を**共有**する SessionState を生成。
    SessionState 側で list/dict を mutate しても旧 dict 経由でも見え、 逆も成立する。"""
    tmp = session_tmp_files.setdefault(sid, [])
    return SessionState(
        meta=sessions_meta[sid],
        stream=stream_states[sid],
        status=agent_status[sid],
        tmp_files=tmp,
        last_seen_at=session_last_seen_at.get(sid),
    )


def _init_session_states() -> None:
    session_states.clear()
    for sid in sessions_meta:
        session_states[sid] = _build_session_state(sid)


_init_session_states()


# backend プロセスの起動時刻 (= /status payload に含めて frontend が再起動を検知)。
# LaunchAgent KeepAlive で自動再起動した場合に、 frontend 側で stale な streaming bubble を
# 停止扱いに固定するためのシグナル。
backend_start_time: float = time.time()


# --- セッション操作ヘルパ ---
def register_session(
    agent_id: str,
    title: str | None = None,
    parent_id: str | None = None,
    resume_session_id: str | None = None,
    account_id: str | None = None,
    sid: str | None = None,
    child: bool = False,
    tier_tab: str | None = None,
    tier: str | None = None,
    account_pinned: bool = False,
    fallback_from: str | None = None,
    list_folder: str | None = None,
    child_settings: dict[str, str] | None = None,
    child_account: str | None = None,
    parent_home: str | None = None,
    account_named: bool = False,
) -> SessionDef:
    """新規セッションを登録して全状態 dict を初期化する。 永続化まで行う。

    parent_id / resume_session_id はフォーク (= 会話分岐) で生まれたタブにのみ渡す
    (= 出自と、 初回 spawn で resume する claude session id)。 子のタブ (= child) は parent_id だけを持つ。
    tier_tab は階層のタブとして置くタブにだけ渡す (= 新しい会話をその階層で起動する)。
    tier は、 claude が起動する前から決まっている階層 (= 子のタブは親の階層で起動する)。
    account_pinned は子のタブが固定つきで立つ時の印。 fallback_from は、 本来の口座と違う口座で立てるタブの本来の口座。
    child_account は、 このタブが立てる子の口座 (= フォークは元のタブから写す)。 parent_home は子のタブ (とそのフォーク) の
    親の本来の口座。 account_named は、 子のタブの口座が `tabs new --account` で名指された物のままの時の印。
    list_folder は、 一覧でこのタブを並べる folder (= 確かめ済みの値。 `_common/list_folder.py`)。
    child_settings は、 親が子のタブに選んだ model と effort (= 子の最初の発話の `<child-start>` の塊から読んだ物)。
    account_id は config.json accounts の key (= 個人 / 会社 OAuth の選択)。 None は
    personal 相当 (= 通常 ~/.claude/) として扱う。
    sid が指定された場合は新規生成せずその値で登録する (= ADR-020 e2e seed が
    fixture 固定 sid を要求するため、 デフォルトは従来通り _new_session_id())。
    """
    if agent_id not in _agents():
        raise ValueError(f"Unknown agent_id: {agent_id}")
    if sid is None:
        sid = _new_session_id()
    if not title:
        existing_count = sum(1 for m in sessions_meta.values() if m.agent_id == agent_id)
        title = _default_title(agent_id, existing_count + 1)
    meta = SessionDef(
        id=sid, agent_id=agent_id, title=title, created_at=int(time.time()),
        parent_id=parent_id, resume_session_id=resume_session_id,
        account_id=account_id, child=child, tier_tab=tier_tab, tier=tier,
        account_pinned=account_pinned, fallback_from=fallback_from, list_folder=list_folder,
        child_settings=dict(child_settings or {}), child_account=child_account, parent_home=parent_home,
        account_named=account_named,
    )
    if child:
        # 子のタブは親が仕事を渡すために立てる物で、 進みは親への報告で届く。 通知は切って立てる (= 画面の ⚙ で入れ直せる)
        meta.notify_mode = NotifyMode.OFF.value
    sessions_meta[sid] = meta
    stream_states[sid] = StreamState(agent_id=agent_id)
    agent_status[sid] = _make_agent_status(agent_id)
    session_states[sid] = _build_session_state(sid)
    save_sessions_meta()
    # 全部の画面のタブの一覧に、 増えたタブを今すぐ知らせる (= 画面は snapshot の sid の集まりで一覧を合わせる)
    sessions_overview.notify()
    return meta


def unregister_session(session_id: str) -> bool:
    """セッションを完全削除。 PTY / tmux の停止は呼び出し側責任。"""
    if session_id not in sessions_meta:
        return False
    sessions_meta.pop(session_id, None)
    stream_states.pop(session_id, None)
    agent_status.pop(session_id, None)
    session_tmp_files.pop(session_id, None)
    session_last_seen_at.pop(session_id, None)
    session_states.pop(session_id, None)
    save_sessions_meta()
    sessions_overview.notify()
    return True


def _forks_of(parent_id: str) -> list[SessionDef]:
    """The forks of the tab `parent_id` (= the tabs that have it as `parent_id` and are not child tabs), oldest first."""
    return sorted((m for m in sessions_meta.values() if m.parent_id == parent_id and not m.child),
                  key=lambda m: m.created_at)


def _reparent_forks(forks: list[SessionDef], new_parent: str | None, mark_tier: str | None) -> int:
    """Put `forks` under `new_parent` (= None: at the top). When `mark_tier` is a tier, the oldest of them that works in
    that tier takes over the tier tab's mark (`SessionDef.tier_tab`). → how many were moved."""
    heir = next((f for f in forks if mark_tier is not None and f.tier_tab is None and f.working_tier() == mark_tier),
                None)
    for fork in forks:
        fork.parent_id = new_parent
        if fork is heir:
            fork.tier_tab = mark_tier
        logger.info("fork reparented session=%s parent=%s tier_tab=%s", fork.id, new_parent or "none",
                    mark_tier if fork is heir else "none")
    if forks:
        save_sessions_meta()
        sessions_overview.notify()
    return len(forks)


def release_forks_of(session_id: str) -> int:
    """Before the tab `session_id` is closed: put its forks under its own parent (= at the top when it has none), and
    hand its tier tab's mark to the oldest fork that works in the same tier, so a tier keeps one main tab. Child tabs
    keep their `parent_id` (= the child watch and the report read it). → how many forks were moved."""
    closing = sessions_meta.get(session_id)
    if closing is None:
        return 0
    return _reparent_forks(_forks_of(session_id), closing.parent_id, closing.tier_tab)


def reparent_forks_of_missing_parents() -> int:
    """Put each fork whose parent is no longer a tab at the top (= its grandparent is not known). → how many were moved."""
    gone = sorted({m.parent_id for m in sessions_meta.values()
                   if not m.child and m.parent_id and m.parent_id not in sessions_meta})
    return sum(_reparent_forks(_forks_of(parent_id), None, None) for parent_id in gone)


def rename_session(session_id: str, title: str) -> bool:
    if session_id not in sessions_meta or not title:
        return False
    sessions_meta[session_id].title = title
    save_sessions_meta()
    sessions_overview.notify()
    return True


def set_notify_mode(session_id: str, mode: str | NotifyMode) -> bool:
    """セッションの通知モード (both / banner / off) を設定して永続化する。
    NotifyMode Enum も string も受ける (= crosscut-F-20 で Enum 化、 wire 形式は string)。
    """
    if session_id not in sessions_meta:
        return False
    value = mode.value if isinstance(mode, NotifyMode) else mode
    if value not in NOTIFY_MODES:
        return False
    sessions_meta[session_id].notify_mode = value
    save_sessions_meta()
    return True


def set_account_pinned(session_id: str, pinned: bool) -> bool:
    """タブの口座の固定の印を付ける / 外して永続化する。 タブが無ければ False。"""
    meta = sessions_meta.get(session_id)
    if meta is None:
        return False
    meta.account_pinned = pinned
    save_sessions_meta()
    sessions_overview.notify()
    return True


def set_child_account(session_id: str, account_id: str | None) -> bool:
    """The account the child tabs this tab opens start on (a checked account), None to follow the table of accounts by
    tier again; kept with the tab. → False when there is no such tab."""
    meta = sessions_meta.get(session_id)
    if meta is None:
        return False
    meta.child_account = account_id
    save_sessions_meta()
    sessions_overview.notify()
    return True


def set_list_folder(session_id: str, list_folder: str | None) -> bool:
    """The folder of the list the tab goes in (a checked value, `_common/list_folder.py`), None to place it by its agent
    again; kept with the tab. → False when there is no such tab."""
    meta = sessions_meta.get(session_id)
    if meta is None:
        return False
    meta.list_folder = list_folder
    save_sessions_meta()
    sessions_overview.notify()
    return True


def set_list_in_other(session_id: str, in_other: bool) -> bool:
    """Put the tab in the list's folder "Other" (True) or above it (False), as the operator chose, and keep it with
    the tab. → False when there is no such tab."""
    meta = sessions_meta.get(session_id)
    if meta is None:
        return False
    meta.list_in_other = in_other
    save_sessions_meta()
    sessions_overview.notify()
    return True


def demote_fork_to_normal(session_id: str) -> str | None:
    """Make a forked tab an ordinary tab, for a restart that starts a fresh conversation.

    With `resume_session_id` left in place the respawn runs `claude --resume <same id>`, which claude refuses as a
    duplicate and exits at once. The fork's record stays: it holds the conversation the tab had since the fork, and
    the tab goes on showing it. Old records are removed by age and size like every other tab's (`cleanup_old_jsonl`).

    Returns the resume id that was cleared, or None for a tab that was not a fork.
    """
    meta = sessions_meta.get(session_id)
    if meta is None:
        return None
    fork_resume_id = getattr(meta, "resume_session_id", None)
    if not fork_resume_id:
        return None
    meta.resume_session_id = None
    save_sessions_meta()
    return fork_resume_id


# SDK レスポンス / HTTP header の解析と agent_status の更新は
# `usage.py` に分離した (2026-05-17)。 state.py は純粋に state の定義 / lifecycle に専念。
