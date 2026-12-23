// @vitest-environment jsdom
//
// "Your turn" as the task table's own kind of table, over a book with the new kinds of rows: the headings of the places nest (a theme in a theme), a row in two themes is whole under both, with a mark and one answer for both, the
// places stand as tags in their own columns, a heading or a column the face takes away is gone, and the face keeps the view as a preset of the screen `turn`, puts one back and opens with the one chosen as the default.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act, waitFor } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchYourTurn: vi.fn(), fetchChanges: vi.fn(), fetchItems: vi.fn(), fetchViewPresets: vi.fn(), putViewPresets: vi.fn(), postOpenRowConversation: vi.fn(), postOpenTab: vi.fn(), postAnswer: vi.fn(), postState: vi.fn() }))
vi.mock('../../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))

const wide = vi.hoisted(() => ({ value: true }))
vi.mock('../../../../src/_common/useIsWide.js', () => ({ useIsWide: () => wide.value }))

import YourTurn from '../../../../src/features/deck/YourTurn.jsx'
import { getSnapshot as getBoard, resetBoard } from '../../../../src/features/deck/boardState.js'
import { applyDeckFrame, resetDeck } from '../../../../src/features/deck/deckState.js'
import { chooseDisplay, getSnapshot as getDisplay, resetDisplay } from '../../../../src/features/deck/displayState.js'
import { resetSeats } from '../../../../src/features/deck/seatState.js'
import { resetSort } from '../../../../src/features/deck/sortState.js'
import { resetSplit } from '../../../../src/features/deck/splitState.js'
import { resetPresets } from '../../../../src/features/deck/table/presetState.js'
import { resetOpenedPresets } from '../../../../src/features/deck/table/useViewPage.js'
import { setSessions } from '../../../../src/state/sessions.js'
import { OUTLOOK_RESPONSE } from '../sampleBoard.js'
import { DeckApiError } from '../../../../src/features/deck/deckApi.js'
import { resetRowWrites } from '../../../../src/features/deck/rowWrites.js'
import { SAMPLE_RESPONSE, answeredVersionOf } from '../sampleYourTurn.js'
import { DOORS, KEEP_SERVERS, KINDS_ITEMS, KINDS_RESPONSE, MIGRATION, WRITE_TABLE } from '../table/kindsBoard.js'

const EMPTY = { ok: true, available: true, presets: [], defaults: {} }

function makeLocalStorage() {
  let held = {}
  return { getItem: (key) => (key in held ? held[key] : null), setItem: (key, value) => { held[key] = String(value) }, removeItem: (key) => { delete held[key] } }
}

const itemOf = (id) => KINDS_ITEMS.find((item) => item.id === id)
const entryOf = (id) => ({ item: { ...itemOf(id), counterpart_tab: 'tab-deck', wait_condition: 'Which one?', needs_human: true }, path: [], order_key: [0, id] })
const OPEN = [entryOf(WRITE_TABLE), entryOf(KEEP_SERVERS), entryOf(DOORS)]

beforeEach(() => {
  vi.stubGlobal('localStorage', makeLocalStorage())
  vi.useFakeTimers({ toFake: ['Date'] })
  vi.setSystemTime(new Date('2026-12-12T10:00:00'))
  api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, open: OPEN, answered: [], proposals: [] })
  api.fetchChanges.mockResolvedValue({ ok: true, changes: [] })
  api.fetchItems.mockResolvedValue({ ...KINDS_RESPONSE, books: KINDS_RESPONSE.books, machines: [], peer_machines: [], peer_unreachable: [], peer_down: {}, outlook: OUTLOOK_RESPONSE })
  api.fetchViewPresets.mockResolvedValue(EMPTY)
  api.putViewPresets.mockImplementation(async (body) => ({ ok: true, available: true, ...body }))
  setSessions([{ id: 'tab-deck', title: 'Deck tab', created_at: 1 }])
  act(() => applyDeckFrame({ revisions: { personal: 1 }, your_turn: 2 }))
})

