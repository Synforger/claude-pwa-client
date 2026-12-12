"""The hand `timeline`: set the rows the tab puts in the Timeline of a file in the window. The set replaces the one
before for that file; an empty set takes the rows away. A row's `at` is a date and time with its zone, in ISO 8601
(`2026-12-12T18:30:00+09:00`, or `Z` for UTC)."""
from __future__ import annotations

from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, Field

from backend.ide.hands._hand import Hand
from backend.ide.hands.shared_args import AbsoluteFile, HandArgs

#: The most rows one file holds, and the longest label and detail of a row.
TIMELINE_ROW_LIMIT = 200
TIMELINE_LABEL_CHARS = 200
TIMELINE_DETAIL_CHARS = 2000


def _moment(text: str) -> str:
    try:
        moment = datetime.fromisoformat(text)
    except ValueError:
        raise ValueError("must be a date and time in ISO 8601, like 2026-12-12T18:30:00+09:00") from None
    if moment.tzinfo is None:
        raise ValueError("must carry its zone, like +09:00 or Z")
    return text


class TimelineRow(HandArgs):
    at: Annotated[str, AfterValidator(_moment)]
    label: Annotated[str, Field(min_length=1, max_length=TIMELINE_LABEL_CHARS)]
    detail: Annotated[str, Field(max_length=TIMELINE_DETAIL_CHARS)] = ""


class TimelineArgs(HandArgs):
    file: AbsoluteFile
    items: Annotated[list[TimelineRow], Field(max_length=TIMELINE_ROW_LIMIT)]


HAND = Hand(kind="timeline", flow="action", args=TimelineArgs)
