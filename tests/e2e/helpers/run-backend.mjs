#!/usr/bin/env node
// playwright webServer launcher.
// Boots the v2 backend on port 18765 (≠ prod 8765 LaunchAgent) with a tmp
// data dir + minimal config + stub claude binary so the operator's real chat
// history is never touched. SIGINT / SIGTERM tear the child down cleanly.
// `--stop` stops the backend that a launcher of the same runtime folder started (= helpers/backend-pidfile.mjs).
import { spawn, spawnSync } from 'node:child_process'
import { mkdirSync, writeFileSync, rmSync, existsSync } from 'node:fs'
import { homedir } from 'node:os'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { removePidFile, stopBackend, writePidFile } from './backend-pidfile.mjs'
import { makePlatformRoot, withPlatformRoot } from './platform-root.mjs'

const __dirname = dirname(fileURLToPath(import.meta.url))
const E2E_ROOT = resolve(__dirname, '..')
const REPO_ROOT = resolve(E2E_ROOT, '..', '..')

// A second backend of the same run (= the peer scenarios start two) names its own folder; one that starts again
// after being stopped keeps what the first run wrote (CPC_E2E_REUSE_RUNTIME=1).
const RUNTIME = process.env.CPC_E2E_RUNTIME_DIR
  ? resolve(process.env.CPC_E2E_RUNTIME_DIR)
  : resolve(E2E_ROOT, 'fixtures', '_runtime')
const REUSE_RUNTIME = process.env.CPC_E2E_REUSE_RUNTIME === '1'

// `--stop` stops the backend a launcher of this runtime folder started (= the one its pid file names) and does nothing
// else: it must come before the folders below are wiped and made again.
if (process.argv.includes('--stop')) {
  process.exit(await stopBackend(RUNTIME))
}

const DATA_DIR = resolve(RUNTIME, 'data')
const LOGS_DIR = resolve(RUNTIME, 'logs')
const SECRETS_DIR = resolve(RUNTIME, 'secrets')
// What the user and their agents write (favorites.txt). The default is under the real HOME,
// so the test backend gets its own, or a run would rewrite the operator's list.
const USER_DIR = resolve(RUNTIME, 'user')
// The folder the test agents run in. A tab's memo is written under it (`pages/<tab id>/memo.md`), so it is not
// the real HOME.
const AGENT_DIR = resolve(RUNTIME, 'agent')
const CONFIG_PATH = resolve(RUNTIME, 'config.json')
// The platform root the backend runs in: a scenario that needs a root with content of its own names it
// (`CPC_E2E_PLATFORM_ROOT`), every other run gets an empty one in the runtime folder. It is never the root of whoever
// started the run (= helpers/platform-root.mjs).
const PLATFORM_ROOT = process.env.CPC_E2E_PLATFORM_ROOT
  ? resolve(process.env.CPC_E2E_PLATFORM_ROOT)
  : resolve(RUNTIME, 'platform')
const RATE_LIMITS_LOG = resolve(RUNTIME, 'rate-limits.jsonl')
// The one notebook of Deck this backend knows (`deck_books_dir`): declared here, left empty. A scenario of the Deck screens fills it
// (= helpers/deck-sample.js). Without this key a machine with a platform root would read the operator's real books.
const DECK_DIR = resolve(RUNTIME, 'deck')
const DECK_BOOKS_DIR = resolve(DECK_DIR, 'books')
const DECK_BOOK = 'e2e'

const PORT = process.env.CPC_E2E_PORT || '18765'
// The page origin's folder and port (= the setting `page_origin`): HTML in this folder opens from its own port. The
// folder is under HOME, as the backend serves nothing outside it, and apart from the folders other scenarios write.
const PAGE_ORIGIN_DIR = resolve(homedir(), '.cache', 'cpc-e2e', 'page-origin')
const PAGE_ORIGIN_PORT = Number(PORT) + 10

// Fresh tmp tree per launch — global-teardown also wipes this but a crashed
// run could leave stale files. Idempotent.
if (!REUSE_RUNTIME) rmSync(RUNTIME, { recursive: true, force: true })
mkdirSync(DATA_DIR, { recursive: true })
mkdirSync(LOGS_DIR, { recursive: true })
mkdirSync(SECRETS_DIR, { recursive: true, mode: 0o700 })
mkdirSync(USER_DIR, { recursive: true })
mkdirSync(PAGE_ORIGIN_DIR, { recursive: true })
mkdirSync(AGENT_DIR, { recursive: true })
mkdirSync(DECK_BOOKS_DIR, { recursive: true })
makePlatformRoot(PLATFORM_ROOT)
// One line of a declaration file: <book name> <database file> <place folder> <readable boundary> (- = none).
writeFileSync(resolve(DECK_BOOKS_DIR, 'e2e.txt'), `${DECK_BOOK} ${resolve(DECK_DIR, 'e2e.sqlite3')} ${resolve(DECK_DIR, 'place')} -\n`)

