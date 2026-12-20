// Golden path: the load watch over a real child tab's busy loop, on a machine whose load is only written in a file.
//
// A backend of its own runs with a platform root of the run and a settings file whose times are seconds. A parent tab
// opens a child through the real door, so the child's terminal is a real shell on the backend's tmux socket. From that
// shell a busy loop is started by a shell that ends at once, so the loop has lost its parent. The sample file holds
// the real processes of the run's tabs and a 1-minute load over the line (`helpers/load_sample.py`), so nothing loads
// the machine but the one loop. The settings put the tabs' own line low (`tab_ratio`), so the one loop's CPU crosses it
// and the tabs' CPU without the loop is under its line out. Then:
//   - `tabs capacity --machine --json` lists the loop to the parent tab under the child's name, orphaned, with its
//     parent, and to any other reader under the name cell of a tab it may not see
//   - the state file goes to `stop`
//   - the child is told once, not again within `notify_minutes`, then again with its parent
//   - with the load back under the line, the tabs a hook stopped are woken one a look, and the record is emptied
// The loop is killed at the end, and by the teardown when a step failed.
import { execFileSync, spawnSync } from 'node:child_process'
import { existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { test, expect } from '@playwright/test'
import { PeerBackend } from '../../helpers/peer-backends.js'

const __dirname = dirname(fileURLToPath(import.meta.url))
const REPO = resolve(__dirname, '..', '..', '..', '..')
const LOAD_SAMPLE = resolve(__dirname, '..', '..', 'helpers', 'load_sample.py')
const PORT = 18880
const SOCKET = `cpc-e2e-${PORT}`
const PARENT = 'ses_lw_parent0'
const PLATFORM = 'ses_lw_platform'
const CHILD_TITLE = 'busy child'
// What a reader that may not see a tab gets in the name and tier cells (`backend/cli/hidden_tabs.py`)
const HIDDEN_NAME = '(別の境界のタブ)'
const HIDDEN_TIER = '別の境界'
const PYTHON = [process.env.CPC_E2E_PYTHON, resolve(REPO, '.venv', 'bin', 'python3')]
  .find((path) => path && existsSync(path)) || 'python3'
// Seconds instead of minutes: a look every 3 s, a bundle old enough after 3 s, a second notice after 30 s.
const SETTINGS = `
[line]
tab_ratio = 0.05
tab_exit_ratio = 0.04
pressure_stop = 4
[bundles]
cpu_percent = 50
age_minutes = 0.05
notify_minutes = 0.5
[wake]
interval_minutes = 0.05
[notify]
platform_tier = "tiers/platform"
`
const LOOK_MS = 3_000
const NOTIFY_MS = 30_000

const sleep = (ms) => new Promise((done) => setTimeout(done, ms))

// `explain` (when given) says what the machine looked like when the wait ran out, so a run that fails where it cannot
// be watched (a CI runner) names its cause in its own error.
async function until(read, { timeout = 30_000, step = 500, explain = null } = {}) {
  const deadline = Date.now() + timeout
  for (;;) {
    const value = read()
    if (value) return value
    if (Date.now() > deadline) throw new Error(`not reached in ${timeout} ms: ${read}${explain ? `\n${explain()}` : ''}`)
    await sleep(step)
  }
}

test.describe('golden: load-watch', () => {
  test.describe.configure({ timeout: 180_000 })
  let backend
  let root
  let sample
  let loopPid = null

  const tmux = (...args) => spawnSync('tmux', ['-L', SOCKET, ...args], { encoding: 'utf-8', timeout: 5_000 })
  const writeSample = (load1, tabs) => execFileSync(PYTHON, [LOAD_SAMPLE, sample, String(load1), ...tabs])
  const state = () => {
    try { return JSON.parse(readFileSync(resolve(root, 'state', 'platform', 'load-line.json'), 'utf-8')) } catch (_) { return null }
  }
  const told = (record, tag) => readFileSync(record, 'utf-8').split('\n').filter(Boolean).map((line) => JSON.parse(line))
    .filter((row) => row.type === 'user' && String(row.message?.content).includes(`<${tag}`))
  // What a tab's terminal needs and what the backend said about it: the tmux server of the run's socket, the login shell
  // the terminal starts (`PTY_INITIAL_ARGV` of `backend/terminal/runner.py`) and the tail of the backend's own log.
  const whyNoTerminal = () => {
    const sessions = tmux('list-sessions')
    const shell = spawnSync('sh', ['-c', 'command -v zsh'], { encoding: 'utf-8' })
    const logs = resolve(backend.runtimeDir, 'logs')
    const tails = existsSync(logs) ? readdirSync(logs).map((name) => {
      const lines = readFileSync(resolve(logs, name), 'utf-8').split('\n').filter(Boolean)
      return `--- ${name}\n${lines.slice(-40).join('\n')}`
    }) : []
    return [`tmux -L ${SOCKET} list-sessions: ${sessions.stdout.trim() || sessions.stderr.trim() || '(nothing)'}`,
      `zsh on PATH: ${shell.stdout.trim() || 'no'}`, ...tails].join('\n')
  }
  // What the child's terminal shows when the line typed into it did not start the loop (a menu of the shell, an error).
  const pane = (name) => () => {
    const shown = tmux('capture-pane', '-p', '-t', name)
    return `tmux capture-pane of ${name}:\n${shown.stdout.trimEnd() || shown.stderr.trim() || '(nothing)'}`
  }
  const killLoop = () => {
    if (loopPid === null) return
    try { process.kill(loopPid, 'SIGKILL') } catch (_) { /* already gone */ }
    loopPid = null
  }

  test.beforeAll(async () => {
    root = mkdtempSync(resolve(tmpdir(), 'cpc-load-watch-'))
    mkdirSync(resolve(root, 'manifest'), { recursive: true })
    writeFileSync(resolve(root, 'manifest', 'load-line.toml'), SETTINGS)
    sample = resolve(root, 'sample.json')
    writeSample(0.5, [])
    backend = new PeerBackend({ name: 'load-watch', port: PORT,
      extraEnv: { AGENT_PLATFORM_ROOT: root, CPC_LOAD_SAMPLE_FILE: sample } })
    await backend.start()
  })

  test.afterAll(async () => {
    killLoop()
    await backend?.stop()
    if (root) rmSync(root, { recursive: true, force: true })
  })

  test('tells the owner of a long busy loop, its parent later, and wakes the stopped tabs under the line', async () => {
    const seed = async (data) => {
      const res = await backend.api.post('/debug/e2e/seed', { data: { account_id: 'e2e', ...data } })
      if (!res.ok()) throw new Error(`seed ${data.sid}: ${res.status()} ${await res.text()}`)
      return res.json()
    }
    const parentRecord = (await seed({ sid: PARENT, title: 'load head', tier: 'tiers/Work' })).jsonl_path
    await seed({ sid: PLATFORM, title: 'platform', tier: 'tiers/platform' })

    // The parent opens a child through the real door: its terminal is a real shell carrying the parent's id. The
    // child has no record yet, so the first message cannot be written and the door answers 409; the tab stands.
    await backend.api.post(`/sessions/${PARENT}/children`, { multipart: { text: 'run a busy loop', title: CHILD_TITLE } })
    const sessions = await (await backend.api.get('/sessions')).json()
    const child = sessions.find((row) => row.parent_id === PARENT && row.child).id
    await until(() => tmux('has-session', '-t', `pwa-${child}`).status === 0, { explain: whyNoTerminal })
    expect(tmux('show-environment', '-t', `pwa-${child}`, 'PWA_PARENT_SID').stdout.trim()).toBe(`PWA_PARENT_SID=${PARENT}`)
    const childRecord = (await seed({ sid: child, title: CHILD_TITLE, child: true, parent_id: PARENT,
      tier: 'tiers/Work' })).jsonl_path

    // From the child's shell, a shell that starts the busy loop and ends: the loop's parent is gone.
    const pidFile = resolve(root, 'loop.pid')
    await sleep(2_000)                                        // the login shell of the pane reads its files first
    tmux('send-keys', '-t', `pwa-${child}`,
      `sh -c '"${PYTHON}" -c "while True: pass" & echo $! > "${pidFile}"'`, 'Enter')
    loopPid = Number(await until(() => existsSync(pidFile) && readFileSync(pidFile, 'utf-8').trim(),
      { explain: pane(`pwa-${child}`) }))
    // The sample keeps the age the loop had when it was written: let it pass `age_minutes` (3 s) first.
    await sleep(LOOK_MS + 1_500)

    const cores = JSON.parse(execFileSync(PYTHON, ['-c', 'import os, json; print(json.dumps(os.cpu_count()))']))
    writeSample(cores * 2, [PARENT, PLATFORM, child])

    // `--machine` asks the backend nothing, so it shows a bundle by name only to the tab that asks (`PWA_SID`), its
    // children and its parent. The list names the loop to its parent under the child's name, orphaned; any other
    // reader gets the name cell of a tab it may not see.
    const capacity = (reader) => {
      const { PWA_SID: _own, PWA_PARENT_SID: _parent, ...ambient } = process.env
      const env = { ...ambient, AGENT_PLATFORM_ROOT: root, CPC_LOAD_SAMPLE_FILE: sample, CPC_DATA_DIR: backend.dataDir,
        ...(reader ? { PWA_SID: reader } : {}) }
      return JSON.parse(execFileSync(PYTHON, [resolve(REPO, 'backend', 'cli', 'tabs.py'), 'capacity', '--machine', '--json'],
        { cwd: REPO, env })).top.find((entry) => entry.tab === child)
    }
    const loop = capacity(PARENT)
    expect(loop).toMatchObject({ name: CHILD_TITLE, parent: PARENT, orphaned: true, outside: false })
    expect(loop.cpu_percent).toBeGreaterThanOrEqual(50)
    expect(capacity(null)).toMatchObject({ name: HIDDEN_NAME, tier: HIDDEN_TIER, cwd: null, command: null, orphaned: true })

    // The state file goes to stop.
    await until(() => state()?.state === 'stop')

    // The child is told once, and not again within `notify_minutes`; its parent hears nothing yet.
    const first = await until(() => told(childRecord, 'heavy-bundle').length === 1 && Date.now())
    expect(told(childRecord, 'heavy-bundle')[0].message.content).toContain('Choose one: stop it')
    await sleep(NOTIFY_MS - 2 * LOOK_MS - (Date.now() - first))
    expect(told(childRecord, 'heavy-bundle')).toHaveLength(1)
    expect(told(parentRecord, 'heavy-bundle')).toHaveLength(0)

    // After `notify_minutes` the loop still runs: the child is told again, and its parent with it.
    await until(() => told(childRecord, 'heavy-bundle').length === 2 && told(parentRecord, 'heavy-bundle').length === 1,
      { timeout: 4 * LOOK_MS + 10_000 })
    expect(told(parentRecord, 'heavy-bundle')[0].message.content).toContain('it still runs, so you are told too')
    killLoop()

    // The hook stopped two calls of the child and one of the parent (and one of no tab) above the line.
    const blocked = resolve(root, 'state', 'platform', 'load-blocked.jsonl')
    const row = (tab, command) => JSON.stringify({ at: new Date().toISOString(), session_id: 'c', tab, cwd: '/work', command })
    writeFileSync(blocked, [row(child, 'pytest -n 8'), row(PARENT, 'make build'), row(child, 'pytest -k one'),
      row(null, 'no tab')].join('\n') + '\n')

    // Back under the line: one tab is woken a look, the child (oldest row) first with both its calls, then the parent.
    writeSample(0.5, [PARENT, PLATFORM, child])
    await until(() => state()?.state === 'under')
    const childWoken = await until(() => told(childRecord, 'load-line-under').length === 1 && Date.now())
    const wake = told(childRecord, 'load-line-under')[0].message.content
    expect(wake).toContain('pytest -n 8 (in /work)')
    expect(wake).toContain('pytest -k one (in /work)')
    const parentWoken = await until(() => told(parentRecord, 'load-line-under').length === 1 && Date.now())
    expect(parentWoken - childWoken).toBeGreaterThan(LOOK_MS / 2)
    await sleep(2 * LOOK_MS)
    expect(told(childRecord, 'load-line-under')).toHaveLength(1)
    expect(readFileSync(blocked, 'utf-8')).toBe('')
  })
})
