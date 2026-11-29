# How this repository is verified

`task ci` is the full gate suite (see `CONTRIBUTING.md`). These checks are not part of it, or do not run on
GitHub Actions:

- **End-to-end scenarios** (`tests/e2e/`): run them when a change touches the screen or the send/receive path.
  Install with `npm ci` in `tests/e2e/` and build the screen with `task build` first. The scenarios start their
  own backend on a separate tmux socket (`CPC_TMUX_SOCKET`, `cpc-e2e` by default); never point them at a backend
  in use.
- **The macOS speech engine** (`engines/apple-speech/`): `task test` builds it and runs its tests on macOS only,
  so GitHub Actions (Linux) skips them. Run `task test:engines` on a Mac when a change touches it.
- **The iPhone app** (`shell/`): `task lint` checks the usage descriptions in `Info.plist`; the app itself is
  built and tried on a device, as described in `docs/setup/ios-app.md`.
