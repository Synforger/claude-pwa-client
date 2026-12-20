#!/usr/bin/env python3
"""cpc retier: move the tiers the client holds for one agent to new tiers, when the agent's folders are renamed
(= `cpc retier --agent-dir <folder> --map <file> [--dry-run] [--deck-only] [--stopped] [--label <name>] [-- <command> ...]`;
docs/reference/tier-tabs.md).

Stops the resident backend (it holds the state in memory and would write it back), runs the command after `--` that
renames the folders, works out what changes (`retier_plan.py`), copies each file and writes it (`retier_changes.py`),
and starts the backend again (`retier_service.py`). The backend is started again on every way out. With `--stopped` the
caller has stopped it and starts it. `--dry-run` only reads. `--deck-only` changes the Deck books alone, for folders that
were renamed already (= the other places are moved, or are not to be).

What it prints is counts: no path, tier or mark, since a tier's name may be one that must not reach a terminal or a log.

Exit codes: 0 = done (or nothing to change) / 2 = refused, nothing written / 1 = failed while writing and put back from
the copies, or the backend did not start again.
"""

from __future__ import annotations

import argparse
import signal
import subprocess
import sys
import time
from pathlib import Path

from backend._common import paths
from backend.cli.backend_port import backend_port
from backend.cli.body_file import BodyFileUnreadable, read_body_file
from backend.cli import retier_changes, retier_plan, retier_service
from backend.cli.retier_map import RetierMap, RetierMapError

DONE = 0
FAILED = 1
REFUSED = 2
#: The signals that would end the process with the backend stopped; each is turned into an interrupt
ENDING_SIGNALS = (signal.SIGTERM, signal.SIGHUP)


def main(argv: list[str]) -> int:
    own, move_command = (argv[:argv.index("--")], argv[argv.index("--") + 1:]) if "--" in argv else (argv, [])
    args = _arguments(own)
    try:
        retier_map = RetierMap.parse(read_body_file(Path(args.map)))
    except RetierMapError as error:
        return _refuse(f"対応の file を読めません: {error}")
    except BodyFileUnreadable:
        # 文は path を含むので出さない (= この命令は path や階層を端末へ出さない)
        return _refuse("対応の file を読めません (file が無い・権限が無い・UTF-8 の文字ではない、 のどれかです)")
    agent_folder = Path(args.agent_dir).expanduser().resolve()
    try:
        agents = retier_plan.owner_agents(retier_plan.read_settings(), agent_folder)
    except (OSError, ValueError) as error:
        return _refuse(f"設定を読めません ({type(error).__name__})")
    if not agents:
        return _refuse("設定に、 この folder を cwd に持つエージェントがありません")

    if args.deck_only and move_command:
        return _refuse("--deck-only は folder を移す命令と一緒に使えません (= folder は改名した後です)")
    if args.dry_run:
        try:
            _report(retier_plan.build_plan(agent_folder, retier_map, deck_only=args.deck_only))
        except Exception as error:  # noqa: BLE001 - a traceback would print the tiers it was reading
            return _refuse(f"状態を読めません ({type(error).__name__})")
        _say("見ただけです (何も書いていません)")
        return DONE

    services = retier_service.backend_agents(args.label)
    if args.label and not services:
        return _refuse("--label の名前の LaunchAgent がありません")
    if args.stopped:
        ports = [service.port for service in services if service.port] or [backend_port()]
        for port in ports:
            if retier_service.answers(port):
                return _refuse(f"backend が port {port} で動いています。 止めてから打ってください")
        return _move(agent_folder, retier_map, move_command, args.deck_only)

    if len(services) != 1:
        return _refuse(f"backend の常駐が {len(services)} 本見つかりました。 --label <LaunchAgent の名前> で指してください")
    service = services[0]
    if service.port is None:
        return _refuse("常駐の引数に --port がありません。 自分で止めて --stopped で打ってください")
    if service.platform_root and Path(service.platform_root).expanduser().resolve() != paths.PLATFORM_ROOT:
        return _refuse("この命令の AGENT_PLATFORM_ROOT が常駐の物と違います (= 別の置き場の状態を書き換えてしまいます)")
    return _with_backend_stopped(service, agent_folder, retier_map, move_command, args.deck_only)


