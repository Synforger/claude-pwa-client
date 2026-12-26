"""FastAPI app のエントリポイント。
ロギング初期化 → ルータ登録 → 静的ファイル配信、を組み立てるだけ。
ビジネスロジックは下記の責務別モジュールに分かれている:

- config.py        設定 / 定数
- state.py         プロセス共有状態
- pty_runner.py    PTY-attached claude CLI 駆動 (= tmux 内で claude TUI を起動)
- chat_routes.py   session メタ / status / config エンドポイント
- pty_routes.py    /ws/pty/{session_id} WebSocket + /pty/{sid}/send (= 入力経路)
- jsonl_routes.py  /jsonl/stream/{sid} SSE (= JSONL tail で出力配信) + blocker 監視
- hooks_routes.py  /hooks/event (= claude CLI hooks → Web Push)
- files_routes.py  ファイル系エンドポイント
- push.py          Web Push 配信 + エンドポイント
- agent_messages.py  /agent-messages (= タブの中の claude から別のタブの claude への連絡)
"""
import asyncio
import contextlib
import functools
import logging
import logging.handlers
import time
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# --- ロギング初期化 (各モジュール import より前) ---
# 全 logger は RotatingFileHandler で自動 rotate (= ファイルサイズ上限を 5MB、 過去 3 世代まで
# 保持)。 backend を長時間稼働させても backend.error.log は最大 ~20MB で頭打ち。
# 加えて uvicorn の access log (= 通常 stdout に流れて LaunchAgent の StandardOutPath で
# backend.log に永続 append されてた、 過去 18MB まで膨らんだ実績) も同じ機構に流す
# (= setup_uvicorn_access_log() で別 file に rotation 付きで投入)。
from backend._common.paths import LOGS_DIR as LOG_DIR  # noqa: E402
ERROR_LOG_PATH = LOG_DIR / "backend.error.log"
ACCESS_LOG_PATH = LOG_DIR / "backend.access.log"
LOG_MAX_BYTES = 5 * 1024 * 1024   # 5MB / file
LOG_BACKUP_COUNT = 3              # 過去 3 世代 (= 合計 ~20MB 上限)
_LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s %(message)s"


def _make_rotating_handler(path: Path) -> logging.Handler:
    h = logging.handlers.RotatingFileHandler(
        str(path), maxBytes=LOG_MAX_BYTES, backupCount=LOG_BACKUP_COUNT, encoding="utf-8"
    )
    h.setFormatter(logging.Formatter(_LOG_FORMAT))
    return h


_root = logging.getLogger()
_root.setLevel(logging.INFO)
# basicConfig だと既設 handler があれば no-op になるので addHandler で明示
_root.addHandler(_make_rotating_handler(ERROR_LOG_PATH))


def setup_uvicorn_access_log() -> None:
    """uvicorn の access logger を専用 rotating file に向ける。
    LaunchAgent の StandardOutPath (= backend.log) に永続 append されてた経路を断つ。"""
    access = logging.getLogger("uvicorn.access")
    # propagate=False で root logger (= error.log) への二重出力を防ぐ
    access.propagate = False
    access.setLevel(logging.INFO)
    # 既存 handler が居れば外す (= uvicorn が StreamHandler を default で付ける)
    for h in list(access.handlers):
        access.removeHandler(h)
    access.addHandler(_make_rotating_handler(ACCESS_LOG_PATH))


setup_uvicorn_access_log()
logger = logging.getLogger(__name__)

# --- アプリ内モジュール ---
# 2026-06-21 (backend-F-35): lifespan 内に散らばっていた関数内 import を全部
# ここに集約。 旧版は循環 import 回避を理由に function-local import を多用して
# いたが、 backend._common.paths / backend._common.state / backend._common.* の依存方向が確定した
# 現在は不要。 起動 path で動的解決する import が残ると静的解析 (= unused/
# unresolved warn) のノイズになる。
from backend._common import config as _config  # noqa: E402
from backend._common import open_files  # noqa: E402
from backend._common.config import page_origin, validate_runtime_paths  # noqa: E402
from backend._common.paths import LEGACY_NOTES_DIR  # noqa: E402
from backend._common.state import sessions_meta  # noqa: E402

