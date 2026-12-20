"""Reads the tokens the answers of a conversation record took: for every answer, the sum of its input, cache write, cache
read and output tokens. Claude Code writes one row per block of an answer, each with the answer's usage, so the figures
are kept by the answer's id and the last row of an answer stands for it. A record copied from another (= a resumed or
forked conversation) names the same ids, so a caller that merges the answers of several records counts each once.

Only what was written since the last call is read. Blocking (files). Used by `child_facts.py`.
"""
from __future__ import annotations

import json
import logging
import threading
from pathlib import Path

logger = logging.getLogger(__name__)

TOKEN_FIELDS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")
#: A record is read in pieces of this size, so that a large record never sits in memory whole
READ_CHUNK_BYTES = 4 * 1024 * 1024

# Per record: how far it was read and the answers found so far. Only a shortcut: reading from the start gives the same.
_scans: dict[str, tuple[int, dict[str, int]]] = {}
_scans_lock = threading.Lock()


def answer_tokens(record: Path) -> dict[str, int]:
    """Answer id → tokens, for the whole record. Raises `OSError` when the record cannot be read."""
    with _scans_lock:
        key = str(record)
        offset, answers = _scans.get(key, (0, {}))
        if record.stat().st_size < offset:
            offset, answers = 0, {}
        read_bytes, carry = 0, b""
        with record.open("rb") as file:
            file.seek(offset)
            while chunk := file.read(READ_CHUNK_BYTES):
                read_bytes += len(chunk)
                data = carry + chunk
                cut = data.rfind(b"\n") + 1          # a last line without a newline is still being written
                for line in data[:cut].split(b"\n"):
                    _add_line(answers, line)
                carry = data[cut:]
        _scans[key] = (offset + read_bytes - len(carry), answers)
        return dict(answers)


def _add_line(answers: dict[str, int], line: bytes) -> None:
    if b'"usage"' not in line:          # most rows carry no usage; they are not worth parsing
        return
    try:
        row = json.loads(line)
    except ValueError:
        logger.debug("tab status: a line of a record could not be parsed")
        return
    if not isinstance(row, dict) or row.get("type") != "assistant":
        return
    message = row.get("message")
    usage = message.get("usage") if isinstance(message, dict) else None
    answer = (message.get("id") or row.get("uuid")) if isinstance(usage, dict) else None
    if isinstance(answer, str):
        answers[answer] = sum(count for name in TOKEN_FIELDS if isinstance(count := usage.get(name), int))
