"""Move the tickets that sit outside every boundary but hold what may not be kept there into the place the guard names for
them. Such a ticket was written while the guard's judgements of the tickets were not configured (= nothing judged where
it went or what went in). Run once when the backend starts, after which every ticket is judged as it is written.
Called by `main.py`.

A ticket is judged by its file's lines as they are written (= with the names and tiers of the tabs that wrote them, not
only the texts the guard judges when a line is added), and moved to the place the guard gives for the tab that opened
it, as when it was opened. A ticket the guard cannot place, or that does not fit the place it gives, stays where it is
and is named in the log, for a person to decide.

The judgements that cannot change on their own are remembered (`relocate_memory.py`), so the next start leaves those
tickets alone and the log names a stay once. The tickets left are judged `READ_PARALLEL` at a time, each remembered as soon
as it is judged.
"""
from __future__ import annotations

import asyncio
import logging
import shutil
import time
from collections.abc import Collection
from pathlib import Path
from typing import NamedTuple

from fastapi import HTTPException

from backend._common import config as _config
from backend._common import paths, state
from backend._internal.stop_signal import BackendStopping
from backend.tickets import guard_command, relocate_memory, ticket_checks, ticket_entry, ticket_file, ticket_index, ticket_places

logger = logging.getLogger(__name__)

#: Why a ticket stays, by the code its judgement ended in (= the log's sentence after `stays:`)
STAYS_REASONS = {
    relocate_memory.OPENER_REMOVED: "its opener is not in the tab list (= the tab was removed)",
    relocate_memory.OUTSIDE_BOUNDARY: "its opener's place is outside every boundary",
    relocate_memory.PLACE_SPLIT: "what its opener has read does not fit one place",
    relocate_memory.NOT_FIT: "it does not fit its opener's place either",
    relocate_memory.JUDGE_FAILED: "the guard did not give an answer",
}


class Outcome(NamedTuple):
    """How the judgement of one ticket ended: its code, and what the log adds to it (the place moved to, or why the judgement
    failed)."""

    code: str
    detail: str = ""


def _raw_text(folder: Path, ticket: str) -> str:
    try:
        return ticket_file.path_of(folder, ticket).read_text(encoding="utf-8")
    except OSError:
        return ""


async def _fits(folder: Path, text: str, typed_in_tab: str | None = None) -> bool | None:
    """Whether `text` may be kept in `folder` (= the guard's write judgement, with the operator's words counted as typed in
    `typed_in_tab` when given). None when the judgement could not run (= not the same as False, which is an answer)."""
    typed_in = ticket_checks.session_of(typed_in_tab) if typed_in_tab else ""
    result = await guard_command.run_command(_config.TICKET_WRITE_CHECK, {"place": str(folder), "typed_in": typed_in}, text)
    return None if result.status not in (0, 1) else result.status == 0


def _typed_in(entries: list[dict]) -> str | None:
    """The tab where the operator typed the words the ticket quotes (= its `operator` line), or None."""
    return next((entry.get("typed_in") for entry in entries
                 if entry.get("kind") == ticket_entry.OPERATOR and isinstance(entry.get("typed_in"), str)), None)


def _move(ticket: str, source: Path, folder: Path) -> bool:
    """Move the ticket's file into `folder` and point its row there, both under the ticket's lock. → False when the
    ticket was moved or changed place meanwhile."""
    with ticket_file.lock_for(ticket), ticket_index.locked():
        row = ticket_index.get(ticket)
        if row is None or row.place_key != ticket_places.outside_key():
            return False
        target = ticket_file.path_of(folder, ticket)
        if target.exists():
            return False
        folder.mkdir(parents=True, exist_ok=True)
        shutil.move(str(ticket_file.path_of(source, ticket)), str(target))
        ticket_index.put(ticket, row._replace(place_key=ticket_places.remember(folder)))
    return True


async def _relocate_one(ticket: str, opener: str, raw: str) -> Outcome:
    """Judge and, when it must, move one ticket kept outside every boundary, whose file reads `raw`."""
    outside = paths.TICKETS_DIR
    if not raw:
        return Outcome(relocate_memory.NO_FILE)
    fits_outside = await _fits(outside, raw)
    if fits_outside is None:
        return Outcome(relocate_memory.JUDGE_FAILED, "the write judgement could not run")
    if fits_outside:
        return Outcome(relocate_memory.FITS)
    if opener not in state.sessions_meta:
        return Outcome(relocate_memory.OPENER_REMOVED)
    typed_in = _typed_in(ticket_entry.parse_lines(raw))
    try:
        folder = await ticket_checks.decide_place(opener, typed_in)
    except HTTPException as error:
        code = error.detail.get("code")
        return Outcome(relocate_memory.PLACE_SPLIT if code == "ticket_place_split" else relocate_memory.JUDGE_FAILED, str(code))
    if folder == outside or not folder.parent.is_dir():
        return Outcome(relocate_memory.OUTSIDE_BOUNDARY)
    fits_there = await _fits(folder, raw, typed_in)
    if fits_there is None:
        return Outcome(relocate_memory.JUDGE_FAILED, "the write judgement could not run")
    if fits_there is False:
        return Outcome(relocate_memory.NOT_FIT)
    if not _move(ticket, outside, folder):
        return Outcome(relocate_memory.CHANGED_MEANWHILE)
    return Outcome(relocate_memory.MOVED, f"to place {ticket_places.key_of(folder)}")


async def _places() -> list[Path]:
    """The folders a ticket may be kept in, for the fingerprint of the rules (= none when the guard does not name them)."""
    try:
        return await ticket_checks.list_places()
    except HTTPException:
        return []