import backend.maintenance.maintenance as maintenance  # noqa: E402
import backend.push.push as push  # noqa: E402
from backend.usage.usage import rate_limits_log_health  # noqa: E402
import backend.jsonl.routes as jsonl_routes  # noqa: E402
import backend.jsonl.jsonl_watcher as jsonl_watcher  # noqa: E402
import backend.terminal.child_folder as child_folder  # noqa: E402
import backend.terminal.memo_migration as memo_migration  # noqa: E402
import backend.terminal.pty_discover as pty_discover  # noqa: E402
import backend.routes.account_hold as account_hold_routes  # noqa: E402
import backend.routes.agent_messages as agent_messages_routes  # noqa: E402
import backend.routes.ask as ask_routes  # noqa: E402
import backend.routes.calendar_events as calendar_events_routes  # noqa: E402
import backend.routes.chat as chat_routes  # noqa: E402
import backend.routes.child_sessions as child_sessions_routes  # noqa: E402
import backend.routes.capacity as capacity_routes  # noqa: E402
import backend.routes.machine_load as machine_load_routes  # noqa: E402
import backend.routes.tab_status as tab_status_routes  # noqa: E402
import backend.routes.device as device_routes  # noqa: E402
import backend.routes.extensions as extensions_routes  # noqa: E402
import backend.routes.favorites as favorites_routes  # noqa: E402
import backend.routes.file_resolve as file_resolve_routes  # noqa: E402
import backend.routes.files as files_routes  # noqa: E402
import backend.routes.hooks as hooks_routes  # noqa: E402
import backend.routes.ide as ide_routes  # noqa: E402
import backend.routes.link_preview as link_preview_routes  # noqa: E402
import backend.routes.notes as notes_routes  # noqa: E402
import backend.routes.page_url as page_url_routes  # noqa: E402
import backend.routes.permission_window as permission_window_routes  # noqa: E402
import backend.routes.window_hold_wiring  # noqa: E402,F401 (= what the kept messages are typed and told with)
from backend.permission_window import window_hold  # noqa: E402
from backend.terminal import first_message, input_ready  # noqa: E402
import backend.routes.restart as restart_routes  # noqa: E402
import backend.rollover.rollover as rollover  # noqa: E402
import backend.sleep as sleep  # noqa: E402
import backend.cache_warm.warm_patrol as cache_warm  # noqa: E402
import backend.account_fallback as account_fallback  # noqa: E402
import backend.account_hold as account_hold  # noqa: E402
import backend.account_hold.new_conversation_account as new_conversation_account  # noqa: E402
import backend.api_tabs as api_tabs  # noqa: E402
import backend.limit_resume as limit_resume  # noqa: E402
import backend.error_resume.error_patrol as error_resume  # noqa: E402
import backend.child_watch.watch_patrol as child_watch  # noqa: E402
import backend.machine_load.load_watch as load_watch  # noqa: E402
import backend.engine_wake.wake_patrol as engine_wake  # noqa: E402
import backend.peers as peers  # noqa: E402
from backend.cli_spool import spool_patrol  # noqa: E402
from backend.peers.seen_message_ids import forget_in_flight  # noqa: E402
from backend._internal.stop_signal import accept_work, end_work, on_stop_signal  # noqa: E402
from backend.ask import turn_waiters  # noqa: E402
from backend.observability.loop_stall import loop_stall_watch  # noqa: E402
import backend.terminal.session_resolver as session_resolver  # noqa: E402
import backend.routes.rollover as rollover_routes  # noqa: E402
import backend.routes.settings as settings_routes  # noqa: E402
import backend.routes.subagents as subagents_routes  # noqa: E402
import backend.routes.deck as deck_routes  # noqa: E402
import backend.routes.deck_operator as deck_operator_routes  # noqa: E402
import backend.routes.deck_peer as deck_peer_routes  # noqa: E402
import backend.routes.deck_peer_notices as deck_peer_notices_routes  # noqa: E402
import backend.routes.deck_export as deck_export_routes  # noqa: E402
import backend.routes.deck_merge_map as deck_merge_map_routes  # noqa: E402
import backend.routes.tickets as tickets_routes  # noqa: E402
import backend.routes.remote_run as remote_run_routes  # noqa: E402
import backend.routes.peer_update as peer_update_routes  # noqa: E402
import backend.routes.tier_tabs as tier_tabs_routes  # noqa: E402
import backend.routes.tier_close as tier_close_routes  # noqa: E402
import backend.routes.usage_cost as usage_cost_routes  # noqa: E402
import backend.tier_tabs.tier_tabs as tier_tabs  # noqa: E402
import backend.deck.doors.open_books as deck_open_books  # noqa: E402
import backend.deck.doors.book_parties as deck_book_parties  # noqa: E402
import backend.deck.doors.child_agent_tiers as deck_child_agent_tiers  # noqa: E402
import backend.deck.doors.stray_standing as deck_stray_standing  # noqa: E402
import backend.deck.doors.ticket_mover as deck_ticket_mover  # noqa: E402
import backend.deck.loops as deck_loops  # noqa: E402
import backend.deck.doors.merge_on_start as deck_merge_on_start  # noqa: E402
import backend.deck.store.default_declaration as deck_default_declaration  # noqa: E402
import backend.tickets.ticket_relocate as ticket_relocate  # noqa: E402
import backend.routes.unified_stream as unified_stream_routes  # noqa: E402
import backend.routes.voice as voice_routes  # noqa: E402
import backend.routes.voice_call as voice_call_routes  # noqa: E402
import backend.terminal.routes as pty_routes  # noqa: E402
import backend.terminal.runner as pty_runner  # noqa: E402


