// Fills the notebooks of two test backends (`helpers/peer-backends.js`) for the scenario in which one machine's screen reads the other's Deck
// (`scenarios/_golden/deck-two-machines.spec.js`). Each backend declares its own notebook `e2e` (the same name on both machines, as `personal` is on the
// two real ones); the second also declares a notebook inside a boundary, which must never reach the first.
import { execFileSync } from 'node:child_process'
import { existsSync, mkdirSync, writeFileSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const __dirname = dirname(fileURLToPath(import.meta.url))
const REPO_ROOT = resolve(__dirname, '..', '..', '..')
const PYTHON = [process.env.CPC_E2E_PYTHON, resolve(REPO_ROOT, '.venv', 'bin', 'python3')].filter(Boolean).find((path) => existsSync(path)) || 'python3'

export const BOOK = 'e2e'
export const BOUNDARY_BOOK = 'e2e-boundary'
const BOUNDARY = 'company'

const deckOf = (backend) => resolve(backend.runtimeDir, 'deck')

/** Fill the notebook `book` of `backend` with the small Deck of `label`, whose questions are held by `tab`; `boundary` (a name, or none) is what its declaration says. */
export function fillBook(backend, { book = BOOK, label, tab, boundary = null }) {
  const folder = deckOf(backend)
  const file = resolve(folder, `${book}.sqlite3`)
  execFileSync(PYTHON, [resolve(__dirname, 'load_two_machines_deck_sample.py'), file, label, tab], { cwd: REPO_ROOT, stdio: 'inherit' })
  mkdirSync(resolve(folder, 'books'), { recursive: true })
  writeFileSync(resolve(folder, 'books', `${book}.txt`), `${book} ${file} ${resolve(folder, 'place')} ${boundary ?? '-'}\n`)
}

/** Fill the notebook of the second machine that sits inside a boundary. */
export const fillBoundaryBook = (backend, { label, tab }) => fillBook(backend, { book: BOUNDARY_BOOK, label, tab, boundary: BOUNDARY })
