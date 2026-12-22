// @vitest-environment jsdom
//
// The table view: the rows of a page of the kind the face chose (the tasks of a book at first, or its themes, milestones or PJs), with a column for each kind above and below the row (tags with the way up
// through their own kind, and "n (m done)" that opens the rows under it), the headings the face stacks (a theme or a milestone nests, a row in two places is whole in both, a PJ's tasks are cut by label),
// a press on a heading orders the rows, the hand's order moves a row among its brothers, a theme and a milestone are closed from it, a deadline is moved from it, and a narrow screen draws a card for each row.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act, waitFor, within } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchItems: vi.fn(), fetchOutlook: vi.fn(), postReorder: vi.fn(), postState: vi.fn(), patchItem: vi.fn() }))
vi.mock('../../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))
const wide = vi.hoisted(() => ({ value: true }))
const asked = vi.hoisted(() => ({ widths: [] }))
vi.mock('../../../../src/_common/useIsWide.js', () => ({ useIsWide: (_ref, minWidth) => { asked.widths.push(minWidth); return wide.value } }))

import { resetBoard } from '../../../../src/features/deck/boardState.js'
import { resetDeck } from '../../../../src/features/deck/deckState.js'
import { chooseDisplay, resetDisplay } from '../../../../src/features/deck/displayState.js'
import { getSnapshot as getSeats, resetSeats } from '../../../../src/features/deck/seatState.js'
import { resetSort } from '../../../../src/features/deck/sortState.js'
import { closePage, getSnapshot as getPage } from '../../../../src/features/deck/pages/pageState.js'
import { closeSheet, getSnapshot as getSheet } from '../../../../src/features/deck/sheetState.js'
import { getSnapshot as getSplit, resetSplit } from '../../../../src/features/deck/splitState.js'
import RowsView from '../../../../src/features/deck/table/RowsView.jsx'
import { laneWidthPx } from '../../../../src/features/deck/table/laneRows.js'
import { COLUMNS_FROM_PX, columnsFromPx, fixedColumnsFromPx } from '../../../../src/features/deck/table/tableWidth.js'
import { useCurrentView } from '../../../../src/features/deck/table/useCurrentView.js'
import { DeckApiError } from '../../../../src/features/deck/deckApi.js'
import { ITEMS_RESPONSE, OUTLOOK_RESPONSE, PERSONAL_ITEMS, row } from '../sampleBoard.js'
import { expectButtonsZoom, keep, kept, percentOf, useDeviceStorage } from '../zoomAssert.js'
import { BETA, DECK_TABLE, DOORS, ENRICH, KINDS_RESPONSE, PLAIN, PLATFORM, RELEASE, UPKEEP, WRITE_TABLE } from './kindsBoard.js'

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
  api.fetchItems.mockResolvedValue(KINDS_RESPONSE)
  api.fetchOutlook.mockResolvedValue(OUTLOOK_RESPONSE)
  wide.value = true
})

afterEach(() => {
  cleanup()
  act(() => { resetBoard(); resetDeck(); resetSeats(); resetSort(); resetDisplay(); resetSplit(); closeSheet(); closePage() })
  vi.resetAllMocks()
  vi.unstubAllGlobals()
})

const mount = async (scope = { book: null, rootId: null }, choices = {}) => {
  act(() => chooseDisplay({ tableSort: [{ column: 'name', direction: 'asc' }], ...choices }))
  render(<Page scope={scope} />)
  await screen.findByTestId('deck-table')
}
const titleOf = (node) => node.querySelector('[data-testid="deck-table-open"]').textContent
const titles = () => screen.getAllByTestId('deck-table-row').map(titleOf)
const rowOf = (title) => screen.getAllByTestId('deck-table-row').find((node) => titleOf(node) === title)
const heading = (column) => screen.getByTestId(`deck-table-heading-${column}`)
// the innermost box of each place is the place itself; the boxes round it are the way up
const chipsOf = (title, column) => [...rowOf(title).querySelectorAll(`[data-column="${column}"] .deck-box-leaf > .deck-box-label`)].map((node) => node.textContent)
const wayOfBox = (cell) => [...cell.querySelectorAll('.deck-box:not(.deck-box-leaf) > .deck-box-label')].map((node) => node.textContent)
const groups = () => screen.getAllByTestId('deck-table-group').map((node) => `${'  '.repeat(Number(node.dataset.depth))}${node.dataset.groupKind}:${node.querySelector('[data-testid="deck-table-group-title"]').textContent.replace(/^(Theme|Milestone|PJ)/, '')}`)

