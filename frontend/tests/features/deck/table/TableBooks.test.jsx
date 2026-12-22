// @vitest-environment jsdom
//
// The table of two books: the rows of both stand in one table (a book is where Deck keeps a row, not a division the operator reads), the name of a book is nowhere over them, two rows of one number in the two
// books stay two rows, and what the operator writes from a row (closing a theme, moving a deadline, a new place among its brothers) goes to the book of that row.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act, waitFor, within } from '@testing-library/react'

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
import { OUTLOOK_RESPONSE, TIER_DECK, row } from '../sampleBoard.js'
import { TODAY } from './kindsBoard.js'

// Both books number their rows from 1: a theme 1, a PJ 2 under it, a task 3 under the PJ.
const book = (name, themeTitle, taskTitle, extra = {}) => ({
  name,
  kind: extra.kind,
  links: [],
  health_advice: {},
  items: [
    row(1, 'goal', null, 1, themeTitle, { book: name, theme_ids: [], milestone_ids: [], theme_counts: { open: 1, late: 0 } }),
    row(2, 'project', 1, 1, `${themeTitle} PJ`, { book: name, theme_ids: [1], milestone_ids: [], assignee: TIER_DECK }),
    row(3, 'task', 2, 1, taskTitle, { book: name, theme_ids: [], milestone_ids: [], assignee: TIER_DECK, due: '2026-12-20', deadline: '2026-12-25', deadline_with: 'a customer' }),
    row(4, 'task', 2, 2, `${taskTitle} second`, { book: name, theme_ids: [], milestone_ids: [], assignee: TIER_DECK, due: '2026-12-21' }),
  ],
})
const TWO_BOOKS = { ok: true, machine: 'work', agents: { agent_a: 'Alpha' }, peer_agents: {}, today: TODAY, books: [book('personal', 'Home', 'Water the plants'), book('company', 'Office', 'Send the report', { kind: 'company' })] }

function Page({ scope }) {
  return <RowsView scope={scope} view={useCurrentView()} />
}
const storage = () => {
  const held = {}
  return { getItem: (key) => (key in held ? held[key] : null), setItem: (key, value) => { held[key] = String(value) }, removeItem: (key) => { delete held[key] } }
}

beforeEach(() => {
  vi.stubGlobal('localStorage', storage())
  api.fetchItems.mockResolvedValue(TWO_BOOKS)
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
  render(<Page scope={{ book: null, rootId: null }} />)
  await screen.findByTestId('deck-table')
}
const titleOf = (node) => node.querySelector('[data-testid="deck-table-open"]').textContent
const rowOf = (title) => screen.getAllByTestId('deck-table-row').find((node) => titleOf(node) === title)

describe('the rows of two books', () => {
  it('stand in one table with no name of a book over it, the rows of one number in the two books being two rows', async () => {
    await mount()
    expect(screen.getAllByTestId('deck-table-section')).toHaveLength(1)
    expect(screen.getAllByTestId('deck-table')).toHaveLength(1)
    expect(screen.queryByTestId('deck-table-book-name')).toBeNull()
    expect(screen.getAllByTestId('deck-table-row').map(titleOf)).toEqual(['Send the report', 'Send the report second', 'Water the plants', 'Water the plants second'])
    expect(screen.getByTestId('deck-table-note').textContent).toContain('4')
    expect(rowOf('Send the report').dataset.book).toBe('company')
    expect(rowOf('Water the plants').dataset.book).toBe('personal')
  })

  it('are put under the headings the face chose, a heading holding the rows of both books when its value is the same (a state), and a theme of each book standing apart', async () => {
    await mount({ tableGroup: ['state'] })
    expect(screen.getAllByTestId('deck-table-group')).toHaveLength(1)
    expect(within(screen.getByTestId('deck-table-group')).getByText('4')).toBeTruthy()
    cleanup()
    await mount({ tableGroup: ['theme'] })
    expect(screen.getAllByTestId('deck-table-group').map((node) => node.querySelector('[data-testid="deck-table-group-title"]').textContent.replace(/^Theme/, ''))).toEqual(['Home', 'Office'])
  })

  it('are put in the hand\'s order book after book, and a row is moved among the brothers of its own book', async () => {
    api.postReorder.mockImplementation(async ({ ids }) => ({ ok: true, items: ids.map((id, at) => ({ ...TWO_BOOKS.books[1].items.find((item) => item.id === id), position: at + 1 })) }))
    await mount({ tableSort: [{ column: 'hand', direction: 'asc' }] })
    expect(screen.getAllByTestId('deck-table-row').map(titleOf)).toEqual(['Water the plants', 'Water the plants second', 'Send the report', 'Send the report second'])
    fireEvent.keyDown(within(rowOf('Send the report')).getByTestId('deck-table-handle'), { key: 'ArrowDown' })
    await waitFor(() => expect(api.postReorder).toHaveBeenCalledWith({ book: 'company', parentId: 2, ids: [4, 3] }))
    expect(api.postReorder).toHaveBeenCalledTimes(1)
  })
})

describe('what is written from a row', () => {
  it('goes to the book of the row: a theme closed and a deadline moved in the second book', async () => {
    api.postState.mockResolvedValue({ ok: true })
    api.patchItem.mockResolvedValue({ ok: true })
    await mount({ rowKind: 'theme' })
    fireEvent.click(within(rowOf('Office')).getByTestId('deck-goal-close-open'))
    fireEvent.click(within(screen.getByTestId('deck-goal-close')).getByTestId('deck-goal-close-submit'))
    await waitFor(() => expect(api.postState).toHaveBeenCalledWith({ book: 'company', id: 1, to: 'done' }))
    cleanup()
    await mount({ rowKind: 'task' })
    fireEvent.click(within(rowOf('Send the report')).getByTestId('deck-table-deadline'))
    const dialog = screen.getByTestId('deck-deadline-edit')
    fireEvent.change(within(dialog).getByTestId('deck-deadline-day'), { target: { value: '2026-12-28' } })
    fireEvent.click(within(dialog).getByTestId('deck-deadline-save'))
    await waitFor(() => expect(api.patchItem).toHaveBeenCalledWith(expect.objectContaining({ book: 'company', id: 3 })))
  })
})
