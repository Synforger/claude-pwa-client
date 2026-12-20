"""PTY-attached claude CLI runner.

`claude` を実 pseudo-terminal + tmux で起動し、 ターミナルで `claude` を打つ時とまったく
同じ起動経路 (= TUI 形式) で動かす。 backend は SDK や `--print` 等の非対話モードを経由
しない。

経路上の不変条件 (= TUI 形式を保つために守る):
    - claude-agent-sdk を import / 経由しない
    - ANTHROPIC_BASE_URL を子 env に渡さない (= 親 env にも設定されてないことを起動時確認)
    - --print / --output-format / --input-format / --permission-mode 等の非対話フラグを渡さない
    - slave fd を子の stdin/stdout/stderr に dup して、 子で isatty() True
    - bypassPermissions 系の flag を渡さない (= default interactive)

非同期設計:
    - pty.openpty() で master/slave fd ペア生成
    - asyncio.create_subprocess_exec で claude を spawn、 slave を子 fd に
    - loop.add_reader で master fd を非ブロッキング read、 chunk を Queue に積む
    - WebSocket route 側が Queue を await して client に流し、 client 入力は write_pty で master に書く
    - resize は TIOCSWINSZ ioctl で master fd に通知

tmux 永続化 + control mode:
    USE_TMUX_WRAP=True (= 既定) のとき、 zsh を直接でなく
    `tmux -CC new-session -A -s <session_id> zsh` 経由で起動する。
    - 1 度目の attach: tmux セッション + zsh を新規作成して control mode で attach
    - 2 度目以降の attach: 既存セッションに control mode で attach (= 中の claude は生きたまま)
    - WebSocket が切れたら attach (= control client) を terminate、 ただし tmux サーバ内の
      セッション + claude は生存し続けるので backend 再起動でも保たれる

    `-CC` = control mode。 tmux は生画面でなく構造化通知 (%output %<pane> <octal> 等) を
    送る。 出力は ControlModeLineBuffer で行に組み立てて %output の生データだけを queue に
    積み、 入力は send-keys -H、 resize は refresh-client -C で control client に書く。
    これでクライアント (= xterm) が自分の桁数を tmux に伝えてその幅で描画させられるため、
    生 passthrough で起きていた桁数不一致による折り返し崩壊が原理的に解消する。
"""
from __future__ import annotations

import asyncio
import errno
import fcntl
import hashlib
import logging
import os
import pty
import re
import struct
import subprocess
import termios
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from backend._common import config as _config
from backend._common import state
from backend._common.paths import FAVORITES_PATH, PLATFORM_ROOT
from backend.terminal import input_ready
from backend.terminal.tab_memo import log_not_made, memo_path
from backend.terminal.tab_environment import read_environment, tab_environment
from backend.terminal.pane_order import in_typing_order
from backend.terminal.control_mode import (
    ControlModeLineBuffer,
    build_refresh_client_line,
    build_send_keys_lines,
)

logger = logging.getLogger(__name__)

# 同時稼働 PTY セッション (= session_id -> PtySession)。
# module-level に置くことで state.py への import 循環を避けつつ shutdown から到達可能。
pty_sessions: dict[str, "PtySession"] = {}

# tmux で wrap して永続化する。 開発 / test では monkeypatch で False に倒せる。
USE_TMUX_WRAP: bool = True
TMUX_BIN: str = "tmux"

# tmux socket 名 (= `tmux -L <name>`)。 未設定 = default socket (= 本番)。
# e2e の test-mode backend は CPC_TMUX_SOCKET で専用 socket に隔離する: tmux の
# 名前空間はユーザーグローバルなので、 隔離しないと test backend の maintenance が
# 本番の pwa-* session を「自分の管理外の残骸」 と誤認して kill する (= 2026-07-15
# resume storm 事故の根本原因。 port / data dir の隔離だけでは不十分)。
# With an agent platform root, the default socket is one per root, so a second backend started on another
# root (a test build, a worktree) never sees this root's sessions, even when CPC_TMUX_SOCKET is forgotten.
def platform_socket_name(root: str | None) -> str | None:
    """The tmux socket name of an agent platform root (None without a root)."""
    if not root or not root.strip():
        return None
    return "agent-platform-" + hashlib.sha1(os.path.realpath(root.strip()).encode()).hexdigest()[:8]


TMUX_SOCKET_NAME: str | None = (os.environ.get("CPC_TMUX_SOCKET")
                                or platform_socket_name(os.environ.get("AGENT_PLATFORM_ROOT")))


def tmux_base_argv() -> list[str]:
    """tmux 実行 argv の共通 prefix (= socket 指定を 1 点に集約)。

    backend 内の tmux subprocess は全部この prefix を使うこと (= 直書き `["tmux", ...]`
    を作ると socket 隔離から漏れて別 socket の session を触る事故に戻る)。"""
    if TMUX_SOCKET_NAME:
        return [TMUX_BIN, "-L", TMUX_SOCKET_NAME]
    return [TMUX_BIN]

# PTY で初期起動するコマンド。 default は対話 login shell (= zsh -il) でユーザの
# .zshrc / 関数 / alias を載せた状態にする。 これにより claude 直起動でなく
# 「ターミナルが開いた状態」 で接続でき、 ユーザは自分の関数 (= claude 起動 wrapper
# 等) を打って claude を立ち上げられる。
# CLAUDE_PATH (= config.json) は path 検証のためだけに残し、 ここでは使わない。
PTY_INITIAL_ARGV: list[str] = ["zsh", "-il"]

# tmux session 名に使える文字に session_id を sanitize する。 tmux は
# `.`, `:`, ` `, `\` などを名前に許さない。 安全のため英数 + - + _ だけ通す。
_TMUX_NAME_SAFE = re.compile(r"[^A-Za-z0-9_-]")


# backend がタブごとに決めて渡す環境変数 (= agent cfg の `env` では上書きさせない)
_SESSION_ENV_RESERVED = frozenset({"PWA_SID", "PWA_FAVORITES", "PWA_NOTE", "AGENT_PLATFORM_ROOT", "AGENT_CHILD",
                                   "PWA_PARENT_SID"})