describe('the table of tasks of a book', () => {
  it('lists the open tasks with a column for each kind above them, the requests one step in, and the heading line named by the columns', async () => {
    await mount()
    expect(titles()).toEqual(['Doors for the presets', 'Keep the servers', 'Plain task', 'Write the table', 'Write the migration'])
    expect(rowOf('Write the migration').className).toContain('deck-table-request')
    expect([...screen.getByTestId('deck-table-head').querySelectorAll('.deck-table-heading')].map((node) => node.dataset.testid)).toEqual(
      ['name', 'theme', 'milestone', 'project', 'assignee', 'due', 'deadline', 'state', 'progress', 'marks'].map((column) => `deck-table-heading-${column}`),
    )
    expect(heading('name').textContent).toContain('Task')
    expect(screen.getByTestId('deck-table-note').textContent).toBe('4 tasks · 1 done hidden (show them with Display ▾)')
  })

  it('says where a task stands in boxes: one for each parent, the boxes of the way up through the kind round it, and the project of a task in a theme as nothing', async () => {
    await mount()
    expect(chipsOf('Write the table', 'theme')).toEqual(['Platform', 'Upkeep'])
    expect(chipsOf('Write the table', 'milestone')).toEqual(['Beta'])
    expect(chipsOf('Write the table', 'project')).toEqual(['Deck table'])
    const way = (title, column) => wayOfBox(rowOf(title).querySelector(`[data-column="${column}"]`))
    expect(way('Write the table', 'theme')).toEqual(['Enrich life'])
    expect(way('Write the table', 'milestone')).toEqual(['Release 1.0'])
    expect(chipsOf('Keep the servers', 'theme')).toEqual(['Upkeep'])
    expect(chipsOf('Keep the servers', 'project')).toEqual([])
  })

  it('stacks a row\'s parents two lines at most and says "N more" for the rest, and folds a way over three steps to its ends with "…" that opens the whole way', async () => {
    const deep = (id, parent, title) => row(id, 'goal', parent, id, title, { theme_ids: parent ? [parent] : [], milestone_ids: [], theme_counts: { open: 0, late: 0 } })
    const items = [deep(81, null, 'One'), deep(82, 81, 'Two'), deep(83, 82, 'Three'), deep(84, 83, 'Four'), deep(85, 84, 'Five'),
      row(86, 'project', 85, 1, 'Deep PJ', { theme_ids: [85, 81, 82], milestone_ids: [] }), row(87, 'task', 86, 1, 'Deep task', { theme_ids: [], milestone_ids: [] })]
    api.fetchItems.mockResolvedValue({ ...KINDS_RESPONSE, books: [{ name: 'personal', items, links: [], health_advice: {} }] })
    await mount({ book: null, rootId: null }, { rowKind: 'project' })
    const cell = rowOf('Deep PJ').querySelector('[data-column="theme"]')
    expect(within(cell).getAllByTestId('deck-table-place')).toHaveLength(2)
    expect(within(cell).getByTestId('deck-table-more').textContent).toBe('1 more')
    const place = within(cell).getAllByTestId('deck-table-place')[0]
    expect([...place.querySelectorAll('.deck-box-label')].map((node) => node.textContent)).toEqual(['One', '…', 'Five'])
    fireEvent.click(within(place).getByTestId('deck-table-way-more'))
    expect([...within(cell).getAllByTestId('deck-table-place')[0].querySelectorAll('.deck-box-label')].map((node) => node.textContent)).toEqual(['One', 'Two', 'Three', 'Four', 'Five'])
  })

  it('goes to the page of a theme, a milestone or a PJ that is pressed, and opens the sheet of a task over the page of its PJ', async () => {
    await mount()
    fireEvent.click(within(rowOf('Write the table')).getByText('Platform'))
    expect(getPage().page).toEqual({ kind: 'goal', book: 'personal', id: PLATFORM })
    fireEvent.click(within(rowOf('Write the table')).getByText('Beta'))
    expect(getPage().page).toEqual({ kind: 'milestone', book: 'personal', id: BETA })
    fireEvent.click(within(rowOf('Write the table')).getByText('Deck table'))
    expect(getPage().page).toEqual({ kind: 'project', book: 'personal', id: DECK_TABLE })
    act(() => closePage())
    fireEvent.click(within(rowOf('Write the table')).getByTestId('deck-table-open'))
    expect(getPage().page).toEqual({ kind: 'project', book: 'personal', id: DECK_TABLE })
    expect(getSheet().target).toMatchObject({ kind: 'row', book: 'personal' })
  })

  it('does not name the book over the table, on the page of a book or of a row: the rows of the books stand in one table', async () => {
    await mount()
    expect(screen.queryByTestId('deck-table-book-name')).toBeNull()
    expect(screen.getAllByTestId('deck-table-section')).toHaveLength(1)
    cleanup()
    await mount({ book: 'personal', rootId: UPKEEP })
    expect(screen.queryByTestId('deck-table-book-name')).toBeNull()
    expect(screen.getByTestId('deck-table-note')).toBeTruthy()
    expect(titles()).toEqual(['Doors for the presets', 'Keep the servers', 'Plain task', 'Write the table', 'Write the migration'])
  })

  it('puts the rows in the order of a heading that is pressed, turns it round when it is pressed again, and says the place of each column of the order', async () => {
    await mount()
    expect(heading('name').getAttribute('aria-sort')).toBe('ascending')
    fireEvent.click(heading('name'))
    expect(titles()[0]).toBe('Write the table')
    expect(heading('name').getAttribute('aria-sort')).toBe('descending')
    fireEvent.click(heading('due'))
    expect(heading('due').textContent).toContain('↑¹')
    expect(heading('name').textContent).toContain('↓²')
    fireEvent.click(heading('theme'))
    expect(heading('due').textContent).toContain('↑²')
    expect(heading('name').textContent).toContain('↓³')
  })

  it('shows the done rows where the face says, and a request only while the face asks for them', async () => {
    await mount(undefined, { closedMode: 'bottom' })
    expect(titles().slice(-1)).toEqual(['Sign the app'])
    expect(rowOf('Sign the app').className).toContain('deck-table-closed')
    act(() => chooseDisplay({ showRequests: false }))
    expect(titles()).not.toContain('Write the migration')
  })

  it('cuts the next step of a task to a line, and opens it whole when it is pressed', async () => {
    await mount()
    const step = within(rowOf('Write the table')).getByTestId('deck-table-next-step')
    expect(step.parentElement.className).not.toContain('deck-table-next-open')
    fireEvent.click(step)
    expect(step.parentElement.className).toContain('deck-table-next-open')
    expect(step.getAttribute('aria-expanded')).toBe('true')
    expect(within(rowOf('Keep the servers')).queryByTestId('deck-table-next-step')).toBeNull()
  })

  it('narrows the split to the tier whose tag is pressed, and leaves the tag of the operator unpressed', async () => {
    await mount()
    expect(within(rowOf('Plain task')).queryByTestId('deck-table-tier')).toBeNull()
    expect(within(rowOf('Plain task')).getByTestId('deck-table-holder').textContent).toBe('You')
    fireEvent.click(within(rowOf('Write the table')).getByTestId('deck-table-tier'))
    expect(getSplit().tier).toBe('below:agent_a:tiers/AP/tiers/Deck')
  })
})

