"""The `log.md` of a row: how one entry is written (`## YYYY-MM-DD HH:MM` in Japan time, then the lines `- 起きた事:`, `- 決め:` and `- 次の 1 手:`;
a line with nothing to say is not written) and how the file is cut into entries again. What does not fit the form is kept, not dropped: the text
before the first heading is one entry with no time, and a line inside an entry that is none of the three is added to the body of that entry.
Pure. Used by `doors/work_place.py` and `doors/work_door.py`.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

JAPAN_TIME = timezone(timedelta(hours=9), "JST")
HEADING = re.compile(r"^## (\d{4}-\d{2}-\d{2} \d{2}:\d{2})[ \t]*$")
WHAT_LABEL = "起きた事"
DECIDED_LABEL = "決め"
NEXT_LABEL = "次の 1 手"
LABELS = {WHAT_LABEL: "what", DECIDED_LABEL: "decided", NEXT_LABEL: "next"}
_FIELD_LINE = re.compile(rf"^- ({'|'.join(map(re.escape, LABELS))}): ?(.*)$")
_CONTINUATION = "  "
# The first line of the proof a row was closed with is what the entry of its closing says.
DONE_WORD = "済"
ASK_WORD = "問い"
ANSWER_WORD = "答え"


@dataclass(frozen=True, slots=True)
class LogEntry:
    """One entry of a `log.md`. `at` is an ISO 8601 time with its offset (None for the text that came before the first heading), `body` the
    lines that were none of the three."""

    at: str | None = None
    what: str | None = None
    decided: str | None = None
    next: str | None = None
    body: str | None = None


def heading_of(moment: datetime) -> str:
    """The heading line of an entry written at `moment` (any offset; written in Japan time)."""
    return f"## {moment.astimezone(JAPAN_TIME):%Y-%m-%d %H:%M}"


def entry_text(moment: datetime, *, what: str, decided: str | None = None, next_step: str | None = None) -> str:
    """The text of one entry, to be added at the end of a file (it starts with a blank line when the file has text, which the writer adds)."""
    lines = [heading_of(moment)]
    for label, value in ((WHAT_LABEL, what), (DECIDED_LABEL, decided), (NEXT_LABEL, next_step)):
        if value is not None and value.strip():
            first, *rest = value.strip().splitlines()
            lines.append(f"- {label}: {first}")
            lines.extend(f"{_CONTINUATION}{line}" for line in rest)
    return "\n".join(lines) + "\n"


def done_what(evidence: str | None) -> str:
    """The `起きた事` of the entry a row's closing adds: `済: <the first line of the proof>`."""
    first = next((line.strip() for line in (evidence or "").splitlines() if line.strip()), "")
    return f"{DONE_WORD}: {first}" if first else DONE_WORD


def question_what(question: str, answer: str) -> str:
    """The `起きた事` of the entry an answered question adds: `問い: <the question> / 答え: <the answer>`, each cut to its first line."""
    return f"{ASK_WORD}: {_first_line(question)} / {ANSWER_WORD}: {_first_line(answer)}"


def _first_line(text: str) -> str:
    return next((line.strip() for line in text.splitlines() if line.strip()), "")


def entries_of(text: str) -> list[LogEntry]:
    """The entries of a `log.md`, in the order of the file; text that is not in the form is kept in `body`."""
    chunks: list[tuple[str | None, list[str]]] = [(None, [])]
    for line in text.splitlines():
        match = HEADING.match(line)
        if match is not None and (moment := _moment(match.group(1))) is not None:
            chunks.append((moment, []))
        else:
            chunks[-1][1].append(line)
    return [entry for moment, lines in chunks if (entry := _entry(moment, lines)) is not None]


def _moment(text: str) -> str | None:
    try:
        return datetime.strptime(text, "%Y-%m-%d %H:%M").replace(tzinfo=JAPAN_TIME).isoformat()
    except ValueError:
        return None


def _entry(at: str | None, lines: list[str]) -> LogEntry | None:
    fields: dict[str, list[str]] = {}
    loose: list[str] = []
    current: list[str] | None = None
    for line in lines:
        match = _FIELD_LINE.match(line)
        if match is not None:
            current = fields.setdefault(LABELS[match.group(1)], [])
            current.append(match.group(2))
        elif current is not None and line.startswith(_CONTINUATION):
            current.append(line[len(_CONTINUATION):])
        else:
            current = None
            loose.append(line)
    body = "\n".join(loose).strip("\n")
    if not fields and not body.strip():
        return LogEntry(at=at) if at is not None else None
    texts = {name: "\n".join(values).strip() for name, values in fields.items()}
    return LogEntry(at=at, what=texts.get("what"), decided=texts.get("decided"), next=texts.get("next"), body=body if body.strip() else None)
