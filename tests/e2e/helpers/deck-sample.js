// Puts the sample notebook of Deck (backend/deck/sample/sample_deck.py) into the notebook the test backend declared
// (helpers/run-backend.mjs), and gives the scenarios the doors they read it through. Used by scenarios/_golden/deck-views.spec.js.
import { execFileSync } from 'node:child_process'
import { existsSync, renameSync, rmSync, writeFileSync } from 'node:fs'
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

// The sample notebook's declaration (helpers/run-backend.mjs writes it) and where it is kept while a scenario holds the notebook back.
const SAMPLE_DECLARATION = resolve(RUNTIME, 'deck', 'books', 'e2e.txt')
const SAMPLE_DECLARATION_HELD = `${SAMPLE_DECLARATION}.held`

/** Let the backend forget the sample notebook for a scenario that counts what it reads from the notebooks of its own (a notebook the other scenarios filled stays in the run and would be counted too); its file and rows stay. */
export function holdBackSampleDeckBook() {
  if (existsSync(SAMPLE_DECLARATION)) renameSync(SAMPLE_DECLARATION, SAMPLE_DECLARATION_HELD)
}

/** Declare the sample notebook again after `holdBackSampleDeckBook`. */
export function bringBackSampleDeckBook() {
  if (existsSync(SAMPLE_DECLARATION_HELD)) renameSync(SAMPLE_DECLARATION_HELD, SAMPLE_DECLARATION)
}

/** Fill the notebook with the sample when it has no rows yet; the backend reads the file at its next look. */
export function loadDeckSample() {
  execFileSync(PYTHON, [resolve(__dirname, 'load_deck_sample.py'), BOOK_FILE], { cwd: REPO_ROOT, stdio: 'inherit' })
}

// The notebook of the one event of a calendar the sheet of an event is tried on (helpers/load_sheet_event.py: it stands at noon today, for an hour). It is declared for the scenario
// and let go of after, so that the event is not in the week the other scenarios read.
export const SHEET_EVENT_BOOK = 'e2e-sheet-event'
const SHEET_EVENT_DECLARATION = resolve(RUNTIME, 'deck', 'books', `${SHEET_EVENT_BOOK}.txt`)
const SHEET_EVENT_BOOK_FILE = resolve(RUNTIME, 'deck', `${SHEET_EVENT_BOOK}.sqlite3`)

/** Declare the sheet-event notebook to the backend and put the event in it when it has none. */
export function declareSheetEventDeckBook() {
  execFileSync(PYTHON, [resolve(__dirname, 'load_sheet_event.py'), SHEET_EVENT_BOOK_FILE], { cwd: REPO_ROOT, stdio: 'inherit' })
  writeFileSync(SHEET_EVENT_DECLARATION, `${SHEET_EVENT_BOOK} ${SHEET_EVENT_BOOK_FILE} ${resolve(RUNTIME, 'deck', 'place')} -\n`)
}

/** Let the backend forget the sheet-event notebook: only its declaration goes, the file with its event stays. */
export function dropSheetEventDeckBook() {
  rmSync(SHEET_EVENT_DECLARATION, { force: true })
}

/** The rows of the notebook, as the screen reads them: `{ today, items }` (today = the day on the backend's machine). */
export async function readDeckRows(request) {
  const response = await request.get('/deck/operator/items')
  if (!response.ok()) throw new Error(`GET /deck/operator/items failed: ${response.status()} ${await response.text()}`)
  const body = await response.json()
  return { today: body.today, items: body.books.find((book) => book.name === DECK_BOOK).items }
}

/** One change of the row `id`, as the screen's door takes the operator's own change. */
async function patchRow(request, id, title, changes) {
  const response = await request.patch(`/deck/operator/items/${DECK_BOOK}/${id}`, { data: { changes } })
  if (!response.ok()) throw new Error(`PATCH of ${title} failed: ${response.status()} ${await response.text()}`)
}