// Isolate the e2e account's claude config dir to fixtures/_runtime/.claude
// so the resolved projects dir is fixtures/_runtime/.claude/projects, NOT
// the operator's real ~/.claude/projects. Without this override
// backend._common.config._projects_dirs_from_accounts falls back to $HOME/.claude
// and the seed channel happily writes JSONL into the real chat tree.
const E2E_CLAUDE_DIR = resolve(RUNTIME, '.claude')
mkdirSync(E2E_CLAUDE_DIR, { recursive: true })
// A second account whose Claude Code settings ask for Japanese, for the scenarios about prose
// written in another language (= the first account stays without a language, so English fixtures render as is).
const E2E_JA_CLAUDE_DIR = resolve(RUNTIME, '.claude-ja')
mkdirSync(E2E_JA_CLAUDE_DIR, { recursive: true })
writeFileSync(resolve(E2E_JA_CLAUDE_DIR, 'settings.json'), JSON.stringify({ language: '日本語' }))

// An API tab (`CPC_E2E_API_TABS=1`): a tab with no Claude Code whose conversation a program writes to a record file, and
// the wallet it spends from. The record starts with one answer that carries a `usage` (= 12,300 tokens of context) and
// the wallet with this month's spend, so a scenario sees both on the screen without writing anything first.
const API_TABS = process.env.CPC_E2E_API_TABS === '1'
const API_DIR = resolve(RUNTIME, 'api')
const API_RECORD = resolve(API_DIR, 'support-bot.jsonl')
const API_SPEND = resolve(API_DIR, 'spend.json')
const API_SOURCE_DIR = resolve(RUNTIME, 'api-source')
const API_SOURCE_TABS = resolve(API_SOURCE_DIR, 'tabs.json')
const API_SOURCE_SETTINGS = resolve(RUNTIME, 'api-source-config', 'settings.json')
if (API_TABS) {
  mkdirSync(API_DIR, { recursive: true })
  const at = new Date()
  const row = (type, uuid, message) => JSON.stringify({ type, uuid, timestamp: at.toISOString(), message })
  writeFileSync(API_RECORD, [
    row('user', 'api-u1', { role: 'user', content: 'How long is the return window?' }),
    row('assistant', 'api-a1', {
      id: 'msg_api_a1', role: 'assistant', model: 'claude-sonnet-5-5', stop_reason: 'end_turn',
      content: [{ type: 'text', text: 'Thirty days from delivery.' }],
      usage: { input_tokens: 300, cache_read_input_tokens: 12000, cache_creation_input_tokens: 0, output_tokens: 8 },
    }),
  ].join('\n') + '\n')
  const month = `${at.getFullYear()}-${String(at.getMonth() + 1).padStart(2, '0')}`
  writeFileSync(API_SPEND, JSON.stringify({ month, spent: 123, limit: 1000, currency: 'JPY', updated_at: at.toISOString() }))
  // A program that lists its own tabs (`api_tab_sources`): one tab whose amount the program says (42,000 of a window of
  // 100,000), its own spend, and two settings the settings screen may change. The settings file is not there yet.
  mkdirSync(resolve(API_SOURCE_DIR, 'conversations'), { recursive: true })
  mkdirSync(dirname(API_SOURCE_SETTINGS), { recursive: true })
  writeFileSync(resolve(API_SOURCE_DIR, 'conversations', 'g-trip.jsonl'), [
    row('user', 'src-u1', { role: 'user', content: 'Where shall we stay?' }),
    row('assistant', 'src-a1', {
      id: 'msg_src_a1', role: 'assistant', model: 'claude-haiku-5-5', stop_reason: 'end_turn',
      content: [{ type: 'text', text: 'Three inns near the station.' }],
      usage: { input_tokens: 999, cache_read_input_tokens: 0, cache_creation_input_tokens: 0, output_tokens: 8 },
    }),
  ].join('\n') + '\n')
  writeFileSync(API_SOURCE_TABS, JSON.stringify({
    updated_at: at.toISOString(),
    context_window: 100000,
    settings_fields: [
      { key: 'monthly_budget_usd', label: 'Monthly budget', unit: 'USD', min: 1, max: 1000, step: 1, default: 100 },
      { key: 'rollover_percent', label: 'Rollover at', unit: '%', min: 10, max: 95, step: 1, default: 60 },
    ],
    tabs: [{ name: 'g-trip', title: 'Trip group', record: resolve(API_SOURCE_DIR, 'conversations', 'g-trip.jsonl'),
      context_tokens: 42000, spend: { month, spent: 0.5, limit: 50, currency: 'USD' } }],
  }))
}

