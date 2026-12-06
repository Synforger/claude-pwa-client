"""claude が打鍵を受け取れる状態かを PWA session ごとに持つ旗。

送信経路 (= `/pty/{sid}/send`) が見ていたのは tmux session の存在だけで、 pane の中身が
zsh でも起動途中の claude でも真になっていた。 セッション終了 (= restart) 直後は
「tmux は在るが claude はまだ起動していない」 窓が数秒あり、 そこへ本文 + Enter を打つと
claude はまだ端末を読んでいないので入力が端末の待ち行列に溜まり、 TUI が立ち上がった
瞬間に 1 度に読まれる。 送信側が本文と Enter を 0.3s 空けても、 読み手が読んでいなければ
その間隔は消える。 結果 Enter が確定でなく本文の改行として入り、 本文だけが入力欄に残る。

実測 (= 2026-09-08、 restart 44 回):

    送信が SessionStart hook より前  14 件 → 14 件とも未達 (= 5.3s 〜 2h25m 遅れ)
    送信が SessionStart hook より後  30 件 → 25 件が 0.1s 以内に着弾

旗の意味:
    未登録   = 判定材料が無い (= 従来どおり素通しで打つ)
    starting = claude 起動中、 打鍵は待たせる
    ready    = claude 本体が SessionStart hook で起動を通知した

A launch typed into a pane and not announced yet is also written to a file of the state folder (`LAUNCH_MARKS_PATH`):
a backend that starts again reads it back (`restore_launch_marks`), or it would take a pane that is still starting for
one that takes keys and type a message into the shell. The file holds when each launch was typed and nothing else.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import time

from backend._common.paths import LAUNCH_MARKS_PATH
from backend._common.state import atomic_write_text, sessions_meta
from backend._internal.stop_signal import BackendStopping, until_stop

logger = logging.getLogger(__name__)

# 旗が立つのを待つ上限。 実測 (= 同 44 回) の spawn → SessionStart は中央値 2.8s /
# 最大 16.0s。 待ち切れずに打つと本文が入力欄に取り残されるので、 実測最大に余裕を
# 足した値にする。 超えた時は打鍵せず失敗を返し、 本文を入力欄へ戻す経路に載せる。
INPUT_READY_TIMEOUT_SEC: float = 20.0

# How long a launch typed into a pane counts as still starting while its claude has not announced itself. The flag
# above gives up after its own wait so that a broken detection does not hold every send, but a launch that is merely
# slow must not be typed a second time. Measured under a load average over 100: a new pane's shell took about four
# minutes to show its prompt and the launch five minutes to reach SessionStart; this is twice that.
LAUNCH_GIVE_UP_SEC: float = 600.0
# How often a wait for the end of a launch looks again.
LAUNCH_LOOK_SEC: float = 0.5

_events: dict[str, asyncio.Event] = {}
# When the launch now in flight was typed, per tab (= `time.monotonic()`); absent once its claude announced itself.
_launch_started: dict[str, float] = {}
# The same launches by the wall-clock time they were typed (`time.time()`), which is what the file holds.
_marks: dict[str, float] = {}


def _slot(session_id: str) -> asyncio.Event:
    ev = _events.get(session_id)
    if ev is None:
        ev = asyncio.Event()
        _events[session_id] = ev
    return ev


def mark_starting(session_id: str) -> None:
    """claude をこれから起動する (= 打鍵を待たせる)。 spawn が launch_alias を投入する
    経路だけが呼ぶ。 alias を投入しない再 attach は既に claude が走っているので対象外。"""
    _slot(session_id).clear()
    _launch_started[session_id] = time.monotonic()


def mark_ready(session_id: str) -> None:
    """claude が起動を通知した (= 打鍵してよい)。 SessionStart hook から呼ぶ。"""
    _slot(session_id).set()
    _launch_started.pop(session_id, None)
    _drop_mark(session_id)


def forget(session_id: str) -> None:
    """session ごと消える時に旗も落とす (= delete 経路)。"""
    _events.pop(session_id, None)
    _launch_started.pop(session_id, None)
    _drop_mark(session_id)


def abandon_launch(session_id: str) -> None:
    """Stop waiting for the launch in flight, which was given up: the next send may type a launch again and is not
    held back by the flag of the abandoned one."""
    _slot(session_id).set()
    _launch_started.pop(session_id, None)
    _drop_mark(session_id)


def note_launch_typed(session_id: str) -> None:
    """The launch typed into the tab's pane was taken by the shell: write when, so that a backend that starts again
    knows the launch is still on its way. Called right after the typing succeeded (= not from `mark_starting`: a launch
    that was never typed leaves no mark). Nothing is written when the launch is not in flight any more (= its claude
    announced itself while the keys were typed)."""
    if session_id not in _launch_started:
        return
    _marks[session_id] = time.time()
    _save_marks()


def restore_launch_marks() -> list[str]:
    """Read the file of the launches that were still starting when the last backend stopped, and put each back as in
    flight, by the time it was typed. Marks past `LAUNCH_GIVE_UP_SEC` and marks of a tab that is gone are dropped.
    Called once, when the backend starts; it looks at nothing outside the file (= nothing here blocks) and leaves the
    flag as it is, so a send during the start is held behind the launch like any other. → the tabs put back."""
    try:
        stored = json.loads(LAUNCH_MARKS_PATH.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []
    except (OSError, ValueError):
        logger.warning("launch marks: the file could not be read, starting with none: %s", LAUNCH_MARKS_PATH)
        return []
    if not isinstance(stored, dict):
        logger.warning("launch marks: the file is not a table of tabs, starting with none: %s", LAUNCH_MARKS_PATH)
        return []
    wall, mono = time.time(), time.monotonic()
    restored: list[str] = []
    for session_id, typed_at in stored.items():
        well_formed = isinstance(typed_at, (int, float)) and not isinstance(typed_at, bool)
        if well_formed and session_id in sessions_meta and 0 <= wall - typed_at < LAUNCH_GIVE_UP_SEC:
            _marks[session_id] = float(typed_at)
            _launch_started[session_id] = mono - (wall - typed_at)
            restored.append(session_id)
    if len(restored) != len(stored):
        _save_marks()
    logger.info("launch marks: %d launches still starting were read back", len(restored))
    return restored


def _drop_mark(session_id: str) -> None:
    if _marks.pop(session_id, None) is not None:
        _save_marks()


def _save_marks() -> None:
    """Write the marks to the file (600, the old file replaced whole)."""
    try:
        atomic_write_text(LAUNCH_MARKS_PATH, json.dumps(_marks))
        os.chmod(LAUNCH_MARKS_PATH, 0o600)
    except OSError:
        logger.warning("launch marks: the file could not be written (a restart will not find the launches): %s",
                       LAUNCH_MARKS_PATH, exc_info=True)


def launching(session_id: str) -> bool:
    """Whether a launch typed into the tab's pane is still starting: its claude has not announced itself and
    `LAUNCH_GIVE_UP_SEC` has not passed. Unlike `is_ready`, the end of a wait does not end it, so nothing types a
    second launch into a pane whose first one is still on its way."""
    started = _launch_started.get(session_id)
    return started is not None and time.monotonic() - started < LAUNCH_GIVE_UP_SEC


async def wait_launched(session_id: str) -> bool:
    """Wait for the launch in flight to end. True when its claude announced itself (or none was in flight); False when
    it was given up after `LAUNCH_GIVE_UP_SEC`."""
    while launching(session_id):
        await asyncio.sleep(LAUNCH_LOOK_SEC)
    return session_id not in _launch_started


def is_ready(session_id: str) -> bool:
    """待たずに今の状態だけ見る (= 未登録は判定材料が無いので True)。"""
    ev = _events.get(session_id)
    return True if ev is None else ev.is_set()


async def wait_ready(session_id: str, timeout: float | None = None) -> bool:
    """claude が打鍵を受け取れるまで待つ。 待てたら True、 上限超過で False。

    上限を超えた時は旗を立てて返す (= 検出経路が効いていないのに次の送信まで毎回
    待たせない)。 呼び手は False を受けたら打鍵せず失敗を返し、 本文を入力欄へ戻す。

    backend が止まる時 (= `_internal/stop_signal.py`) も、 待たずに False を返す。 旗は立てない (= claude の
    起動は待ち切れていないので、 打鍵してよいとは言えない)。
    """
    ev = _events.get(session_id)
    if ev is None or ev.is_set():
        return True
    # 既定値は import 時でなく呼び出し時に読む (= 上限を差し替えて試験できる形)
    timeout = INPUT_READY_TIMEOUT_SEC if timeout is None else timeout
    try:
        await until_stop(_wait_for_flag(ev, timeout))
        return True
    except BackendStopping:
        logger.info("input_ready: the backend is stopping; not waiting for claude to report startup session=%s",
                    session_id)
        return False
    except asyncio.TimeoutError:
        logger.warning(
            "input_ready: claude did not report startup within %.1fs session=%s; "
            "refusing to type into a pane that is not listening yet",
            timeout, session_id,
        )
        ev.set()
        return False


async def _wait_for_flag(flag: asyncio.Event, timeout: float) -> None:
    """Wait for `flag`, up to `timeout`. Nothing waits before this runs, so a stop that came first leaves nothing unawaited."""
    await asyncio.wait_for(flag.wait(), timeout=timeout)