afterEach(() => {
  cleanup()
  act(() => { resetDeck(); resetRowWrites(); resetBoard(); resetSeats(); resetSort(); resetDisplay(); resetSplit(); resetPresets(); resetOpenedPresets(); setSessions([]) })
  wide.value = true
  vi.resetAllMocks()
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

const press = (testId) => fireEvent.click(screen.getByTestId(testId))
const rowOf = (title) => screen.getAllByTestId('deck-row').find((row) => row.textContent.includes(title))
// the innermost box of each place is the place itself
const chipsOf = (row, column) => [...row.querySelectorAll(`[data-column="${column}"] .deck-box-leaf > .deck-box-label`)].map((chip) => chip.textContent)
/** The rows of the lines that follow a heading, up to the next heading (the lines are drawn one after another). */
const rowsUnder = (head) => {
  const lines = [...document.querySelectorAll('[data-testid="deck-table-group"], [data-testid="deck-row"]')]
  const from = lines.indexOf(head) + 1
  const next = lines.findIndex((line, at) => at >= from && line.dataset.testid === 'deck-table-group')
  return lines.slice(from, next < 0 ? undefined : next)
}

async function show() {
  render(<YourTurn />)
  await screen.findByTestId('deck-group-open')
  // the places are read from the book, which is read after the rows
  await waitFor(() => expect(getBoard().books).toHaveLength(1))
  await screen.findAllByTestId('deck-row')
}

describe('the headings of the places', () => {
  it('nest a theme in a theme, and stand over the rows that belong to them', async () => {
    act(() => chooseDisplay({ turnGroup: ['theme'] }))
    await show()
    const heads = screen.getAllByTestId('deck-table-group')
    expect(heads.map((head) => [head.dataset.depth, head.querySelector('.deck-table-group-title').textContent])).toEqual([['0', 'Enrich life'], ['1', 'Platform'], ['0', 'Upkeep']])
    // both tasks of the PJ stand in Platform and in Upkeep; the nearest day (the one past) first
    expect(rowsUnder(heads[1]).map((row) => row.dataset.item)).toEqual([String(DOORS), String(WRITE_TABLE)])
  })

  it('show a row that stands in two themes whole under both, with a mark that says how many places it has', async () => {
    act(() => chooseDisplay({ turnGroup: ['theme'] }))
    await show()
    const places = screen.getAllByTestId('deck-row').filter((row) => row.dataset.item === String(WRITE_TABLE))
    expect(places).toHaveLength(2)
    for (const place of places) expect(place.querySelector('[data-testid="deck-places-mark"]').textContent).toBe('2 places')
    expect(screen.queryByTestId('deck-table-folded')).toBeNull()
    expect(screen.queryByTestId('deck-table-other')).toBeNull()
    // a row in one place has no mark
    expect(rowOf('Keep the servers').querySelector('[data-testid="deck-places-mark"]')).toBeNull()
    // shut the theme that comes first: the row is still whole in the other
    fireEvent.click(screen.getAllByTestId('deck-table-fold')[0])
    expect(screen.getAllByTestId('deck-row').filter((row) => row.dataset.item === String(WRITE_TABLE))).toHaveLength(1)
  })

  it('stand after the headings with no heading of their own when a row has no milestone', async () => {
    act(() => chooseDisplay({ turnGroup: ['milestone'] }))
    await show()
    const words = screen.getAllByTestId('deck-table-group').map((head) => head.querySelector('.deck-table-group-title').textContent)
    expect(words).toEqual(['Release 1.0', 'Beta'])
    expect(screen.queryByText('No milestone')).toBeNull()
  })
})

describe('a row that stands in two places is one row to answer', () => {
  const withRecommendation = (id) => { const entry = entryOf(id); return { ...entry, item: { ...entry.item, recommendation: 'Yes' } } }
  const deferred = () => { let settle; let fail; const promise = new Promise((resolve, reject) => { settle = resolve; fail = reject }); return { promise, settle, fail } }
  const placesOf = (testId, id) => screen.getAllByTestId(testId).filter((row) => row.dataset.item === String(id))

  beforeEach(() => {
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, open: [withRecommendation(WRITE_TABLE), withRecommendation(KEEP_SERVERS)], answered: [], proposals: [] })
    act(() => chooseDisplay({ turnGroup: ['theme'] }))
  })

  it('moves to "answered" in both places at once when one of them decides, and holds both while the write is on its way', async () => {
    const write = deferred()
    api.postAnswer.mockReturnValue(write.promise)
    await show()
    expect(placesOf('deck-row', WRITE_TABLE)).toHaveLength(2)
    fireEvent.click(placesOf('deck-row', WRITE_TABLE)[0].querySelector('[data-testid="deck-decide"]'))
    await waitFor(() => expect(placesOf('deck-row', WRITE_TABLE).map((row) => row.querySelector('[data-testid="deck-decide"]').disabled)).toEqual([true, true]))
    // the other place is pressed in the short while before the answer is back: nothing is written twice
    fireEvent.click(placesOf('deck-row', WRITE_TABLE)[1].querySelector('[data-testid="deck-decide"]'))
    expect(api.postAnswer).toHaveBeenCalledTimes(1)
    await act(async () => write.settle({ ok: true, item: answeredVersionOf(entryOf(WRITE_TABLE), 'Yes'), told: [] }))
    expect(screen.queryAllByTestId('deck-row').filter((row) => row.dataset.item === String(WRITE_TABLE))).toHaveLength(0)
    // the rows answered stand under the same headings, so it is in both themes there too
    expect(placesOf('deck-answered-row', WRITE_TABLE)).toHaveLength(2)
    expect(screen.getAllByTestId('deck-row').map((row) => row.dataset.item)).toEqual([String(KEEP_SERVERS)])
  })

  it('tells a refusal in both places and lets either be pressed again', async () => {
    api.postAnswer.mockRejectedValue(new DeckApiError('deck_tab_gone', 'gone', 409))
    await show()
    fireEvent.click(placesOf('deck-row', WRITE_TABLE)[1].querySelector('[data-testid="deck-decide"]'))
    await waitFor(() => expect(placesOf('deck-row', WRITE_TABLE).map((row) => !!row.querySelector('[data-testid="deck-row-error"]'))).toEqual([true, true]))
    expect(placesOf('deck-row', WRITE_TABLE).map((row) => row.querySelector('[data-testid="deck-decide"]').disabled)).toEqual([false, false])
  })

  it('counts the row once in the switch, whatever the places it stands in', async () => {
    await show()
    expect(screen.getAllByTestId('deck-row')).toHaveLength(3)
    expect(screen.getByTestId('deck-switch-count-questions').textContent).toBe('2')
  })

  it('leaves both places of a do when one of them is done', async () => {
    const write = deferred()
    api.postState.mockReturnValue(write.promise)
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, open: [{ ...entryOf(WRITE_TABLE), kind: 'do' }], answered: [], proposals: [] })
    render(<YourTurn />)
    await waitFor(() => expect(getBoard().books).toHaveLength(1))
    press('deck-switch-dos')
    await screen.findAllByTestId('deck-do-row')
    expect(placesOf('deck-do-row', WRITE_TABLE)).toHaveLength(2)
    fireEvent.click(placesOf('deck-do-row', WRITE_TABLE)[0].querySelector('[data-testid="deck-do-did"]'))
    await waitFor(() => expect(placesOf('deck-do-row', WRITE_TABLE).map((row) => row.querySelector('[data-testid="deck-do-did"]').disabled)).toEqual([true, true]))
    expect(screen.getByTestId('deck-switch-count-dos').textContent).toBe('1')
    await act(async () => write.settle({ ok: true, item: { ...entryOf(WRITE_TABLE).item, state: 'done' } }))
    expect(screen.queryAllByTestId('deck-do-row')).toHaveLength(0)
  })
})

