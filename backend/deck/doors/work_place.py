"""The folders a row writes in, inside the folder of one agent: make the folder of a row and its `log.md`, move it to a new name, add an entry to the `log.md`, and read it.
Every path is resolved first (a link counts), and it is used only when it lies inside the agent's folder and, for a book with a boundary, inside the
folder of that boundary; a path that leaves them (`..`, a link to the outside) is refused when it is written and gives nothing when it is read.
Used by `doors/work_door.py`.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from backend.deck.refused import Refused
from backend.deck.rules.work_folder import LOG_FILE
from backend.deck.rules.work_log import LogEntry, entries_of

OUTSIDE_CODE = "work_folder_outside"
EXISTS_CODE = "work_target_exists"


@dataclass(frozen=True, slots=True)
class WorkPlace:
    """The folder of the agent that holds a row (`agent_folder`) and the folder of the boundary of the row's book (None for a book with none)."""

    agent_folder: Path
    boundary_folder: Path | None = None

    def make(self, work_path: str) -> Path:
        """Make the folder `work_path` (from the agent's folder) and its empty `log.md` when they are not there. → the folder. Raises `Refused`
        (`work_folder_outside`) for a path that is not inside."""
        folder = self._inside(work_path)
        log_file = self._inside(f"{work_path.rstrip('/')}/{LOG_FILE}")
        if folder is None or log_file is None:
            raise Refused([OUTSIDE_CODE])
        folder.mkdir(parents=True, exist_ok=True)
        log_file.touch(exist_ok=True)
        return folder

    def move(self, work_path: str, new_path: str) -> bool:
        """Move the folder `work_path` (with what is in it, its `log.md` too) to `new_path`, both from the agent's folder. A folder that is not there is
        not moved: the folder `new_path` is made empty, so that a path that points at nothing can be mended. → whether a folder was moved. Raises
        `Refused` (`work_folder_outside` for a path that is not inside or a folder that is a link, `work_target_exists` when `new_path` is there)."""
        source, target = self._inside(work_path), self._inside(new_path)
        if source is None or target is None or (self.agent_folder / work_path.rstrip("/")).is_symlink():
            raise Refused([OUTSIDE_CODE])
        if os.path.lexists(target):
            raise Refused([EXISTS_CODE])
        if not source.is_dir():
            self.make(new_path)
            return False
        source.rename(target)
        return True

    def append(self, work_path: str, text: str) -> None:
        """Add `text` (one entry) at the end of the `log.md` of `work_path`, a blank line between it and what is there; the folder and the
        file are made when they are not. Raises `Refused` (`work_folder_outside`)."""
        self.make(work_path)
        log_file = self._inside(f"{work_path.rstrip('/')}/{LOG_FILE}")
        if log_file is None:
            raise Refused([OUTSIDE_CODE])
        before = log_file.read_text(encoding="utf-8", errors="replace")
        lead = "" if not before.strip() else ("\n" if before.endswith("\n") else "\n\n")
        with log_file.open("a", encoding="utf-8") as stream:
            stream.write(lead + text)

    def read(self, work_path: str) -> list[LogEntry]:
        """The entries of the `log.md` of `work_path`; none when the file is not there, cannot be read, or is not inside."""
        log_file = self._inside(f"{work_path.rstrip('/')}/{LOG_FILE}")
        if log_file is None or not log_file.is_file():
            return []
        try:
            return entries_of(log_file.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            return []

    def _inside(self, relative: str) -> Path | None:
        """`relative` from the agent's folder as a resolved path, None when it is absolute or lies outside the agent's folder or the boundary."""
        parts = PurePosixPath(relative).parts
        if not parts or relative.startswith("/") or ".." in parts:
            return None
        resolved = (self.agent_folder / relative).resolve()
        roots = [self.agent_folder.resolve(), *([self.boundary_folder.resolve()] if self.boundary_folder is not None else [])]
        return resolved if all(resolved.is_relative_to(root) for root in roots) else None