/**
 * Set the due day of the row titled `title` (the operator's own change, as the screen's door takes it). A row stays inside the span of the rows above it,
 * and the sample's dates are fixed ones, so the rows above are first widened (from the top) to hold the day, and the row's own start is moved back when it
 * would stand after the day.
 */
export async function setDue(request, title, due) {
  const { items } = await readDeckRows(request)
  const row = items.find((item) => item.title === title)
  if (!row) throw new Error(`no row titled ${title} in the sample`)
  const above = []
  for (let up = items.find((item) => item.id === row.parent_id); up; up = items.find((item) => item.id === up.parent_id)) above.unshift(up)
  for (const parent of above) {
    const widened = {}
    if (parent.start_planned && parent.start_planned > due) widened.start_planned = due
    if (parent.deadline && parent.deadline < due) widened.deadline = due
    if (parent.due && parent.due < due) widened.due = due
    if (Object.keys(widened).length) await patchRow(request, parent.id, parent.title, widened)
  }
  await patchRow(request, row.id, title, { due, ...(row.start_planned && row.start_planned > due ? { start_planned: due } : {}) })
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

// The notebook of the events of one week with long titles (helpers/load_week_titles_deck_sample.py), for the scenario that reads every title of the week's grid. Declared for it
// and let go of after.
export const WEEK_TITLES_BOOK = 'e2e-week-titles'
const WEEK_TITLES_DECLARATION = resolve(RUNTIME, 'deck', 'books', `${WEEK_TITLES_BOOK}.txt`)
const WEEK_TITLES_BOOK_FILE = resolve(RUNTIME, 'deck', `${WEEK_TITLES_BOOK}.sqlite3`)

/** Declare the week-titles notebook to the backend and fill it when it has no events yet. */
export function declareWeekTitlesDeckBook() {
  execFileSync(PYTHON, [resolve(__dirname, 'load_week_titles_deck_sample.py'), WEEK_TITLES_BOOK_FILE], { cwd: REPO_ROOT, stdio: 'inherit' })
  writeFileSync(WEEK_TITLES_DECLARATION, `${WEEK_TITLES_BOOK} ${WEEK_TITLES_BOOK_FILE} ${resolve(RUNTIME, 'deck', 'place')} -\n`)
}

/** Let the backend forget the week-titles notebook: only its declaration goes, the file with its events stays. */
export function dropWeekTitlesDeckBook() {
  rmSync(WEEK_TITLES_DECLARATION, { force: true })
}

// The third notebooks, of the proposals a tab hands over (helpers/load_proposals_deck_sample.py): a bundle of a tab that is open, of one that is gone, one made before
// the bundles kept their sentence, rows of no bundle, and a question whose tab is gone. Declared for the scenario that draws them and let go of after. Each scenario
// has a book (and a file) of its own: a file that has rows is left as it is, so one that took a bundle away, or named another tab as the open one, would change
// what the next scenario reads.
export const PROPOSALS_BOOK = 'e2e-proposals'
export const TALK_PROPOSALS_BOOK = 'e2e-proposals-talk'
export const WITHDRAW_PROPOSALS_BOOK = 'e2e-proposals-withdraw'

const declarationOf = (book) => resolve(RUNTIME, 'deck', 'books', `${book}.txt`)
const bookFileOf = (book) => resolve(RUNTIME, 'deck', `${book}.sqlite3`)

/** Declare the proposals notebook `book` to the backend and fill it when it has no rows yet; `openTab` is the id of the tab that puts the first bundle forward. */
function declareProposals(book, openTab) {
  execFileSync(PYTHON, [resolve(__dirname, 'load_proposals_deck_sample.py'), bookFileOf(book), openTab], { cwd: REPO_ROOT, stdio: 'inherit' })
  writeFileSync(declarationOf(book), `${book} ${bookFileOf(book)} ${resolve(RUNTIME, 'deck', 'place')} -\n`)
}

/** Let the backend forget the notebook `book`: only its declaration goes, the file with its rows stays. */
const dropProposals = (book) => rmSync(declarationOf(book), { force: true })

/** The notebook of the scenario that draws the proposals. */
export const declareProposalsDeckBook = (openTab) => declareProposals(PROPOSALS_BOOK, openTab)
export const dropProposalsDeckBook = () => dropProposals(PROPOSALS_BOOK)

/** The notebook of the scenario that presses "Talk ›" of a proposal. */
export const declareTalkProposalsDeckBook = (openTab) => declareProposals(TALK_PROPOSALS_BOOK, openTab)
export const dropTalkProposalsDeckBook = () => dropProposals(TALK_PROPOSALS_BOOK)

/** The notebook of the scenario that takes a proposal back. */
export const declareWithdrawProposalsDeckBook = (openTab) => declareProposals(WITHDRAW_PROPOSALS_BOOK, openTab)
export const dropWithdrawProposalsDeckBook = () => dropProposals(WITHDRAW_PROPOSALS_BOOK)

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

// The sixth notebook, of the rows the gantt draws in its different ways (helpers/load_gantt_ends_deck_sample.py): both days, a due day only, a start day only,
// one day and no day. Declared for the scenario that reads the gantt over it and let go of after.
export const GANTT_ENDS_BOOK = 'e2e-gantt-ends'
const GANTT_ENDS_DECLARATION = resolve(RUNTIME, 'deck', 'books', `${GANTT_ENDS_BOOK}.txt`)
const GANTT_ENDS_BOOK_FILE = resolve(RUNTIME, 'deck', `${GANTT_ENDS_BOOK}.sqlite3`)

/** Declare the gantt-ends notebook to the backend and fill it when it has no rows yet. */
export function declareGanttEndsDeckBook() {
  execFileSync(PYTHON, [resolve(__dirname, 'load_gantt_ends_deck_sample.py'), GANTT_ENDS_BOOK_FILE], { cwd: REPO_ROOT, stdio: 'inherit' })
  writeFileSync(GANTT_ENDS_DECLARATION, `${GANTT_ENDS_BOOK} ${GANTT_ENDS_BOOK_FILE} ${resolve(RUNTIME, 'deck', 'place')} -\n`)
}

/** Let the backend forget the gantt-ends notebook: only its declaration goes, the file with its rows stays. */
export function dropGanttEndsDeckBook() {
  rmSync(GANTT_ENDS_DECLARATION, { force: true })
}

// The seventh notebook, of the rows the pictures of the gantt, the list and the calendar's tasks are taken over (helpers/load_picture_deck_sample.py): bars across the edges
// of the days, rows that wait for another, a due day in next year, and the rows of the week. Declared for the scenario that reads them and let go of after.
export const PICTURE_BOOK = 'e2e-picture'
const PICTURE_DECLARATION = resolve(RUNTIME, 'deck', 'books', `${PICTURE_BOOK}.txt`)
const PICTURE_BOOK_FILE = resolve(RUNTIME, 'deck', `${PICTURE_BOOK}.sqlite3`)

/** Declare the picture notebook to the backend and fill it when it has no rows yet. */
export function declarePictureDeckBook() {
  execFileSync(PYTHON, [resolve(__dirname, 'load_picture_deck_sample.py'), PICTURE_BOOK_FILE], { cwd: REPO_ROOT, stdio: 'inherit' })
  writeFileSync(PICTURE_DECLARATION, `${PICTURE_BOOK} ${PICTURE_BOOK_FILE} ${resolve(RUNTIME, 'deck', 'place')} -\n`)
}

/** Let the backend forget the picture notebook: only its declaration goes, the file with its rows stays. */
export function dropPictureDeckBook() {
  rmSync(PICTURE_DECLARATION, { force: true })
}
