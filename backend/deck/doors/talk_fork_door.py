"""Forks the conversation of a tab at work when the operator sends it words, so that the talk is held in the fork and the tab goes
on with what it was doing. `fork_for_talk` reads what is known of the tab, asks `rules/talk_fork_decision.py`, and, when the words
go to a fork, opens the fork of the tab's conversation up to its latest finished turn (`routes/sessions.py:open_fork`) named after
the Deck row the tab is working on, else after the head of the words (`rules/fork_title.py`). A send repeated with the same key
(the screen sends again when an answer is lost) gets the fork it made the first time, not a second one. A fork that cannot be made
leaves the words to go to the tab, as they did, and is logged. Used by `routes/talk_fork_wiring.py`, which the doors the
operator's words come through (`terminal/routes.py`) reach by `terminal/send_redirect.py`.
"""
from __future__ import annotations

import asyncio
import logging
from collections import OrderedDict

import backend.jsonl.jsonl_watcher as jsonl_watcher
from backend._common.state import is_voice_open, sessions_meta
from backend.deck.doors import fork_hands
from backend.deck.doors.caller import caller_of
from backend.deck.doors.book_access import default_book_name
from backend.deck.doors.open_books import database_of
from backend.deck.rules.fork_title import fork_title
from backend.deck.rules.talk_fork_decision import TalkFacts, forks_the_talk
from backend.deck.store.book_declarations import read_declarations
from backend.routes.overview import is_busy
from backend.routes.sessions import open_fork

logger = logging.getLogger(__name__)

# How many sends are remembered by their key (a repeat comes seconds after the first; the screen sends one at a time per tab).
REMEMBERED_SENDS = 64
_made: OrderedDict[tuple[str, str], str] = OrderedDict()


async def fork_for_talk(tab_id: str, text: str, send_key: str | None) -> str | None:
    """The fork the operator's `text` goes to instead of the tab `tab_id`, None when it goes to the tab. Called from the event
    loop before the words are typed anywhere."""
    if send_key is not None and (made := _made.get((tab_id, send_key))) in sessions_meta:
        return made
    meta = sessions_meta.get(tab_id)
    if meta is None or not is_busy(tab_id):
        return None
    try:
        facts = TalkFacts(
            text=text, is_working=True, is_fork_or_child=meta.child or meta.parent_id is not None, voice_is_open=is_voice_open(tab_id),
            has_conversation=jsonl_watcher.get_jsonl_for(tab_id) is not None,
            cache_is_warm=(await asyncio.to_thread(fork_hands.cache_of, tab_id)).is_warm)
        if not forks_the_talk(facts):
            return None
        fork = await open_fork(tab_id, None, title=await asyncio.to_thread(_title_of, tab_id, text))
    except Exception:  # noqa: BLE001 (the words go to the tab, whatever went wrong)
        logger.exception("talk fork not made tab=%s", tab_id)
        return None
    if send_key is not None:
        _made[(tab_id, send_key)] = fork.id
        while len(_made) > REMEMBERED_SENDS:
            _made.popitem(last=False)
    logger.info("talk fork made tab=%s fork=%s", tab_id, fork.id)
    return fork.id


def _title_of(tab_id: str, text: str) -> str:
    """The title of the talk's fork: the row the tab took up last and has not finished, else the head of the words."""
    try:
        declaration = read_declarations().find(default_book_name(caller_of(tab_id)))
        if declaration is not None and declaration.database_file.is_file():
            errands = fork_hands.errands_of(database_of(declaration), tab_id)
            if errands:
                return fork_title(errands[0].title, None, text)
    except Exception:  # noqa: BLE001 (a book that cannot be read leaves the title to the words)
        logger.exception("talk fork title not read from the book tab=%s", tab_id)
    return fork_title(None, None, text)
