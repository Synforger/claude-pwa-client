"""The commit of the base branch that the last green run of the gates covered, so a push tests only what came after it.

Used by run_tests.py after a push to the base branch. GitHub keeps each run of `ci.yml` with the commit it ran; the
newest successful push run whose commit is behind the one being tested is the last commit known green. The list is
asked of GitHub's public API without a token (`GITHUB_TOKEN` or `GH_TOKEN` when the environment has one); when it cannot
be read or holds no such commit, the caller tests everything.
"""

from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterable
from typing import Any

API_ROOT = "https://api.github.com"
WORKFLOW_FILE = "ci.yml"
RUN_COUNT = 20
TIMEOUT_SECONDS = 15


def newest_green_behind(runs: Iterable[dict[str, Any]], current: str, is_behind: Callable[[str], bool]) -> str | None:
    """The commit of the newest of `runs` (newest first) that is not `current` and that `is_behind` says is behind it."""
    for run in runs:
        commit = run.get("head_sha", "")
        if commit and commit != current and is_behind(commit):
            return commit
    return None


def read_green_runs(repository: str, branch: str) -> list[dict[str, Any]]:
    """The successful push runs of the gates on a branch, newest first; an error of the network or of GitHub raises."""
    query = urllib.parse.urlencode({"branch": branch, "event": "push", "status": "success", "per_page": RUN_COUNT})
    request = urllib.request.Request(f"{API_ROOT}/repos/{repository}/actions/workflows/{WORKFLOW_FILE}/runs?{query}",
                                     headers={"Accept": "application/vnd.github+json", "User-Agent": "gates-test-selection"})
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as answer:
        return json.load(answer)["workflow_runs"]
