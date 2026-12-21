// @vitest-environment jsdom
//
// The table view: the goals of a book as rows with the chips of their projects, the projects of a goal, the tasks of a project with their requests one step in; a press on a heading orders the
// rows (again to turn it round), a press on the tag of a tier narrows the split to it, the hidden columns are not drawn, and a narrow screen draws a card for each row.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act, waitFor, within } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchItems: vi.fn(), fetchOutlook: vi.fn(), postReorder: vi.fn() }))
vi.mock('../../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))
const wide = vi.hoisted(() => ({ value: true }))
vi.mock('../../../../src/_common/useIsWide.js', () => ({ useIsWide: () => wide.value }))

import { resetBoard } from '../../../../src/features/deck/boardState.js'
import { resetDeck } from '../../../../src/features/deck/deckState.js'
import { chooseDisplay } from '../../../../src/features/deck/displayState.js'
import { resetSeats } from '../../../../src/features/deck/seatState.js'
import { resetSort } from '../../../../src/features/deck/sortState.js'
import { closePage, getSnapshot as getPage } from '../../../../src/features/deck/pages/pageState.js'
import { closeSheet, getSnapshot as getSheet } from '../../../../src/features/deck/sheetState.js'
import { getSnapshot as getSplit } from '../../../../src/features/deck/splitState.js'
import RowsView from '../../../../src/features/deck/table/RowsView.jsx'
import { useCurrentView } from '../../../../src/features/deck/table/useCurrentView.js'
import { ITEMS_RESPONSE, OUTLOOK_RESPONSE, row } from '../sampleBoard.js'
import { expectButtonsZoom, keep, kept, percentOf, useDeviceStorage } from '../zoomAssert.js'

// The rows are read as the seat reads them: from the view the bar and the face keep.
function Page({ scope }) {
  return <RowsView scope={scope} view={useCurrentView()} />
}

function makeLocalStorage() {
  let held = {}
  return { getItem: (key) => (key in held ? held[key] : null), setItem: (key, value) => { held[key] = String(value) }, removeItem: (key) => { delete held[key] } }
}

beforeEach(() => {
  vi.stubGlobal('localStorage', makeLocalStorage())
  api.fetchItems.mockResolvedValue(ITEMS_RESPONSE)
  api.fetchOutlook.mockResolvedValue(OUTLOOK_RESPONSE)
  wide.value = true
})

afterEach(() => {
  cleanup()
  act(() => { resetBoard(); resetDeck(); resetSeats(); resetSort(); closeSheet(); closePage() })
  vi.resetAllMocks()
  vi.unstubAllGlobals()
})

const mount = async (scope, choices = {}) => {
  act(() => chooseDisplay(choices))
  render(<Page scope={scope} />)
  await screen.findByTestId('deck-table')
}
const titles = () => screen.getAllByTestId('deck-table-row').map((node) => node.querySelector('[data-testid="deck-table-open"]').textContent)
const rowOf = (title) => screen.getAllByTestId('deck-table-row').find((node) => node.querySelector('[data-testid="deck-table-open"]').textContent === title)
const heading = (column) => screen.getByTestId(`deck-table-heading-${column}`)

describe('the table of a book', () => {
  it('lists the goals, each with the chips of its projects, the state and progress Deck derives and the heading line', async () => {
    api.fetchItems.mockResolvedValue({ ...ITEMS_RESPONSE, books: [{ ...ITEMS_RESPONSE.books[0], items: ITEMS_RESPONSE.books[0].items.map((item) => (item.id === 1
      ? { ...item, derived_state: 'todo', progress: { done: 0, total: 2, doing: 0, waiting: 0, todo: 2, estimate_pct: null, actual_pct: null } } : item)) }] })
    await mount({ book: 'personal', rootId: null })
    expect(titles()).toEqual(['Ship Deck', 'Standing: deck tab'])
    const ship = rowOf('Ship Deck')
    expect(within(ship).getAllByTestId('deck-table-open').map((node) => node.textContent)).toEqual(['Ship Deck', 'Deck core', 'Deploy'])
    expect(within(ship).getByTestId('deck-table-progress').textContent).toBe('PJ 0 / 2 done')
    expect(within(ship).getByTestId('deck-table-state').dataset.state).toBe('todo')
    expect(screen.getByTestId('deck-table-note').textContent).toContain('2 themes')
    expect([...screen.getByTestId('deck-table-head').querySelectorAll('button')].map((node) => node.dataset.testid)).toEqual(
      ['name', 'pj', 'assignee', 'due', 'state', 'progress'].map((column) => `deck-table-heading-${column}`),
    )
  })

  it('goes to the page of a goal or a project that is pressed, and opens the sheet of a task over the page of its project', async () => {
    await mount({ book: 'personal', rootId: null })
    fireEvent.click(within(rowOf('Ship Deck')).getAllByTestId('deck-table-open')[0])
    expect(getPage().page).toEqual({ kind: 'goal', book: 'personal', id: 1 })
    fireEvent.click(within(rowOf('Ship Deck')).getAllByTestId('deck-table-open')[1])
    expect(getPage().page).toEqual({ kind: 'project', book: 'personal', id: 2 })
    expect(getSheet().target).toBeNull()
    cleanup()
    await mount({ book: 'personal', rootId: 2 })
    fireEvent.click(within(rowOf('Doors for the tabs')).getAllByTestId('deck-table-open')[0])
    expect(getPage().page).toEqual({ kind: 'project', book: 'personal', id: 2 })
    expect(getSheet().target).toMatchObject({ kind: 'row', book: 'personal' })
  })

  it('names the book over the table of the book and leaves the name out on the page of a row, whose way names it', async () => {
    await mount({ book: 'personal', rootId: null })
    expect(screen.queryByTestId('deck-table-book-name')).not.toBeNull()
    cleanup()
    await mount({ book: 'personal', rootId: 2 })
    expect(screen.queryByTestId('deck-table-book-name')).toBeNull()
    expect(screen.getByTestId('deck-table-note')).toBeTruthy()
  })

  it('puts the rows in the order of a heading that is pressed, turns it round when it is pressed again, and says the way in the heading', async () => {
    await mount({ book: 'personal', rootId: null }, { tableSort: [] })
    expect(heading('name').getAttribute('aria-sort')).toBe('none')
    fireEvent.click(heading('name'))
    expect(titles()).toEqual(['Ship Deck', 'Standing: deck tab'])
    expect(heading('name').getAttribute('aria-sort')).toBe('ascending')
    fireEvent.click(heading('name'))
    expect(titles()).toEqual(['Standing: deck tab', 'Ship Deck'])
    expect(heading('name').getAttribute('aria-sort')).toBe('descending')
    fireEvent.click(heading('due'))
    expect(heading('due').textContent).toContain('↑')
    expect(heading('name').textContent).toContain('↓²')
  })
})

describe('the table of a project', () => {
  const PROJECT = { book: 'personal', rootId: 2 }

  it('lists the tasks with the requests of a task one step in under it, and none of the done, cancelled and provisional rows', async () => {
    await mount(PROJECT, { tableSort: [{ column: 'name', direction: 'asc' }] })
    expect(titles()).toEqual(['Check the sample', 'Doors for the tabs', 'Tables and rules', 'Where do the books live?', 'Write the migration'])
    expect(rowOf('Write the migration').dataset.level).toBe('subtask')
    expect(rowOf('Write the migration').className).toContain('deck-table-request')
    expect(rowOf('Tables and rules').className).not.toContain('deck-table-request')
  })

  it('has the requests as rows only when the face says so', async () => {
    await mount(PROJECT, { showRequests: false })
    expect(titles()).not.toContain('Write the migration')
  })

  it('draws no cell of a hidden column, and no heading of it', async () => {
    await mount(PROJECT, { hiddenColumns: ['due', 'state'] })
    expect(screen.queryByTestId('deck-table-heading-due')).toBeNull()
    expect(screen.queryAllByTestId('deck-table-due')).toHaveLength(0)
    expect(screen.queryAllByTestId('deck-table-state')).toHaveLength(0)
    expect(screen.getAllByTestId('deck-table-tier').length).toBeGreaterThan(0)
  })

  it('narrows the split to the tier whose tag is pressed', async () => {
    await mount(PROJECT)
    fireEvent.click(within(rowOf('Doors for the tabs')).getByTestId('deck-table-tier'))
    expect(getSplit().tier).toBe('below:agent_a:tiers/AP/tiers/Client')
    expect(titles()).toEqual(['Doors for the tabs'])
  })

  it('leaves the tag of the operator and of a person unpressed', async () => {
    api.fetchItems.mockResolvedValue({ ...ITEMS_RESPONSE, books: [{ ...ITEMS_RESPONSE.books[0], items: [...ITEMS_RESPONSE.books[0].items, row(50, 'task', 2, 9, 'Ask', { assignee: 'operator' })] }] })
    await mount(PROJECT)
    expect(within(rowOf('Ask')).queryByTestId('deck-table-tier')).toBeNull()
    expect(within(rowOf('Ask')).getByTestId('deck-table-holder').textContent).toBe('You')
  })

  it('shows the done and cancelled rows where the face says, with their state', async () => {
    await mount(PROJECT, { closedMode: 'bottom', showCancelled: true })
    const lines = titles()
    expect(lines.slice(-2).sort()).toEqual(['Own calendar widget', 'Write the plan'])
    expect(rowOf('Write the plan').className).toContain('deck-table-closed')
  })
})

describe('the note of the heading line', () => {
  it('says how many rows the face keeps out, and where to show them', async () => {
    api.fetchItems.mockResolvedValue({ ...ITEMS_RESPONSE, books: [{ ...ITEMS_RESPONSE.books[0], items: [...ITEMS_RESPONSE.books[0].items, row(60, 'goal', null, 5, 'Old theme', { state: 'done' }), row(61, 'goal', null, 6, 'Dropped theme', { state: 'cancelled' })] }] })
    await mount({ book: 'personal', rootId: null })
    expect(screen.getByTestId('deck-table-note').textContent).toBe('2 themes · 1 done, 1 cancelled hidden (show them with Display ▾)')
  })
})

describe('the headings of the rows', () => {
  it('put the tasks of every project under a heading of its project, with where each stands', async () => {
    await mount({ book: 'personal', rootId: null }, { tableGroup: 'project' })
    expect(screen.getAllByTestId('deck-table-group').map((node) => node.textContent)).toEqual(['PJDeck core3', 'PJDeploy4'])
    expect(rowOf('Phone signing')).toBeTruthy()
    expect(within(rowOf('Phone signing')).getAllByTestId('deck-table-open').map((node) => node.textContent)).toEqual(['Phone signing', 'Ship Deck', 'Deploy'])
  })

  it('say under a heading of a project how far it has come, the state Deck derived and how it is going, and say nothing when the row carries none', async () => {
    const facts = { derived_state: 'doing', progress: { done: 1, total: 4, doing: 1, waiting: 0, todo: 2, estimate_pct: null, actual_pct: null }, situation: { level: 'late', why: ['a task is past its day'] } }
    api.fetchItems.mockResolvedValue({ ...ITEMS_RESPONSE, books: [{ ...ITEMS_RESPONSE.books[0], items: ITEMS_RESPONSE.books[0].items.map((item) => (item.title === 'Deck core' ? { ...item, ...facts } : item)) }] })
    await mount({ book: 'personal', rootId: null }, { tableGroup: 'project' })
    const [first, second] = screen.getAllByTestId('deck-table-group')
    expect(within(first).getByTestId('deck-table-group-progress').textContent).toBe('Tasks 1 / 4 done')
    expect(within(first).getByTestId('deck-table-group-state').dataset.state).toBe('doing')
    expect(within(first).getByTestId('deck-table-group-situation').dataset.level).toBe('late')
    expect(within(second).queryByTestId('deck-table-group-facts')?.textContent ?? '').toBe('')
  })
})

describe('a narrow screen', () => {
  it('has no heading line and names each cell of a card', async () => {
    wide.value = false
    await mount({ book: 'personal', rootId: 2 })
    expect(screen.queryByTestId('deck-table-head')).toBeNull()
    expect(screen.getByTestId('deck-table').className).toContain('deck-table-narrow')
    expect(rowOf('Tables and rules').querySelectorAll('[data-label="Due"]')).toHaveLength(1)
  })
})

describe('what the face chose', () => {
  it('reaches the table through the display state', async () => {
    await mount({ book: 'personal', rootId: 2 })
    expect(titles()).not.toContain('Maybe a map screen')
    act(() => chooseDisplay({ showProvisional: true }))
    await screen.findByText('Maybe a map screen')
  })
})

describe('the zoom', () => {
  useDeviceStorage()

  it('has its buttons at the right over the rows and a zoom of its own, kept for the table and not for the tree beside it', async () => {
    keep({ tree: 0.5 })
    await mount({ book: null, rootId: null })
    expect(percentOf('table')).toBe('100%')
    await expectButtonsZoom('table')
    fireEvent.click(screen.getByTestId('deck-zoom-out'))
    await waitFor(() => expect(kept()).toEqual({ tree: 0.5, table: 0.8 }))
  })

  it('asks for its columns by the width it has at the zoom: a table drawn smaller has the room for them in a narrower screen', async () => {
    await mount({ book: null, rootId: null })
    expect(screen.getByTestId('deck-table-pane').className).toContain('deck-zoom-body')
    expect(screen.getByTestId('deck-table-pane').closest('[data-zoom-screen="table"]')).not.toBeNull()
  })
})