// Agents a scenario adds to the test configuration (`CPC_E2E_AGENTS`, JSON like the setting `agents`), after the ones
// below. A key of one of those replaces its entry and keeps its place in the order.
const EXTRA_AGENTS = JSON.parse(process.env.CPC_E2E_AGENTS || '{}')

const config = {
  agents: {
    agent_e2e: {
      cwd: AGENT_DIR,
      model: 'Opus',
      display_name: 'E2E Agent',
      launch_alias: 'agent_e2e',
    },
    // An agent with a voice that also listens. The speech and listening engines are the
    // test backend's own fixtures (= backend/routes/debug_e2e.py), standing in for engine processes.
    agent_e2e_voice: {
      cwd: AGENT_DIR,
      model: 'Opus',
      display_name: 'E2E Voice Agent',
      launch_alias: 'agent_e2e_voice',
      voice: {
        engine: `http://127.0.0.1:${PORT}/ext/fixture-voice`,
        speaker: 1,
        marks: { calm: { speedScale: 1.1 }, happy: { speedScale: 1.2 } },
        default: 'calm',
        // CPC_E2E_LISTEN_ENGINE / CPC_E2E_TURN_MODEL point the agent at a real listening engine and a
        // real Smart Turn model (= the live scenario, scenarios/live/voice-conversation.spec.js).
        listen: {
          engine: process.env.CPC_E2E_LISTEN_ENGINE || `http://127.0.0.1:${PORT}/ext/fixture-listen`,
          ...(process.env.CPC_E2E_TURN_MODEL ? { turn: process.env.CPC_E2E_TURN_MODEL } : {}),
        },
      },
    },
  },
  accounts: {
    e2e: {
      display_name: 'E2E',
      env: { CLAUDE_CONFIG_DIR: E2E_CLAUDE_DIR },
    },
    e2e_ja: {
      display_name: 'E2E (Japanese)',
      env: { CLAUDE_CONFIG_DIR: E2E_JA_CLAUDE_DIR },
    },
  },
  // Served by the test backend itself (= backend/routes/debug_e2e.py fixture_router),
  // standing in for an extension that Tailscale Serve would mount in production.
  // The second one opens as a page (the whole space above the chat input) instead of a band.
  extensions: [
    { id: 'fixture', title: 'Fixture', icon: '🧪' },
    { id: 'fixture-page', title: 'Fixture page', icon: '📄', view: 'page' },
  ],
  page_origin: { folder: PAGE_ORIGIN_DIR, port: PAGE_ORIGIN_PORT },
  // The usage log is the run's own file: without this key, a machine with a platform root makes the test backend read
  // the operator's real log, and what the screens show then depends on their plan.
  rate_limits_log: RATE_LIMITS_LOG,
  deck_books_dir: DECK_BOOKS_DIR,
  claude_path: '/usr/bin/true',
  cors_allow_origins: ['*'],
  ...(API_TABS ? {
    api_accounts: { api: { display_name: 'API', spend: API_SPEND } },
    api_tabs: { 'support-bot': { title: 'Support bot', agent_id: 'agent_e2e', account: 'api', record: API_RECORD } },
    api_tab_sources: { 'line-group': { tabs: API_SOURCE_TABS, agent_id: 'agent_e2e', account: 'api',
      settings: API_SOURCE_SETTINGS } },
  } : {}),
  // The other machines this backend may message (= `agent_message_peers`), as JSON: {"<name>": {"url", "address"}}.
  // `address` is where the other backend's calls come from: 127.0.0.1 when both run on this machine.
  ...(process.env.CPC_E2E_PEERS ? { agent_message_peers: JSON.parse(process.env.CPC_E2E_PEERS) } : {}),
  // The name the other machine's screen writes for this machine (= `machine_display_name`); without it the host's name is written (= a CI runner's).
  ...(process.env.CPC_E2E_MACHINE_DISPLAY_NAME ? { machine_display_name: process.env.CPC_E2E_MACHINE_DISPLAY_NAME } : {}),
}
Object.assign(config.agents, EXTRA_AGENTS)
writeFileSync(CONFIG_PATH, JSON.stringify(config, null, 2))