describe('what holds a row back', () => {
  it('says under the title of a task which row it depends on and who holds it, one line for each, and none once that row is done', async () => {
    const book = KINDS_RESPONSE.books[0]
    const links = [{ kind: 'depends', item_id: WRITE_TABLE, other_id: DOORS, external_db: null }, { kind: 'depends', item_id: WRITE_TABLE, other_id: null, external_db: 'company' }]
    api.fetchItems.mockResolvedValue({ ...KINDS_RESPONSE, books: [{ ...book, links }] })
    await mount()
    const lines = within(rowOf('Write the table')).getAllByTestId('deck-table-blocker').map((line) => line.textContent)
    expect(lines).toHaveLength(2)
    expect(lines[0]).toContain('Doors for the presets')
    expect(lines[1]).toContain('company')
    expect(within(rowOf('Doors for the presets')).queryByTestId('deck-table-blocker')).toBeNull()
    cleanup()
    api.fetchItems.mockResolvedValue({ ...KINDS_RESPONSE, books: [{ ...book, links, items: book.items.map((item) => (item.id === DOORS ? { ...item, state: 'done' } : item)) }] })
    await mount(undefined, { closedMode: 'flow' })
    expect(within(rowOf('Write the table')).getAllByTestId('deck-table-blocker')).toHaveLength(1)
  })
})

