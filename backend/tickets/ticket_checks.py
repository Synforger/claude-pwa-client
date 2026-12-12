"""The guard's judgements the tickets rest on, each one a command the configuration names (a key that is not there means
no judgement, as with `agent_message_check`):

- `ticket_place_check`: where a ticket opened by this tab is kept (the folder of its `tickets/`)
- `ticket_places_check`: every folder a ticket may be kept in
- `ticket_write_check`: whether a text may be added to the ticket kept in a place
- `ticket_covers_check`: whether a tab may read what is kept in a place, asked where no text of the ticket is judged: when a
  ticket is passed (both tabs) and when the operator's answer is typed into the holder
- `ticket_read_check`: whether a tab may read one line of a ticket, and the name and tier of the tab that wrote it

On a machine whose messages the guard judges (`agent_message_check`), a key left out is not "no judgement": what it
guards is refused (`ticket_check_missing`), since a ticket would otherwise carry, unjudged and outside every boundary,
what a message could not.

A session is told to the guard as the tab's Claude conversation (the name of its record), as a message is; a tab with no
conversation yet is a `tier-tab:<id>` that has read nothing. Called by `ticket_service.py` and `ticket_places.py`.
"""
from __future__ import annotations

import asyncio
import logging
import time
from pathlib import Path

from backend._common import config as _config
from backend._common import paths
from backend._common.errors import raise_error
from backend.routes.agent_messages import HIDDEN_SENDER
from backend.terminal.runner import jsonl_path_for_session
from backend.terminal.tab_memo import tier_folder
from backend.tickets import guard_command, ticket_entry

logger = logging.getLogger(__name__)

#: How many lines of one ticket are judged at the same time when it is read
READ_PARALLEL = 8


def _command(key: str) -> list[str]:
    """The guard's command of a judgement (`key` is one of `TICKET_CHECK_KEYS`), or empty for no judgement.
    `ticket_check_missing` when it is left out on a machine whose messages the guard judges."""
    command = getattr(_config, key)
    if not command and _config.AGENT_MESSAGE_CHECK:
        raise_error(503, "ticket_check_missing",
                    f"番人が連絡を判定する機械で、 票の検査コマンド `{key.lower()}` が設定にありません。 設定に書くまで票は扱えません")
    return command


def session_of(tab_id: str) -> str:
    """The tab's conversation as the guard knows it."""
    record = jsonl_path_for_session(tab_id)
    return record.stem if record is not None else f"tier-tab:{tab_id}"


async def decide_place(tab_id: str, typed_in_tab: str | None = None) -> Path:
    """The folder a ticket opened by `tab_id` is kept in; `typed_in_tab` is the tab where the operator typed the words the
    ticket quotes. Without the command, the folder outside every boundary (`paths.TICKETS_DIR`).

    The command prints the folder on its first line. Exit 1 means what the tab has read does not fit one place
    (`ticket_place_split`); any other failure, and a line that is not the path of a folder, is `ticket_place_unknown`."""
    command = _command("TICKET_PLACE_CHECK")
    if not command:
        return paths.TICKETS_DIR
    # the tier's folder is where the tab works, which the guard counts as read even before the conversation read anything
    names = {"session": session_of(tab_id), "typed_in": session_of(typed_in_tab) if typed_in_tab else "",
             "folder": str(tier_folder(tab_id))}
    result = await guard_command.run_command(command, names)
    if result.status == 1:
        raise_error(409, "ticket_place_split",
                    f"このタブが読んだ境界は 1 つの置き場に収まりません。 境界をまたぐ形で頼んでください: {result.reason}")
    first = next((line.strip() for line in result.stdout.splitlines() if line.strip()), "")
    if result.status != 0 or not Path(first).is_absolute():
        raise_error(503, "ticket_place_unknown", f"票の置き場を決められませんでした: {result.reason or first or 'no answer'}")
    return Path(first)


async def list_places() -> list[Path]:
    """Every folder the guard says a ticket may be kept in. Empty without the command or when it fails (= the places
    already known stay known)."""
    command = _command("TICKET_PLACES_CHECK")
    if not command:
        return []
    result = await guard_command.run_command(command, {})
    if result.status != 0:
        return []
    return [Path(line.strip()) for line in result.stdout.splitlines() if Path(line.strip()).is_absolute()]