def _truncate_if_oversized(path: Path, max_bytes: int) -> None:
    """launchd の StandardOutPath は app の RotatingFileHandler と別管理で自動 rotate
    されない。 起動時に上限超過してたら 0 に切り詰める (= 同 inode を保つので launchd の
    O_APPEND fd は次 write から先頭に append し直し、 単調増加を防ぐ)。"""
    try:
        if path.exists() and path.stat().st_size > max_bytes:
            open(path, "w").close()
    except OSError:
        logger.debug("truncate oversized log failed: %s", path, exc_info=True)


def _prune_uploads_tmp(max_age_sec: float = 24 * 3600) -> None:
    """uploads/tmp の古い添付ファイルを掃除する。 セッション削除時にも消えるが、
    削除しない運用 + 無停止 backend だと溜まるので定期 + 起動時に sweep する。"""
    uploads_dir = _config.UPLOADS_TMP
    if not uploads_dir.exists():
        return
    cutoff = time.time() - max_age_sec
    for f in uploads_dir.iterdir():
        try:
            if f.is_file() and f.stat().st_mtime < cutoff:
                f.unlink(missing_ok=True)
        except OSError:
            logger.debug("upload tmp unlink failed: %s", f, exc_info=True)


class _PageServer(uvicorn.Server):
    """ページの origin (= `files.page_app`) を配る 2 つ目の待ち受け。 本体と同じ process と event loop で走る。

    終了の合図は本体の uvicorn が受け、 lifespan の終わりで止める (= 既定の serve は合図の受け手を自分に差し替え、
    本体の終了を横取りする)。
    """

    @contextlib.contextmanager
    def capture_signals(self):
        yield

    async def startup(self, sockets=None):
        await super().startup(sockets=sockets)
        # ここへ来たのは待ち受けを開けた時だけ (= 開けなければ uvicorn は中で exit する)。 /file/open が回し始める
        files_routes.page_listening = True


async def _serve_pages(server: _PageServer, port: int) -> None:
    try:
        await server.serve()
    except SystemExit:
        # uvicorn は待ち受けを開けないと exit する (= port が塞がっている)。 本体の backend は止めない。
        logger.error("page origin: could not listen on 127.0.0.1:%d; pages open sandboxed", port)
    finally:
        files_routes.page_listening = False


def _start_page_server() -> tuple[_PageServer, asyncio.Task] | None:
    """config に page_origin が在る時だけ、 その port で folder の file を配り始める。"""
    origin = page_origin()
    if origin is None:
        return None
    folder, port = origin
    server = _PageServer(uvicorn.Config(
        files_routes.page_app, host="127.0.0.1", port=port, ws="none", lifespan="off", log_config=None,
    ))
    logger.info("page origin: serving %s on 127.0.0.1:%d", folder, port)
    return server, asyncio.create_task(_serve_pages(server, port))