describe('the table of another kind of row', () => {
  it('lists the themes with how many rows under each are open and late and no state, and the kinds above and below them', async () => {
    await mount(undefined, { rowKind: 'theme' })
    expect(titles()).toEqual(['Enrich life', 'Platform', 'Upkeep'])
    expect(within(rowOf('Platform')).getByTestId('deck-table-theme-counts').textContent).toBe('5 open · 1 late')
    expect(within(rowOf('Platform')).queryByTestId('deck-table-state')).toBeNull()
    expect(screen.getByTestId('deck-table-note').textContent).toBe('3 themes')
    expect([...screen.getByTestId('deck-table-head').querySelectorAll('.deck-table-heading')].map((node) => node.dataset.testid.replace('deck-table-heading-', ''))).toEqual(
      ['name', 'milestone', 'project', 'task', 'assignee', 'due', 'deadline', 'state', 'progress', 'marks'],
    )
    expect(wayOfBox(rowOf('Platform'))).toEqual(['Enrich life'])
  })

  it('says on a theme that holds only proposals how many there are, and a press goes to the proposals of your turn', async () => {
    const kinds = { theme_ids: [], milestone_ids: [] }
    api.fetchItems.mockResolvedValue({ ...KINDS_RESPONSE, books: [{ ...KINDS_RESPONSE.books[0], items: [...KINDS_RESPONSE.books[0].items, row(61, 'goal', null, 9, 'Only proposals', kinds), row(62, 'project', 61, 1, 'Proposed PJ', { ...kinds, state: 'provisional', theme_ids: [61] })] }] })
    await mount(undefined, { rowKind: 'theme' })
    expect(screen.getAllByTestId('deck-table-theme-proposals')).toHaveLength(1)
    const line = within(rowOf('Only proposals')).getByTestId('deck-table-theme-proposals')
    expect(line.textContent).toBe('1 proposals ›')
    fireEvent.click(line)
    expect(getSeats()).toMatchObject({ pane: 'your_turn', turnView: 'proposals' })
  })

  it('counts the rows of a kind under a row with how many are done, and opens them as a list under the row when the count is pressed (and shuts it again)', async () => {
    await mount(undefined, { rowKind: 'project' })
    const count = within(rowOf('Deck table')).getAllByTestId('deck-table-below')[0]
    expect(count.textContent).toBe('3 (0 done)')
    expect(within(rowOf('Lonely')).getAllByTestId('deck-table-below-none')).toHaveLength(1)
    fireEvent.click(count)
    const list = screen.getByTestId('deck-table-below-list')
    expect([...list.querySelectorAll('button')].map((node) => node.textContent)).toEqual(['Write the table', 'Doors for the presets', 'Plain task'])
    fireEvent.click(within(list).getByText('Plain task'))
    expect(getSheet().target).toMatchObject({ kind: 'row' })
    fireEvent.click(count)
    expect(screen.queryByTestId('deck-table-below-list')).toBeNull()
  })

  it('says how many PJs a milestone has done, and the days left in its heading', async () => {
    await mount(undefined, { rowKind: 'milestone' })
    expect(titles()).toEqual(['Beta', 'Release 1.0'])
    expect(within(rowOf('Beta')).getByTestId('deck-table-progress').textContent).toBe('PJs 0 / 1 done')
    expect(wayOfBox(rowOf('Beta').querySelector('[data-column="name"]'))).toEqual(['Release 1.0'])
  })

  it('puts the tasks that stand straight under a milestone under its PJs in the progress (a line each), with one bar for both', async () => {
    const items = [...KINDS_RESPONSE.books[0].items, row(71, 'task', BETA, 5, 'A filing for Beta', { theme_ids: [], milestone_ids: [], state: 'done' }), row(72, 'task', BETA, 6, 'Another filing', { theme_ids: [], milestone_ids: [] })]
    api.fetchItems.mockResolvedValue({ ...KINDS_RESPONSE, books: [{ ...KINDS_RESPONSE.books[0], items }] })
    await mount(undefined, { rowKind: 'milestone' })
    const beta = rowOf('Beta')
    expect(within(beta).getByTestId('deck-table-progress').textContent).toBe('PJs 0 / 1 done')
    expect(within(beta).getByTestId('deck-table-progress-tasks').textContent).toBe('Tasks 1 / 2 done')
    expect(within(rowOf('Release 1.0')).queryByTestId('deck-table-progress-tasks')).toBeNull()
  })

  it('lists the PJs under a theme of a page, whatever kinds stand between', async () => {
    await mount({ book: 'personal', rootId: ENRICH }, { rowKind: 'project' })
    expect(titles()).toEqual(['Client app', 'Deck table'])
    cleanup()
    await mount({ book: 'personal', rootId: RELEASE }, { rowKind: 'project' })
    expect(titles()).toEqual(['Deck table'])
  })

  it('leaves out the columns the face did not choose, and draws the ones it did, with no heading and no cell of the rest', async () => {
    await mount(undefined, { columns: ['project', 'estimate'] })
    expect(screen.queryByTestId('deck-table-heading-due')).toBeNull()
    expect(screen.queryAllByTestId('deck-table-due')).toHaveLength(0)
    expect(screen.queryAllByTestId('deck-table-state')).toHaveLength(0)
    expect(screen.getByTestId('deck-table-heading-estimate')).toBeTruthy()
    expect(chipsOf('Write the table', 'project')).toEqual(['Deck table'])
  })
})

