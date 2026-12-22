"""The file that keeps one example of each call that told the operator (`operator-door-alerts.jsonl` in the log folder).

Used by `operator_door_alert.py`. A line holds the time, the method, the template of the door, the first characters of
the User-Agent and where the call came from; never a header's value, a body or a token.
"""
from __future__ import annotations

import json
import threading
from pathlib import Path

FILE_NAME = "operator-door-alerts.jsonl"


class OperatorDoorAlertLog:
    def __init__(self, folder: Path) -> None:
        self._path = folder / FILE_NAME
        self._lock = threading.Lock()

    @property
    def path(self) -> Path:
        return self._path

    def add(self, *, time: str, method: str, door: str, user_agent: str, source: str) -> None:
        """Append one line (the folder is made when it is not there)."""
        line = json.dumps({"time": time, "method": method, "door": door, "user_agent": user_agent, "from": source},
                          ensure_ascii=False)
        with self._lock:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            with self._path.open("a", encoding="utf-8") as file:
                file.write(line + "\n")