def tmux_session_env_args(session_id: str, extra_env: dict | None) -> list[str]:
    """tmux session env に注入する `-e KEY=VALUE` の並び。

    - `PWA_SID`       = このタブの識別子
    - `PWA_FAVORITES` = お気に入りの file (= エージェントは 1 行足すだけで登録できる。 routes/favorites.py)
    - `PWA_NOTE`      = このタブのメモの file (= エージェントが書くと 📋 に出る。 routes/notes.py)
      The tier is chosen by the script that starts claude, so until one is known this is the agent
      folder's `pages/<tab id>/memo.md`. A tab whose tier is known but has no folder is given none (= no memo is
      made anywhere else).
    - `AGENT_PLATFORM_ROOT` = 器の根 (= backend が渡された時だけ。 タブの中の claude と hook が根を知る。
      tmux の session は backend の環境をそのまま受け継ぐとは限らない)
    - `AGENT_CHILD=1` = 子のタブの時だけ (= `tabs report` はこれで子と知る。 子かどうかはタブの記録が決め、
      どの agent で立ったか・起動の命令が何かに依らない)
    - `PWA_PARENT_SID` = 子のタブの時だけ、 親のタブの id (= 子が立てた process は親が切れた後もこれを持つので、
      負荷の一覧と見張りがその束の親を引ける。 `backend/machine_load/`)
    - agent cfg の `env`
    """
    args = [
        "-e", f"PWA_SID={session_id}",
        "-e", f"PWA_FAVORITES={FAVORITES_PATH}",
    ]
    note = memo_path(session_id)
    if note is None:
        log_not_made(session_id, "memo")
    else:
        args.extend(["-e", f"PWA_NOTE={note}"])
    if PLATFORM_ROOT is not None:
        args.extend(["-e", f"AGENT_PLATFORM_ROOT={PLATFORM_ROOT}"])
    meta = state.sessions_meta.get(session_id)
    if meta is not None and meta.child:
        args.extend(["-e", "AGENT_CHILD=1"])
        if meta.parent_id:
            args.extend(["-e", f"PWA_PARENT_SID={meta.parent_id}"])
    for k, v in (extra_env or {}).items():
        if v is None or k in _SESSION_ENV_RESERVED:
            continue
        args.extend(["-e", f"{k}={v}"])
    return args


def _tmux_session_name(session_id: str) -> str:
    """tmux 安全な名前に正規化。 pwa-<original> の prefix で衝突避け。"""
    safe = _TMUX_NAME_SAFE.sub("_", session_id)
    return f"pwa-{safe}"


# tmux サブコマンド 1 発の実行上限。 応答しない tmux server を無限に待たない。
TMUX_CMD_TIMEOUT_SEC: float = 2.0


def _run_tmux(*args: str, timeout: float = TMUX_CMD_TIMEOUT_SEC, text: bool = False):
    """tmux サブコマンドの共通実行ラッパ。 [TMUX_BIN] prefix 付与 + capture_output 固定 +
    timeout、 TimeoutExpired / OSError は None を返す (= 呼び側で失敗扱い)。 成功時は
    CompletedProcess。 tmux 操作の subprocess.run はこれ経由に統一する。"""
    try:
        return subprocess.run(
            [*tmux_base_argv(), *args], capture_output=True, timeout=timeout, text=text,
        )
    except (subprocess.TimeoutExpired, OSError):
        return None


# tmux server 強靭化 (= 2026-07-13、 resume storm 事故対応)。
#
# tmux は「最後の session が死ぬと server ごと終了する」 (= exit-empty on が default)。
# maintenance の残骸掃除等で session を順次 kill すると、 それが最後の 1 個だった瞬間に
# server が巻き添えで落ち、 生きていた全 claude セッションが consolidated に消える →
# 次に各タブを開いた時に `claude --resume` の一斉再走 = 会話全文の再読込で token が
# 大量消費される事故が起きた。 対策 2 枚:
#   1. `exit-empty off` — session 0 個でも server を生かす (server option、 server が
#      生まれ直すたびに再適用が必要なので spawn 経路で毎回叩く。 冪等 + 数 ms)
#   2. 番兵 session `claudepwa-sentinel` — cleanup は `pwa-` prefix しか見ないので
#      構造的に掃除対象外。 /bin/sh の sleep loop で RSS ほぼゼロ
SENTINEL_SESSION = "claudepwa-sentinel"


def ensure_tmux_resilience() -> None:
    """tmux server を「session 全滅で死なない」 状態に固定する (= 冪等)。

    server が存在しなければこの呼び出し自体が server を起こすので、 backend 起動時 +
    各 spawn 前に呼べば「server がいつ生まれ直しても保護が入っている」 を保証できる。
    """
    r = _run_tmux("set", "-s", "exit-empty", "off", text=True)
    if r is None or r.returncode != 0:
        logger.warning(
            "tmux resilience: could not set exit-empty off (rc=%s) — server may die with its last session",
            None if r is None else r.returncode,
        )
    has = _run_tmux("has-session", "-t", SENTINEL_SESSION)
    if has is not None and has.returncode == 0:
        return
    logger.warning(
        "tmux resilience: sentinel session absent (fresh or restarted tmux server) — recreating %s",
        SENTINEL_SESSION,
    )
    created = _run_tmux(
        "new-session", "-d", "-s", SENTINEL_SESSION, "-x", "8", "-y", "2",
        "/bin/sh", "-c", "while :; do sleep 3600; done",
    )
    if created is None or created.returncode != 0:
        logger.warning(
            "tmux resilience: sentinel creation failed (rc=%s)",
            None if created is None else created.returncode,
        )


def clean_server_environment() -> None:
    """Take the backend's Python environment out of the tmux server's global environment (= idempotent).

    A new session starts from the server's global environment, which is the environment of whatever first
    started the server (= any tmux call of this backend), so cleaning only the spawned process is not enough.
    """
    shown = _run_tmux("show-environment", "-g", text=True)
    if shown is None or shown.returncode != 0:
        logger.warning("tmux environment: could not read the server's global environment (rc=%s)",
                       None if shown is None else shown.returncode)
        return
    server = read_environment(shown.stdout)
    wanted = tab_environment(server)
    for name in sorted(server.keys() - wanted.keys()):
        _run_tmux("set-environment", "-g", "-u", name)
    for name, value in wanted.items():
        if server.get(name) != value:
            _run_tmux("set-environment", "-g", name, value)


@dataclass
class PtySession:
    """1 セッション = 1 claude プロセス + master fd + 出力 queue。

    `control_mode` が True のとき、 master fd は tmux -CC (= control mode) client に
    繋がっており、 生バイトでなく構造化通知が流れる。 出力は `_cmbuf` で行に組み立てて
    %output の生データだけを output_queue に積み、 入力/resize は send-keys -H /
    refresh-client -C コマンドとして master fd に書く。
    """
    session_id: str
    process: asyncio.subprocess.Process
    master_fd: int
    output_queue: asyncio.Queue[bytes]
    exit_event: asyncio.Event
    control_mode: bool = False
    _reader_attached: bool = False
    _cmbuf: ControlModeLineBuffer = field(default_factory=ControlModeLineBuffer)
    # backend-F-49: zsh prompt が画面に出た瞬間に set する signal。 `_send_launch_alias`
    # が固定 1s sleep でなくこれを await することで、 遅い端末でも prompt 出現を待って
    # 確実に alias を投入、 速い端末では即時投入できる。 prompt 検出は `_enqueue_output`
    # で bracketed-paste enable sequence (= `\x1b[?2004h`、 zsh の標準 prompt 末尾) を
    # 見たら set。 backend-F-49 ヒューリスティック (= 100% 確実ではないので timeout fallback あり)。
    prompt_ready: asyncio.Event = field(default_factory=asyncio.Event)


