"""PWA session_id から PTY spawn パラメータ (cwd / launch alias / autoresume) を解決する。

`pty_routes` から呼ばれる。 旧実装は pty_routes.py 内に同居していたが、 「session 設定の解決」
は endpoint 経路 / 送信確認とは独立した責務なので分離した。

主要 API:
    ensure_pty_session_for(session_id) — 必要なら spawn し PtySession を pty_sessions に登録
    resolve_launch_alias(session_id)   — 初回 zsh prompt に送る起動コマンド (alias or claude --resume)
    resolve_autoresume_fallback(sid)   — autoresume が即 exit した時 watchdog が打ち直す通常 alias
    uses_launcher(session_id)          — agent の launch_alias が launcher (= 最初の発話と再開を受け取る) か
    takes_asks(session_id)             — agent が program に聞かれる設定 (= `"ask": true`) か
    first_message_command(sid, path)   — launcher に最初の発話を渡して起動するコマンド

launcher (= agent cfg `launcher: true`) の agent は、 新しい会話を最初の発話が来るまで起動しない
(= launcher が発話を見て起動の仕方を決める。 例: どの階層で起動するか)。 再開 (= autoresume /
フォーク / アカウント移し) も `claude --resume` を直接打たず `<alias> --resume <id>` で launcher を通す。
"""
from __future__ import annotations

import asyncio
import logging
import shlex
import time
from collections.abc import Awaitable, Callable
from pathlib import Path

from backend._common import config as _config
from backend.terminal.runner import has_tmux_session, pty_sessions, spawn_pty_session
from backend.terminal.tab_tier import tab_tier
from backend.terminal.tier import DEFAULT_TIER
from backend._common.state import sessions_meta

logger = logging.getLogger(__name__)

# Mac / backend 再起動跨ぎで前回 claude session を自動 resume する時の鮮度上限。
# これより古い jsonl は「もう死んだ会話」 扱いで resume せず通常起動に倒す (= 衛生面)。
AUTORESUME_MAX_AGE_DAYS = 30


def agent_setting(session_id: str, key: str) -> object:
    """One section of the tab's agent (`agents.<agent>.<key>`), as the tab's tier replaces it.

    When `agents.<agent>.tiers.<tier>` has `key` (one of `TIER_SETTING_KEYS`), its value replaces the agent's whole
    section, nothing merged; any other value than an object reads as no section. The tier is the one the tab works in
    (`tab_tier`), `normal` when none is known. None when the tab or its agent is unknown.
    """
    cfg = resolve_agent_cfg(session_id) or {}
    tiers = cfg.get("tiers")
    if key in _config.TIER_SETTING_KEYS and isinstance(tiers, dict):
        section = tiers.get(tab_tier(session_id) or DEFAULT_TIER)
        if isinstance(section, dict) and key in section:
            return section[key]
    return cfg.get(key)


def resolve_agent_cfg(session_id: str) -> dict | None:
    """session_id から AGENTS の cfg dict を解決する (= cwd と launch_alias の共通解決)。"""
    cfg = _config.AGENTS.get(session_id)
    if cfg:
        return cfg
    meta = sessions_meta.get(session_id)
    if meta is not None:
        return _config.AGENTS.get(meta.agent_id)
    return None



def last_resumable_claude_sid(session_id: str) -> str | None:
    """PWA タブの最終 claude session_id を bindings から引いて autoresume 可否を判定する。

    Mac 再起動跨ぎで tmux server が消えると、 backend は spawn 時に新規 tmux + 新規 claude
    を立ち上げる。 そのまま放置だと前回の会話が失われるので、 bindings に confirmed として
    残ってる最後の claude_sid を返して呼び出し側で `claude --resume <id>` させる。

    None を返す条件:
      - bindings に該当タブの entry が無い / confirmed=false
      - jsonl ファイルが消えている (= claude 側 cleanup / 手動削除)
      - jsonl の最終更新が AUTORESUME_MAX_AGE_DAYS より古い (= 死んだ会話)
    """
    try:
        import backend.jsonl.jsonl_watcher as jsonl_watcher  # noqa: PLC0415
        info = jsonl_watcher.list_bindings().get(session_id)
    except Exception:
        logger.exception("autoresume lookup failed session=%s", session_id)
        return None
    if not info or not info.get("confirmed"):
        return None
    jsonl_path = info.get("jsonl_path")
    if not jsonl_path:
        return None
    p = Path(jsonl_path)
    if not p.is_file():
        return None
    if time.time() - p.stat().st_mtime > AUTORESUME_MAX_AGE_DAYS * 86400:
        return None
    return p.stem