async def _uploads_tmp_gc_loop(interval_sec: float = 3600.0) -> None:
    """1 時間ごとに uploads/tmp を sweep する軽量 GC タスク。"""
    while True:
        await asyncio.sleep(interval_sec)
        try:
            _prune_uploads_tmp()
        except Exception:
            logger.exception("uploads tmp gc failed")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 起動: 古い tmp ファイル / 大きすぎるエラーログの掃除 + 各種 background task 起動

    # First of all, since everything below opens files.
    open_files.raise_open_file_limit()

    # 起動時 sanity check (= backend-F-67): 重要な設定 / path の欠落を log に固定。
    # 失敗しても起動は続ける (= 個人運用、 ログを見て直す前提)。
    try:
        validate_runtime_paths()
        ok, reason = rate_limits_log_health()
        if ok:
            logger.info("rate-limits log: %s", reason)
        else:
            logger.warning("rate-limits log check: %s", reason)
    except Exception:
        logger.exception("startup sanity check failed")

    # Memos an earlier version kept in one folder move to each tab's own place (once; later starts find none).
    try:
        memo_migration.migrate_memos(LEGACY_NOTES_DIR)
    except Exception:
        logger.exception("memo migration failed")

    # The messages kept while a window was open (= `permission_window/window_hold.py`) are read from their file: the patrol of
    # the detector releases or drops them from its first look.
    window_hold.load()

    # The launches typed before the last stop and not announced yet are read back at once (= a send meanwhile is held
    # behind them, not typed into a pane that is still starting); the panes are looked at afterwards, off the loop.
    launch_check_task = None
    try:
        restored_launches = input_ready.restore_launch_marks()
        if restored_launches:
            launch_check_task = asyncio.create_task(first_message.settle_restored_launches(restored_launches))
    except Exception:
        logger.exception("reading the launch marks failed")

    # Child and fork tabs get no top page of their own; the ones an earlier version made go while untouched.
    try:
        child_folder.clear_derived_pages()
    except Exception:
        logger.exception("clearing the top pages of child and fork tabs failed")

    # tmux server の status bar を全 session で OFF にする (= 端末画面下の緑バー除去)。
    # `-g` でサーバ全体に効くので、 既存 session も新規 session も等しく status off。
    # tmux 未起動 / 未インストール時は黙って失敗させる。
    if pty_runner.USE_TMUX_WRAP:
        try:
            import subprocess as _sp
            _sp.run(
                [*pty_runner.tmux_base_argv(), "set-option", "-g", "status", "off"],
                check=False, timeout=2,
                stdout=_sp.DEVNULL, stderr=_sp.DEVNULL,
            )
        except Exception:
            logger.debug("tmux status off failed", exc_info=True)

    # 常時 tail: PWA 接続有無に関係なく全 sid の JSONL を監視して、 AskUserQuestion /
    # stop_reason 異常を Web Push に流す (= jsonl_routes SSE 経路と独立)。
    blocker_monitor_task = asyncio.create_task(jsonl_routes.monitor_all_sessions_loop())

    # JSONL watcher: ~/.claude/projects/ を fsevents で監視して、 各 PWA session の
    # claude プロセスが書く JSONL を backend mem に確定保持する。
    jsonl_watcher.start_watcher()
    # 既存 tmux session (= backend 再起動跨ぎ) の claude プロセスを registry に登録。
    # 一斉 create_task すると session 数 × 16 回の pgrep/ps subprocess が起動直後に殺到する
    # ので、 各 sid を順次 stagger (= 0.2s 間隔) で起こす。

    async def _staggered_register():
        for sid in list(sessions_meta.keys()):
            asyncio.create_task(pty_discover.register_claude_when_ready(sid))
            await asyncio.sleep(0.2)

    asyncio.create_task(_staggered_register())

    # uploads/tmp: 起動時 sweep + 1 時間ごとの定期 GC (= 無停止運用でも溜め続けない)
    _prune_uploads_tmp()
    uploads_gc_task = asyncio.create_task(_uploads_tmp_gc_loop())

    # サスティナビリティ整備: stale tmux session kill / 古い JSONL 削除 / statusline map
    # cleanup を起動時に 1 回 + 24 時間ごとに実行 (= 放置すると無限蓄積する分の自動整理)。
    try:
        startup_summary = maintenance.run_all_maintenance()
        logger.info("startup maintenance: %s", startup_summary)
    except Exception:
        logger.exception("startup maintenance failed")
    maintenance_task = asyncio.create_task(maintenance.maintenance_loop())

    # 自動の入れ替え: 設定に条件を書いた agent のタブを見回り、 条件が立ったら締めを頼む
    # (= `backend/rollover/rollover.py`。 条件の無い agent のタブには何もしない)。
    rollover_task = asyncio.create_task(rollover.rollover_loop())

    # 眠り: 設定に `sleep` を書いた agent の静かなタブの claude を終わらせ、 同じ会話で起こせる形にする
    # (= `backend/sleep/`。 設定の無い agent のタブには何もしない)。
    sleep_task = asyncio.create_task(sleep.sleep_loop())
    # 眠りの逼迫: メモリの判定を 15 秒おきに読み、 機械が逼迫している間は静かなタブを 1 本ずつ眠らせる (= `backend/sleep/memory_watch.py`)。
    # 眠りの見回りの周が長くなっても止まらないよう、 周の外に置く。
    memory_task = asyncio.create_task(sleep.memory_loop())

    # 温め: 設定に `warm` を書いた agent の黙ったタブに、 cache が切れる前に短い 1 通を打つ (= `backend/cache_warm/`)。
    warm_task = asyncio.create_task(cache_warm.warm_loop())

    # 口座の逃げ先: 設定に `fallback` を書いた口座のタブを、 使用率が線に届いた間だけ逃げ先の口座で動かす
    # (= `backend/account_fallback/`)。 眠っているタブと、 claude の居ない会話を持つタブは、 開き直す時に移す。 設定の無い口座のタブには何もしない。
    account_fallback.warn_unusable()
    session_resolver.register_wake_hook(new_conversation_account.move_before_reopen)
    session_resolver.register_spawn_hook(new_conversation_account.settle_before_spawn)
    fallback_task = asyncio.create_task(account_fallback.fallback_loop())

    # 口座の止める線: 設定に `hold` を書いた口座のタブを、 7 日の使用率が線に届いた間だけ区切りで止める
    # (= `backend/account_hold/`)。 続けるのは操作者が画面から行い、 自動では再開しない。
    account_hold.warn_unusable()
    hold_task = asyncio.create_task(account_hold.hold_loop())

    # 上限が戻った時の続き: 上限で止まったタブに、 戻ったら続けての連絡を 1 通送る (= `backend/limit_resume/`)。
    resume_task = asyncio.create_task(limit_resume.resume_loop())

    # API の誤りで切れたターンの続き: 一時の誤りでターンが終わったタブに、 続けての連絡を送る。 続かなければ親か操作者へ
    # 1 回知らせる (= `backend/error_resume/`)。
    error_resume_task = asyncio.create_task(error_resume.resume_loop())

    # 止まった子: 報告せずに入力待ちで止まった子のタブがあれば、 親のタブへ 1 通知らせる (= `backend/child_watch/`)。
    child_watch_task = asyncio.create_task(child_watch.watch_loop())

    # 票の判定が無いうちに境界の外の置き場へ書かれ、 そこに置けない中身を持つ票を、 開いたタブの置き場へ 1 回だけ移す
    # (= `backend/tickets/ticket_relocate.py`)。 移せない票は log に名前を出して残す。
    ticket_relocate_task = asyncio.create_task(ticket_relocate.relocate_on_start())
    # 閉じていない票を Deck の行へ 1 回だけ移す。 設定 `deck_move_tickets_on_start` が true で、 移しの済みの印が無い時だけ動き、
    # 票の置き場の移しが終わってから始める (= `backend/deck/doors/ticket_mover.py`)。
    ticket_move_task = asyncio.create_task(deck_ticket_mover.move_on_start(after=ticket_relocate_task))

    # Deck: the day's copy of each book, and the patrol that sends again the notices still owed to tabs (= `backend/deck/loops.py`).
    # A machine with no declaration of a book gets that of `personal` (= `backend/deck/store/default_declaration.py`), before the loops read them.
    deck_default_declaration.place_default_declaration()
    # The standing rows of a tier whose agent this machine does not have and that nobody touched (the tests of an earlier client made
    # them in a real book) are hidden once; the day's copy is made first (= `backend/deck/doors/stray_standing.py`).
    stray_standing_task = asyncio.create_task(deck_stray_standing.hide_on_start())
    # The tier ids a child tab wrote with the child agent's id (`agent_sub:tiers/X`) take the id of the parent agent, after the strays
    # are hidden, since both write the same books (= `backend/deck/doors/child_agent_tiers.py`).
    child_agent_tiers_task = asyncio.create_task(deck_child_agent_tiers.rewrite_on_start(after=stray_standing_task))
    # The move of a book of the other machine into a book here, once for each setting `deck_merge_from`, after the writes above (= `backend/deck/doors/merge_on_start.py`).
    deck_merge_task = asyncio.create_task(deck_merge_on_start.watch(after=child_agent_tiers_task))
    deck_tasks = [*deck_loops.start_loops(), asyncio.create_task(deck_book_parties.warm_declared()), deck_merge_task]

    # The load line: measure the machine every interval of its settings, decide its state and write the state file;
    # above the line tell the tabs that own long heavy runs, under it wake the stopped tabs one at a time
    # (= `backend/machine_load/load_watch.py`).
    load_watch_task = asyncio.create_task(load_watch.watch_loop())

    # 声の engine: 設定に `voice.engine_service` を書いた agent の engine を、 声が開いたら起こし、 使わなくなったら
    # 止める (= `backend/engine_wake/`。 設定の無い engine は常駐に任せる)。
    engine_wake_task = asyncio.create_task(engine_wake.wake_loop())

    # 階層のタブ: `tier_tabs: true` の agent の folder を見回り、 まだタブを立てたことの無い階層にタブを立てて
    # 起動する (= `backend/tier_tabs/tier_tabs.py`。 設定の無い agent には何もしない)。
    tier_tabs_task = asyncio.create_task(tier_tabs.tier_tabs_loop())

    # API tabs: follow the record files of `api_tabs`, the tab list files of `api_tab_sources` and the spend files of
    # `api_accounts`, and stream the rows added to the screens that subscribed (= `backend/api_tabs/`; its table is not
    # the Claude tabs' table, so no other patrol reaches it; nothing happens when the configuration declares none). The
    # sources are read once here, so that the first list already has their tabs.
    api_tabs.sources.look(api_tabs.current_table().source_paths())
    api_tabs.current_table()
    api_tabs_task = asyncio.create_task(api_tabs.api_tab_stream_loop())

    # 別の機械: 設定した相手が答えるかを見張り、 答えない間に預かった連絡を、 戻った回に届ける
    # (= `backend/peers/`。 相手の設定が無くても、 預かったまま古くなった連絡の始末はする)。
    # 届けている途中だった連絡の id は、 その届けごと process と一緒に消えたので忘れる。
    try:
        forget_in_flight()
    except Exception:
        logger.exception("forgetting the message ids in flight failed")
    peer_task = asyncio.create_task(peers.peer_loop())
    # What `tabs report` and `tabs send` kept while this backend did not answer: delivered 30 s after the start (= after
    # `forget_in_flight`, so that no id of a dead delivery blocks one) and every 30 s (`backend/cli_spool/`).
    cli_spool_task = asyncio.create_task(spool_patrol.spool_loop())

    # ページの origin: 設定した folder の HTML を、 sandbox を外して別の port から配る (= 設定が無ければ立てない)。
    page_server = _start_page_server()

    # tmux pane に「入力待ち」 (= subprocess prompt / TUI 選択肢 / bypass 下の思わぬ待機)
    # が発生したら SSE で chip UI + Web Push で通知する。 全 session 500ms poll。
    from backend.terminal.prompt_detector_loop import prompt_detector_loop
    prompt_detector_task = asyncio.create_task(prompt_detector_loop())

    # 止まった backend の報告: event loop が止まったら全 thread の stack を log の folder に書く
    # (= `backend/observability/loop_stall.py`)。
    loop_stall_task = asyncio.create_task(loop_stall_watch(LOG_DIR))
    served_names_task = asyncio.create_task(_served_names.refresh_loop())

    # tmux server 強靭化 (= exit-empty off + 番兵 session)。 起動直後に一度固定して
    # おくことで、 最初の PTY spawn を待たずに「session 全滅 → server 死 → 次の attach
    # が claude --resume 一斉再走」 のカスケードを封じる (= 2026-07-13 resume storm)。
    from backend.terminal.runner import USE_TMUX_WRAP, ensure_tmux_resilience
    if USE_TMUX_WRAP:
        ensure_tmux_resilience()

    # backend.error.log / backend.access.log は RotatingFileHandler で自動 rotate。
    # launchd の StandardOutPath (= backend.log) / StandardErrorPath (= backend.boot.log) は
    # launchd 管理で rotate されないので起動時に上限超過を切る (= app の rotate 系とは別ファイル)。
    for _log_name in ("backend.log", "backend.boot.log"):
        _truncate_if_oversized(LOG_DIR / _log_name, LOG_MAX_BYTES)

    # A stream with no end, an ask waiting for its answer and a message waiting for its tab hold the stop until
    # uvicorn's timeout cancels them: tell them at the signal, since the end of this lifespan only runs after that
    # timeout.
    unified_stream_routes.accept_streams()
    ide_routes.accept_streams()
    turn_waiters.accept_waits()
    accept_work()
    give_back_held = functools.partial(first_message.give_back_held, unified_stream_routes.put_in_streams)
    # The last one wrapped is the first to run: the held messages are told back before the streams end (= `_END` is
    # queued behind what `give_back_held` puts in the queues).
    with on_stop_signal(unified_stream_routes.end_streams), on_stop_signal(ide_routes.end_streams), \
            on_stop_signal(turn_waiters.end_waits), on_stop_signal(end_work), on_stop_signal(give_back_held):
        yield

    # 終了: 常時 tail task + uploads GC task + maintenance task + prompt detector を停止
    blocker_monitor_task.cancel()
    uploads_gc_task.cancel()
    maintenance_task.cancel()
    rollover_task.cancel()
    if launch_check_task is not None:
        launch_check_task.cancel()
    sleep_task.cancel()
    memory_task.cancel()
    warm_task.cancel()
    fallback_task.cancel()
    hold_task.cancel()
    resume_task.cancel()
    error_resume_task.cancel()
    child_watch_task.cancel()
    ticket_relocate_task.cancel()
    ticket_move_task.cancel()
    for _deck_task in deck_tasks:
        _deck_task.cancel()
    load_watch_task.cancel()
    engine_wake_task.cancel()
    tier_tabs_task.cancel()
    api_tabs_task.cancel()
    peer_task.cancel()
    cli_spool_task.cancel()
    prompt_detector_task.cancel()
    loop_stall_task.cancel()
    served_names_task.cancel()
    for _t in (blocker_monitor_task, uploads_gc_task, maintenance_task, rollover_task, sleep_task, memory_task, warm_task, fallback_task,
               hold_task, resume_task, error_resume_task, child_watch_task, ticket_relocate_task, ticket_move_task, stray_standing_task, child_agent_tiers_task, *deck_tasks, load_watch_task, engine_wake_task, tier_tabs_task, api_tabs_task, peer_task, cli_spool_task, prompt_detector_task,
               loop_stall_task, served_names_task):
        try:
            await _t
        except (asyncio.CancelledError, Exception):
            # benign: shutdown path. CancelledError is the expected outcome of cancel(),
            # any other exception during task teardown is swallowed so the rest of the
            # shutdown sequence (pty_runner.shutdown_all + watcher.stop) still runs.
            pass
    if page_server is not None:
        page_server[0].should_exit = True
        await page_server[1]
    deck_open_books.close_all()
    await pty_runner.shutdown_all()
    jsonl_watcher.stop_watcher()


