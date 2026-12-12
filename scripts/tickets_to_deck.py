#!/usr/bin/env python3
"""Moves the tickets that are not closed into Deck rows, one row for each, and closes each moved ticket with "Deck #<book>#<n> へ移した".

    python3 scripts/tickets_to_deck.py [--dry-run | --apply] [--as <tab id>] [--port <port>]

A dry run (the default) writes nothing and prints what each ticket would become; `--apply` writes. A ticket's row carries the key
`ticket:<id>`, so a run that stopped half way is run again and goes on. The tab that runs it is `--as` (else `PWA_SID`) and the
backend is the one on `--port` (else `PWA_PORT`, else 8765). See `docs/reference/deck.md`, "票から行への移し".
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.ticket_move import (FAILED, SKIP, BackendRefused, DeckBackend, apply_moves, http_call,  # noqa: E402
                                 outcome_lines, plan_moves, plan_table)

DEFAULT_PORT = "8765"
EXIT_LEFT_OPEN = 1


def main(argv: list[str], *, call=None) -> int:
    """Run the move. → 0 when every open ticket is (or would be) moved, 1 when some stay open, 2 for a wrong command line."""
    options = _options(argv)
    tab = options.tab or os.environ.get("PWA_SID", "")
    if not tab:
        print("tickets_to_deck: 実行するタブの id (--as か PWA_SID) がありません", file=sys.stderr)
        return 2
    port = options.port or os.environ.get("PWA_PORT", DEFAULT_PORT)
    backend = DeckBackend(call or http_call(f"http://127.0.0.1:{port}"), tab)
    try:
        plans = plan_moves(backend)
    except BackendRefused as refused:
        print(f"tickets_to_deck: 票を読めませんでした: {refused.reason}", file=sys.stderr)
        return EXIT_LEFT_OPEN
    print(plan_table(plans))
    left = sum(plan.action == SKIP for plan in plans)
    if options.apply:
        outcomes = apply_moves(backend, plans)
        print("\n" + outcome_lines(outcomes))
        left = sum(outcome.result in (FAILED, SKIP) for outcome in outcomes)
    return EXIT_LEFT_OPEN if left else 0


def _options(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Move the open tickets into Deck rows.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="write nothing and print the table (the default)")
    mode.add_argument("--apply", action="store_true", help="make the rows and close the tickets")
    parser.add_argument("--as", dest="tab", default="", help="the tab that runs the move (default: PWA_SID)")
    parser.add_argument("--port", default="", help="the backend's port (default: PWA_PORT, else 8765)")
    return parser.parse_args(argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