describe('the headings of the rows', () => {
  it('nest a theme under its parent theme, with how many rows each holds, and take a heading back when the ▸/▾ is pressed', async () => {
    await mount(undefined, { rowKind: 'project', tableGroup: ['theme'] })
    expect(groups()).toEqual(['theme:Enrich life', '  theme:Platform', 'theme:Upkeep'])
    const platform = screen.getAllByTestId('deck-table-group')[1]
    expect(platform.querySelector('.deck-table-group-count').textContent).toBe('2')
    expect(platform.dataset.depth).toBe('1')
    expect(within(platform).getByTestId('deck-table-theme-counts').textContent).toBe('5 open · 1 late')
    expect(titles()).toEqual(['Client app', 'Deck table', 'Deck table', 'Keep the servers', 'Lonely'])
    fireEvent.click(within(platform).getByTestId('deck-table-fold'))
    expect(titles()).toEqual(['Deck table', 'Keep the servers', 'Lonely'])
    expect(within(screen.getAllByTestId('deck-table-group')[1]).getByTestId('deck-table-fold').getAttribute('aria-expanded')).toBe('false')
  })

  it('draw a milestone heading as a row in the colour of milestones with its day and the days left in the columns, nest a milestone in its upper one, and put the PJs of none after them with no heading', async () => {
    await mount(undefined, { rowKind: 'project', tableGroup: ['milestone'] })
    expect(groups()).toEqual(['milestone:Release 1.0', '  milestone:Beta'])
    expect(screen.queryByText('No milestone')).toBeNull()
    expect(titles()).toEqual(expect.arrayContaining(['Client app', 'Lonely']))
    const beta = screen.getAllByTestId('deck-table-group')[1]
    expect(beta.className).toContain('deck-table-heading-row-milestone')
    expect(within(beta.querySelector('[data-column="due"]')).getByTestId('deck-table-due').textContent).toBe('12/20')
    expect(within(beta).getByTestId('deck-table-left').textContent).toBe('8 days left')
    expect(within(screen.getAllByTestId('deck-table-group')[0].querySelector('[data-column="due"]')).getByTestId('deck-table-due').textContent).toBe('12/28')
  })

  it('stack: the second kind goes inside each heading of the first', async () => {
    await mount(undefined, { tableGroup: ['milestone', 'state'] })
    expect(groups()).toEqual([
      'milestone:Release 1.0', '  milestone:Beta', '    state:Doing', '    state:To do', 'state:To do',
    ])
  })

  it('show a row of two parents whole under both, with a small mark that says how many places it has and goes nowhere', async () => {
    await mount(undefined, { rowKind: 'project', tableGroup: ['theme'] })
    const places = screen.getAllByTestId('deck-table-row').filter((node) => node.dataset.rowId === String(DECK_TABLE))
    expect(places).toHaveLength(2)
    for (const place of places) expect(within(place).getByTestId('deck-places-mark').textContent).toBe('2 places')
    expect(screen.queryByTestId('deck-table-folded')).toBeNull()
    expect(screen.queryByTestId('deck-table-other')).toBeNull()
    // a row in one place has no mark
    expect(within(rowOf('Client app')).queryByTestId('deck-places-mark')).toBeNull()
    // the first place shut: the row is still whole in the other
    fireEvent.click(within(screen.getAllByTestId('deck-table-group')[0]).getByTestId('deck-table-fold'))
    expect(screen.queryAllByTestId('deck-table-row').map(titleOf)).toEqual(['Deck table', 'Keep the servers', 'Lonely'])
  })

  it('cut the tasks of a PJ under a small heading for each label, the ones with none last, and take the cut off when the face says so', async () => {
    await mount(undefined, { tableGroup: ['project'] })
    expect(groups()).toEqual(['project:Deck table', '  label:#backend', '  label:#frontend', '  label:No label'])
    const doors = screen.getAllByTestId('deck-table-row').filter((node) => titleOf(node) === 'Doors for the presets')
    expect(doors).toHaveLength(2)
    for (const place of doors) expect(within(place).getByTestId('deck-places-mark').textContent).toBe('2 places')
    act(() => chooseDisplay({ labelSplit: false }))
    expect(groups()).toEqual(['project:Deck table'])
  })

  it('say under a heading of a PJ how far it has come, the state Deck derived and how it is going, and say nothing when the row carries none', async () => {
    const withSituation = KINDS_RESPONSE.books[0].items.map((item) => (item.id === DECK_TABLE ? { ...item, situation: { level: 'late', why: ['a task is past its day'] } } : item))
    api.fetchItems.mockResolvedValue({ ...KINDS_RESPONSE, books: [{ ...KINDS_RESPONSE.books[0], items: withSituation }] })
    await mount(undefined, { tableGroup: ['project'] })
    const [first] = screen.getAllByTestId('deck-table-group')
    expect(within(first).getByTestId('deck-table-progress').textContent).toBe('Tasks 0 / 3 done')
    expect(within(first).getByTestId('deck-table-state').dataset.state).toBe('doing')
    expect(within(first).getByTestId('deck-table-situation').dataset.level).toBe('late')
  })

  it('head by the holder and by the band of the due day, with the words of each', async () => {
    await mount(undefined, { tableGroup: ['due'] })
    expect(screen.getAllByTestId('deck-table-group').map((node) => node.textContent.replace(/\d+$/, ''))).toEqual(['▾Late', '▾This week', '▾Later', '▾No day'])
  })

  it('leave out a heading that does not fit the row kind (a PJ is never headed by a PJ)', async () => {
    await mount(undefined, { rowKind: 'project', tableGroup: ['project'] })
    expect(screen.queryAllByTestId('deck-table-group')).toHaveLength(0)
  })
})