def _set_winsize(fd: int, rows: int, cols: int) -> None:
    """master fd 経由で子の TTY 行/列を設定 (= TIOCSWINSZ)。"""
    winsize = struct.pack("HHHH", rows, cols, 0, 0)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, winsize)


def _make_nonblocking(fd: int) -> None:
    flags = fcntl.fcntl(fd, fcntl.F_GETFL)
    fcntl.fcntl(fd, fcntl.F_SETFL, flags | os.O_NONBLOCK)


async def spawn_pty_session(
    session_id: str,
    cwd: str | None = None,
    initial_rows: int = 40,
    initial_cols: int = 120,
    launch_alias: str | None = None,
    fallback_alias: str | None = None,
    extra_env: dict[str, str] | None = None,
) -> PtySession:
    """claude を PTY 経由で起動して PtySession を返す。

    起動時 sanity check: ANTHROPIC_BASE_URL が親 env に残ってたら起動を拒否。
    残ってると子 claude が proxy 経由に切り替わり TUI 形式が崩れる。

    `launch_alias` 指定時、 tmux session を**新規**作成する場合に限り、 zsh prompt が
    出るのを少し待ってから `tmux send-keys` でその alias + Enter を流す。 これでタブ
    生成直後に claude TUI まで自動で立ち上がる。 既存 tmux session への reattach 時
    (= backend 再起動跨ぎ / タブ切替後) は claude が既に走ってるので alias は送らない。
    """
    if os.environ.get("ANTHROPIC_BASE_URL"):
        raise RuntimeError(
            "ANTHROPIC_BASE_URL is set in backend env; "
            "PTY runner must not route claude through any proxy. "
            "Unset and restart backend."
        )
    if not _config.CLAUDE_PATH:
        # PTY 自体は zsh で動かせるが、 ユーザの wrapper 関数が最終的に呼ぶ claude path
        # はここで検証。 未設定なら設定漏れとして失敗させる。
        raise RuntimeError("CLAUDE_PATH is empty; set `claude_path` in backend/config.json")

    # 新規作成かは spawn の前に見る。 tmux を待つのは thread で、 fd を開く前に済ませる (= 取り消されても漏れない)
    is_new_tmux_session = await asyncio.to_thread(_prepare_tmux, session_id) if USE_TMUX_WRAP else False

    master_fd, slave_fd = pty.openpty()
    _set_winsize(master_fd, initial_rows, initial_cols)

    # 子 env: 親を継承し、 backend 自身の Python の環境と、 proxy 経由に切り替わる変数は剥がす
    child_env = tab_environment(os.environ)
    for var in ("ANTHROPIC_BASE_URL", "ANTHROPIC_API_URL"):
        child_env.pop(var, None)
    # TTY 想定の TERM を確保 (= 親 server が daemon 起動だと TERM 無いことがある)
    child_env.setdefault("TERM", "xterm-256color")
    # feedback survey (= "How is Claude doing this session?" の 1: Bad / 2: Fine ...)
    # を無効化する。 PWA 利用者は選択肢 dialog に不慣れで迷いやすい上、 prompt
    # detector が「入力待ち」 として通知してしまう。 起動時に env で切っておけば dialog
    # 自体が出ない (= 親 env に既に設定があればそれを尊重、 setdefault)。
    child_env.setdefault("CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY", "1")

    # 実行コマンド組み立て: tmux wrap 時は `tmux -CC new-session -A -s <name> zsh`、
    # 直接時は `zsh` 単独。 tmux の -A は「既存なら attach、 無ければ作って attach」。
    # 新規作成判定は spawn 前にやらないと「-A」 が走ったあとは区別不能。
    #
    # `-CC` = control mode。 tmux が生画面 (= ANSI redraw passthrough) でなく構造化通知
    # (%output %<pane> <octal> 等) を送る。 これにより client (= xterm) が自分の桁数を
    # refresh-client -C で tmux に伝え、 tmux がそのサイズで描画するため、 生 passthrough で
    # 起きていた「桁数不一致による折り返し崩壊」 が原理的に起きない (= 移植の主目的)。
    if USE_TMUX_WRAP:
        tmux_name = _tmux_session_name(session_id)
        # `-e PWA_SID=<sid>` で tmux session env に PWA タブ識別子を注入する。 これは
        # session 配下の全 pane に継承され、 zsh → claude → SessionStart hook の curl まで
        # 環境変数として伝わる。 backend の hooks_router が X-PWA-SID header としてこれを
        # 受けて、 claude_sid / transcript_path を確定 bind するための tag になる。
        # `-e` は tmux 3.2+ で対応、 reattach 時は無視される (= 既存 env を優先)。
        # `-x/-y` は新規 session の初期サイズ (= 既存 attach 時は無視され、 接続後に
        # frontend の resize → refresh-client -C で client サイズに補正される)。
        # agent cfg の `env` (= 例 CLAUDE_CONFIG_DIR で別 Claude OAuth プロファイル指定) も
        # tmux session env として注入する。 -e は既存 session への reattach 時は無視される
        # ので、 同タブで env を後から切り替えるなら kill_tmux_session で session 自体を
        # 落とす必要がある (= 切替後の起動分から有効)。
        env_args = tmux_session_env_args(session_id, extra_env)
        argv = [
            *tmux_base_argv(), "-CC", "new-session", "-A", "-s", tmux_name,
            *env_args,
            "-x", str(initial_cols), "-y", str(initial_rows),
            *PTY_INITIAL_ARGV,
        ]
    else:
        argv = list(PTY_INITIAL_ARGV)

    try:
        proc = await asyncio.create_subprocess_exec(
            *argv,
            # 非対話モード (= --print 等) になる引数は一切渡さない
            stdin=slave_fd,
            stdout=slave_fd,
            stderr=slave_fd,
            cwd=cwd,
            env=child_env,
            # 親 backend の controlling tty を継承させない: 新 session leader にする
            start_new_session=True,
            close_fds=True,
        )
    finally:
        # 子に dup されたので親側 slave_fd は不要、 leak すると tty 解放されない
        os.close(slave_fd)

    session = PtySession(
        session_id=session_id,
        process=proc,
        master_fd=master_fd,
        output_queue=asyncio.Queue(maxsize=1024),
        exit_event=asyncio.Event(),
        control_mode=USE_TMUX_WRAP,
    )
    _attach_reader(session)
    asyncio.create_task(_wait_for_exit(session))
    logger.info("spawned PTY session=%s pid=%s cwd=%s", session_id, proc.pid, cwd)
    # 新規 tmux session かつ launch_alias 指定時のみ、 zsh prompt 出現を待ってから alias 送出。
    # 既存 reattach では中で既に claude が走ってる可能性が高いので何もしない。
    if launch_alias and is_new_tmux_session and USE_TMUX_WRAP:
        # これから claude を起動する = 打鍵を受け取れるようになるまで本文送信を待たせる
        # (= `backend/terminal/input_ready.py`)。 旗は SessionStart hook で立つ。
        input_ready.mark_starting(session_id)
        asyncio.create_task(_send_launch_alias(session_id, launch_alias, session=session))
    else:
        # alias を投入しない = 既に claude が走っている pane への再 attach か、 そもそも
        # claude を起こさない起動。 どちらも待たせる意味がない。
        input_ready.mark_ready(session_id)
    # 新規 tmux session でも reattach でも、 claude プロセス起動 (= launch_alias 後の数秒、
    # 既存セッションなら即時) を待って backend mem の binding に登録する
    # pty_discover への遅延 import で循環回避 (= pty_discover が pty_runner の _run_tmux に依存)
    from backend.terminal.pty_discover import register_claude_when_ready as _rcwr
    asyncio.create_task(_rcwr(session_id))
    # autoresume が即 exit した場合の fallback watchdog (= 通常 alias を投入し直す)。
    # `claude --resume <id>` が rc=0 即 exit すると tmux pane は zsh プロンプトに残り
    # JSONL に何も書かれない (= フォーク resume と同型の罠)。 register_claude_when_ready が
    # claude プロセスを検出できなければ autoresume 失敗とみなして fallback alias を打ち直す。
    if fallback_alias and is_new_tmux_session and USE_TMUX_WRAP:
        asyncio.create_task(_autoresume_watchdog(session_id, fallback_alias, session=session))
    return session