app = FastAPI(lifespan=lifespan)

# ADR-012 observability: W3C traceparent middleware を全 endpoint に適用。
# 受信 request の `traceparent` を ContextVar に set + response header に echo、 全 SSE event /
# log entry が 同 trace_id で結合可能になる。 純 ASGI middleware なので SSE / StreamingResponse
# でも contextvars 伝播が壊れない (= starlette.BaseHTTPMiddleware の既知問題回避)。
from backend.observability.correlation import install as _install_correlation  # noqa: E402
from backend.observability.server_timing import install as _install_server_timing  # noqa: E402
_install_correlation(app)
_install_server_timing(app)

# 誰も扱わなかった失敗は、 code つきの 500 にして traceback を error log に残す。
from backend.observability.unhandled_error import install as _install_unhandled_error  # noqa: E402
_install_unhandled_error(app)

# JSON response の gzip (= 2026-07-27 体感速度)。 携帯 + Tailscale 経由で効く。
# SSE (= text/event-stream) は対象外なのでライブ更新の滞留は起きない (= 詳細は module docstring)。
from backend._internal.compression import install as _install_compression  # noqa: E402
_install_compression(app)

# frontend は backend で配信される設計なので、 通常運用では同一オリジン = CORS 不要。
# config に明示指定があった時だけ middleware を有効化 (= dev で vite から叩く等)。
if _config.CORS_ALLOW_ORIGINS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_config.CORS_ALLOW_ORIGINS,
        allow_methods=["*"],
        allow_headers=["*"],
    )