describe('a heading as a row of the table', () => {
  const laneClasses = (lined) => [...lined.querySelectorAll('.deck-table-lane')].map((lane) => lane.className.replace('deck-table-lane', '').trim())

  it('stands in the columns of the rows under it with the values of its own row, so the columns of a heading are the columns of a line', async () => {
    await mount(undefined, { tableGroup: ['project'] })
    const projectHeading = screen.getAllByTestId('deck-table-group')[0]
    expect(projectHeading.querySelector('[data-column="name"]')).not.toBeNull()
    expect(projectHeading.querySelector('[data-column="state"]')).not.toBeNull()
    expect(projectHeading.querySelector('[data-column="progress"]')).not.toBeNull()
    expect(projectHeading.querySelector('[data-column="assignee"]')).not.toBeNull()
    // the PJ column is the heading's own, so neither the line nor the heading has it
    expect(projectHeading.querySelector('[data-column="project"]')).toBeNull()
  })

  it('has a lane for each heading it stands under at the left of the line, the outermost first, and keeps the colour line of the task in the row', async () => {
    await mount(undefined, { tableGroup: ['milestone', 'project'], labelSplit: false })
    const lined = screen.getAllByTestId('deck-table-lined')
    expect(laneClasses(lined[0])).toEqual(['deck-table-lane-milestone deck-table-lane-start', 'deck-table-lane-off', 'deck-table-lane-off'])
    const line = lined.find((node) => node.querySelector('[data-testid="deck-table-row"][data-row-id="' + DOORS + '"]'))
    expect(laneClasses(line)).toEqual(['deck-table-lane-milestone', 'deck-table-lane-milestone', 'deck-table-lane-project'])
    expect(within(line).getByTestId('deck-table-row').className).toContain('deck-table-level-task')
    expect(screen.getByTestId('deck-table').style.getPropertyValue('--deck-lane-width')).toBe(`${laneWidthPx(3)}px`)
  })

  it('leaves no area of lanes in a table with no heading', async () => {
    await mount()
    expect(screen.queryAllByTestId('deck-table-lined').every((node) => node.querySelector('.deck-table-lanes') === null)).toBe(true)
    expect(screen.getByTestId('deck-table').style.getPropertyValue('--deck-lane-width')).toBe('0px')
  })
})

describe('the tasks that belong to no PJ', () => {
  it('stand after the PJs of a table of PJs, with the tag "Task" and the green line, counted apart in the note, and are left out when the face says so', async () => {
    await mount(undefined, { rowKind: 'project' })
    expect(titles()).toEqual(['Client app', 'Deck table', 'Lonely', 'Keep the servers'])
    const loose = rowOf('Keep the servers')
    expect(loose.className).toContain('deck-table-level-task')
    expect(within(loose).getByTestId('deck-list-level').textContent).toBe('Task')
    expect(screen.getByTestId('deck-table-note').textContent).toMatch(/\+ 1 tasks/)
    act(() => chooseDisplay({ showLoose: false }))
    expect(titles()).toEqual(['Client app', 'Deck table', 'Lonely'])
  })

  it('are not asked for in a table of tasks or of themes', async () => {
    await mount(undefined, { rowKind: 'theme' })
    expect(titles()).toEqual(['Enrich life', 'Platform', 'Upkeep'])
  })
})

describe('the new place of a row', () => {
  const answerFor = (parentId) => async ({ ids }) => ({ ok: true, items: ids.map((id, at) => ({ ...KINDS_RESPONSE.books[0].items.find((item) => item.id === id), parent_id: parentId, position: at + 1 })) })
  const handleOf = (title) => within(rowOf(title)).getByTestId('deck-table-handle')

  it('has a handle on each row only while the hand\'s order is the first of the order', async () => {
    await mount()
    expect(screen.queryAllByTestId('deck-table-handle')).toHaveLength(0)
    act(() => chooseDisplay({ tableSort: [{ column: 'hand', direction: 'asc' }] }))
    expect(screen.getAllByTestId('deck-table-handle')).toHaveLength(4)
    expect(titles()).toEqual(['Write the table', 'Write the migration', 'Doors for the presets', 'Plain task', 'Keep the servers'])
    act(() => chooseDisplay({ tableGroup: ['project'] }))
    expect(screen.queryAllByTestId('deck-table-handle')).toHaveLength(0)
  })

  it('moves a row down with the arrow key on its handle among the brothers of its parent on the screen, asking for the order of every child of the parent', async () => {
    api.postReorder.mockImplementation(answerFor(DECK_TABLE))
    await mount(undefined, { tableSort: [{ column: 'hand', direction: 'asc' }] })
    fireEvent.keyDown(handleOf('Write the table'), { key: 'ArrowDown' })
    await waitFor(() => expect(api.postReorder).toHaveBeenCalledWith({ book: 'personal', parentId: DECK_TABLE, ids: [DOORS, WRITE_TABLE, PLAIN] }))
  })

  it('does nothing at the bottom of the brothers, and tells the operator when the backend refuses', async () => {
    api.postReorder.mockRejectedValue(new DeckApiError('deck_refused', 'refused', 400, []))
    await mount(undefined, { tableSort: [{ column: 'hand', direction: 'asc' }] })
    fireEvent.keyDown(handleOf('Plain task'), { key: 'ArrowDown' })
    expect(api.postReorder).not.toHaveBeenCalled()
    fireEvent.keyDown(handleOf('Plain task'), { key: 'ArrowUp' })
    await screen.findByTestId('deck-reorder-failed')
  })
})