def _arguments(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="cpc retier", description="client が持つエージェントの階層を、 対応の file で新しい階層へ書き換える",
        epilog="`--` の後に書いた命令は、 backend を止めた後、 書き換える前に流します (= folder を移す命令)")
    parser.add_argument("--agent-dir", required=True, help="エージェントの folder (= 設定の agents.<id>.cwd)")
    parser.add_argument("--map", required=True, help="対応の file (= 1 行に `<古い頭> <新しい頭>`)")
    parser.add_argument("--dry-run", action="store_true", help="変わる物の数を出すだけで、 止めも書きもしない")
    parser.add_argument("--deck-only", action="store_true",
                        help="Deck の帳面だけを書き換える (= folder は改名済みで、 ほかの置き場には触らない)")
    parser.add_argument("--stopped", action="store_true", help="呼び手が backend を止めている (= 止めない・起こさない)")
    parser.add_argument("--label", help="backend の LaunchAgent の名前 (= 既定は、 この checkout を動かす 1 本)")
    return parser.parse_args(argv)


def _with_backend_stopped(service: retier_service.LaunchAgent, agent_folder: Path, retier_map: RetierMap,
                          move_command: list[str], deck_only: bool) -> int:
    """Stop the backend, move, and start it again whatever happened in between."""
    previous = {number: signal.signal(number, _interrupt) for number in ENDING_SIGNALS}
    status = FAILED
    try:
        _say("backend を止めます")
        if not retier_service.stop(service):
            status = _refuse("backend が止まりません。 何も書いていません")
        elif retier_service.answers(service.port):
            status = _refuse(f"止めた後も port {service.port} が答えます。 何も書いていません")
        else:
            status = _move(agent_folder, retier_map, move_command, deck_only)
    finally:
        started = retier_service.start(service)
        if started:
            _say("backend を起こしました")
        else:
            _say(f"backend を起こせませんでした。 launchctl bootstrap gui/$(id -u) {service.plist} を打ってください")
        for number, handler in previous.items():
            signal.signal(number, handler)
    return status if started else FAILED


def _move(agent_folder: Path, retier_map: RetierMap, move_command: list[str], deck_only: bool) -> int:
    """With the backend stopped: run the command that renames the folders, then copy and write what changes."""
    if move_command:
        _say("移す命令を流します")
        try:
            code = subprocess.run(move_command, check=False).returncode
        except OSError as error:
            return _refuse(f"移す命令を始められません ({type(error).__name__})。 何も書いていません")
        if code != 0:
            return _refuse(f"移す命令が失敗しました (exit {code})。 状態は何も書いていません")
    try:
        plan = retier_plan.build_plan(agent_folder, retier_map, deck_only=deck_only)
    except Exception as error:  # noqa: BLE001 - a traceback would print the tiers it was reading
        return _refuse(f"状態を読めません ({type(error).__name__})。 何も書いていません")
    _report(plan)
    if not plan.changes:
        _say("書き換える物はありません")
        return DONE
    stamp = time.strftime("%Y%m%d-%H%M%S")
    try:
        copies = retier_changes.backup(plan.changes, stamp)
    except OSError as error:
        return _refuse(f"控えを取れません ({type(error).__name__})。 何も書いていません")
    _say(f"控え: 状態の置き場の backups/retier-{stamp}/ (境界の票は、 その tickets/_backups/retier-{stamp}/)")
    try:
        retier_changes.apply(plan.changes)
    except BaseException as error:
        left = retier_changes.restore(copies)
        outcome = f"戻せなかった file が {left} 本あります。 控えから戻してください" if left else "控えから戻しました"
        _say(f"書き換えの途中で失敗しました ({type(error).__name__})。 {outcome}")
        if not isinstance(error, Exception):
            raise
        return FAILED
    _say("書きました")
    return DONE


def _report(plan: retier_plan.Plan) -> None:
    _say(f"エージェント: {plan.agent_count} 体")
    for name, count in plan.counts.items():
        apart = ""
        if name == "票の行の階層" and plan.unknown_owner_count:
            apart = f" (うち持ち主のタブを知らない行 {plan.unknown_owner_count})"
        _say(f"{name}: {count} 件{apart}")
    for fold in plan.deck_folds:
        _say(f"Deck で畳む常設の行: {fold}")
    _say(f"計: {sum(plan.counts.values())} 件・file {len(plan.changes)} 本")
    if plan.unknown_mark_count:
        _say(f"段の分からない印 {plan.unknown_mark_count} 本 (そのまま)")
    if plan.conflict_count:
        _say(f"新しい鍵に別の値があるので変えなかった行: {plan.conflict_count} 件 (設定を手で直してください)")
    if plan.unserved_page_count:
        _say(f"移した後に配られなくなるページ: {plan.unserved_page_count} 本 "
             "(設定の page_origin.folders の * を含む行に、 新しい形の行を足してください)")


def _interrupt(number: int, _frame: object) -> None:
    raise KeyboardInterrupt(number)


def _say(line: str) -> None:
    # flushed, so that the lines stay in order with those of the command that moves the folders
    print(line, flush=True)


def _refuse(reason: str) -> int:
    print(f"cpc retier: {reason}", file=sys.stderr, flush=True)
    return REFUSED


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