class _Run:
    """What one run of the start's judging holds: the rows remembered so far, the code each judgement of this run ended in, and
    the log of each judgement. The judgements run on one event loop and take their results in without awaiting, so the rows
    have no lock."""

    def __init__(self, remembered: dict[str, dict], now: float) -> None:
        self.remembered, self.now = remembered, now
        self.codes: dict[str, str] = {}

    def record(self, ticket: str, key: relocate_memory.Key, outcome: Outcome) -> None:
        """Take a judgement in: remember it when its code is remembered (a row of an earlier judgement goes otherwise), write the
        remembered rows, and log it."""
        previous = self.remembered.get(ticket)
        self.codes[ticket] = outcome.code
        if relocate_memory.is_remembered(outcome.code):
            self.remembered[ticket] = relocate_memory.row_of(outcome.code, key, self.now)
        else:
            self.remembered.pop(ticket, None)
        self.save()
        self._log(ticket, outcome, previous)

    def forget_but(self, tickets: Collection[str]) -> None:
        """Drop the remembered rows of every ticket that is not among `tickets` (= it left the tickets outside every boundary),
        and write the rest."""
        self.remembered = {ticket: row for ticket, row in self.remembered.items() if ticket in tickets}
        self.save()

    def save(self) -> None:
        """Write the remembered rows; a failure to write is a warning, since the judgement itself was made."""
        try:
            relocate_memory.save(self.remembered)
        except OSError as error:
            logger.warning("ticket relocate: the remembered judgements could not be written: %s", error)

    def _log(self, ticket: str, outcome: Outcome, previous: dict | None) -> None:
        """A stay is a warning when it is new, or its code is not the remembered one (= a judgement made again for the same code
        is info); a move is info; what changed nothing is not logged."""
        if outcome.code == relocate_memory.MOVED:
            logger.info("ticket relocate: %s moved %s", ticket, outcome.detail)
        elif outcome.code in STAYS_REASONS:
            reason = STAYS_REASONS[outcome.code] + (f" ({outcome.detail})" if outcome.detail else "")
            is_news = outcome.code == relocate_memory.JUDGE_FAILED or previous is None or previous["code"] != outcome.code
            logger.log(logging.WARNING if is_news else logging.INFO, "ticket relocate: %s stays: %s", ticket, reason)


async def _judge_all(run: _Run, targets: list[tuple[str, str, str, relocate_memory.Key]]) -> None:
    """Judge `targets` (ticket, opener, file text, key) `READ_PARALLEL` at a time into `run`. A stop of the backend ends the
    judging after the tickets judged so far are remembered, and is raised."""
    gate = asyncio.Semaphore(ticket_checks.READ_PARALLEL)
    stops: list[BackendStopping] = []

    async def judge(ticket: str, opener: str, raw: str, key: relocate_memory.Key) -> None:
        async with gate:
            if stops:
                return
            try:
                outcome = await _relocate_one(ticket, opener, raw)
            except BackendStopping as stop:
                stops.append(stop)
                return
            except Exception as error:
                logger.exception("ticket relocate: %s could not be judged; the next ticket is judged", ticket)
                outcome = Outcome(relocate_memory.JUDGE_FAILED, type(error).__name__)
            run.record(ticket, key, outcome)

    await asyncio.gather(*(judge(*target) for target in targets))
    if stops:
        raise stops[0]


async def relocate_outside_tickets() -> dict[str, str]:
    """Judge every ticket kept outside every boundary that is not remembered (as it is now), and move each that may not stay
    there. Nothing is done without the guard's place and write judgements. → the code each ticket judged ended in, by id."""
    if not (_config.TICKET_PLACE_CHECK and _config.TICKET_WRITE_CHECK):
        return {}
    now = time.time()
    rule = relocate_memory.rule_of(_config.TICKET_PLACE_CHECK, _config.TICKET_WRITE_CHECK, await _places())
    remembered, problems = relocate_memory.load(now)
    for problem in problems:
        logger.info("ticket relocate: %s", problem)
    run = _Run(remembered, now)
    outside = {ticket: row.opener for ticket, row in ticket_index.rows().items() if row.place_key == ticket_places.outside_key()}
    kept: list[str] = []
    targets: list[tuple[str, str, str, relocate_memory.Key]] = []
    for ticket, opener in outside.items():
        raw = _raw_text(paths.TICKETS_DIR, ticket)
        key = relocate_memory.key_of(raw, rule, opener)
        row = remembered.get(ticket)
        if row is not None and relocate_memory.holds(row, key, now):
            kept.append(row["code"])
        else:
            targets.append((ticket, opener, raw, key))
    await _judge_all(run, targets)
    if outside:
        # a ticket that left the list outside (= moved, or gone) is forgotten, only when every ticket on it was judged
        run.forget_but(outside)
    kept_codes = ", ".join(f"{code} {kept.count(code)}" for code in sorted(set(kept), key=lambda code: (-kept.count(code), code)))
    logger.info("ticket relocate: %d kept from earlier judgements%s; %d judged", len(kept), f" ({kept_codes})" if kept else "",
                len(targets))
    return run.codes


async def relocate_on_start() -> None:
    """`relocate_outside_tickets` as the backend's start runs it, beside the other work: a failure is logged and the
    backend goes on. A stop of the backend in the middle is no failure: it ends the judging quietly, before the ticket
    being judged moves, and the next start judges the tickets left."""
    try:
        await relocate_outside_tickets()
    except BackendStopping:
        logger.info("ticket relocate: the backend is stopping; the next start judges the tickets left")
    except Exception:
        logger.exception("ticket relocate failed")