def uses_launcher(session_id: str) -> bool:
    """agent の launch_alias が launcher か (= 最初の発話を `--first-message-file` で、 再開を
    `--resume <id>` で受け取る起動 wrapper)。"""
    cfg = resolve_agent_cfg(session_id) or {}
    return bool(cfg.get("launcher")) and bool(cfg.get("launch_alias"))


def takes_asks(session_id: str) -> bool:
    """Whether the tab's agent is set up for a program to ask (= `"ask": true`): `tabs ask` types into it, and the
    client's own messages to tabs are not typed into it, since the program asks again itself."""
    return (resolve_agent_cfg(session_id) or {}).get("ask") is True


def first_message_command(session_id: str, message_file: Path) -> str | None:
    """launcher に最初の発話 (= file) を渡して起動するコマンド。 launcher でなければ None。"""
    if not uses_launcher(session_id):
        return None
    alias = (resolve_agent_cfg(session_id) or {})["launch_alias"]
    return f"{alias} --first-message-file {shlex.quote(str(message_file))}"


def _resume_command(session_id: str, claude_sid: str) -> str | None:
    """会話 `claude_sid` を開き直すコマンド。 launcher は自分で置き場を探して開く。"""
    if uses_launcher(session_id):
        return f"{(resolve_agent_cfg(session_id) or {})['launch_alias']} --resume {shlex.quote(claude_sid)}"
    if not _config.CLAUDE_PATH:
        logger.error("resume spawn needs claude_path but it is empty session=%s", session_id)
        return None
    return f"{shlex.quote(_config.CLAUDE_PATH)} --resume {shlex.quote(claude_sid)}"


def resume_command_for(session_id: str) -> str | None:
    """The command that reopens the tab's last conversation (= a fork's starting point, or the conversation the tab
    last ran), None when there is none to reopen."""
    meta = sessions_meta.get(session_id)
    claude_sid = ((meta.sleeping_claude_sid() or meta.resume_session_id) if meta is not None else None) \
        or last_resumable_claude_sid(session_id)
    return _resume_command(session_id, claude_sid) if claude_sid else None


def resolve_launch_alias(session_id: str, *, prefer_fresh: bool = False) -> str | None:
    """初回 spawn で zsh prompt に送る起動コマンドを解決する。

    通常タブは agent cfg の `launch_alias` (= ユーザの claude 起動 wrapper)。 フォークタブ
    (= SessionDef.resume_session_id を持つ) は wrapper でなく `claude --resume <id>` を直接
    送り、 分岐元から書き出した jsonl をその時点の会話として開く。 cwd は agent 継承 (=
    親と同じ project dir) なので resume が新 jsonl を確実に見つける。

    Mac / backend 再起動跨ぎで bindings に前回の claude_sid が残っていれば `claude --resume
    <id>` を返して autoresume を試みる。 即 exit で失敗した場合の fallback は spawn_pty_session
    側の watchdog (= claude プロセスが時間内に検出されなければ通常 alias を打ち直す) で吸収する。
    zsh の `|| alias` で繋ぐと `claude --resume` が rc=0 で即 exit するパターン (= フォーク
    resume と同型の罠) で右辺が走らず zsh プロンプトに残るので使わない。

    launcher の agent は、 再開を `<alias> --resume <id>` で launcher に渡し、 新しい会話では
    何も打たない (= None。 最初の発話が来た時に `first_message_command` で起動する)。

    `prefer_fresh=True` で autoresume 経路を skip して通常 alias に直行する。 restart
    (= 文脈リセット + プロセスリセット) 経路から呼ぶ用途で、 直前 claude プロセスが完全
    shutdown する前に `claude --resume <直前 sid>` を投入すると重複起動検知で rc=0 即 exit
    する race を回避する (= log 観測で spawn → 2ms exited rc=0 → watchdog の 2s 待ちに
    間に合わず alias 打ち直し届かず chat 起動失敗、 2026-06-29 確認)。 fork resume
    (= 意図的分岐) は prefer_fresh 関係なく resume_session_id 経路が優先される。
    """
    meta = sessions_meta.get(session_id)
    # A tab put to sleep reopens the conversation it slept in (`backend/sleep/`), before anything else: a fork's
    # starting point is older, and the last record the bindings name may be gone.
    asleep_id = meta.sleeping_claude_sid() if meta is not None and not prefer_fresh else None
    if asleep_id:
        return _resume_command(session_id, asleep_id)
    resume_id = getattr(meta, "resume_session_id", None) if meta is not None else None
    if resume_id:
        return _resume_command(session_id, resume_id)
    cfg = resolve_agent_cfg(session_id) or {}
    alias = cfg.get("launch_alias")
    launcher = uses_launcher(session_id)
    if not prefer_fresh:
        autoresume_id = last_resumable_claude_sid(session_id)
        if autoresume_id and alias and (_config.CLAUDE_PATH or launcher):
            return _resume_command(session_id, autoresume_id)
    return None if launcher else alias