def _prepare_tmux(session_id: str) -> bool:
    """Put the tmux server in shape for a new client. → whether the tab has no session yet."""
    # server がいつ生まれ直しても「session 全滅 = server 死」 にならない状態を先に固定
    ensure_tmux_resilience()
    clean_server_environment()
    return not has_tmux_session(session_id)


# 新しい pane で zsh の prompt を待つ上限と、 prompt を見る経路が無い時に置く間。
PROMPT_WAIT_SEC: float = 3.0
PROMPT_FALLBACK_DELAY_SEC: float = 1.0
# 立てたばかりの pane で、 tmux が session を作り終えたかを見に行く間隔。
TMUX_SESSION_POLL_SEC: float = 0.05


async def wait_for_prompt(
    session_id: str,
    session: "PtySession | None",
    *,
    max_wait: float = PROMPT_WAIT_SEC,
    fallback_delay: float = PROMPT_FALLBACK_DELAY_SEC,
) -> None:
    """zsh -il の起動完了 (= prompt 表示) を待つ。

    backend-F-49: 旧版は固定 1s sleep の決め打ちで、 遅い端末では prompt 前に打鍵が
    流れて欠落、 速い端末では無駄に待つ二重損だった。 control mode buffer から zsh の
    bracketed-paste enable (= prompt 末尾の `\\x1b[?2004h`) を検出して
    `session.prompt_ready` が set されたら即時返る。 検出経路が無い場合 (= session 引数
    無し or control_mode 無し) は fallback_delay 秒 sleep する。 検出経路はあるが
    max_wait 内に signal が来なければ「prompt 検出失敗」 として返る (= 呼び手は打診的に
    打つ。 端末が zsh 以外の case)。
    """
    if session is not None and session.control_mode:
        try:
            await asyncio.wait_for(session.prompt_ready.wait(), timeout=max_wait)
        except asyncio.TimeoutError:
            logger.info(
                "prompt_ready not set within %.1fs session=%s (typing anyway)", max_wait, session_id,
            )
    else:
        await asyncio.sleep(fallback_delay)


async def wait_until_typeable(session_id: str, timeout: float) -> bool:
    """pane が打鍵を受けられるまで待つ。 既に在る tmux session は待たずに True。

    立てた直後の pane は、 tmux の client の process が立っただけで、 server がまだ session を
    作っていない (= その間の `tmux_send_keys` は何も打たずに False を返す)。 session ができる
    まで見に行き、 できたら zsh の prompt を待つ。 timeout までにできなければ False。
    """
    if await asyncio.to_thread(has_tmux_session, session_id):
        return True
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while not await asyncio.to_thread(has_tmux_session, session_id):
        if loop.time() >= deadline:
            return False
        await asyncio.sleep(TMUX_SESSION_POLL_SEC)
    await wait_for_prompt(session_id, pty_sessions.get(session_id))
    return True


async def _send_launch_alias(
    session_id: str, alias: str,
    session: "PtySession | None" = None,
    max_wait: float = PROMPT_WAIT_SEC,
    fallback_delay: float = PROMPT_FALLBACK_DELAY_SEC,
) -> None:
    """zsh の prompt を待ってから tmux に alias+Enter を送る (= 待ち方は wait_for_prompt)。"""
    try:
        await wait_for_prompt(session_id, session, max_wait=max_wait, fallback_delay=fallback_delay)
        ok = await in_typing_order(session_id, lambda: tmux_send_keys(session_id, text=alias, enter=True))
        if ok:
            input_ready.note_launch_typed(session_id)
        else:
            logger.warning("launch alias send failed session=%s alias=%s", session_id, alias)
    except Exception:
        logger.exception("_send_launch_alias error session=%s", session_id)


async def _autoresume_watchdog(
    session_id: str, fallback_alias: str,
    initial_delay: float = 2.0, max_wait: float = 10.0, interval: float = 0.5,
    *, session: "PtySession | None" = None,
) -> None:
    """`claude --resume <id>` が即 exit した時に通常 alias で再起動する watchdog。

    pty_discover.find_claude_descendant で pane 子孫の claude プロセスを polling。 `max_wait`
    秒以内に見つかれば autoresume 成功 (= 何もしない、 register_claude_when_ready が同じ経路で
    binding する)。 見つからなければ resume 失敗扱いで tmux に通常 alias を打ち直し、 通常起動
    に倒す (= ユーザ操作不要で前回会話無しの新規セッションとして使える状態に戻す)。

    initial_delay = `_send_launch_alias` の delay (1s) + claude 起動 (~1s) を待ってから polling
    を始める。 こうしないと「polling が早すぎて claude 検出失敗 → fallback alias 発火 → 既に
    起動した claude と二重起動 → 元会話喪失」 の race を起こす。 加えて、 投入直前に
    jsonl_watcher の binding が confirmed=true になっていれば SessionStart hook が走った証拠
    なので fallback は不要 → 投入をキャンセル。

    The `max_wait` window starts once the shell has shown its prompt (`session.prompt_ready`, up to
    `input_ready.LAUNCH_GIVE_UP_SEC`): the alias was typed ahead of it, and on a loaded machine a new shell can take
    minutes to run it, which would otherwise look like a claude that exited at once.
    """
    try:
        from backend.terminal.pty_discover import claude_pid_in_pane
        import backend.jsonl.jsonl_watcher as jsonl_watcher  # noqa: PLC0415
        if session is not None and session.control_mode:
            try:
                await asyncio.wait_for(session.prompt_ready.wait(), timeout=input_ready.LAUNCH_GIVE_UP_SEC)
            except asyncio.TimeoutError:
                logger.warning("autoresume watchdog: the shell showed no prompt session=%s", session_id)
        await asyncio.sleep(initial_delay)
        loop = asyncio.get_running_loop()
        deadline = loop.time() + max_wait
        while loop.time() < deadline:
            if await asyncio.to_thread(claude_pid_in_pane, session_id) is not None:
                return  # autoresume 成功
            await asyncio.sleep(interval)
        # 投入直前 gate: SessionStart hook 経由で confirmed binding が更新されてれば成功扱い
        info = jsonl_watcher.list_bindings().get(session_id)
        if info and info.get("confirmed"):
            return
        logger.warning(
            "autoresume watchdog: no claude after %.1fs, injecting fallback alias session=%s",
            max_wait, session_id,
        )
        await in_typing_order(session_id, lambda: tmux_send_keys(session_id, text=fallback_alias, enter=True))
    except Exception:
        logger.exception("_autoresume_watchdog error session=%s", session_id)


