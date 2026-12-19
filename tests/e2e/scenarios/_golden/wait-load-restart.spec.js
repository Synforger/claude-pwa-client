// Golden path: a tab that asked to be woken when the load is back, while the backend was stopped, is woken once the
// restarted backend sees the machine under its line.
//
// A backend of its own runs with a platform root of the run and a settings file whose times are seconds; the machine's
// load is only written in a sample file. The machine is first over the line (`stop`: the memory pressure is at the level
// that stops new heavy runs, with no process loading the CPU). Then:
//   - the backend is stopped, and `tabs wait-load` (its module, which is run the way the command runs it) is run with the
//     backend down: it adds one row of kind `wait` to the record of stopped calls, and says so a second time for the
//     same sentence instead of adding it again
//   - the backend is started again over the same runtime folder: while the machine is over the line the tab is not woken
//     and its row stays
//   - with the load back under the line the tab is woken once, with its sentence, and the row is taken out of the record
import { execFileSync } from 'node:child_process'
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { test, expect } from '@playwright/test'
import { PeerBackend } from '../../helpers/peer-backends.js'

const __dirname = dirname(fileURLToPath(import.meta.url))
const REPO = resolve(__dirname, '..', '..', '..', '..')
const PORT = 18850
const TAB = 'ses_lwr_waiter'
const SENTENCE = 'run the heavy suite once the load is back'
const PYTHON = [process.env.CPC_E2E_PYTHON, resolve(REPO, '.venv', 'bin', 'python3')]
  .find((path) => path && existsSync(path)) || 'python3'
// The memory pressure levels of the sample: critical stops (`pressure_stop`), normal is under the line
const CRITICAL = 4
const NORMAL = 1
// Seconds instead of minutes: a look every 3 s.
const SETTINGS = `
[line]
tab_ratio = 0.75
tab_exit_ratio = 0.6
pressure_stop = 4
[bundles]
age_minutes = 30
[hook]
stale_minutes = 30
[wake]
interval_minutes = 0.05
`
const LOOK_MS = 3_000

const sleep = (ms) => new Promise((done) => setTimeout(done, ms))

async function until(read, { timeout = 30_000, step = 500 } = {}) {
  const deadline = Date.now() + timeout
  for (;;) {
    const value = read()
    if (value) return value
    if (Date.now() > deadline) throw new Error(`not reached in ${timeout} ms: ${read}`)
    await sleep(step)
  }
}

test.describe('golden: wait-load across a stop of the backend', () => {
  test.describe.configure({ timeout: 150_000 })
  let backend
  let root
  let sample

  const writeSample = (pressure) => writeFileSync(sample,
    JSON.stringify({ load: [0.5, 0.5, 0.5], cores: 8, pressure, processes: [], cwds: {} }))
  const state = () => {
    try { return JSON.parse(readFileSync(resolve(root, 'state', 'platform', 'load-line.json'), 'utf-8')).state } catch (_) { return null }
  }
  const blocked = () => resolve(root, 'state', 'platform', 'load-blocked.jsonl')
  const rows = () => (existsSync(blocked()) ? readFileSync(blocked(), 'utf-8').split('\n').filter(Boolean).map((line) => JSON.parse(line)) : [])
  const wakes = (record) => readFileSync(record, 'utf-8').split('\n').filter(Boolean).map((line) => JSON.parse(line))
    .filter((row) => row.type === 'user' && String(row.message?.content).includes('<load-line-under>'))

  // What the command sees in the tab's shell: the platform root of the run and the tab's id, nothing of the real tab's.
  const loadWait = () => {
    const { PWA_SID: _own, PWA_PARENT_SID: _parent, AGENT_CHILD: _child, ...ambient } = process.env
    return execFileSync(PYTHON, ['-m', 'backend.cli.wait_load', SENTENCE], {
      cwd: REPO, encoding: 'utf-8',
      env: { ...ambient, AGENT_PLATFORM_ROOT: root, CPC_DATA_DIR: backend.dataDir, PWA_SID: TAB } })
  }

  test.beforeAll(() => {
    root = mkdtempSync(resolve(tmpdir(), 'cpc-wait-load-'))
    mkdirSync(resolve(root, 'manifest'), { recursive: true })
    writeFileSync(resolve(root, 'manifest', 'load-line.toml'), SETTINGS)
    sample = resolve(root, 'sample.json')
    backend = new PeerBackend({ name: 'wait-load', port: PORT,
      extraEnv: { AGENT_PLATFORM_ROOT: root, CPC_LOAD_SAMPLE_FILE: sample } })
  })

  test.afterAll(async () => {
    await backend?.stop()
    if (root) rmSync(root, { recursive: true, force: true })
  })

  test('a row added while the backend is stopped wakes the tab once the restarted backend sees the load under the line', async () => {
    writeSample(CRITICAL)
    await backend.start()
    const seeded = await backend.api.post('/debug/e2e/seed', { data: { account_id: 'e2e', sid: TAB, title: 'waiter', tier: 'tiers/Work' } })
    if (!seeded.ok()) throw new Error(`seed ${TAB}: ${seeded.status()} ${await seeded.text()}`)
    const record = (await seeded.json()).jsonl_path
    await until(() => state() === 'stop')

    // The backend is down: the command reads the state file and the record itself.
    await backend.stop()
    expect(loadWait()).toContain('線の下に戻ったら起こします')
    expect(loadWait()).toContain('既に頼んであります')
    expect(rows()).toHaveLength(1)
    expect(rows()[0]).toMatchObject({ tab: TAB, command: SENTENCE, kind: 'wait', session_id: null })

    // The backend starts again over the same runtime folder, still over the line: nobody is woken, the row stays.
    await backend.start({ reuse: true })
    await sleep(2 * LOOK_MS)
    expect(state()).toBe('stop')
    expect(wakes(record)).toHaveLength(0)
    expect(rows()).toHaveLength(1)

    // Under the line, the tab is woken once with its sentence and the row is taken out.
    writeSample(NORMAL)
    await until(() => state() === 'under')
    await until(() => wakes(record).length === 1)
    const wake = wakes(record)[0].message.content
    expect(wake).toContain('you asked to be woken')
    expect(wake).toContain(`  - ${SENTENCE}`)
    await sleep(2 * LOOK_MS)
    expect(wakes(record)).toHaveLength(1)
    expect(rows()).toHaveLength(0)
  })
})