describe('the cells of the places', () => {
  it('say the PJ and the task of a row as tags in their columns, and leave the columns a heading says out', async () => {
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, open: [entryOf(MIGRATION)], answered: [], proposals: [] })
    act(() => chooseDisplay({ turnColumns: ['project', 'task'] }))
    await show()
    expect(chipsOf(rowOf('Write the migration'), 'task')).toEqual(['Write the table'])
    expect(chipsOf(rowOf('Write the migration'), 'project')).toEqual(['Deck table'])
    act(() => chooseDisplay({ turnGroup: ['project'] }))
    expect(rowOf('Write the migration').querySelector('[data-column="project"]')).toBeNull()
  })

  it('say the themes and the milestones too when the columns are chosen, a place in two themes as two tags', async () => {
    act(() => chooseDisplay({ turnColumns: ['theme', 'milestone', 'project'] }))
    await show()
    const row = rowOf('Write the table')
    expect(chipsOf(row, 'theme')).toEqual(['Platform', 'Upkeep'])
    expect(chipsOf(row, 'milestone')).toEqual(['Beta'])
    expect(row.querySelector('[data-column="state"]')).toBeNull()
  })

  it('are cards with the names of the cells in them when the pane is narrow', async () => {
    wide.value = false
    await show()
    expect(screen.getByTestId('deck-turn-table').classList.contains('deck-table-narrow')).toBe(true)
    expect(rowOf('Write the table').querySelector('[data-column="project"]').getAttribute('data-label')).toBe('PJ')
  })
})