def _attach_reader(session: PtySession) -> None:
    """master fd を非ブロッキングにして loop.add_reader でドレインする。"""
    loop = asyncio.get_running_loop()
    fd = session.master_fd
    _make_nonblocking(fd)

    def reader() -> None:
        try:
            data = os.read(fd, 4096)
        except OSError as e:
            if e.errno == errno.EAGAIN:
                return
            if e.errno == errno.EIO:
                # 子が PTY を閉じた (= 通常終了 or kill)
                logger.debug("PTY EIO session=%s, detaching reader", session.session_id)
                loop.remove_reader(fd)
                return
            logger.exception("PTY read error session=%s", session.session_id)
            loop.remove_reader(fd)
            return
        if not data:
            return
        if session.control_mode:
            # control mode: 生バイトを行に組み立て、 %output の生データだけを queue へ。
            # %begin/%end/%layout-change 等の制御通知や起動時 DCS は捨てる。
            for ev in session._cmbuf.feed(data):
                if ev["type"] == "output":
                    _enqueue_output(session, ev["data"])
                # %exit は process 終了 (= _wait_for_exit) が拾うのでここでは無視
        else:
            _enqueue_output(session, data)

    loop.add_reader(fd, reader)
    session._reader_attached = True


def _enqueue_output(session: PtySession, data: bytes) -> None:
    """client 向け出力 queue に積む。 満杯なら最古を 1 個捨てて入れる (= 読み遅れ吸収)。

    backend-F-49: zsh prompt が描画された signal を立てる (= bracketed-paste enable
    `\\x1b[?2004h` は zsh プロンプト末尾で必ず出る制御列、 prompt theme に依存しない)。
    `_send_launch_alias` がこれを await して alias 投入タイミングを精密化する。
    """
    if not session.prompt_ready.is_set() and b"\x1b[?2004h" in data:
        session.prompt_ready.set()
    try:
        session.output_queue.put_nowait(data)
    except asyncio.QueueFull:
        try:
            _ = session.output_queue.get_nowait()
        except asyncio.QueueEmpty:
            # benign: queue went from Full to Empty between our two checks (consumer drained
            # in parallel); the subsequent put_nowait will succeed in that case.
            pass
        try:
            session.output_queue.put_nowait(data)
        except asyncio.QueueFull:
            logger.warning("PTY queue overflow session=%s, dropping chunk", session.session_id)


async def _wait_for_exit(session: PtySession) -> None:
    try:
        await session.process.wait()
    finally:
        session.exit_event.set()
        loop = asyncio.get_running_loop()
        try:
            loop.remove_reader(session.master_fd)
        except (ValueError, OSError):
            # benign: fd already removed (= concurrent shutdown) or never registered
            # (= early exit); close path below still runs.
            pass
        try:
            os.close(session.master_fd)
        except OSError:
            # benign: master fd may already be closed by the kernel after process exit;
            # double-close is harmless and we proceed to log the exit code.
            pass
        logger.info(
            "PTY session=%s exited rc=%s",
            session.session_id,
            session.process.returncode,
        )


def _write_control_command(session: PtySession, line: str) -> None:
    """control client (= master fd) に tmux コマンド 1 行を書く (= 末尾 \\n で確定)。

    control mode の client は stdin の各行を tmux コマンドとして解釈する。 send-keys -H /
    refresh-client -C はこの経路で送る。 コマンドは ASCII なので latin-1 で十分。
    """
    try:
        os.write(session.master_fd, (line + "\n").encode("latin-1"))
    except OSError as e:
        if e.errno not in (errno.EBADF, errno.EIO):
            logger.exception("control command write error session=%s", session.session_id)


def write_pty(session: PtySession, data: bytes) -> None:
    """user 入力を子 claude の stdin に届ける。

    control mode では master fd に生バイトを書いても tmux はコマンドとして誤解釈するので、
    `send-keys -H <hex>` コマンドに変換して control client 経由で pane に注入する。
    生 PTY (= USE_TMUX_WRAP=False) では従来どおり master fd に直書きする。
    """
    if session.exit_event.is_set():
        return
    if session.control_mode:
        tmux_name = _tmux_session_name(session.session_id)
        for line in build_send_keys_lines(tmux_name, data):
            _write_control_command(session, line)
        return
    try:
        os.write(session.master_fd, data)
    except OSError as e:
        if e.errno not in (errno.EBADF, errno.EIO):
            logger.exception("write_pty error session=%s", session.session_id)


def resize_pty(session: PtySession, rows: int, cols: int) -> None:
    """client の桁数変化を子 TTY に反映する。

    control mode では `refresh-client -C <cols>,<rows>` で control client 自身のサイズを
    tmux に通知する (= クライアント権威サイズ。 これが折り返し崩壊を防ぐ本体)。 生 PTY では
    master fd の winsize を直接設定する (= TIOCSWINSZ)。
    """
    if session.exit_event.is_set():
        return
    if session.control_mode:
        _write_control_command(session, build_refresh_client_line(max(1, cols), max(1, rows)))
        return
    if session.master_fd < 0:
        # 端末を持たない session (= e2e の作り物) には、 大きさを伝える先が無い。 fd が負の ioctl は
        # OSError ではなく ValueError を投げるので、 下の except では拾えず、 入力側の受け口ごと落ちる。
        return
    try:
        _set_winsize(session.master_fd, max(1, rows), max(1, cols))
    except OSError:
        logger.exception("resize_pty error session=%s", session.session_id)