# Count requests by where they come from, on the main app and the page app. Added last so it is the outermost
# middleware and sees every request, a CORS preflight included.
from backend.observability.request_origin import APP_NAME_MAIN, APP_NAME_PAGE  # noqa: E402
from backend.observability.request_origin import install as _install_request_origin  # noqa: E402
from backend.observability.served_names import ServedNames  # noqa: E402
_served_names = ServedNames()
# Log a request to an operator's door without a credential. Added before the count, which stays the outermost.
from backend.observability.operator_door import install as _install_operator_door  # noqa: E402
_install_operator_door(app, app_name=APP_NAME_MAIN)
_install_operator_door(files_routes.page_app, app_name=APP_NAME_PAGE)
_install_request_origin(app, app_name=APP_NAME_MAIN, names=_served_names,
                        extra_origins=lambda: tuple(_config.CORS_ALLOW_ORIGINS or ()),
                        is_refusing=lambda: _config.REQUEST_ORIGIN_REFUSE)
_install_request_origin(files_routes.page_app, app_name=APP_NAME_PAGE, names=_served_names,
                        is_refusing=lambda: _config.REQUEST_ORIGIN_REFUSE)

@app.get("/healthz", include_in_schema=False)
async def healthz() -> dict:
    # 軽量 liveness probe。 SPA mount より前、 認証なし、 副作用なし。
    # e2e (= playwright webServer の readiness url) + 監視 / LB 互換用。
    return {"ok": True}


