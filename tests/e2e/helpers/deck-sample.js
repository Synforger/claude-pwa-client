// Puts the sample notebook of Deck (backend/deck/sample/sample_deck.py) into the notebook the test backend declared
// (helpers/run-backend.mjs), and gives the scenarios the doors they read it through. Used by scenarios/_golden/deck-views.spec.js.
import { execFileSync } from 'node:child_process'
import { existsSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const __dirname = dirname(fileURLToPath(import.meta.url))
const E2E_ROOT = resolve(__dirname, '..')
const REPO_ROOT = resolve(E2E_ROOT, '..', '..')
// The same folder run-backend.mjs keeps the run in.
const RUNTIME = process.env.CPC_E2E_RUNTIME_DIR ? resolve(process.env.CPC_E2E_RUNTIME_DIR) : resolve(E2E_ROOT, 'fixtures', '_runtime')

// The name run-backend.mjs declares the notebook under.
export const DECK_BOOK = 'e2e'
const BOOK_FILE = resolve(RUNTIME, 'deck', 'e2e.sqlite3')
const PYTHON = [process.env.CPC_E2E_PYTHON, resolve(REPO_ROOT, '.venv', 'bin', 'python3')].filter(Boolean).find((path) => existsSync(path)) || 'python3'

/** Fill the notebook with the sample when it has no rows yet; the backend reads the file at its next look. */
export function loadDeckSample() {
  execFileSync(PYTHON, [resolve(__dirname, 'load_deck_sample.py'), BOOK_FILE], { cwd: REPO_ROOT, stdio: 'inherit' })
}

/** The rows of the notebook, as the screen reads them: `{ today, items }` (today = the day on the backend's machine). */
export async function readDeckRows(request) {
  const response = await request.get('/deck/operator/items')
  if (!response.ok()) throw new Error(`GET /deck/operator/items failed: ${response.status()} ${await response.text()}`)
  const body = await response.json()
  return { today: body.today, items: body.books.find((book) => book.name === DECK_BOOK).items }
}

/** Set the due day of the row titled `title` (the operator's own change, as the screen's door takes it). */
export async function setDue(request, title, due) {
  const { items } = await readDeckRows(request)
  const row = items.find((item) => item.title === title)
  if (!row) throw new Error(`no row titled ${title} in the sample`)
  const response = await request.patch(`/deck/operator/items/${DECK_BOOK}/${row.id}`, { data: { changes: { due } } })
  if (!response.ok()) throw new Error(`PATCH of ${title} failed: ${response.status()} ${await response.text()}`)
}