async def terminate_pty_session(session: PtySession, timeout: float = 3.0) -> None:
    """SIGTERM → timeout で SIGKILL の段階終了。"""
    if session.process.returncode is not None:
        session.exit_event.set()
        return
    try:
        session.process.terminate()
        await asyncio.wait_for(session.process.wait(), timeout=timeout)
    except asyncio.TimeoutError:
        logger.warning("PTY session=%s did not terminate, killing", session.session_id)
        session.process.kill()
        await session.process.wait()
    finally:
        session.exit_event.set()


def has_tmux_session(session_id: str) -> bool:
    """指定 session の tmux session が既存か。 USE_TMUX_WRAP=False なら常に False。"""
    if not USE_TMUX_WRAP:
        return False
    r = _run_tmux("has-session", "-t", _tmux_session_name(session_id))
    return r is not None and r.returncode == 0


def capture_tmux_scrollback(session_id: str, lines: int = 5000) -> bytes:
    """tmux capture-pane で過去出力を ANSI 付きでバイト列取得 (= 再接続時の復元用)。

    `-e` で escape sequence を保持、 `-J` で wrapping を結合、 `-p` で stdout に出力、
    `-S -<lines>` で過去 `lines` 行ぶん遡る。 結果は ANSI 含むので xterm.write() に
    そのまま流せば過去画面が復元される。
    """
    if not USE_TMUX_WRAP:
        return b""
    r = _run_tmux("capture-pane", "-p", "-e", "-J", "-S", f"-{lines}", "-t", _tmux_session_name(session_id))
    if r is None or r.returncode != 0:
        return b""
    # tmux capture-pane の出力は行末 LF。 そのまま xterm に流すと最終行に余分な改行が
    # 入って claude の現在カーソル位置とズレるので末尾 LF を 1 個だけ剥がす。
    return r.stdout.rstrip(b"\n")


def tmux_send_keys(
    session_id: str,
    text: str | None = None,
    key: str | None = None,
    enter: bool = False,
) -> bool:
    """tmux session に直接キーを送る (= chat UI の入力経路、 PTY attach 不要)。

    出力は JSONL-SSE で取り、 入力はこの send-keys で送ることで、 chat UI が PTY に
    attach せずに済む (= 生 terminal と干渉しない、 master fd の drain 不要)。

    引数:
        text: literal 文字列 (= `-l` で送る、 制御文字として解釈させない)
        key:  tmux のキー名 (= "Escape" / "C-c" 等、 制御キー送信用)
        enter: 末尾に Enter を送る (= プロンプト確定)

    tmux session が存在しなければ False (= claude 未起動)。
    """
    if not USE_TMUX_WRAP:
        return False
    if not has_tmux_session(session_id):
        return False
    tmux_name = _tmux_session_name(session_id)
    arg_sets, chained_enter = _build_send_keys_chain(tmux_name, text=text, key=key, enter=enter)
    if not arg_sets:
        return False
    ok = True
    for args in arg_sets:
        r = _run_tmux(*args)
        if r is None or r.returncode != 0:
            ok = False
            logger.warning("tmux send-keys failed session=%s cmd=%s", session_id, args[-2:])
    # chained_enter は将来 caller 側で「Enter が text と同梱されたか」 を判断したい時の
    # 拡張点 (= 現状未使用、 互換のため内部利用)。
    _ = chained_enter
    return ok


# 2 段送信の paste → Enter 間隔。 TUI の paste 処理 (= bracketed paste の
# `[Pasted text #N]` 化 / 展開) が終わるのを待つ猶予。
TWO_STAGE_ENTER_DELAY_SEC: float = 0.3

# 展開 paste (= 2 回目) 後の短い猶予 (= TUI がプレースホルダを本文へ展開する時間)。
PASTE_EXPAND_DELAY_SEC: float = 0.15

# claude TUI が複数行 paste を畳んだプレースホルダ。 #N は連番。
_PASTE_PLACEHOLDER_RE = re.compile(r"\[Pasted text #(\d+)")


def paste_placeholder_ids(tail: str) -> frozenset[str]:
    """pane tail 内の `[Pasted text #N` プレースホルダ番号集合 (= pure、 展開要否判定用)。"""
    return frozenset(_PASTE_PLACEHOLDER_RE.findall(tail or ""))


def paste_formed_placeholder(before_tail: str, after_tail: str) -> bool:
    """paste の前後 capture を比較し、 **新しい** プレースホルダ番号が現れたか (= pure)。

    会話 log に past のプレースホルダ echo が残っていても、 before にも居るので誤検知
    しない (= 集合差分)。"""
    return bool(paste_placeholder_ids(after_tail) - paste_placeholder_ids(before_tail))


# 入力欄ワイプの往復回数。 C-u (= cursor→行頭を kill) は 1 行しか消せないので、 複数行入力 /
# `[Pasted text #N]` placeholder / 停止で入力欄に戻された queue 文が残る。 C-u で行内容を消し
# BSpace で行頭の改行を消して上行へ merge、 を繰り返して全行を畳む。 空入力への C-u/BSpace は
# no-op なので過剰往復は無害。 C-c/Escape は turn を割り込む (= queue 送信を壊す) ので使わない。
INPUT_WIPE_ROUNDS: int = 20


def build_wipe_keys(rounds: int = INPUT_WIPE_ROUNDS) -> list[str]:
    """入力欄全消し用の tmux キー列 (= (C-u, BSpace) を rounds 回)。 pure、 test 可能。

    C-u 単発だと複数行の最終行しか消えず、 残留に新本文が結合して送られる不具合になる
    (= 「削除コマンドが効かない」 実機報告の root cause)。 行数不明でも往復で畳めるようにする。
    """
    keys: list[str] = []
    for _ in range(rounds):
        keys.append("C-u")
        keys.append("BSpace")
    return keys


def wipe_input_line(session_id: str) -> None:
    """claude TUI の入力欄を全消しする (= 複数行対応、 1 subprocess で送る)。"""
    if not USE_TMUX_WRAP or not has_tmux_session(session_id):
        return
    _run_tmux("send-keys", "-t", _tmux_session_name(session_id), *build_wipe_keys())


def input_box_text(plain: str) -> str | None:
    """claude の画面 (= 色を外した文字) から、 入力欄の文を取り出す (= 最後の 2 本の横線の間。 行頭の ❯ は外す)。

    横線が 2 本無い画面 (= claude が起動していない / 全画面の選択肢を出している) は None。
    """
    lines = plain.split("\n")
    rules = [i for i, line in enumerate(lines) if line.startswith("─")]
    if len(rules) < 2:
        return None
    body = "\n".join(lines[rules[-2] + 1:rules[-1]])
    return body.replace("❯", "", 1).strip()


def read_input_box(session_id: str) -> str | None:
    """その session の claude の入力欄の文 (= 読めなければ None)。"""
    from backend.terminal.ansi_text import strip_ansi  # noqa: PLC0415

    pane = capture_pane_ansi_tail(session_id)
    return input_box_text(strip_ansi(pane)) if pane else None


