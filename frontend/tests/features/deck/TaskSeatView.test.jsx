// @vitest-environment jsdom
//
// The view the task seat opens in: the one chosen in the task seat in this window, else the table; the preset the seat chose as its default gives its filters and the choices of its face, never its kind of view. What a page of a goal, a project or a milestone chose
// (the view, the default of its group, the older `page` default) never reaches the seat, whichever way the page is left (the seat's button, another seat, the screen shut and opened again, the window reloaded).
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act, waitFor } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchItems: vi.fn(), fetchOutlook: vi.fn(), fetchViewPresets: vi.fn(), putViewPresets: vi.fn() }))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))
vi.mock('../../../src/features/deck/pages/pageApi.js', () => ({ fetchTimeline: () => Promise.reject(new Error('no door yet')), fetchQuestionsOf: () => Promise.resolve([]) }))
vi.mock('../../../src/features/deck/yourTurnReader.js', () => ({ readYourTurn: () => Promise.resolve(false) }))
vi.mock('../../../src/features/deck/WeekGrid.jsx', () => ({ default: () => <div data-testid="deck-week-grid" /> }))
vi.mock('../../../src/features/deck/MonthGrid.jsx', () => ({ default: () => <div data-testid="deck-month-grid" /> }))
vi.mock('../../../src/_common/useIsWide.js', () => ({ useIsWide: () => true }))

import DeckScreen from '../../../src/features/deck/DeckScreen.jsx'
import { applyBoardRead, resetBoard } from '../../../src/features/deck/boardState.js'
import { resetDeck } from '../../../src/features/deck/deckState.js'
import { resetPresets } from '../../../src/features/deck/table/presetState.js'
import { resetOpenedPresets } from '../../../src/features/deck/table/useViewPage.js'
import { getSnapshot as getSeats, resetSeats } from '../../../src/features/deck/seatState.js'
import { closePage, openPage } from '../../../src/features/deck/pages/pageState.js'
import { getSnapshot as getDisplay, resetDisplay } from '../../../src/features/deck/displayState.js'
import { resetSort } from '../../../src/features/deck/sortState.js'
import { resetListOrder } from '../../../src/features/deck/listOrderState.js'
import { OUTLOOK_RESPONSE, TIER_DECK, TODAY, row } from './sampleBoard.js'

const ROWS = [
  row(1, 'goal', null, 1, 'One place for rows'),
  row(2, 'project', 1, 1, 'Make Deck', { owner: TIER_DECK }),
  row(3, 'project', 1, 2, 'Move the tickets'),
  row(4, 'task', 2, 1, 'Write to the calendar', { state: 'doing', assignee: TIER_DECK }),
  row(10, 'milestone', null, 1, 'Ship the rebuild'),
]
const BOARD = { today: TODAY, books: [{ name: 'personal', items: ROWS, links: [], health_advice: {} }] }
const answer = (presets = [], defaults = {}) => ({ ok: true, available: true, presets, defaults })

const SEATS_KEY = 'cpc.deck.seats'
const READY = { table: 'deck-table-section', kanban: 'deck-kanban-board', gantt: 'deck-gantt-chart' }

function makeStorage() {
  let held = {}
  return { getItem: (key) => (key in held ? held[key] : null), setItem: (key, value) => { held[key] = String(value) }, removeItem: (key) => { delete held[key] } }
}

/** The screen read the board, on the task seat. */
async function showSeat() {
  render(<DeckScreen />)
  await act(async () => applyBoardRead({ items: BOARD, outlook: OUTLOOK_RESPONSE }))
  fireEvent.click(screen.getByTestId('deck-nav-tasks'))
  await screen.findByTestId('deck-task-seat')
}

const pickView = (view) => fireEvent.click(screen.getByTestId(`deck-task-view-${view}`))
const pressed = (view) => screen.getByTestId(`deck-task-view-${view}`).getAttribute('aria-pressed') === 'true'
const savedSeats = () => JSON.parse(sessionStorage.getItem(SEATS_KEY))

/** Open the page of a PJ, choose the kanban in it and wait for it to stand there. */
async function chooseKanbanInPage() {
  act(() => openPage({ kind: 'project', book: 'personal', id: 2 }))
  await screen.findByTestId('deck-page-rows')
  pickView('kanban')
  await screen.findByTestId(READY.kanban)
  expect(pressed('kanban')).toBe(true)
}

beforeEach(() => {
  vi.stubGlobal('localStorage', makeStorage())
  vi.stubGlobal('sessionStorage', makeStorage())
  api.fetchItems.mockResolvedValue(BOARD)
  api.fetchOutlook.mockResolvedValue(OUTLOOK_RESPONSE)
  api.fetchViewPresets.mockResolvedValue(answer())
  api.putViewPresets.mockResolvedValue(answer())
})

afterEach(() => {
  cleanup()
  act(() => { closePage(); resetBoard(); resetDeck(); resetSeats(); resetSort(); resetListOrder(); resetPresets(); resetOpenedPresets() })
  vi.resetAllMocks()
  vi.unstubAllGlobals()
})

