// @vitest-environment jsdom
//
// The notes of a row that no column holds: the marks of a row (a column that is there from the start), the titles of the late tasks under a theme or a PJ (in its row and in its heading), how many
// child tabs work on a request, and why a row was cancelled. And the count of a heading, which holds a row in two places once.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act, within } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchItems: vi.fn(), fetchOutlook: vi.fn(), postReorder: vi.fn(), postState: vi.fn(), patchItem: vi.fn() }))
vi.mock('../../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))
vi.mock('../../../../src/_common/useIsWide.js', () => ({ useIsWide: () => true }))

import { resetBoard } from '../../../../src/features/deck/boardState.js'
import { resetDeck } from '../../../../src/features/deck/deckState.js'
import { chooseDisplay, resetDisplay } from '../../../../src/features/deck/displayState.js'
import { resetSeats } from '../../../../src/features/deck/seatState.js'
import { resetSort } from '../../../../src/features/deck/sortState.js'
import { closePage } from '../../../../src/features/deck/pages/pageState.js'
import { closeSheet } from '../../../../src/features/deck/sheetState.js'
import { resetSplit } from '../../../../src/features/deck/splitState.js'
import RowsView from '../../../../src/features/deck/table/RowsView.jsx'
import { useCurrentView } from '../../../../src/features/deck/table/useCurrentView.js'
import { OUTLOOK_RESPONSE, row } from '../sampleBoard.js'
import { DECK_TABLE, DOORS, KINDS_BOOK, KINDS_ITEMS, KINDS_RESPONSE, MIGRATION, PLATFORM, UPKEEP, WRITE_TABLE } from './kindsBoard.js'

const CANCELLED = 61
const TIER = KINDS_ITEMS.find((item) => item.id === WRITE_TABLE).assignee

const items = KINDS_ITEMS.map((item) => (item.id === WRITE_TABLE ? { ...item, marks: ['overdue', 'open_too_long', 'size_off_guide'] } : item)).concat(
  row(CANCELLED, 'subtask', WRITE_TABLE, 2, 'Ask for the picture', { assignee: TIER, state: 'cancelled', cancel_reason: 'The picture came with the plan' }),
)
const book = { ...KINDS_BOOK, items, obstacles: { [DECK_TABLE]: ['Doors for the presets', 'Two', 'Three', 'Four', 'Five'], [PLATFORM]: ['Doors for the presets'] }, working_children: { [MIGRATION]: 2 } }

function Page() {
  return <RowsView scope={{ book: null, rootId: null }} view={useCurrentView()} />
}

function makeLocalStorage() {
  let held = {}
  return { getItem: (key) => (key in held ? held[key] : null), setItem: (key, value) => { held[key] = String(value) }, removeItem: (key) => { delete held[key] } }
}

beforeEach(() => {
  vi.stubGlobal('localStorage', makeLocalStorage())
  api.fetchItems.mockResolvedValue({ ...KINDS_RESPONSE, books: [book] })
  api.fetchOutlook.mockResolvedValue(OUTLOOK_RESPONSE)
})

afterEach(() => {
  cleanup()
  act(() => { resetBoard(); resetDeck(); resetSeats(); resetSort(); resetDisplay(); resetSplit(); closeSheet(); closePage() })
  vi.resetAllMocks()
  vi.unstubAllGlobals()
})

const mount = async (choices = {}) => {
  act(() => chooseDisplay({ tableSort: [{ column: 'name', direction: 'asc' }], ...choices }))
  render(<Page />)
  await screen.findByTestId('deck-table')
}
const rowOf = (title) => screen.getAllByTestId('deck-table-row').find((node) => node.querySelector('[data-testid="deck-table-open"]').textContent === title)

describe('the marks of a row', () => {
  it('are a column from the start, the first mark shown and the rest folded into one button that shows them all', async () => {
    await mount()
    expect(screen.getByTestId('deck-table-heading-marks').textContent).toBe('Marks')
    const cell = within(rowOf('Write the table')).getByTestId('deck-table-marks')
    expect([...cell.querySelectorAll('[data-testid="deck-table-mark"]')].map((node) => node.dataset.mark)).toEqual(['overdue'])
    expect(cell.querySelector('.deck-mark').className).toContain('deck-mark-late')
    const fold = within(cell).getByTestId('deck-table-marks-fold')
    expect(fold.textContent).toBe('+2')
    fireEvent.click(fold)
    expect([...cell.querySelectorAll('[data-testid="deck-table-mark"]')].map((node) => node.dataset.mark)).toEqual(['overdue', 'open_too_long', 'size_off_guide'])
    expect(within(rowOf('Plain task')).getByTestId('deck-table-marks').children).toHaveLength(0)
  })

  it('are not an order: the heading of the column is not pressed', async () => {
    await mount()
    expect(screen.getByTestId('deck-table-heading-marks').tagName).toBe('SPAN')
  })
})

describe('the late tasks under a theme or a PJ', () => {
  it('are named under the title of its row, the first three and how many more', async () => {
    await mount({ rowKind: 'project' })
    const line = within(rowOf('Deck table')).getByTestId('deck-table-late-tasks')
    expect(line.textContent).toBe('Late tasks: Doors for the presets, Two, Three 2 more')
    expect(line.title).toBe('Doors for the presets\nTwo\nThree\nFour\nFive')
    expect(within(rowOf('Client app')).queryByTestId('deck-table-late-tasks')).toBeNull()
  })

  it('are named in the heading of the theme or the PJ, and a task has none of its own', async () => {
    await mount({ rowKind: 'task', tableGroup: ['project'] })
    const heading = screen.getAllByTestId('deck-table-group').find((node) => node.textContent.includes('Deck table'))
    expect(within(heading).getByTestId('deck-table-late-tasks').textContent).toContain('Doors for the presets')
    expect(within(rowOf('Doors for the presets')).queryByTestId('deck-table-late-tasks')).toBeNull()
  })
})

describe('a request', () => {
  it('says how many child tabs work on it, and a cancelled one why it was cancelled', async () => {
    await mount({ showCancelled: true })
    expect(within(rowOf('Write the migration')).getByTestId('deck-table-working-children').textContent).toBe('2 child tabs working')
    expect(within(rowOf('Ask for the picture')).getByTestId('deck-table-cancel-reason').textContent).toBe('Cancelled because: The picture came with the plan')
    expect(within(rowOf('Write the migration')).queryByTestId('deck-table-cancel-reason')).toBeNull()
    expect(within(rowOf('Doors for the presets')).queryByTestId('deck-table-working-children')).toBeNull()
  })
})

describe('the count of a heading', () => {
  it('holds a row in two places once, so a heading whose only row stands in another place too does not read as empty', async () => {
    await mount({ rowKind: 'project', tableGroup: ['theme'], showLoose: false })
    const upkeep = screen.getAllByTestId('deck-table-group').find((node) => node.dataset.group.endsWith(`theme:personal:${UPKEEP}`))
    expect(upkeep.querySelector('.deck-table-group-count').textContent).toBe('1')
    expect(screen.getAllByTestId('deck-places-mark').length).toBeGreaterThan(0)
  })
})