async def send_text_two_stage(
    session_id: str,
    text: str,
    key: str | None = None,
    *,
    wipe: bool = True,
    window_check: Callable[[], None] | None = None,
) -> bool:
    """本文送信の 2 段送信 (= C-u wipe → 本文 paste → 猶予 → [展開 paste] → Enter 単発)。

    text 経路 (= /pty/{sid}/send) と添付経路 (= /pty/{sid}/send-with-files) の共通
    protocol。 本文 paste と Enter を分離するのは、 同梱だと tmux queue 上の順序は
    保証されても TUI 内部の paste 処理と Enter 消費が競合して本文が入力欄に残る
    取りこぼしがあるため (= 旧実装は救済 Enter で事後修理していた、 #109-#113)。

    複数行 text の展開 paste (= 2026-07-10 根治): claude TUI は複数行 paste を
    `[Pasted text #N]` プレースホルダに畳むことがあり、 その場合のみ同 paste をもう一度
    送ると本文へ展開される。 旧実装は無条件で 2 回 paste しており、 プレースホルダが
    形成されないケースで本文が二重になっていた。 現行は paste 前後の pane capture を
    差分して **新プレースホルダが実際に出た時だけ** 展開 paste を送る (= 画面の真値)。

    入力欄ワイプ前置は他 client の typing 残骸 / 前回 send-keys の残骸 / 停止で入力欄へ戻された
    queue 文で汚れていても wipe してから本文を送るため。 C-u 単発は 1 行しか消せず複数行残留に
    新本文が結合するので、 (C-u, BSpace) 往復で全行を畳む (= wipe_input_line、 build_wipe_keys)。
    空入力への往復は no-op。

    wipe=False は入力欄を消さずに、 在る文の後ろへ打つ (= 声の発話を Escape の後に打つ時。 claude が入力欄へ
    戻した前の発話を残し、 続けて 1 つの発話として送る)。

    window_check は、 打つ順の鍵の中で打つ直前に呼ぶ見張り (= 入力欄を消す前・展開の貼り付けの前・Enter の直前)。
    窓が画面に出ていれば例外を上げ、 その手の前で止める (= 窓へは 1 文字も打たない)。
    """
    from backend.terminal.ansi_text import strip_ansi  # noqa: PLC0415

    multiline = "\n" in text

    def look() -> None:
        if window_check is not None:
            window_check()

    # 消してから貼るまでに、 他の打鍵を挟ませない
    def wipe_and_paste() -> tuple[bool, str]:
        look()
        if wipe:
            wipe_input_line(session_id)
        shown = strip_ansi(capture_pane_ansi_tail(session_id) or "") if multiline else ""
        return tmux_send_keys(session_id, text=text, key=key, enter=False), shown

    ok, before = await in_typing_order(session_id, wipe_and_paste)
    if not ok:
        return False
    await asyncio.sleep(TWO_STAGE_ENTER_DELAY_SEC)
    if multiline:
        after = strip_ansi(await asyncio.to_thread(capture_pane_ansi_tail, session_id) or "")
        if paste_formed_placeholder(before, after):
            # プレースホルダが実際に形成された時だけ、 同 paste をもう一度 = 展開。
            await in_typing_order(session_id, lambda: (look(), tmux_send_keys(session_id, text=text, enter=False))[1])
            await asyncio.sleep(PASTE_EXPAND_DELAY_SEC)
    return await in_typing_order(session_id, lambda: (look(), tmux_send_keys(session_id, enter=True))[1])


# Control characters that must not reach a pane as keys: every C0 character except tab and LF (CR is turned into LF first).
_DROPPED_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b-\x1f]")


def _typed_text(text: str) -> str:
    """The text as it is typed into a pane: CR and CRLF become LF, and control characters other than tab and LF are dropped."""
    return _DROPPED_CONTROL_CHARS.sub("", text.replace("\r\n", "\n").replace("\r", "\n"))


def _build_send_keys_chain(
    tmux_name: str,
    text: str | None = None,
    key: str | None = None,
    enter: bool = False,
) -> tuple[list[list[str]], bool]:
    """tmux_send_keys が流す subprocess 引数 set を組み立てる純粋 helper (= backend-F-53)。

    旧版は tmux_send_keys 関数内に組立 + 実行 + 戻り値処理 が混ざっていて、 chain の
    どこに Enter が同梱されたか (= chained_enter) を flag 変数で書き戻すスタイルだった。
    組立だけを抽出すると test 可能 + chained_enter を tuple で素直に返せる。

    返り値: (arg_sets, chained_enter)
        arg_sets: tmux subprocess に流す引数列のリスト (順次実行)
        chained_enter: text 同梱で Enter を入れたか (= 別途 Enter コマンド要否の合図)

    text 送信:
      - 複数行 text は paste-buffer 経路 (= claude TUI で `[Pasted text #N]` プレースホルダ
        化)。 1 行 text は素の send-keys -l (= paste-buffer は 2 回送る必要があり 1 行で
        やると「重複 paste」 になるため避ける)。
      - text と Enter が 2 subprocess に分かれると paste の pane feed 完了前に Enter が
        届いて取りこぼされる実機ケースがあるため、 tmux の `;` chain で 1 invocation に
        まとめる (= tmux server 内の queue で順次処理が保証される)。
    """
    arg_sets: list[list[str]] = []
    chained_enter = False
    text = _typed_text(text) if text else text
    if text:
        text_args: list[str] | None = None
        if "\n" in text:
            # backend-F-51: time.time() * 1_000_000 は同一 μs を 2 度返す race があるので
            # uuid4 ハッシュ 8 字に切替 (= 2^32 衝突率で実質衝突無し)。
            buf_name = f"pwa-paste-{uuid.uuid4().hex[:8]}"
            try:
                proc = subprocess.run(
                    [*tmux_base_argv(), "load-buffer", "-b", buf_name, "-"],
                    input=text.encode("utf-8"),
                    capture_output=True,
                    timeout=TMUX_CMD_TIMEOUT_SEC,
                )
                if proc.returncode == 0:
                    # paste は **1 回だけ** 送る (= 2026-07-10 根治)。 旧実装は 「claude TUI が
                    # 1 回目を `[Pasted text #N]` プレースホルダに畳むので展開に同 paste を
                    # もう一度」 という前提で無条件 2 回チェーンしていたが、 プレースホルダが
                    # 形成されないケース (= 短い複数行等) では 2 回がそのまま 2 回入り
                    # **本文の文字が二重**になっていた (= 実運用報告)。 展開の要否は
                    # send_text_two_stage が paste 後の pane を見て判定する (= 画面の真値、
                    # expand_paste_if_placeholder)。
                    text_args = [
                        "paste-buffer", "-p", "-b", buf_name, "-t", tmux_name, "-d",
                    ]
            except (subprocess.TimeoutExpired, OSError):
                # benign: tmux paste-buffer optimisation failed (slow tmux / fd race);
                # fall back to the unconditional send-keys path below.
                pass
        if text_args is None:
            # `--` ends tmux's options, so a sentence starting with `-` stays text. tmux also reads a trailing `;`
            # of an argument as the end of a command; `\;` is how it takes one as a character.
            literal = f"{text[:-1]}\\;" if text.endswith(";") else text
            text_args = ["send-keys", "-t", tmux_name, "-l", "--", literal]
        if enter:
            text_args = [*text_args, ";", "send-keys", "-t", tmux_name, "Enter"]
            chained_enter = True
        arg_sets.append(text_args)
    if key:
        arg_sets.append(["send-keys", "-t", tmux_name, key])
    if enter and not chained_enter:
        arg_sets.append(["send-keys", "-t", tmux_name, "Enter"])
    return arg_sets, chained_enter


