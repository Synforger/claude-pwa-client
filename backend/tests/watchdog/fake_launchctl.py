"""A stand-in for `/bin/launchctl` that writes the arguments it was called with to a file and answers `print` by a flag file."""
from __future__ import annotations

import json
import stat
import sys
from pathlib import Path

_SCRIPT = """#!{python}
import json, os, sys

here = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(here, "calls.jsonl"), "a", encoding="utf-8") as calls:
    calls.write(json.dumps(sys.argv[1:]) + "\\n")
if sys.argv[1] == "print":
    sys.exit(0 if os.path.exists(os.path.join(here, "loaded")) else 113)
sys.exit(0)
"""


class FakeLaunchctl:
    """`path` is what to pass as `--launchctl`; `calls()` are the arguments of every call so far."""

    def __init__(self, folder: Path, *, is_job_loaded: bool = True) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        self.path = folder / "launchctl"
        self.path.write_text(_SCRIPT.format(python=sys.executable), encoding="utf-8")
        self.path.chmod(self.path.stat().st_mode | stat.S_IXUSR)
        self._calls_file = folder / "calls.jsonl"
        self._loaded_flag = folder / "loaded"
        self.set_loaded(is_job_loaded)

    def set_loaded(self, is_job_loaded: bool) -> None:
        if is_job_loaded:
            self._loaded_flag.touch()
        else:
            self._loaded_flag.unlink(missing_ok=True)

    def calls(self) -> list[list[str]]:
        if not self._calls_file.exists():
            return []
        return [json.loads(line) for line in self._calls_file.read_text(encoding="utf-8").splitlines()]
