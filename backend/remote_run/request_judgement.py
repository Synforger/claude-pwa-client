"""Decide whether a request to run a command is accepted, and how the command is started. No file, git or process is touched.

Called by `routes/remote_run.py` (the receiving door), `runner.py` (the command line and the worktree's name) and
`backend/cli/remote_run.py` (the same shapes, checked before a call is made).
"""
from __future__ import annotations

import posixpath
import re
from collections.abc import Collection
from dataclasses import dataclass

#: A commit as `git rev-parse` takes it: 7 to 40 hexadecimal digits
REF_PATTERN = re.compile(r"^[0-9a-fA-F]{7,40}$")
#: What a run is called: it names the worktree and the heavy-run claim
LABEL_PATTERN = re.compile(r"^[a-z0-9][a-z0-9:_-]{0,39}$")
#: The repository's own door for a heavy command, used when the checked-out commit has one
HEAVY_RUN_PATH = ".tooling/runners/heavy_run.py"
#: The `nice` level of every run, so that a run does not slow the tabs of this machine
NICE_LEVEL = "10"
#: How many characters of the commit name the worktree, and how many a full commit name has
SHORT_SHA_LENGTH = 7
FULL_SHA_LENGTH = 40

UNKNOWN_REPO = "remote_run_unknown_repo"
BAD_REF = "remote_run_bad_ref"
BAD_LABEL = "remote_run_bad_label"
BAD_COMMAND = "remote_run_bad_command"
BAD_CWD = "remote_run_bad_cwd"


@dataclass(frozen=True)
class RunRequest:
    """A request that was accepted: the repository's name in the platform's list, the commit as written (lowercase), the
    label, the command (never empty) and the folder to run it in, relative to the repository's root and in its plainest form
    (None = the root)."""

    repo: str
    ref: str
    label: str
    command: tuple[str, ...]
    cwd: str | None = None


@dataclass(frozen=True)
class Refusal:
    """A request that is refused: the code of the answer and the sentence for the person who typed it."""

    code: str
    message: str


def judge(body: object, repos: Collection[str] | None) -> RunRequest | Refusal:
    """The request in `body` (= `{repo, ref, label, command}` and, optionally, `cwd`), or the first thing wrong with it. `repos` are the names the
    platform lists; None skips that check (= the calling side, which does not know the other machine's list)."""
    fields = body if isinstance(body, dict) else {}
    repo, ref, label, command = (fields.get(key) for key in ("repo", "ref", "label", "command"))
    if not isinstance(repo, str) or not repo or (repos is not None and repo not in repos):
        return Refusal(UNKNOWN_REPO, f"その repo は一覧にありません: {repo}")
    if not isinstance(ref, str) or not REF_PATTERN.match(ref):
        return Refusal(BAD_REF, "ref は 7 桁から 40 桁の 16 進の commit で書いてください")
    if not isinstance(label, str) or not LABEL_PATTERN.match(label):
        return Refusal(BAD_LABEL, "label は英小文字と数字で始まり、 英小文字・数字・: _ - の 40 字までで書いてください")
    if not isinstance(command, list) or not command or not all(isinstance(word, str) and "\0" not in word for word in command) \
            or not command[0]:
        return Refusal(BAD_COMMAND, "流す命令が空か、 形が正しくありません")
    cwd = _plain_cwd(fields.get("cwd"))
    if isinstance(cwd, Refusal):
        return cwd
    return RunRequest(repo, ref.lower(), label, tuple(command), cwd)


def worktree_name(label: str, sha: str) -> str:
    """The folder name of a run's worktree: the label (with `:` as `-`, since a folder name keeps it out of a path's way) and
    the head of the commit."""
    return f"{label.replace(':', '-')}-{sha[:SHORT_SHA_LENGTH]}"


def command_line(label: str, command: tuple[str, ...], *, heavy_run: str | None) -> list[str]:
    """What is started: the command behind the repository's heavy-run door (`heavy_run` = its absolute path, given when the
    commit has one, since the command may run in a folder below the root), else as it is, both at `nice` level `NICE_LEVEL`."""
    if heavy_run is not None:
        return ["nice", "-n", NICE_LEVEL, "python3", heavy_run, "--where", "local", "--label", label, "--", *command]
    return ["nice", "-n", NICE_LEVEL, *command]


def _plain_cwd(cwd: object) -> str | None | Refusal:
    """The folder `cwd` names in its plainest form (`a/../b` is `b`; None for the root itself or no folder), or a refusal for one
    that is not a relative path inside the root: an absolute path, one that goes out by `..` once it is plain, or not text."""
    if cwd is None:
        return None
    refusal = Refusal(BAD_CWD, "cwd は repo の根からの相対の folder で、 根の外に出ない形で書いてください")
    if not isinstance(cwd, str) or not cwd or "\0" in cwd or cwd.startswith("/"):
        return refusal
    plain = posixpath.normpath(cwd)
    if plain == ".." or plain.startswith("../"):
        return refusal
    return None if plain == "." else plain