async def list_pane_alternate_states() -> dict[str, bool] | None:
    """全 tmux session の {session_name: alternate_on} を 1 subprocess で取得する。

    detector loop の 500ms hot path 用: per-session の has-session + display-message
    (= session 数 × 2 subprocess) を全 session まとめて 1 発に潰す。 key は tmux 側の
    session 名 (= `_tmux_session_name` 適用後、 pwa- prefix)。 subprocess は
    `asyncio.to_thread` で event loop の外に逃がす。

    tmux 不在 / USE_TMUX_WRAP=False / コマンド失敗は None (= caller は per-session
    fallback に倒す)。
    """
    if not USE_TMUX_WRAP:
        return None
    r = await asyncio.to_thread(
        _run_tmux, "list-panes", "-a", "-F", "#{session_name}\t#{alternate_on}",
        text=True,
    )
    if r is None or r.returncode != 0:
        return None
    states: dict[str, bool] = {}
    for line in r.stdout.splitlines():
        name, _, alt = line.partition("\t")
        if name:
            states[name] = alt.strip() == "1"
    return states


def get_pane_alternate_on(session_id: str) -> bool | None:
    """pane が alternate-screen buffer に切替中か (= full-screen TUI 走行中か) を返す。

    `\\e[?1049h` を送った pane で 1、 `\\e[?1049l` で 0。 less / vim / nano / fzf /
    $EDITOR 等が対象。 実測で 100% 反映を確認済 (= verify script tmux 3.6a)。 取得
    失敗は None (= tmux 不在 / USE_TMUX_WRAP=False)、 caller はこれを「不明」 として
    扱う (= False と同義でよい)。

    prompt_detector の tier A で使う。
    """
    if not USE_TMUX_WRAP:
        return None
    r = _run_tmux(
        "display-message", "-p", "-t", _tmux_session_name(session_id), "#{alternate_on}",
        text=True,
    )
    if r is None or r.returncode != 0:
        return None
    s = r.stdout.strip()
    if s == "1":
        return True
    if s == "0":
        return False
    return None


def capture_pane_ansi_tail(session_id: str, lines: int = 70) -> str | None:
    """末尾 N 行を SGR escape 付きで取る (= prompt_detector の tier B/C 素材)。

    `-p` stdout、 `-J` wrap 結合、 `-e` で SGR (= 色 / 反転) を保持する。 plain text は
    呼び側が `ansi_text.strip_ansi` で導出する (= 1 回の capture から plain / ANSI の
    両方を得る。 別々に 2 回 capture すると間に redraw を挟んで行ズレする race がある)。
    `-S -30` で可視画面の上 30 行分の scrollback も含める: phone サイズの小さい pane
    では /model 等の背高 picker が可視領域に収まらず、 先頭 option が scrollback に
    押し出される (= 2026-07-06 実測、 excerpt から option 1 が消えた)。 空 pane /
    tmux 不在は None。

    行数 default は 70 (= 可視 ~40 行 + scrollback 30 行)。
    """
    if not USE_TMUX_WRAP:
        return None
    r = _run_tmux(
        "capture-pane", "-p", "-J", "-e", "-S", "-30",
        "-t", _tmux_session_name(session_id),
        text=True,
    )
    if r is None or r.returncode != 0:
        return None
    body = r.stdout.rstrip("\n")
    tail_lines = body.splitlines()[-lines:]
    return "\n".join(tail_lines)


def get_pane_cursor_y(session_id: str) -> int | None:
    """pane の現在カーソル行 (= y 座標) を `display-message -p` で取得する (= backend-F-22)。

    `_confirm_after_send` の Enter 救済前に呼んで、 「prompt 行に居る (= 入力されてない)」
    か「下に降りた (= text が入って改行/折り返しがあった)」 を区別する。 取得失敗 (= tmux
    が応答しない / session 不在) は None を返し、 caller は従来挙動 (= 救済を打つ) に倒す。
    """
    if not USE_TMUX_WRAP:
        return None
    r = _run_tmux(
        "display-message", "-p", "-t", _tmux_session_name(session_id), "#{cursor_y}",
        text=True,
    )
    if r is None or r.returncode != 0:
        return None
    s = r.stdout.strip()
    return int(s) if s.isdigit() else None


def kill_tmux_session(session_id: str) -> bool:
    """指定 session の tmux session を強制終了する (= 中の claude も死ぬ)。

    Returns True if a session existed and was killed, False otherwise.
    通常の WebSocket disconnect では呼ばない (= 永続化のため)。 ユーザが明示的に
    「このセッション破棄」 を指示した時だけ呼ぶ。
    """
    if not USE_TMUX_WRAP:
        return False
    r = _run_tmux("kill-session", "-t", _tmux_session_name(session_id), text=True)
    return r is not None and r.returncode == 0


def jsonl_path_for_session(session_id: str) -> Path | None:
    """tmux pane 配下の claude プロセスが書いてる JSONL ファイルを返す。

    `jsonl_watcher` の backend mem registry を引くだけ。 spawn 時に
    `_register_claude_when_ready` 経由で binding を登録、 watchdog が新規 JSONL の
    birth event を見て紐付ける。 紐付け未完なら None。
    """
    import backend.jsonl.jsonl_watcher as jsonl_watcher
    return jsonl_watcher.get_jsonl_for(session_id)


async def shutdown_all() -> None:
    """backend shutdown 時、 全 PTY child (= attach 接続) を綺麗に閉じる。

    tmux session は意図的に殺さない (= 中の claude をプロセスごと残して backend
    再起動後に reattach できる)。 セッション破棄が必要なら別途 kill_tmux_session を
    呼ぶ。
    """
    for session_id, session in list(pty_sessions.items()):
        try:
            await terminate_pty_session(session)
        except Exception:
            logger.exception("shutdown_all: failed to terminate session=%s", session_id)
    pty_sessions.clear()