def resolve_autoresume_fallback(session_id: str, *, prefer_fresh: bool = False) -> str | None:
    """autoresume が即 exit した時に投入する通常 alias を返す (= 失敗時 fallback)。

    `resolve_launch_alias` が autoresume 用の `claude --resume <id>` を返したケースに限り、
    その失敗時にこの alias を打ち直して通常起動に倒す。 autoresume 経路でない (= 元から alias)
    やフォーク resume (= 意図的分岐) では fallback 不要なので None。 prefer_fresh=True は
    そもそも autoresume を踏まないので fallback も不要。
    """
    if prefer_fresh:
        return None
    # launcher の失敗は打ち直さない: pane は zsh に残り、 次の送信が最初の発話として起動する。
    if uses_launcher(session_id):
        return None
    meta = sessions_meta.get(session_id)
    if meta is not None and (getattr(meta, "resume_session_id", None) or meta.sleeping_claude_sid()):
        return None     # a fork, or a sleeping tab: a new conversation would not be the one that must come back
    if last_resumable_claude_sid(session_id) is None:
        return None
    cfg = resolve_agent_cfg(session_id) or {}
    return cfg.get("launch_alias")


# What runs before a tab that is to be reopened is (= registered at startup by the feature that may want the tab to wake
# on another account): a sleeping tab, and a tab with no claude that has a conversation to reopen. The terminal layer
# only offers the place: it never imports that feature. It answers False when the tab was to be moved and was not.
_wake_hook: Callable[[str], Awaitable[bool]] | None = None


def register_wake_hook(hook: Callable[[str], Awaitable[bool]] | None) -> None:
    """Set the coroutine function called, with the tab's id, before a tab that is to be reopened is (None clears it). It
    answers whether the tab is on the account it is to be reopened on."""
    global _wake_hook
    _wake_hook = hook


async def move_before_reopening(session_id: str, *, with_shell: bool = False) -> bool:
    """Put the tab on the account it is to be reopened on, before it is: the registered hook moves a sleeping tab, and a
    tab with no claude that has a conversation to reopen. It moves the tab itself, which then opens again, so the
    caller holds no lock of the openers (`spawn_lock`, `pane_order.deciding_launch`) while it asks.

    `with_shell` says the caller may open a tab whose terminal holds a shell (a message, the first message); without
    it only a tab with no terminal is asked about (the terminal's own start, which every screen that follows a tab
    makes, would otherwise start claude in every shell). A hook that fails leaves the tab where it is.
    → False when the tab was to be moved and was not; True when it is where it is to be opened, or no hook is set."""
    meta = sessions_meta.get(session_id)
    if _wake_hook is None or meta is None:
        return True
    if meta.sleeping_claude_sid() is None:
        existing = pty_sessions.get(session_id)
        if existing is not None and not existing.exit_event.is_set():
            return True
        if resume_command_for(session_id) is None:
            return True
        if not with_shell and await asyncio.to_thread(has_tmux_session, session_id):
            return True
    try:
        return await _wake_hook(session_id)
    except Exception:
        logger.exception("wake hook failed session=%s; the tab is opened where it is", session_id)
        return True


# What runs, holding the spawn lock, before a tab's terminal is created (= registered at startup by the feature that
# decides the account the terminal's environment is made for). The terminal layer only offers the place.
_spawn_hook: Callable[[str], Awaitable[None]] | None = None


def register_spawn_hook(hook: Callable[[str], Awaitable[None]] | None) -> None:
    """Set the coroutine function called, with the tab's id and under its spawn lock, before its terminal is created
    (None clears it)."""
    global _spawn_hook
    _spawn_hook = hook


