#!/usr/bin/env python3
"""cpc retier: move the tiers the client's state holds for one agent to new tiers, after the agent's folders moved
(= `cpc retier --agent-dir <folder> --map <file> [--dry-run] [--port <port>]`; docs/reference/tier-tabs.md).

Reads the map (`retier_map.py`), works out what changes in each state file (`retier_stores.py`), prints it, and unless
`--dry-run` copies each file that changes and writes it. The backend keeps the state in memory and writes it back, so
the command refuses while a backend answers on its port.

Exit codes: 0 = done (or nothing to change) / 2 = refused (a mistake in the arguments or the map, no agent with that
folder, or a backend running).
"""

from __future__ import annotations

import argparse
import os
import socket
import sys
import time
from pathlib import Path

from backend.cli import retier_stores
from backend.cli.retier_map import RetierMap, RetierMapError

#: The backend's port when neither `--port`, `PWA_PORT` nor the checkout's `.env` names one
DEFAULT_PORT = 8765
#: How long to wait for the backend to answer on its port before taking it as stopped
PROBE_TIMEOUT_SEC = 1.0
#: How many moves of each file are shown
SHOWN_MOVES = 3
REPO_ROOT = Path(__file__).resolve().parents[2]
REFUSED = 2


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="cpc retier", description="状態が持つエージェントの階層を、 対応の file で新しい階層へ書き換える")
    parser.add_argument("--agent-dir", required=True, help="エージェントの folder (= 設定の agents.<id>.cwd)")
    parser.add_argument("--map", required=True, help="対応の file (= 1 行に `<古い頭> <新しい頭>`)")
    parser.add_argument("--dry-run", action="store_true", help="変わる物を出すだけで、 写しも書き込みもしない")
    parser.add_argument("--port", type=int, help="動いているかを見る backend の port (= 既定は PWA_PORT、 .env の PORT、 8765)")
    args = parser.parse_args(argv)

    try:
        retier_map = RetierMap.parse(Path(args.map).read_text(encoding="utf-8"))
    except (OSError, RetierMapError) as error:
        return _refuse(f"対応の file を読めません: {error}")
    agent_folder = Path(args.agent_dir).expanduser().resolve()
    config = retier_stores.read_config()
    agents = retier_stores.owner_agents(config, agent_folder)
    if not agents:
        return _refuse(f"設定に、 この folder のエージェントがありません: {agent_folder}")
    port = args.port or _configured_port()
    if not args.dry_run and _answers(port):
        return _refuse(f"backend が port {port} で動いています。 止めてから打ってください (= 動いている backend は状態を書き戻す)")

    changes = retier_stores.plan(agent_folder, retier_map, agents)
    _print_changes(changes, retier_stores.config_lines(config, agent_folder, retier_map, agents), sorted(agents))
    if args.dry_run or not changes:
        return 0
    stamp = time.strftime("%Y%m%d-%H%M%S")
    for folder in retier_stores.backup(changes, stamp):
        print(f"写し: {folder}")
    retier_stores.write(changes)
    print("書きました")
    return 0


def _print_changes(changes: list[retier_stores.FileChange], config_lines: list[tuple[str, str]], agents: list[str]) -> None:
    print(f"エージェント: {', '.join(agents)}")
    for change in changes:
        unknown = f" (うち持ち主のタブを知らない行 {change.unknown_owner_count})" if change.unknown_owner_count else ""
        print(f"{change.path}: {len(change.moves)} 件{unknown}")
        for old, new in change.moves[:SHOWN_MOVES]:
            print(f"  {old} → {new}")
    print(f"計: {len(changes)} file・{sum(len(change.moves) for change in changes)} 件")
    for where, new in config_lines:
        print(f"設定 (手で直す。 この命令は書かない): {where} → {new}")


def _configured_port() -> int:
    if os.environ.get("PWA_PORT", "").isdigit():
        return int(os.environ["PWA_PORT"])
    env_file = REPO_ROOT / ".env"
    for line in env_file.read_text(encoding="utf-8").splitlines() if env_file.is_file() else []:
        name, _, value = line.partition("=")
        if name.strip() == "PORT" and value.strip().isdigit():
            return int(value.strip())
    return DEFAULT_PORT


def _answers(port: int) -> bool:
    """Whether something accepts a connection on the local `port`."""
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=PROBE_TIMEOUT_SEC):
            return True
    except OSError:
        return False


def _refuse(reason: str) -> int:
    print(f"cpc retier: {reason}", file=sys.stderr)
    return REFUSED


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
