// Puts the sample notebook of Deck (backend/deck/sample/sample_deck.py) into the notebook the test backend declared
// (helpers/run-backend.mjs), and gives the scenarios the doors they read it through. Used by scenarios/_golden/deck-views.spec.js.
import { execFileSync } from 'node:child_process'
import { existsSync, rmSync, writeFileSync } from 'node:fs'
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

// The second notebook, of rows as long as the screens ever meet them (helpers/load_long_deck_sample.py). It is declared for the scenario that wants it and
// let go of after, so the scenarios that read the sample above see the one notebook they expect.
export const LONG_BOOK = 'e2e-long'
const LONG_DECLARATION = resolve(RUNTIME, 'deck', 'books', `${LONG_BOOK}.txt`)
const LONG_BOOK_FILE = resolve(RUNTIME, 'deck', `${LONG_BOOK}.sqlite3`)

/** Declare the long notebook to the backend and fill it when it has no rows yet (its file stays for the next run of a project). */
export function declareLongDeckBook() {
  execFileSync(PYTHON, [resolve(__dirname, 'load_long_deck_sample.py'), LONG_BOOK_FILE], { cwd: REPO_ROOT, stdio: 'inherit' })
  writeFileSync(LONG_DECLARATION, `${LONG_BOOK} ${LONG_BOOK_FILE} ${resolve(RUNTIME, 'deck', 'place')} -\n`)
}

/** Let the backend forget the long notebook: only its declaration goes, the file with its rows stays. */
export function dropLongDeckBook() {
  rmSync(LONG_DECLARATION, { force: true })
}

// The third notebook, of the proposals a tab hands over (helpers/load_proposals_deck_sample.py): a bundle of a tab that is open, of one that is gone, one made before
// the bundles kept their sentence, rows of no bundle, and a question whose tab is gone. Declared for the scenario that draws them and let go of after.
export const PROPOSALS_BOOK = 'e2e-proposals'
const PROPOSALS_DECLARATION = resolve(RUNTIME, 'deck', 'books', `${PROPOSALS_BOOK}.txt`)
const PROPOSALS_BOOK_FILE = resolve(RUNTIME, 'deck', `${PROPOSALS_BOOK}.sqlite3`)

/** Declare the proposals notebook to the backend and fill it when it has no rows yet; `openTab` is the id of the tab that puts the first bundle forward. */
export function declareProposalsDeckBook(openTab) {
  execFileSync(PYTHON, [resolve(__dirname, 'load_proposals_deck_sample.py'), PROPOSALS_BOOK_FILE, openTab], { cwd: REPO_ROOT, stdio: 'inherit' })
  writeFileSync(PROPOSALS_DECLARATION, `${PROPOSALS_BOOK} ${PROPOSALS_BOOK_FILE} ${resolve(RUNTIME, 'deck', 'place')} -\n`)
}

/** Let the backend forget the proposals notebook: only its declaration goes, the file with its rows stays. */
export function dropProposalsDeckBook() {
  rmSync(PROPOSALS_DECLARATION, { force: true })
}

// The proposals notebook with one more bundle, of a tier the folder lost (the third argument of helpers/load_proposals_deck_sample.py): a book of its own, so the
// scenarios that count the bundles of the one above keep their four.
export const RETIRED_PROPOSALS_BOOK = 'e2e-proposals-retired'
const RETIRED_DECLARATION = resolve(RUNTIME, 'deck', 'books', `${RETIRED_PROPOSALS_BOOK}.txt`)
const RETIRED_BOOK_FILE = resolve(RUNTIME, 'deck', `${RETIRED_PROPOSALS_BOOK}.sqlite3`)

/** Declare the notebook of the bundles with the one of `retiredTier`; `openTab` is the tab that puts the first bundle forward. */
export function declareRetiredProposalsDeckBook(openTab, retiredTier) {
  execFileSync(PYTHON, [resolve(__dirname, 'load_proposals_deck_sample.py'), RETIRED_BOOK_FILE, openTab, retiredTier], { cwd: REPO_ROOT, stdio: 'inherit' })
  writeFileSync(RETIRED_DECLARATION, `${RETIRED_PROPOSALS_BOOK} ${RETIRED_BOOK_FILE} ${resolve(RUNTIME, 'deck', 'place')} -\n`)
}

/** Let the backend forget the notebook of the retired tier: only its declaration goes, the file with its rows stays. */
export function dropRetiredProposalsDeckBook() {
  rmSync(RETIRED_DECLARATION, { force: true })
}

// The fourth notebook, of a company's rows (helpers/load_tier_scope_deck_sample.py): a goal with a project and tasks of the tier of another agent, and a goal that holds only
// proposals. Declared for the scenario that reads it beside the sample notebook and let go of after.
export const TIER_SCOPE_BOOK = 'e2e-scope'
const TIER_SCOPE_DECLARATION = resolve(RUNTIME, 'deck', 'books', `${TIER_SCOPE_BOOK}.txt`)
const TIER_SCOPE_BOOK_FILE = resolve(RUNTIME, 'deck', `${TIER_SCOPE_BOOK}.sqlite3`)

/** Declare the company notebook to the backend and fill it when it has no rows yet. */
export function declareTierScopeDeckBook() {
  execFileSync(PYTHON, [resolve(__dirname, 'load_tier_scope_deck_sample.py'), TIER_SCOPE_BOOK_FILE], { cwd: REPO_ROOT, stdio: 'inherit' })
  writeFileSync(TIER_SCOPE_DECLARATION, `${TIER_SCOPE_BOOK} ${TIER_SCOPE_BOOK_FILE} ${resolve(RUNTIME, 'deck', 'place')} -\n`)
}

/** Let the backend forget the company notebook: only its declaration goes, the file with its rows stays. */
export function dropTierScopeDeckBook() {
  rmSync(TIER_SCOPE_DECLARATION, { force: true })
}

// The fifth notebook family, of questions of the operator's whose tabs are of the kinds a press of "Talk ›" has to reach (helpers/load_talk_deck_sample.py): one
// question for each tab named. A press makes forks and moves the rows to them, so a scenario takes a notebook of its own name for each test and lets go of it after.
const TALK_DECLARATIONS = resolve(RUNTIME, 'deck', 'books')

/** Declare a talk notebook of the name `book` to the backend, filled with a question for each of `tabs`. */
export function declareTalkDeckBook(book, tabs) {
  const file = resolve(RUNTIME, 'deck', `${book}.sqlite3`)
  execFileSync(PYTHON, [resolve(__dirname, 'load_talk_deck_sample.py'), file, ...tabs], { cwd: REPO_ROOT, stdio: 'inherit' })
  writeFileSync(resolve(TALK_DECLARATIONS, `${book}.txt`), `${book} ${file} ${resolve(RUNTIME, 'deck', 'place')} -\n`)
}

/** Let the backend forget the talk notebook `book`: only its declaration goes, the file with its rows stays (the backend may hold it open). */
export function dropTalkDeckBook(book) {
  rmSync(resolve(TALK_DECLARATIONS, `${book}.txt`), { force: true })
}