describe('a task seat that nothing was chosen in', () => {
  it('opens on the table', async () => {
    await showSeat()
    await screen.findByTestId(READY.table)
    expect(pressed('table')).toBe(true)
  })

  it('opens on the table after a page was left in the kanban, whichever way the page is left', async () => {
    await showSeat()
    // by the seat's button in the nav
    await chooseKanbanInPage()
    fireEvent.click(screen.getByTestId('deck-nav-tasks'))
    await screen.findByTestId(READY.table)
    expect(pressed('table')).toBe(true)
    expect(savedSeats().taskView).toBe('table')
    // by another seat first
    await chooseKanbanInPage()
    fireEvent.click(screen.getByTestId('deck-nav-calendar'))
    fireEvent.click(screen.getByTestId('deck-nav-tasks'))
    await screen.findByTestId(READY.table)
    expect(savedSeats().taskView).toBe('table')
    // by the page being closed
    await chooseKanbanInPage()
    act(() => closePage())
    expect(getSeats().taskView).toBe('table')
    expect(savedSeats().taskView).toBe('table')
  })

  it('opens on the table in a window that was reloaded, and in a screen that was shut and opened again, after a page was left in the kanban', async () => {
    const { unmount } = render(<DeckScreen />)
    await act(async () => applyBoardRead({ items: BOARD, outlook: OUTLOOK_RESPONSE }))
    await chooseKanbanInPage()
    unmount()
    expect(getSeats().taskView).toBe('table')
    expect(savedSeats().taskView).toBe('table')
    vi.resetModules()
    const fresh = await import('../../../src/features/deck/seatState.js')
    expect(fresh.getSnapshot().taskView).toBe('table')
  })

  it('opens on the table with the default of a kind of page in the kanban, and with the one the older screen kept under `page` once the backend read it as the nine', async () => {
    api.fetchViewPresets.mockResolvedValue(answer(
      ['theme', 'project', 'milestone'].map((kind) => ({ name: 'Board', screen: `page-${kind}-kanban`, view: { kind: 'kanban', row_kind: 'task' } })),
      { 'page-theme-kanban': 'Board', 'page-project-kanban': 'Board', 'page-milestone-kanban': 'Board', 'page-project-table': 'Board' },
    ))
    await showSeat()
    await screen.findByTestId(READY.table)
    act(() => openPage({ kind: 'project', book: 'personal', id: 2 }))
    await screen.findByTestId('deck-page-rows')
    act(() => closePage())
    fireEvent.click(screen.getByTestId('deck-nav-tasks'))
    await screen.findByTestId(READY.table)
    expect(pressed('table')).toBe(true)
  })
})

describe('a task seat that something was chosen in', () => {
  it('opens on what was chosen in it, not on what a page chose', async () => {
    await showSeat()
    pickView('gantt')
    await screen.findByTestId(READY.gantt)
    await chooseKanbanInPage()
    fireEvent.click(screen.getByTestId('deck-nav-tasks'))
    await screen.findByTestId(READY.gantt)
    expect(pressed('gantt')).toBe(true)
    expect(savedSeats().taskView).toBe('gantt')
  })

})

describe('a task seat whose default preset is the kanban', () => {
  const GROUPED_KANBAN = { name: 'Board', screen: 'tasks', view: { kind: 'kanban', row_kind: 'project', group: ['state'] } }

  it('opens on the table in a window that chose nothing, and still takes the filters and the choices of the face of that preset', async () => {
    api.fetchViewPresets.mockResolvedValue(answer([GROUPED_KANBAN], { tasks: 'Board' }))
    await showSeat()
    await waitFor(() => expect(getDisplay().tableGroup).toEqual(['state']))
    expect(getDisplay().rowKind).toBe('project')
    await screen.findByTestId(READY.table)
    expect(pressed('table')).toBe(true)
    expect(getSeats().taskView).toBe('table')
  })

  it('opens on the gantt again when the gantt was chosen in the seat, the default being put back as it is each time the window is read', async () => {
    api.fetchViewPresets.mockResolvedValue(answer([GROUPED_KANBAN], { tasks: 'Board' }))
    await showSeat()
    pickView('gantt')
    await screen.findByTestId(READY.gantt)
    cleanup()
    act(() => { resetPresets(); resetOpenedPresets(); resetDisplay() })
    await showSeat()
    await waitFor(() => expect(getDisplay().tableGroup).toEqual(['state']))
    await screen.findByTestId(READY.gantt)
    expect(pressed('gantt')).toBe(true)
    expect(getSeats().taskView).toBe('gantt')
  })

  it('keeps the preset it chose as its default (the seat does not take it away)', async () => {
    api.fetchViewPresets.mockResolvedValue(answer([GROUPED_KANBAN], { tasks: 'Board' }))
    await showSeat()
    await screen.findByTestId(READY.table)
    expect(api.putViewPresets).not.toHaveBeenCalled()
    expect(screen.getByTestId('deck-view-tag-presets').textContent).toContain('Board')
  })
})
