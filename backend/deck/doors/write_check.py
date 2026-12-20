"""The guard's judgement of a write before it is made: the words of a row, of a reason, a proof, a label or an answer are judged
as a message to the place of the book they are written into (`peers.py --to-place`), so that what a tab writes into a book
does not carry what the book's boundary keeps out of it. Exit 0 passes; 1 refuses with the reason (403 `deck_refused`, the
reason and the lines that hit in `params`); any other, or a check that did not run, is 503 `deck_check_failed`. The
operator's own writes are not judged. A text that cannot be written down (a lone surrogate) is refused first, as 400
`deck_text_unwritable`, before the guard is asked. Used by `routes/deck.py`.
"""
from __future__ import annotations

from pathlib import Path

from backend._common.errors import raise_error
from backend.deck.doors.guard_commands import write_command
from backend.deck.rules.writable_text import around, lone_surrogate_at
from backend.tickets import guard_command


async def check_write(place: Path, text: str) -> None:
    """Judge `text` for the place of a book. Nothing is judged for no words."""
    place_of_break = lone_surrogate_at(text)
    if place_of_break is not None:
        raise_error(400, "deck_text_unwritable",
                    f"書く文に、 文字として書けない文字 (対になっていない surrogate) が {place_of_break + 1} 文字目にあります: "
                    f"{around(text, place_of_break)}。 その文字を消して、 もう一度書いてください",
                    position=place_of_break + 1, around=around(text, place_of_break))
    if not text.strip():
        return
    command = write_command()
    if command is None:
        return
    result = await guard_command.run_command(command, {"place": str(place)}, text)
    if result.status == 0:
        return
    if result.status == 1:
        where = "".join(f"\n  {hit}" for hit in result.hits)
        raise_error(403, "deck_refused", f"Deck に書けませんでした: {result.reason}{where}", reason=result.reason,
                    **({"hits": result.hits} if result.hits else {}))
    raise_error(503, "deck_check_failed", f"Deck への書きの検査を実行できませんでした: {result.reason}")
