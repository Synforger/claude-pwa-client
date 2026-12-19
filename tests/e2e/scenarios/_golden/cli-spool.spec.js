// Golden path: a child tab's `tabs report` typed while the backend is stopped is kept by the command and arrives, once,
// at its parent when the backend is back.
//
// A backend of its own runs (`helpers/run-backend.mjs`) with a parent tab and its child. It is stopped, so the child's
// `tabs report done` finds no backend: it keeps the report in the `cli_spool` folder of the data folder, says so and
// ends with 0, and the memo says the child is done. The backend is started again over the same runtime folder, and its
// patrol of the kept messages (every two seconds here, thirty in production) types the report into the parent's
// conversation with the line that says it comes late. The patrol looks again and types nothing a second time.
import { spawnSync } from 'node:child_process'
import { existsSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { test, expect } from '@playwright/test'
import { PeerBackend } from '../../helpers/peer-backends.js'

const __dirname = dirname(fileURLToPath(import.meta.url))
const REPO = resolve(__dirname, '..', '..', '..', '..')
const PORT = 18810
const PARENT = 'ses_cs_parent0'
const CHILD = 'ses_cs_child00'
const PATROL_INTERVAL_SEC = 2
const ARRIVAL_TIMEOUT_MS = 60_000
const PYTHON = [process.env.CPC_E2E_PYTHON, resolve(REPO, '.venv', 'bin', 'python3')]
  .find((path) => path && existsSync(path)) || 'python3'

const count = (text, word) => text.split(word).length - 1
const sleep = (ms) => new Promise((done) => setTimeout(done, ms))

test.describe('golden: cli-spool', () => {
  test.describe.configure({ timeout: 180_000 })
  let backend
  let work

  test.beforeAll(async () => {
    work = mkdtempSync(resolve(tmpdir(), 'cpc-cli-spool-'))
    backend = new PeerBackend({ name: 'cli-spool', port: PORT,
      extraEnv: { CPC_CLI_SPOOL_INTERVAL_SEC: String(PATROL_INTERVAL_SEC) } })
    await backend.start()
  })

  test.afterAll(async () => {
    await backend?.stop()
    if (work) rmSync(work, { recursive: true, force: true })
  })

  test('a report typed while the backend is stopped reaches the parent once the backend is back', async () => {
    const seed = async (data) => {
      const res = await backend.api.post('/debug/e2e/seed', { data: { account_id: 'e2e', ...data } })
      if (!res.ok()) throw new Error(`seed ${data.sid}: ${res.status()} ${await res.text()}`)
      return res.json()
    }
    const parent = await seed({ sid: PARENT, title: 'spool head' })
    await seed({ sid: CHILD, title: 'spool child', child: true, parent_id: PARENT })

    // The child's memo and its report. Only what the command reads is given: its own id, its parent's id (which the
    // backend cannot say now), its memo, and the places of the runtime, so that nothing outside it is touched.
    const memo = resolve(work, 'memo.md')
    writeFileSync(memo, `# spool child\n\n- 親のタブ: ${PARENT}\n- 状態: 作業中\n`)
    const body = resolve(work, 'report.md')
    writeFileSync(body, 'the work of the child is done: kept-while-down')
    const report = () => spawnSync(PYTHON, [resolve(REPO, 'backend', 'cli', 'tabs.py'), 'report', 'done', body], {
      cwd: REPO, encoding: 'utf-8', timeout: 60_000,
      env: { PATH: process.env.PATH, HOME: process.env.HOME, PWA_SID: CHILD, AGENT_CHILD: '1', PWA_PARENT_SID: PARENT,
        PWA_NOTE: memo, PWA_PORT: String(PORT), CPC_DATA_DIR: backend.dataDir,
        CPC_LOGS_DIR: resolve(backend.runtimeDir, 'logs'), CPC_SECRETS_DIR: resolve(backend.runtimeDir, 'secrets') },
    })

    // The backend stops. The report is kept, not refused, and the memo says the child reported.
    await backend.stop()
    const typed = report()
    expect(typed.status, typed.stderr).toBe(0)
    expect(typed.stdout).toContain('預けました')
    expect(readFileSync(memo, 'utf-8')).toContain('- 状態: 完了')
    const spool = resolve(backend.dataDir, 'cli_spool')
    const kept = () => (existsSync(spool) ? readdirSync(spool).filter((name) => name.endsWith('.json')) : [])
    expect(kept()).toHaveLength(1)
    const message = JSON.parse(readFileSync(resolve(spool, kept()[0]), 'utf-8'))
    expect(message).toMatchObject({ kind: 'report', from: CHILD, to: PARENT, parent_state_before: '作業中',
      reported_state: '完了' })
    expect(message.message_id).toMatch(/^[0-9a-f]{32}$/)

    // The same words typed again do not keep a second one.
    const again = report()
    expect(again.status, again.stderr).toBe(0)
    expect(again.stdout).toContain('既に預けてあります')
    expect(kept()).toHaveLength(1)
    expect(readFileSync(parent.jsonl_path, 'utf-8')).not.toContain('kept-while-down')

    // The backend starts again over what it had. Its patrol delivers the report to the parent, with the line that says
    // it comes late, and deletes the file.
    await backend.start({ reuse: true })
    await expect.poll(() => kept().length, { timeout: ARRIVAL_TIMEOUT_MS, intervals: [500] }).toBe(0)
    const record = readFileSync(parent.jsonl_path, 'utf-8')
    expect(count(record, 'kept-while-down')).toBe(1)
    expect(record).toContain('backend が止まっていたため今届きました')
    expect(record).toContain(`子のタブ ${CHILD} の報告 (完了)`)

    // The patrol looks again and types nothing a second time.
    await sleep((PATROL_INTERVAL_SEC + 2) * 1_000)
    expect(count(readFileSync(parent.jsonl_path, 'utf-8'), 'kept-while-down')).toBe(1)
    expect(readFileSync(memo, 'utf-8')).toContain('- 状態: 完了')
  })
})