describe('closing a theme or a milestone', () => {
  const openClose = async (title, rowKind = 'theme') => {
    await mount(undefined, { rowKind })
    fireEvent.click(within(rowOf(title)).getByTestId('deck-goal-close-open'))
    return screen.getByTestId('deck-goal-close')
  }

  it('has a ⋯ on an open theme and an open milestone, in a row and in a heading, and none on a done row or the standing theme', async () => {
    const items = KINDS_RESPONSE.books[0].items.map((item) => (item.id === UPKEEP ? { ...item, permanent_key: 'waiting' } : item.id === ENRICH ? { ...item, state: 'done' } : item))
    api.fetchItems.mockResolvedValue({ ...KINDS_RESPONSE, books: [{ ...KINDS_RESPONSE.books[0], items }] })
    await mount(undefined, { rowKind: 'theme', closedMode: 'flow' })
    expect(within(rowOf('Platform')).getAllByTestId('deck-goal-close-open')).toHaveLength(1)
    expect(within(rowOf('Enrich life')).queryByTestId('deck-goal-close-open')).toBeNull()
    expect(within(rowOf('Upkeep')).queryByTestId('deck-goal-close-open')).toBeNull()
    cleanup()
    await mount(undefined, { rowKind: 'project', tableGroup: ['milestone'] })
    expect(within(screen.getAllByTestId('deck-table-group')[0]).getAllByTestId('deck-goal-close-open')).toHaveLength(1)
  })

  it('puts a theme away without a reason, as the operator, and reads the board again', async () => {
    api.postState.mockResolvedValue({ ok: true })
    const dialog = await openClose('Platform')
    expect(within(dialog).getByTestId('deck-goal-close-submit').textContent).toBe('Put away')
    fireEvent.click(within(dialog).getByTestId('deck-goal-close-submit'))
    await waitFor(() => expect(api.postState).toHaveBeenCalledWith({ book: 'personal', id: PLATFORM, to: 'done' }))
    await waitFor(() => expect(screen.queryByTestId('deck-goal-close')).toBeNull())
    expect(api.fetchItems).toHaveBeenCalledTimes(2)
  })

  it('marks a milestone done, or cancels it only with a reason in a line (sent trimmed)', async () => {
    api.postState.mockResolvedValue({ ok: true })
    const dialog = await openClose('Beta', 'milestone')
    expect(within(dialog).getByTestId('deck-goal-close-submit').textContent).toBe('Mark done')
    fireEvent.click(within(dialog).getByTestId('deck-goal-close-cancelled'))
    const submit = within(dialog).getByTestId('deck-goal-close-submit')
    expect(submit.disabled).toBe(true)
    fireEvent.change(within(dialog).getByTestId('deck-goal-close-reason'), { target: { value: '  no longer wanted ' } })
    fireEvent.click(submit)
    await waitFor(() => expect(api.postState).toHaveBeenCalledWith({ book: 'personal', id: BETA, to: 'cancelled', reason: 'no longer wanted' }))
  })

  it('keeps the window open with the reasons when the backend refuses', async () => {
    api.postState.mockRejectedValue(new DeckApiError('deck_refused', 'refused', 409, ['already_in_state']))
    const dialog = await openClose('Platform')
    fireEvent.click(within(dialog).getByTestId('deck-goal-close-submit'))
    expect((await screen.findByTestId('deck-row-refused')).textContent).toContain('It is already in that state')
    expect(screen.getByTestId('deck-goal-close')).toBeTruthy()
  })
})

describe('moving a deadline', () => {
  const withDeadline = () => {
    const items = KINDS_RESPONSE.books[0].items.map((item) => (item.id === WRITE_TABLE ? { ...item, deadline: '2026-12-24', deadline_with: 'the customer' } : item))
    api.fetchItems.mockResolvedValue({ ...KINDS_RESPONSE, books: [{ ...KINDS_RESPONSE.books[0], items }] })
  }
  const openDeadline = async () => {
    withDeadline()
    await mount()
    fireEvent.click(within(rowOf('Write the table')).getByTestId('deck-table-deadline'))
    return screen.getByTestId('deck-deadline-edit')
  }

  it('is pressed on a row that has a deadline, opens on the day and the person it was promised to, and a row with only a due day has nothing to press', async () => {
    const dialog = await openDeadline()
    expect(within(dialog).getByTestId('deck-deadline-day').value).toBe('2026-12-24')
    expect(within(dialog).getByTestId('deck-deadline-who').value).toBe('the customer')
    expect(within(rowOf('Doors for the presets')).queryByTestId('deck-table-deadline')).toBeNull()
    expect(within(rowOf('Write the table')).getByTestId('deck-table-deadline').textContent).toBe('⚑ 12/24')
  })

  it('writes the day and whom it was promised to, or takes the deadline off with the person', async () => {
    api.patchItem.mockResolvedValue({ ok: true })
    const dialog = await openDeadline()
    fireEvent.change(within(dialog).getByTestId('deck-deadline-day'), { target: { value: '2026-12-27' } })
    fireEvent.click(within(dialog).getByTestId('deck-deadline-save'))
    await waitFor(() => expect(api.patchItem).toHaveBeenCalledWith({ book: 'personal', id: WRITE_TABLE, changes: { deadline: '2026-12-27', deadline_with: 'the customer' } }))
    await waitFor(() => expect(screen.queryByTestId('deck-deadline-edit')).toBeNull())
    fireEvent.click(within(rowOf('Write the table')).getByTestId('deck-table-deadline'))
    fireEvent.click(within(screen.getByTestId('deck-deadline-edit')).getByTestId('deck-deadline-remove'))
    await waitFor(() => expect(api.patchItem).toHaveBeenCalledWith({ book: 'personal', id: WRITE_TABLE, changes: { deadline: null, deadline_with: null } }))
  })
})

