# Claude PWA Client

> 🇯🇵 日本語版: [README.ja.md](README.ja.md)

> **Unofficial third-party client for Claude Code. Not affiliated with Anthropic. Apache 2.0, provided AS IS ([LICENSE](./LICENSE)).**

> **Self-hosted, single-user by design.** Run the backend on your own machine, against your own Claude subscription (or API key), for your own use. Exposing it to serve additional users — routing Anthropic consumer authentication "on behalf of their users" — is unsupported and against Anthropic's usage policy. See [Claude Code — Legal and compliance](https://code.claude.com/docs/en/legal-and-compliance).

A PWA client for operating [Claude Code](https://docs.claude.com/en/docs/claude-code) (Anthropic's official CLI) from your smartphone. Your phone's browser connects over Tailscale to a backend running on your host machine; add it to the home screen and use it as a standalone PWA. The backend launches the `claude` CLI as a real PTY + tmux subprocess, staying within the Anthropic Usage Policy (the subscription / API key choice is left to the user; no tokens are extracted).


<p align="center">
  <img src="docs/images/chat.png" width="260" alt="Chat — markdown tables and code blocks rendered inline" />
  <img src="docs/images/markdown-preview.png" width="260" alt="Markdown file preview opened from a path link" />
  <img src="docs/images/notification.png" width="260" alt="Lock-screen push notification asking a question" />
</p>

## Features

- **Chat**: multiple concurrent sessions, tab switching, incremental SSE rendering
- **Background continuation**: processing continues host-side while the screen is closed; on return the client reconnects and catches up on the delta
- **Web Push notifications**: proactive prompts such as `AskUserQuestion` are pushed to iOS / Android; notification mode is switchable per session
- **Terminal prompt detection + quick replies**: when the terminal is waiting for input — permission dialogs, y/n confirmations, password prompts, option pickers, even ones raised by subprocesses — a banner above the chat box shows the prompt excerpt, a push notification fires, and one-tap quick-reply buttons (numbers / Y-n / arrow keys) answer it without opening the terminal view
- **Proactive auto-delivery**: turns initiated by the agent (`Monitor` / `cron` / `ScheduleWakeup`, etc.) appear immediately
- **Notification-center sync**: OS notifications, badges, and the backend unread counter are reconciled when the PWA returns to the foreground
- **File preview**: tap a path to render Markdown with syntax highlighting for 50+ languages; images (png / jpg / gif / webp) open in the same preview and zoom with a pinch, Ctrl / ⌘ + wheel, or a double tap
- **Paths open in the Mac's own apps**: on a computer, a path tapped in a reply or the notes opens on the Mac the backend runs on, as a double click in Finder would: a folder in Finder, a file in its default application. Markdown stays in the preview, and a file that would run something is only shown in its folder. An iPhone keeps everything in the preview ([docs/reference/documents.md](docs/reference/documents.md))
- **Markdown whose text stays put**: in the file preview and the notes, the text folds into the width and never moves sideways as a whole. A code block keeps its lines and scrolls inside itself; a table folds its cells at word breaks and, when still too wide, scrolls inside itself (as GitHub renders them). A pinch or Ctrl / ⌘ + wheel resizes the text, which lays out again in the width, so shrinking it fits more of a wide block. The size is shared by both, kept on the device, and also set by 10% steps from the ⚙ settings in the conversation list
- **File tree + favorites**: browse the tree from the ⋯ menu, star favorites for one-tap navigation. The list is kept on the host, so every device shows the same favorites and nothing is lost when a browser clears its storage; an agent adds one by appending a line to the file named in `PWA_FAVORITES`
- **Notes per tab**: the 📋 button opens a scratch pad that belongs to the tab. It renders like a markdown file and is never folded, however long; the line breaks and spaces of a paragraph stay as written, so a list typed line by line or a tree drawn with box lines keeps its shape. A path written in it opens with a tap, and it is editable in place. The tab's agent writes to the same file (its path is in `PWA_NOTE`), so "put that in the notes" works. The file lives in the agent's own folder (`pages/<tab id>/memo.md`, under the folder of the tier the tab works in) and stays when the tab is closed
- **Image / text attachments**: multipart upload with persisted history
- **Input that grows with the text**: the message box grows as you type and stops at three lines, so the reply above stays readable while you write; past that it scrolls inside. Once the text is longer, a small tab on the top edge (= it takes no room of its own) lets the box grow to six lines, and sending folds it back
- **Images in replies**: an image the agent writes in markdown shows in the reply. A web address is loaded with no Referer, and the picture carries the name of its host in a corner; a path on the host machine (an absolute path, `~/…` or `file://…`) is read through `/file/raw`, so the image never goes into the conversation record. A tap opens it in the file preview (or a new tab for a web image). Embedded `data:` images are not shown. The picture-in-picture window shows only the description, and the voice skips the image
- **Charts and drawings in replies**: a ```` ```chart ```` block (bar or line, a few lines of comma-separated values) and a ```` ```svg ```` block are drawn in place in the reply, with a button back to the text. An SVG is shown only as an image, so nothing in it runs or loads. Their text does not count towards the folding of long replies (see [docs/reference/figures.md](docs/reference/figures.md))
- **HTML pages open in the browser**: tapping the path of an `.html` file (in a reply, a note, the file tree or favorites) opens it in your default browser with its scripts running, served through `/file/view/…` so the images, scripts and styles it reads by relative path load as well. Pages in a folder named by `page_origin` open instead as ordinary pages from a port of their own, so what they keep in `localStorage` is still there next time (see `docs/reference/config.md`). In the iPhone app it opens in the iPhone's default browser; from a Home Screen web app it opens in Safari, because such an app has no way to hand a page to the default browser. Web links in a reply (and a tapped web image) open the same way: in the iPhone app's default browser, and in Safari from a Home Screen web app, never in a sheet inside the app. Documents (PDF, Office, TIFF), images, Markdown and code always open inside the client, also when another tool or a link in a page opens one in a new browser tab: that tab shows the client with the file in its preview
- **Documents open as pages**: tapping a PDF, an Office file (`.pptx` / `.xlsx` / `.docx`) or a TIFF opens it the same way, as its pages turned into images, stacked. Markdown is never turned into a page: it always opens in the file preview. The first opening converts it (LibreOffice and Poppler on the host) and keeps the result until the file changes (see `docs/reference/documents.md`)
- **Long replies fold without losing formatting**: a reply past 4,000 characters collapses to a preview and expands in place, staying rendered as markdown either way. The preview is cut at a block boundary outside code fences, so tables and code blocks are never sliced in half
- **Prose in another language is folded**: when Claude Code's `language` setting (in the account's `settings.json`) is Japanese and a passage of a reply is English prose, the screen folds it into one closed line that opens on a tap, and the voice, the picture-in-picture window and the push notification skip it. Code, quotes and names in a Japanese reply stay as they are. Pair it with a hook that asks Claude to say such a passage again in the configured language, and only the reply said again reaches you
- **Tool activity inline**: every tool call (Bash, Edit, Write, …) appears as a collapsible row in the conversation — tap to expand its input and result
- **The last answer stays at hand**: the agent's last reply to what you typed (or to the briefing after a rollover) is kept in a drawer that opens from 🔖 at the top right, half the screen wide, so messages between tabs that arrive later never push it out of sight
- **Status bar**: model, 5h / 7d rate-limit usage with reset times (only the windows your plan has), and context usage, always on; plan mode and remaining budget appear when the session provides them
- **Conversation forking**: branch any message into a new tab; parents and children are shown hierarchically in the drawer
- **Persistent message history**: compressed with lz-string into localStorage
- **Multi-account**: switch between personal / work etc. via the `accounts` config, and move a tab to another account from the ⋯ menu: the same tab continues its conversation there. Intended for accounts that already belong to different parties — an employer-issued one alongside your own — not for one person spreading usage across several personal subscriptions to get around limits (see [docs/reference/config.md](docs/reference/config.md))