app.include_router(account_hold_routes.router)
app.include_router(agent_messages_routes.router)
app.include_router(ask_routes.router)
app.include_router(calendar_events_routes.router)
app.include_router(chat_routes.router)
app.include_router(child_sessions_routes.router)
app.include_router(capacity_routes.router)
app.include_router(machine_load_routes.router)
app.include_router(tab_status_routes.router)
app.include_router(device_routes.router)
app.include_router(extensions_routes.router)
app.include_router(favorites_routes.router)
app.include_router(file_resolve_routes.router)
app.include_router(files_routes.router)
app.include_router(hooks_routes.router)
app.include_router(ide_routes.router)
app.include_router(jsonl_routes.router)
app.include_router(link_preview_routes.router)
app.include_router(notes_routes.router)
app.include_router(permission_window_routes.router)
app.include_router(page_url_routes.router)
app.include_router(pty_routes.router)
app.include_router(restart_routes.router)
app.include_router(rollover_routes.router)
app.include_router(settings_routes.router)
app.include_router(push.router)
app.include_router(subagents_routes.router)
app.include_router(deck_routes.router)
app.include_router(deck_operator_routes.router)
app.include_router(deck_peer_routes.router)
app.include_router(deck_peer_notices_routes.router)
app.include_router(deck_export_routes.router)
app.include_router(deck_merge_map_routes.router)
app.include_router(tickets_routes.router)
app.include_router(remote_run_routes.router)
app.include_router(peer_update_routes.router)
app.include_router(tier_tabs_routes.router)
app.include_router(tier_close_routes.router)
app.include_router(unified_stream_routes.router)
app.include_router(usage_cost_routes.router)
app.include_router(voice_routes.router)
app.include_router(voice_call_routes.router)

