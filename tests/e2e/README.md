# e2e — playwright scenarios for claude-pwa-client v2

W4 deliverable. Pins the contract between the v2 backend (= contracts/ + observability/) and the v2 frontend (= features/ + transport/) by exercising real browser sessions against a test-mode backend.

## Layout

```
tests/e2e/
├── README.md                ← this file
├── package.json             ← playwright + @playwright/test devDep only
├── playwright.config.js     ← projects (chromium-desktop + webkit-mobile), webServer hook
├── .gitignore               ← node_modules / test-results / playwright-report / fixtures/_runtime
├── helpers/
│   ├── run-backend.mjs      ← test-mode backend launcher (uvicorn + stub config + tmp data dir)
│   ├── platform-root.mjs    ← the backend's own empty platform root, and its environment without the starter's places
│   ├── global-setup.js      ← seed fixtures into the runtime data dir
│   ├── global-teardown.js   ← purge tmp dir after the run
│   ├── pwa.js               ← `openClient(page)` boilerplate (mount frontend, wait for first SSE)
│   └── png.js               ← writes a test-card PNG of any size (image fixtures without binary files)
├── fixtures/
│   ├── README.md            ← fixture conventions + how to add a new one
│   ├── _runtime/            ← gitignored, created by global-setup, removed by teardown
│   ├── sessions/<sid>.jsonl ← per-sid JSONL fixtures (claude format, uuid-stamped)
└── scenarios/
    ├── _regression/         ← direct regression of recent production bugs
    │   ├── reconcile-no-duplicate.spec.js
    │   ├── bg-fg-resume.spec.js
    │   ├── tab-switch-isolation.spec.js
    │   ├── send-then-input-restored.spec.js
    │   ├── terminal-utf8-boundary.spec.js
    │   └── refetch-chat-restores.spec.js
    ├── _golden/             ← feature golden paths (the required ones are listed in scripts/check-coverage.mjs)
    └── _contract/           ← contract-level guards (healthcheck / heartbeat / refresh sync)
```

## Run

Safe to run next to a live production backend: the test backend is isolated on its own tmux socket (`CPC_TMUX_SOCKET`, default `cpc-e2e`) in addition to its own port (18765) and tmp data dir. Never bypass the socket isolation — the tmux namespace is user-global and the backend's maintenance kills `pwa-*` sessions it does not manage.

`npm test` runs Playwright behind the machine's heavy-run gate (heavy_run.py of the repository template's runners) when the repository has it, so the browsers start only when the memory has room; `scripts/heavy-run.sh` falls back to a plain run without the gate and in CI. `task test:backend`, `task test:frontend` and `task build` go through the same gate.

`npm test` also installs the packages `package-lock.json` pins when `node_modules` is missing, and the backend's `.venv` with `uv sync` when it is missing (a worktree that was just cut), so a fresh checkout needs only the browsers once per machine.

```bash
cd <path-to-this-repo>/tests/e2e
npx playwright install --with-deps chromium webkit   # once per machine
npm test
```

### Runs in CI

The full set runs on GitHub as the workflow `.github/workflows/e2e.yml`, in both projects: on the pull request that
promotes the base branch into `main` from a `release/v<version>` branch; any other pull request into `main` skips it, and it is not started by hand. The browser is an axis of
the matrix, so the jobs `e2e (chromium <shard>)` and `e2e (webkit <shard>)` each show their own time; every project is
split over 4 shards, each on a runner of its own, and a shard that fails keeps its Playwright report and test results as
the artifact `playwright-report-<project>-<shard>` for 14 days. A pull request into the base branch and a push do not run
them (`task ci` leaves `tests/e2e/` out), so a change that touches the screen or the send/receive path is tried by
starting the workflow on its branch. `scenarios/live/` needs a real speech engine and model and skips itself in CI.

For an iterated debug loop attach to a pre-launched backend:

```bash
CPC_E2E_KEEP_BACKEND=1 \
CPC_E2E_BASE_URL=http://127.0.0.1:18765 \
  node ./helpers/run-backend.mjs &
CPC_E2E_KEEP_BACKEND=1 npm test
```

Stop a backend started by hand with `node ./helpers/run-backend.mjs --stop` (same `CPC_E2E_RUNTIME_DIR` as the one that started it). The launcher writes its pid, uvicorn's pid and the port to `<runtime>/backend.pid.json`; `--stop` signals only those pids, and only while they are still the processes written there. Never find the process by a word in its command line (`pkill -f`, `pgrep -f`): that also matches other tabs' claudes.

The backend launcher binds to **18765** by default (= avoids the dev / prod 8765 LaunchAgent listener). It runs with `CPC_CLAUDE_PATH=/usr/bin/true` and a freshly created `fixtures/_runtime/data/` so it never touches the operator's real chat history.

## "bug → fixture → scenario" loop (= core principle)

Every regression we ship must arrive here as a deterministic fixture, not a flake. The shape:

1. Reproduce the bug in a v2 fixture (`fixtures/sessions/<sid>.jsonl` or `fixtures/replay/<name>.json`).
2. Add a scenario in `scenarios/_regression/` that asserts the **expected** post-fix behaviour. Run it red against the buggy build first.
3. Land the fix on `v2-architecture`. Re-run; the scenario goes green and stays green from then on.

The scenario file name encodes the bug — it should still grep for the issue years later.

## Coverage check (= inventory ↔ scenarios)

`scripts/check-coverage.mjs` (in this directory) walks the feature inventory and the `scenarios/_golden/` directory; any feature category without a matching spec fails the run. CI wires this to the post-test step. The inventory path is configurable via `CPC_E2E_INVENTORY` so the script stays runnable from any checkout.