describe('the note of the heading line', () => {
  it('says how many rows the face keeps out, and where to show them', async () => {
    api.fetchItems.mockResolvedValue({ ...ITEMS_RESPONSE, books: [{ ...ITEMS_RESPONSE.books[0], items: [...PERSONAL_ITEMS, row(60, 'goal', null, 5, 'Old theme', { state: 'done' }), row(61, 'goal', null, 6, 'Dropped theme', { state: 'cancelled' })] }] })
    await mount(undefined, { rowKind: 'theme' })
    expect(screen.getByTestId('deck-table-note').textContent).toBe('2 themes · 1 done, 1 cancelled hidden (show them with Display ▾)')
  })
})

describe('a narrow screen', () => {
  it('has no heading line and names each cell of a card', async () => {
    wide.value = false
    await mount()
    expect(screen.queryByTestId('deck-table-head')).toBeNull()
    expect(screen.getByTestId('deck-table').className).toContain('deck-table-narrow')
    expect(rowOf('Write the table').querySelectorAll('[data-label="Due"]')).toHaveLength(1)
    expect(rowOf('Write the table').querySelectorAll('[data-label="Theme"]')).toHaveLength(1)
  })
})

describe('what the face chose', () => {
  it('reaches the table through the display state', async () => {
    api.fetchItems.mockResolvedValue({ ...KINDS_RESPONSE, books: [{ ...KINDS_RESPONSE.books[0], items: [...KINDS_RESPONSE.books[0].items, row(90, 'task', DECK_TABLE, 9, 'Maybe a map', { state: 'provisional', theme_ids: [], milestone_ids: [] })] }] })
    await mount()
    expect(titles()).not.toContain('Maybe a map')
    act(() => chooseDisplay({ showProvisional: true }))
    await screen.findByText('Maybe a map')
  })
})

describe('the zoom', () => {
  useDeviceStorage()

  it('has its buttons at the right over the rows and a zoom of its own, kept for the table', async () => {
    keep({ gantt: 0.5 })
    await mount()
    expect(percentOf('table')).toBe('100%')
    await expectButtonsZoom('table')
    fireEvent.click(screen.getByTestId('deck-zoom-out'))
    await waitFor(() => expect(kept()).toEqual({ gantt: 0.5, table: 0.8 }))
  })

  const FACTS = ['assignee', 'due', 'deadline', 'state', 'progress', 'marks']

  it('asks for the width the title at its least and the fixed columns need after the zoom (never less than 640 px): a table drawn smaller has the room in a narrower screen, so a card turns into a table', async () => {
    const lastAsk = () => asked.widths[asked.widths.length - 1]
    const need = Math.max(COLUMNS_FROM_PX, fixedColumnsFromPx(FACTS))
    await mount(undefined, { columns: FACTS })
    expect(screen.getByTestId('deck-table-pane').className).toContain('deck-zoom-body')
    expect(lastAsk()).toBe(need)
    cleanup()
    keep({ table: 0.5 })
    await mount(undefined, { columns: FACTS })
    expect(lastAsk()).toBe(need * 0.5)
    cleanup()
    keep({ table: 1.25 })
    await mount(undefined, { columns: FACTS })
    expect(lastAsk()).toBe(need * 1.25)
  })

  it('asks for more width the more fixed columns are chosen, so the title is never squeezed to its least with the fixed columns sideways out of sight; the places go sideways inside the frame', async () => {
    const everyColumn = ['theme', 'milestone', 'project', ...FACTS, 'estimate']
    await mount(undefined, { columns: everyColumn })
    expect(asked.widths[asked.widths.length - 1]).toBe(fixedColumnsFromPx(everyColumn))
    expect(fixedColumnsFromPx(everyColumn)).toBeGreaterThan(fixedColumnsFromPx(FACTS))
    const frame = screen.getByTestId('deck-table-frame')
    expect(frame.contains(screen.getByTestId('deck-table'))).toBe(true)
    expect(screen.getByTestId('deck-table').style.getPropertyValue('--deck-table-min')).toBe(`${columnsFromPx(everyColumn)}px`)
    cleanup()
    await mount(undefined, { columns: ['assignee', 'due'] })
    expect(asked.widths[asked.widths.length - 1]).toBe(COLUMNS_FROM_PX)
  })
})