# ADR-012 /debug/* (= 3 file 分割: observability / e2e seed / healthcheck)。 localhost +
# Host header allowlist の 2 段防御で外からは触れない (e2e は CPC_E2E env の 3 段目付き)。
# production build でも router を含む (= 開発者の手元 PC で機能)。
from backend.routes import debug as debug_routes  # noqa: E402
from backend.routes import debug_e2e as debug_e2e_routes  # noqa: E402
from backend.routes import debug_healthcheck as debug_healthcheck_routes  # noqa: E402
app.include_router(debug_routes.router)
app.include_router(debug_e2e_routes.router)
app.include_router(debug_e2e_routes.fixture_router)
app.include_router(debug_healthcheck_routes.router)


# --- 静的ファイル配信 (Vite ビルド成果物) ---
from backend._internal.static_files import CacheControlledStaticFiles  # noqa: E402
from backend._common.paths import FRONTEND_DIST  # noqa: E402


if FRONTEND_DIST.exists():
    app.mount(
        "/",
        CacheControlledStaticFiles(directory=str(FRONTEND_DIST), html=True),
        name="frontend",
    )
else:
    # frontend をビルドしてない状態で backend を立てると静的配信が無効、 ブラウザから
    # PWA を開けない (= API だけ生きる)。 起動ログに残して原因特定を早める。
    logging.getLogger(__name__).warning(
        "frontend dist not found at %s; PWA assets will not be served. "
        "Run `cd frontend && pnpm run build`.",
        FRONTEND_DIST,
    )