### Optional extras

- **Desktop screen sharing**: mirror the host desktop inside the PWA and control it by touch, via [Sunshine](https://github.com/LizardByte/Sunshine) + [moonlight-web-stream](https://github.com/MrCreativ3001/moonlight-web-stream). See [docs/setup/path-b-screenshare.md](docs/setup/path-b-screenshare.md)
- **A tab as a program's model**: a program on the same Mac types a text into a tab set up for it and gets the turn's last answer back with `tabs ask`, optionally in a fresh conversation each time. Only agents marked `ask` take it, and they run without tools (see [docs/reference/ask.md](docs/reference/ask.md))
- **Requests between tabs kept as tickets**: when one tab asks another to do something, the request lives in one append-only ticket file instead of being rewritten at every hand-over, so the last tab reads the first tab's own words. Tabs add to a ticket, ask the operator through it, close it, or pass it on with `tabs ticket` (one line tells the receiving tab); only the backend writes the files, and optional check commands decide which tabs may read and write them (see [docs/reference/tickets.md](docs/reference/tickets.md))
- **Extensions**: open your own web app from the 🧩 in the top bar as a band above the chat, served from a separate process through Tailscale Serve. The chat input stays usable, and collapsing the band keeps the app running. See [docs/setup/extensions.md](docs/setup/extensions.md)

## Architecture

```
[Smartphone]                     [Host machine]
                                ┌──────────────────────┐
   PWA (Safari/Chrome) ─────┐   │ FastAPI backend      │
       │                    │   │   ├ Claude Code CLI  │
       │                    ├─▶ │   │   subprocess     │
       │                    │   │   └ Web Push (VAPID) │
   Add to home screen,      │   │                      │
   launch standalone        │   │ moonlight-web-stream │ ← optional
                            │   │   └ Sunshine         │ ← optional
                            │   └──────────────────────┘
                            │              ↕ Tailscale
                            └──────────────┘
```

- The backend runs resident on the host and launches the `claude` CLI as a **real PTY + tmux** subprocess (no SDK, no `--print` non-interactive mode). Output flows JSONL tail → SSE; input goes through tmux
- Works as-is with your existing Claude Code subscription (Pro / Max) — no API key, no metered billing
- The smartphone reaches the host over HTTPS via Tailscale; nothing is exposed to the public internet

For the detailed layer structure and the SSE / JSONL / tmux responsibilities, see [docs/internals/architecture/overview.md](docs/internals/architecture/overview.md).

## Security model

This repository is designed for a personal host machine exposed only inside a Tailscale tailnet. It has no authentication / authorization layer for public-internet deployment. Under the assumption that "anyone who can reach the tailnet has the equivalent of a login on the host", it enforces a minimal set of boundaries:

- **`/file` (GET/PUT) and `/file/raw` (image preview) are restricted to HOME plus a secrets deny list** (truth: `backend/routes/files.py::_DENY_RE`); `/file/raw` serves only png / jpg / gif / webp, never SVG:
  - SSH: `~/.ssh/`, and the bare filenames `authorized_keys` / `id_rsa` / `id_ed25519` / `id_ecdsa` / `id_dsa` / `known_hosts`
  - Cloud credentials: `~/.aws/`, `~/.gnupg/`, `~/.docker/`, `~/.kube/`, `~/.azure/`, `~/.config/gh/`, `~/.config/gcloud/`, `~/Library/Keychains/`, `~/.netrc`
  - Files that hold tokens in plain text, wherever they sit: `.env` and `.env.*` (templates named `.env.example` / `.env.sample` / `.env.template` stay readable), `.envrc`, any `secrets/` directory, `.credentials.json`, `.claude.json`, `.npmrc`, `.pypirc`, `.git-credentials`, `.pgpass`
  - Shell init / history: `~/.zshrc` / `~/.zshenv` / `~/.zprofile` / `~/.bashrc` / `~/.bash_profile` / `~/.profile` / `~/.zsh_history` / `~/.bash_history`
  - Extensions: `*.pem` / `*.key` / `*.p12` / `*.pfx`
- **`/file/view` serves pages sandboxed**: every response carries `Content-Security-Policy: sandbox allow-scripts allow-popups allow-popups-to-escape-sandbox allow-downloads` with `connect-src 'none'`. The page runs in an origin of its own, cannot call the backend or any other host, and loads images, scripts and styles from this backend only; its links open new tabs and downloads as an ordinary page's do. What a page loads is chosen under HOME minus the same deny list, by extension (HTML, CSS, JS, JSON, images, fonts, audio, video), up to 50 MB each. A file opened through a link is shown in that browser, and any other extension is shown as text when its content is text and downloaded otherwise
- **`page_origin` serves one folder with a looser sandbox**: off unless configured. The folder's files are served on a port of their own, bound to `127.0.0.1`, with the same policy as `/file/view`, but a sandbox that keeps the page's own origin and lets it run forms, pop-ups and dialogs; only moving the window above it (`target="_top"`) is withheld, so a page shown in the app's frame cannot replace the chat. Pages in the folder share one origin, separate from the backend's, so `localStorage` persists; they still cannot call the backend or any other host, and load images, scripts and styles from that port only. A page can fetch two things on that port: the files of its own folder and below it (a contents bar can read the folder's top page), and the page store (`/.store/<page path>`), one JSON document per page, so a page reads the same state from any browser or device. Name a folder whose pages you trust
- **`/hooks/event` accepts localhost only**: claude CLI hooks are loopback by design
- **Tabs start without `ANTHROPIC_API_KEY` / `ANTHROPIC_AUTH_TOKEN`**: claude would use such a key instead of the account it is logged in to, so the backend leaves them out of every tab's environment and of the tmux server's, and `bin/claude-launcher` leaves them out once more
- **`/sessions/{id}/ask` types only into tabs of agents marked `ask`**: it is plain input, as the operator's own words are, so the tabs agents work in never take it; it accepts localhost only
- **`/tickets` doors answer localhost only, and only the backend writes ticket files**: tabs reach them through `tabs ticket`, and optional check commands decide which tabs may read and write each ticket (see [docs/reference/tickets.md](docs/reference/tickets.md))
- **Markdown URLs pass through react-markdown's standard sanitizer**: dangerous schemes like `javascript:` / `data:` are blocked (only the internal `cpc-file://` and `slack://`, which hands the link to the Slack app, are passed through)
- **Web Push subscriptions / VAPID keys are stored as JSON under `backend/secrets/` / `backend/data/`** (gitignored; see `docs/reference/data-schemas.md`)

WebSockets (`/ws/pty/{sid}`, `/views/ws`, `/jsonl/stream/{sid}`) and the `/sessions/*` HTTP surface carry no authentication and rely on tailnet ACLs. Public or multi-tenant deployment would require additional middleware auth.

For the tailnet to be the only way in, the backend has to listen on loopback (`--host 127.0.0.1`, as every setup example does) with `tailscale serve` in front of it. Started with `--host 0.0.0.0`, the same unauthenticated surface is also open to every device on the host's local network.

For vulnerability reporting, the audit log, and the full threat model, see [SECURITY.md](SECURITY.md).

## Setup

The user-facing entry points are unified behind `task` ([go-task](https://taskfile.dev) required; on macOS `brew install go-task/tap/go-task`). `task --list` shows everything. `task setup` never touches user-global settings such as `~/.claude/settings.json` or shell rc files (avoiding unintended overwrites). The four prerequisites below are on you.

Two-stage structure:

- **Path A** (chat + notifications only): [docs/setup/path-a-chat.md](docs/setup/path-a-chat.md)
- **Path B** (Path A + desktop screen sharing): [docs/setup/path-b-screenshare.md](docs/setup/path-b-screenshare.md)
- **Windows (WSL2)**: [docs/setup/windows-wsl.md](docs/setup/windows-wsl.md)

### Prerequisites (the four common stumbling points — clear these before `task setup`)

1. **Put the `claude` CLI on PATH** and define a **`launch_alias` shell alias per agent** (e.g. `alias agent_a='cd /path/to/agent_a && claude'`) in `~/.zshrc` or similar (details: [docs/setup/path-a-chat.md](docs/setup/path-a-chat.md))
2. **Claude hook settings** — without the backend `/hooks/event` POST hook in `~/.claude/settings.json`, no history appears in chat ([path-a-chat.md](docs/setup/path-a-chat.md))
3. **Statusline settings** — the StatusBar stays empty unless your statusline appends `rate_limits` to the JSONL ([path-a-chat.md](docs/setup/path-a-chat.md))
4. **`jq` / `tmux`** required, plus **Tailscale** installed on both the host and the phone, joined to the same tailnet

### Fastest path (Path A, macOS / Linux)

```bash
git clone https://github.com/Synforger/claude-pwa-client.git
cd claude-pwa-client

# 1. One-shot setup (uv sync / pnpm install / config / VAPID / git hooks)
task setup
# → edit backend/config.json (agents / claude_path / accounts)

# 2. Build the frontend + run the backend (foreground, Ctrl-C to stop)
task build
task run

# In another shell, publish to the tailnet
task tailscale-serve
```

Open `https://<your-host>.tail<xxxx>.ts.net/` on your phone; on iOS Safari use Share → Add to Home Screen to install it as a PWA. Enable notifications from the ⚙ settings in the conversation list → "Enable notifications" (requires iOS 16.4+ and the home-screen install).

### Resident operation (LaunchAgent, recommended on macOS)

```bash
task install-service      # places ~/Library/LaunchAgents/<label>.plist + prints editing guidance
# edit the absolute paths inside the plist, then:
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.claudepwa.client.plist
task status               # one-shot check: LaunchAgent + port + 12-item /debug/healthcheck
```

For Linux (including WSL2) see [docs/setup/windows-wsl.md](docs/setup/windows-wsl.md); on Windows use the same procedure inside WSL2.

### After a host reboot

LaunchAgent KeepAlive should bring everything back up; check with `task status` first. If unresponsive, `task restart` kickstarts it; logs via `task logs`. Detailed recovery steps: [docs/troubleshooting/troubleshoot.md](docs/troubleshooting/troubleshoot.md).

## Configuration

Skeleton of `backend/config.json` (copy from `configs/config.example.json`):

```json
{
  "agents": {
    "agent_a": {
      "cwd": "/path/to/agent_a",
      "model": "Opus",
      "display_name": "Agent A",
      "launch_alias": "agent_a"
    }
  },
  "accounts": {
    "personal": { "display_name": "Personal", "env": {} },
    "work": { "display_name": "Work", "env": { "CLAUDE_CONFIG_DIR": "<path-to-your-claude-config-dir>" } }
  },
  "claude_path": "/path/to/claude",
  "rate_limits_log": "/path/to/rate-limits.jsonl",
  "notification_title": "Claude",
  "cors_allow_origins": []
}
```

Every field (`agents` / `accounts` / `claude_path` / `launch_alias`, etc.) and `frontend/.env.local` are documented in [docs/reference/config.md](docs/reference/config.md).

## Troubleshooting

Common stumbling points and recovery procedures are collected in [docs/troubleshooting/troubleshoot.md](docs/troubleshooting/troubleshoot.md) (Chromium HTTPS certificate errors, Sunshine encoder hangs, broken moonlight pairing, `__pycache__` import accidents, the PWA bundle update flow, claude_sid recovery after a session ends, and more).

## Documentation

- User guide index: [docs/README.md](docs/README.md)
- Setup: [docs/setup/path-a-chat.md](docs/setup/path-a-chat.md) (Path A, fastest on macOS / Linux) / [docs/setup/path-b-screenshare.md](docs/setup/path-b-screenshare.md) (add screen sharing) / [docs/setup/windows-wsl.md](docs/setup/windows-wsl.md) (Windows)
- When stuck: [docs/troubleshooting/troubleshoot.md](docs/troubleshooting/troubleshoot.md)
- Configuration reference: [docs/reference/config.md](docs/reference/config.md)

Internal material for contributors lives in [docs/internals/](docs/internals/) (you never need it just to use the PWA).

## License

Apache License 2.0 (see `LICENSE` / `NOTICE`).

Dependency license audit (2026-06-29): all backend Python deps and frontend npm production deps are **permissive** (MIT / BSD / Apache-2.0 / ISC / MPL-2.0 weak copyleft / PSF / CC0-1.0); zero strong copyleft (GPL / AGPL / LGPL / SSPL). The per-package listing and license summary live in [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).

Sunshine / moonlight-web-stream are GPL-3.0, but this repository neither bundles nor links them: they run as separate processes and are integrated over HTTP / WebRTC, so GPL copyleft does not propagate (per the FSF GPL FAQ, process separation does not normally create a derivative work). In particular, moonlight-web-stream is only loaded by the PWA frontend as `<iframe src="/moonlight/">` — a web server the user builds and runs separately, reverse-proxied via Tailscale Serve (this repo ships neither its source nor binaries; an iframe is a separate document context, i.e. aggregation, not a derivative work). Device-side Moonlight clients (iOS / Android / PC native apps) are not part of this repo's path (the PWA is browser-only and uses moonlight-web-stream exclusively).

Derivative works must retain `NOTICE` and mark modified key files accordingly (Apache-2.0 §4). When adding / removing / bumping dependencies, regenerate `THIRD_PARTY_NOTICES.md` with `task gen-notices`.

## Acknowledgements

- [Claude Code](https://docs.claude.com/en/docs/claude-code) — Anthropic's official CLI
- [Sunshine](https://github.com/LizardByte/Sunshine) — self-hosted game streaming server
- [moonlight-web-stream](https://github.com/MrCreativ3001/moonlight-web-stream) — bridge that receives Sunshine in the browser over WebRTC
