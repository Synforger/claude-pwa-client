#!/bin/sh
# Runs the command given (the e2e run) behind the machine's heavy-run gate when the repository template has brought it,
# so the browsers start only when the memory has room; without the gate, or in CI, it runs the command as it is.
gate="$(cd "$(dirname "$0")/../../.." && pwd)/.tooling/runners/heavy_run.py"
# A worktree cut from the repository has neither node_modules nor the backend's .venv of its own: npx would fetch a
# Playwright that cannot load the config, and run-backend.mjs would fall back to a python3 without uvicorn. Install what
# package-lock.json and uv.lock pin first, so a fresh worktree runs the scenarios with no setup step.
e2e="$(cd "$(dirname "$0")/.." && pwd)"
repo="$(cd "$e2e/../.." && pwd)"
[ -d "$e2e/node_modules/@playwright/test" ] || npm ci --prefix "$e2e" --no-audit --no-fund || exit $?
if [ ! -x "$repo/.venv/bin/python3" ] && command -v uv > /dev/null; then
  (cd "$repo" && uv sync --quiet) || exit $?
fi
if [ -z "${CI:-}" ] && [ -f "$gate" ]; then
  exec python3 "$gate" --label e2e -- npx "$@"
fi
exec npx "$@"