# ensure_pty_session_for の per-sid 直列化 lock。 「pty_sessions 未登録確認 → spawn 完了」
# の間に await (= spawn_pty_session 内の subprocess 起動) があり、 同一 sid の並行呼び出し
# (= per-sid SSE 開通と /jsonl/stream/all の再接続 sweep が time-close に発火する等) が
# その窓を通ると tmux control client が二重 spawn され、 先勝ち側の PtySession が
# pty_sessions から追跡されなくなる (= shutdown でも terminate されないプロセスリーク)。
# lock dict は sid ごとに生えたまま残すが、 1 sid = asyncio.Lock 1 個なので実害なし。
_spawn_locks: dict[str, asyncio.Lock] = {}


def resolve_extra_env(session_id: str, cfg: dict) -> dict | None:
    """agent cfg.env (= 共有 env) と account.env (= タブ毎) をマージして返す (account 優先)。

    spawn 経路 (ensure_pty_session_for) と PTY 再接続 fallback (terminal/routes.py) の
    2 箇所が同文のマージを別実装していた drift 温床の集約 (= 2026-07-27 退役 audit)。
    """
    from backend._common.config import ACCOUNTS  # noqa: PLC0415
    from backend._common.state import sessions_meta  # noqa: PLC0415
    meta = sessions_meta.get(session_id)
    acct_env = (ACCOUNTS.get(meta.account_id) or {}).get("env") if meta and meta.account_id else None
    agent_env = cfg.get("env") if isinstance(cfg.get("env"), dict) else {}
    return {**agent_env, **(acct_env or {})} if (agent_env or acct_env) else None


def spawn_lock(session_id: str) -> asyncio.Lock:
    """The lock held from the look at a tab's terminal to the client started for it."""
    return _spawn_locks.setdefault(session_id, asyncio.Lock())


async def ensure_pty_session_for(session_id: str, *, prefer_fresh: bool = False) -> None:
    """指定 session の tmux + claude を起動 (既にあれば何もしない)。

    `/ws/pty/{sid}` (= ターミナル画面) 経由だけでなく、 `/jsonl/stream/{sid}` /
    `/jsonl/stream/all` (= チャット画面) や POST /sessions (= 新規タブ作成) からも呼ぶ
    ことで、 ターミナル画面を一度も開いていないタブでも claude が立ち上がって JSONL が
    作られるようにする。 同一 sid の並行呼び出しは per-sid lock で直列化する (= 後続は
    先行の spawn 完了を待ってから existing 確認に入るので二重 spawn しない)。

    `prefer_fresh=True` は restart 経路用 (= autoresume race 回避)、 詳細は
    `resolve_launch_alias` の docstring 参照。
    """
    meta = sessions_meta.get(session_id)
    if meta is None:
        # Not a tab of the client's (an API tab has no terminal, and an unknown id has nothing to start): no cwd to
        # start in, and it must never fall back to the backend's own folder.
        return
    # before the lock: the hook may move the tab, which starts it again through this function
    await move_before_reopening(session_id)
    async with spawn_lock(session_id):
        if session_id not in sessions_meta:
            return  # closed while the lock was waited for
        existing = pty_sessions.get(session_id)
        if existing is not None and not existing.exit_event.is_set():
            return
        if await asyncio.to_thread(has_tmux_session, session_id):
            # tmux session は生きてるが backend 側に PtySession 記録が無い (= backend 再起動跨ぎ)。
            # チャット画面側からは attach の必要なし。 JSONL は claude プロセスが書き続けてるので
            # 解決経路 (= jsonl_path_for_session) が拾える。 spawn 重複も避ける
            return
        if session_id not in sessions_meta:
            return  # closed while tmux was asked
        if _spawn_hook is not None:
            # the terminal fixes its environment (= the account's) when it is created, so the account is settled first
            try:
                await _spawn_hook(session_id)
            except Exception:
                logger.exception("spawn hook failed session=%s; the terminal is created for the account it has", session_id)
        cfg = resolve_agent_cfg(session_id) or {}
        cwd = cfg.get("cwd")
        launch_alias = resolve_launch_alias(session_id, prefer_fresh=prefer_fresh)
        fallback_alias = resolve_autoresume_fallback(session_id, prefer_fresh=prefer_fresh)
        try:
            extra_env = resolve_extra_env(session_id, cfg)
            session = await spawn_pty_session(
                session_id, cwd=cwd, launch_alias=launch_alias,
                fallback_alias=fallback_alias,
                extra_env=extra_env,
            )
        except Exception:
            logger.exception("ensure_pty_session_for: spawn failed session=%s", session_id)
            return
        pty_sessions[session_id] = session
