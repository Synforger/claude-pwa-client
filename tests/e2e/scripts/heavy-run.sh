#!/bin/sh
# Runs the command given (the e2e run) behind the machine's heavy-run gate when the repository template has brought it,
# so the browsers start only when the memory has room; without the gate, or in CI, it runs the command as it is.
gate="$(cd "$(dirname "$0")/../../.." && pwd)/.tooling/runners/heavy_run.py"
if [ -z "${CI:-}" ] && [ -f "$gate" ]; then
  exec python3 "$gate" --label e2e -- npx "$@"
fi
exec npx "$@"
