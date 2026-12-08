"""A guard of the tests for the hiding of the heavy bundles: the boundaries by folder, the boundaries each
conversation has read, and the outward names, behind the guard's two doors `tabs list` uses (`peers.py --covers` and
`--roles`, and the boundary table of `corpus-scan.py`). `backend/cli/hidden_tabs.py` is pointed at it, so no test
reads the machine's own guard.

The fake guard: a conversation knows a boundary when it has read it; it covers another conversation when it has read
every boundary that one has read.
"""
from __future__ import annotations

import json
from pathlib import Path

import backend.cli.hidden_tabs as hidden_tabs

FAKE_PEERS = '''
import json
import sys
from pathlib import Path

here = Path(__file__).parent
args = sys.argv[1:]


def read(session):
    path = here / "marks" / f"{session}.json"
    return set(json.loads(path.read_text(encoding="utf-8"))["areas"]) if path.is_file() else set()


if "--covers" in args:
    sys.exit(0 if read(args[args.index("--covers") + 1]) <= read(args[args.index("--to") + 1]) else 1)
if "--roles" in args:
    for name, folder in json.loads((here / "roles.json").read_text(encoding="utf-8")).items():
        print(f"{name}\\t{folder}")
    sys.exit(0)
sys.exit(2)
'''

FAKE_SCAN = '''
import json
from pathlib import Path

here = Path(__file__).parent


def load_areas():
    return {name: [Path(root)] for name, root in json.loads((here / "areas.json").read_text(encoding="utf-8")).items()}


def unknown_areas(read, areas):
    return [name for name in areas if name not in read]
'''


class GuardWorld:
    """The fake guard under `folder`, which `hidden_tabs` reads while the test runs."""

    def __init__(self, folder: Path, monkeypatch) -> None:
        self.hooks = folder / "home/.git-hooks/agent-hooks/claude-code"
        self.scanners = folder / "home/.git-hooks/scanners"
        (self.hooks / "marks").mkdir(parents=True)
        self.scanners.mkdir(parents=True)
        (self.hooks / "peers.py").write_text(FAKE_PEERS, encoding="utf-8")
        (self.scanners / "corpus-scan.py").write_text(FAKE_SCAN, encoding="utf-8")
        self.areas: dict[str, str] = {}
        self.roles: dict[str, str] = {}
        self._save()
        monkeypatch.setattr(hidden_tabs, "PEERS", self.hooks / "peers.py")
        monkeypatch.setattr(hidden_tabs, "MARKS", self.hooks / "marks")

    def boundary(self, name: str, folder: Path) -> Path:
        """Make `folder` (created) the boundary `name`."""
        folder.mkdir(parents=True, exist_ok=True)
        self.areas[name] = str(folder.resolve())
        self._save()
        return folder

    def read(self, conversation: str, *areas: str) -> None:
        """Mark the conversation as having read inside `areas`."""
        (self.hooks / "marks" / f"{conversation}.json").write_text(json.dumps({"areas": list(areas)}), encoding="utf-8")

    def outward(self, name: str, folder: Path) -> None:
        """Let the guard show the folder of a boundary by `name`."""
        self.roles[name] = str(folder)
        self._save()

    def _save(self) -> None:
        (self.scanners / "areas.json").write_text(json.dumps(self.areas), encoding="utf-8")
        (self.hooks / "roles.json").write_text(json.dumps(self.roles), encoding="utf-8")