describe('the face of the table', () => {
  const open = async () => { await show(); press('deck-turn-display') }

  it('keeps the view as a preset of the screen `turn`, with the split and the choices of the table', async () => {
    act(() => chooseDisplay({ turnGroup: ['theme'], turnSort: [{ column: 'waiting', direction: 'desc' }], turnColumns: ['theme', 'tab'] }))
    await open()
    fireEvent.change(await screen.findByTestId('deck-view-preset-name'), { target: { value: ' By theme ' } })
    press('deck-view-preset-save')
    await waitFor(() => expect(api.putViewPresets).toHaveBeenCalledTimes(1))
    expect(api.putViewPresets.mock.calls[0][0]).toEqual({
      presets: [{ name: 'By theme', screen: 'turn', view: { kind: 'turn', filters: {}, group: ['theme'], sort: [{ column: 'waiting', direction: 'desc' }], columns: ['theme', 'tab'] } }],
      defaults: {},
    })
  })

  it('offers only the presets of this screen, and puts one back: the headings, the order and the columns reach the rows', async () => {
    const view = { kind: 'turn', filters: {}, group: ['state'], sort: [{ column: 'name', direction: 'asc' }], columns: ['assignee'] }
    api.fetchViewPresets.mockResolvedValue({ ...EMPTY, presets: [{ name: 'By state', screen: 'turn', view }, { name: 'Tasks', screen: 'tasks', view: { kind: 'table' } }] })
    await open()
    expect(await screen.findAllByTestId('deck-view-preset')).toHaveLength(1)
    fireEvent.click(screen.getByTestId('deck-view-preset-apply'))
    expect(getDisplay()).toMatchObject({ turnGroup: ['state'], turnSort: [{ column: 'name', direction: 'asc' }], turnColumns: ['assignee'] })
    await waitFor(() => expect(screen.getAllByTestId('deck-table-group').length).toBeGreaterThan(0))
  })

  it('opens with the preset chosen as its default the first time in a window, and leaves what was chosen alone after', async () => {
    const view = { kind: 'turn', filters: {}, group: ['state'], sort: [], columns: null }
    api.fetchViewPresets.mockResolvedValue({ ...EMPTY, presets: [{ name: 'By state', screen: 'turn', view }], defaults: { turn: 'By state' } })
    render(<YourTurn />)
    await waitFor(() => expect(getDisplay().turnGroup).toEqual(['state']))
    act(() => chooseDisplay({ turnGroup: ['theme'] }))
    cleanup()
    render(<YourTurn />)
    await screen.findByTestId('deck-group-open')
    expect(getDisplay().turnGroup).toEqual(['theme'])
  })

  it('has the headings, the order and the columns the table offers, and the first columns put back by a press', async () => {
    act(() => chooseDisplay({ turnColumns: ['tab'] }))
    await open()
    for (const testId of ['deck-turn-group-part', 'deck-turn-sort-part', 'deck-turn-columns-part', 'deck-view-presets-part']) expect(screen.getByTestId(testId)).toBeTruthy()
    expect(screen.getByTestId('deck-turn-column-tab').checked).toBe(true)
    press('deck-turn-columns-first')
    expect(getDisplay().turnColumns).toBeNull()
    expect(screen.getByTestId('deck-turn-column-project').checked).toBe(true)
  })

  it('moves a column of the list with ▲▼, the rows draw their cells in that order, and the first columns put the order back', async () => {
    await open()
    const cells = () => [...screen.getAllByTestId('deck-row')[0].querySelectorAll('[data-column]')].map((cell) => cell.dataset.column)
    const order = () => [...screen.getByTestId('deck-turn-columns-part').querySelectorAll('[data-testid="deck-turn-column-row"]')].map((node) => node.dataset.id)
    expect(order()).toEqual(['project', 'state', 'due', 'deadline', 'tab', 'assignee'])
    press('deck-turn-column-assignee-up')
    press('deck-turn-column-assignee-up')
    press('deck-turn-column-assignee-up')
    expect(order()).toEqual(['project', 'state', 'assignee', 'due', 'deadline', 'tab'])
    expect(getDisplay().turnColumns).toEqual(['project', 'state', 'assignee', 'due', 'deadline', 'tab'])
    expect(cells().slice(1, 4)).toEqual(['project', 'state', 'assignee'])
    press('deck-turn-column-theme')
    expect(order().at(-1)).toBe('theme')
    press('deck-turn-columns-first')
    expect(getDisplay().turnColumns).toBeNull()
    expect(order()).toEqual(['project', 'state', 'due', 'deadline', 'tab', 'assignee'])
  })
})
