# How this repository is verified

`task ci` is the full gate suite (see `CONTRIBUTING.md`). These checks are not part of it, or do not run on
GitHub Actions:

- **End-to-end scenarios** (`tests/e2e/`): the pull request that promotes `develop` into `main` runs the whole set
  in chromium and webkit on GitHub's machines (`.github/workflows/e2e.yml`); pull requests into `develop` do not.
  On a machine, only the one scenario a red run hit is run again, to mend it (`skills/client-operations/SKILL.md`):
  install with `npm ci` in `tests/e2e/` and build the screen with `task build` first. The scenarios start their
  own backend on a separate tmux socket (`CPC_TMUX_SOCKET`, `cpc-e2e` by default); never point them at a backend
  in use.
- **The macOS speech engine** (`engines/apple-speech/`): `task test` builds it and runs its tests on macOS only,
  so GitHub Actions (Linux) skips them. Run `task test:engines` on a Mac when a change touches it.
- **The iPhone app** (`shell/`): `task lint` checks the usage descriptions in `Info.plist`; the app itself is
  built and tried on a device, as described in `docs/setup/ios-app.md`.

## Which tests a change runs

The test stages of `task ci` (`task test:backend`, `test:frontend`, `test:vscode`) run the tests a change needs, not all of them. `scripts/ci/run_tests.py` reads the paths that differ from the base branch (`GITHUB_BASE_REF` on a pull request, else `base_branch`) and `scripts/ci/related_tests.py` decides, for each path:

- A path every test shares (`all` of `.tooling/repo/test-select.txt`, a `conftest.py`) runs everything. A document, a contract table and an end-to-end scenario run none.
- A test file runs itself. A Python file of `backend/` or `scripts/` runs the tests that import it however many files apart (`scripts/ci/python_imports.py` reads the imports from the syntax trees, and a module's dotted name in a string counts; a name written in a function body is followed only from the changed file itself, not on the way from one importer to the next, except in a test file, whose functions pytest calls), the tests that `backend/tests/contracts.txt` ties to it, and the tests that spell its path. The tests that look over the whole backend (`backend/tests/observability`, `backend/tests/architecture`) join whenever a backend test is selected.
- A script or stylesheet of `frontend/src`, `frontend/tests` or `frontend/testing` runs what `vitest related` finds; any other file of `frontend/` runs every frontend test. A file of the screen's words (`frontend/src/i18n/*.json`) that only gained keys since the base runs the tests that read the file and those that spell a gained key, not every test of a component that shows a word; one whose existing word changed or went runs them all. A file of `vscode/` runs the extension's checks.
- Any other path runs the tests that spell it or one of its folders, and none when no test does (the log says `no test names <path>`).

After a push to the base branch the change is what came after the commit the branch was at before the push: `.tooling/repo/repo-choices.yaml` declares `ci_push_select: diff`, so `.github/workflows/ci.yml` passes that commit as `TEST_BASE` to every job (the jobs of a run must pick the same tests, so none asks a service). Every test runs for `TEST_SELECT=all` set by hand, when a run is started by hand (`gh workflow run ci.yml --ref develop`, also before a release), and every night: `.github/workflows/nightly.yml` starts that run at 03:17 Japan time. GitHub runs a schedule from the workflow file of the default branch, so the night's run starts once that file is on it. A test the selection missed, or a commit whose own run was red and was not fixed by the next, is caught by the night's run. A job that cannot fetch the base branch stops, so that a run whose jobs picked differently is run again. The lint reads the changed files in the same way (`scripts/ci/lint_targets.py`) and every file in a run of everything. The log of a stage starts with its plan (`test-plan: backend=… frontend=… vscode=…`).

The same plan decides whether the job sets up node at all. The setup action (`.github/actions/setup/action.yml`) picks the plan first, once, with the system's python3 (`run_tests plan --share`; `task ci` then uses that plan instead of picking again, and stops if it reads another `TEST_SELECT` or `TEST_BASE` than the action did), and `scripts/ci/node_tools.py` says from it whether a node tool runs (`scripts/ci/node_needs.py`): vitest or ESLint for a frontend file, `contracts:check` for a path of `contracts/`, `backend/_generated/` or `frontend/src/contracts/`, the extension's checks for `vscode/`, and all of them in a run of everything. When none runs, as for a change to the backend alone, the job leaves out pnpm, node, the frontend's and contracts' installs and `contracts:check`; otherwise it runs as before.

With `ci_shards: N` (`.tooling/repo/repo-choices.yaml`) each job keeps its share (`TEST_SHARD=k/N`) of what was selected: the backend's files by the seconds in `.tooling/repo/test-seconds.txt` (a file it does not name weighs its size in kilobytes), heaviest first into the lightest shard, and vitest with its own `--shard`. Each backend stage prints `===== <file> (<seconds>s) =====` for the files it ran, so `python3 .tooling/runners/ci_seconds.py --run <id of a run that ran every test> --write .tooling/repo/test-seconds.txt` renews the weights. A test file that takes more than a shard's share (about 20 s) holds every job to its length: split it by what its tests try.