async def check_write(place: Path, text: str, typed_in_tab: str | None = None) -> None:
    """Judge a text before it is added to the ticket kept in `place` (= as a message to a reader that has read the whole
    place). Exit 1 refuses it with the reason; any other failure is `ticket_check_failed`."""
    command = _command("TICKET_WRITE_CHECK")
    if not command:
        return
    names = {"place": str(place), "typed_in": session_of(typed_in_tab) if typed_in_tab else ""}
    result = await guard_command.run_command(command, names, text)
    if result.status == 0:
        return
    if result.status == 1:
        where = "".join(f"\n  {hit}" for hit in result.hits)
        raise_error(403, "ticket_refused", f"票に書き足せませんでした: {result.reason}{where}", reason=result.reason,
                    **({"hits": result.hits} if result.hits else {}))
    raise_error(503, "ticket_check_failed", f"票への書き足しの検査を実行できませんでした: {result.reason}")


async def check_covers(tab_id: str, place: Path) -> None:
    """Make sure the tab has read the place's whole boundary (`ticket_outside_place` otherwise). Asked only where no text is
    judged by `check_write`: a pass (= it writes none) and the operator's answer typed into the holder (= the operator's
    own words, which `check_write` never sees). What a tab adds, asks, withdraws or closes with is judged by its text."""
    command = _command("TICKET_COVERS_CHECK")
    if not command:
        return
    # the tier's folder is where the tab works, which the guard counts with its marks (= boundaries read from there)
    folder = str(tier_folder(tab_id))
    result = await guard_command.run_command(command, {"session": session_of(tab_id), "place": str(place), "folder": folder})
    if result.status is None:
        raise_error(503, "ticket_check_failed", f"票の置き場の検査を実行できませんでした: {result.reason}")
    if result.status != 0:
        raise_error(403, "ticket_outside_place",
                    "このタブは、 その票の置き場の境界を読めません。 境界をまたぐ形で頼んでください", id=tab_id)


async def filter_for_reader(reader_tab: str, entries: list[dict]) -> list[dict]:
    """The lines as `reader_tab` may see them: each line the guard does not let it read is replaced by
    `ticket_entry.hidden` (= a failed or missing run counts as not allowed)."""
    return await filter_for_session(session_of(reader_tab), entries)


async def filter_for_session(session: str, entries: list[dict]) -> list[dict]:
    """The lines as the reader whose session is `session` may see them (= for a tab of another machine, the name
    `<machine>:<tab>`, which is no conversation of this one and so has read nothing of it)."""
    command = _command("TICKET_READ_CHECK")
    if not command:
        return entries
    allowed = await _judge_reads(command, session, [ticket_entry.judged_text(entry) for entry in entries], "lines")
    return [entry if is_allowed else ticket_entry.hidden(entry) for entry, is_allowed in zip(entries, allowed)]


async def hide_writers(session: str, entries: list[dict]) -> list[dict]:
    """The lines with each writer the reader `session` may not know named as a message's envelope names such a sender
    (`HIDDEN_SENDER`, no tier). A name and a tier are judged as the reading of a text is, once for each writer (= a
    failed run hides them). For the doors that show who wrote a line."""
    command = _command("TICKET_READ_CHECK")
    if not command:
        return entries
    writers = sorted({text for entry in entries if (text := ticket_entry.writer_text(entry))})
    known = dict(zip(writers, await _judge_reads(command, session, writers, "writers")))
    return [entry if known.get(ticket_entry.writer_text(entry), True) else ticket_entry.without_writer(entry, HIDDEN_SENDER)
            for entry in entries]


async def _judge_reads(command: str, session: str, texts: list[str], kind: str) -> list[bool]:
    """Whether the reader `session` may read each of `texts`, judged `READ_PARALLEL` at a time, with one log line of how
    long the judgements took (= the time of one ticket's reading can be told from the log alone)."""
    gate = asyncio.Semaphore(READ_PARALLEL)
    durations: list[float] = []

    async def judge(text: str) -> bool:
        async with gate:
            started = time.perf_counter()
            result = await guard_command.run_command(command, {"session": session}, text)
            durations.append(time.perf_counter() - started)
        return result.status == 0

    started = time.perf_counter()
    allowed = list(await asyncio.gather(*(judge(text) for text in texts)))
    logger.info("ticket read check: kind=%s session=%s judged=%d hidden=%d slowest_s=%.2f total_s=%.2f", kind, session,
                len(texts), allowed.count(False), max(durations, default=0.0), time.perf_counter() - started)
    return allowed