// VAPID is generated lazily by backend/cli/gen_vapid.py in prod; for e2e a
// throwaway pair is fine. Push scenarios run against a mock subscription anyway.
const vapidPath = resolve(SECRETS_DIR, 'vapid.json')
if (!existsSync(vapidPath)) {
  writeFileSync(vapidPath, JSON.stringify({
    public_key: 'BDe2eMockPublicKeyDoNotUseInProductionDoNotUseInProductionAA',
    private_key: 'e2eMockPrivateKeyDoNotUseInProductionAA',
    subject: 'mailto:e2e@example.invalid',
  }, null, 2))
}

// tmux socket isolation (2026-07-15, resume-storm incident): tmux's namespace
// is user-global, so port/data-dir isolation alone is NOT enough — this
// backend's maintenance would see the operator's production pwa-* sessions
// as unmanaged leftovers and kill them (which then fight the prod backend's
// auto-resume in a loop). Every tmux call in the backend goes through
// tmux_base_argv(), which honours CPC_TMUX_SOCKET, so the e2e backend lives
// on its own socket and can never touch the default-socket sessions.
const TMUX_SOCKET = process.env.CPC_TMUX_SOCKET || 'cpc-e2e'

const env = {
  ...withPlatformRoot(process.env, PLATFORM_ROOT),
  CPC_DATA_DIR: DATA_DIR,
  CPC_LOGS_DIR: LOGS_DIR,
  CPC_SECRETS_DIR: SECRETS_DIR,
  CPC_USER_DIR: USER_DIR,
  CPC_CONFIG_PATH: CONFIG_PATH,
  CPC_E2E: '1',
  CPC_TMUX_SOCKET: TMUX_SOCKET,
  PYTHONUNBUFFERED: '1',
}

// Single-stage spawn: resolve the python binary up front so SIGTERM reaches
// uvicorn directly. A launcher such as `uv run` adds a process layer that swallows
// signals (= orphans uvicorn on teardown), so we bypass it.
//
// Resolution order:
//   1. $CPC_E2E_PYTHON                       (= explicit override)
//   2. <repo>/.venv/bin/python3              (= what `uv sync` / `task setup` builds)
//   3. `python3` on PATH                     (= last resort)
const candidates = [
  process.env.CPC_E2E_PYTHON,
  resolve(REPO_ROOT, '.venv', 'bin', 'python3'),
].filter(Boolean)
const pythonBin = candidates.find((p) => existsSync(p)) || 'python3'

// `e2e_backend.py` is uvicorn with the sites outside cut off (= no scenario reaches the real web).
const child = spawn(pythonBin, [
  resolve(__dirname, 'e2e_backend.py'), 'backend.main:app',
  '--host', '127.0.0.1', '--port', PORT,
], {
  cwd: REPO_ROOT,
  env,
  stdio: ['ignore', 'inherit', 'inherit'],
})
// The pids `--stop` signals; removed when this launcher ends (= the `exit` handler below).
writePidFile(RUNTIME, { uvicornPid: child.pid, port: PORT, tmuxSocket: TMUX_SOCKET })

// Tear down the isolated tmux server (kills any fixture sessions + their
// stub processes). Safe by construction: it only ever addresses the e2e
// socket, never the default one.
// Synchronous, so it has finished before this process exits (an asynchronous spawn from an exit handler may never run).
const killE2eTmuxServer = () => {
  try {
    spawnSync('tmux', ['-L', TMUX_SOCKET, 'kill-server'], { stdio: 'ignore', timeout: 5_000 })
  } catch (_) { /* tmux absent / server already gone */ }
}

let shuttingDown = false
const shutdown = (sig) => {
  if (shuttingDown) return
  shuttingDown = true
  try { child.kill(sig) } catch (_) { /* benign: child already gone */ }
  killE2eTmuxServer()
  // hard fallback if uvicorn ignores SIGTERM (= during long shutdown hooks)
  setTimeout(() => { try { child.kill('SIGKILL') } catch (_) {} }, 5_000).unref()
}
process.on('SIGINT', () => shutdown('SIGINT'))
process.on('SIGTERM', () => shutdown('SIGTERM'))
process.on('exit', () => {
  try { child.kill('SIGTERM') } catch (_) { /* benign */ }
  killE2eTmuxServer()
  removePidFile(RUNTIME)
})

child.on('exit', (code, sig) => {
  process.exitCode = code ?? (sig ? 1 : 0)
})
