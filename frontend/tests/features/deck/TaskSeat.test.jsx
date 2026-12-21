// @vitest-environment jsdom
//
// The task seat: one bar over the table, the tree, the kanban and the gantt (the switch of the view, the "Display ▾" button and the "?"), kept for the seat,
// and the 7-day outlook band that folds under it. Each choice of the Display face (the four filters among them) reaches the views. The rows below are read from the tree unless a test picks another view.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act, within } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchItems: vi.fn(), fetchOutlook: vi.fn(), postReorder: vi.fn() }))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))
const wide = vi.hoisted(() => ({ value: true }))
vi.mock('../../../src/_common/useIsWide.js', () => ({ useIsWide: () => wide.value }))

import TaskSeat from '../../../src/features/deck/TaskSeat.jsx'
import { resetBoard } from '../../../src/features/deck/boardState.js'
import { resetDeck } from '../../../src/features/deck/deckState.js'
import { choose as chooseSeat, resetSeats } from '../../../src/features/deck/seatState.js'
import { resetSort } from '../../../src/features/deck/sortState.js'
import { setActiveId, setSessions } from '../../../src/state/sessions.js'
import { ITEMS_RESPONSE, OUTLOOK_RESPONSE, OVER_OUTLOOK, PERSONAL_ITEMS, row } from './sampleBoard.js'

beforeEach(() => {
  api.fetchItems.mockResolvedValue(ITEMS_RESPONSE)
  api.fetchOutlook.mockResolvedValue(OUTLOOK_RESPONSE)
  wide.value = true
})

afterEach(() => {
  cleanup()
  act(() => { resetBoard(); resetDeck(); resetSeats(); resetSort(); setSessions([]) })
  vi.resetAllMocks()
})

const SCOPE = 'deck-task-split-tier'
const ORDER = 'deck-task-order'
const CLOSED_FLOW = 'deck-view-closed-flow'
const CANCELLED = 'deck-view-cancelled'
const FACE = 'deck-display-face'
const pressDisplay = () => fireEvent.click(screen.getByTestId('deck-task-display'))
/** Open the face of the Display button unless it stands open. */
const openFace = () => { if (!screen.queryByTestId(FACE)) pressDisplay() }
const pickView = (view) => fireEvent.click(screen.getByTestId(`deck-task-view-${view}`))
const pick = (testId, value) => fireEvent.change(screen.getByTestId(testId), { target: { value } })
const optionLabels = (testId) => [...screen.getByTestId(testId).querySelectorAll('option')].map((node) => node.textContent)

// What each view shows, as the titles of its rows or cards: the list's rows (a row of the way too), the kanban's cards, the gantt's bars.
const shown = {
  list: () => screen.queryAllByTestId('deck-list-row').map((node) => node.querySelector('[data-testid="deck-list-title"]').textContent),
  kanban: () => screen.queryAllByTestId('deck-kanban-title').map((node) => node.textContent),
  gantt: () => screen.queryAllByTestId('deck-gantt-row').filter((node) => node.getAttribute('data-kind') === 'task').map((node) => node.querySelector('.deck-gantt-title-text').textContent),
}
const READY = { list: 'deck-list-book', kanban: 'deck-kanban-board', gantt: 'deck-gantt-chart' }

/** The seat on `view` (the tree at first) with the face of the "Display ▾" button open, unless `face` is false. */
async function show(view = 'list', { face = true } = {}) {
  act(() => chooseSeat({ taskView: 'list' }))
  render(<TaskSeat />)
  await screen.findByTestId('deck-list-book')
  if (view !== 'list') {
    pickView(view)
    await screen.findByTestId(READY[view])
  }
  if (face) openFace()
}

describe('the bar', () => {
  it('has the switch of the view (table, tree, kanban, gantt), the "Display ▾" button and the "?" and nothing else, in one line when wide', async () => {
    await show('list', { face: false })
    const bar = screen.getByTestId('deck-task-bar')
    expect(bar.className).not.toContain('deck-task-bar-two')
    expect([...bar.querySelectorAll('[data-testid^="deck-task-view-"]')].map((node) => node.getAttribute('data-testid'))).toEqual(['deck-task-view-table', 'deck-task-view-list', 'deck-task-view-kanban', 'deck-task-view-gantt'])
    for (const id of ['deck-task-display', 'deck-task-help']) expect(within(bar).getByTestId(id)).toBeTruthy()
    // the four filters, the order and the checks stand in the face of the button, not in the bar
    for (const id of [SCOPE, ORDER, CLOSED_FLOW, 'deck-task-provisional', 'deck-task-subtasks']) expect(within(bar).queryByTestId(id)).toBeNull()
    expect(screen.queryByTestId(FACE)).toBeNull()
    openFace()
    for (const id of [SCOPE, ORDER, CLOSED_FLOW, 'deck-task-provisional', 'deck-task-subtasks']) expect(within(screen.getByTestId(FACE)).getByTestId(id)).toBeTruthy()
  })

  it('opens on the table, and a press on a view fills the seat with it and paints it', async () => {
    render(<TaskSeat />)
    await screen.findByTestId('deck-table-pane')
    expect(screen.getByTestId('deck-task-view-table').getAttribute('aria-pressed')).toBe('true')
    for (const [view, pane] of [['kanban', 'deck-kanban'], ['gantt', 'deck-gantt'], ['list', 'deck-list'], ['table', 'deck-table-pane']]) {
      pickView(view)
      expect(screen.getByTestId(`deck-task-view-${view}`).getAttribute('aria-pressed')).toBe('true')
      expect(screen.getByTestId(pane)).toBeTruthy()
    }
    expect(screen.getAllByTestId('deck-table-pane')).toHaveLength(1)
  })

  it('stands in two lines on a narrow bar: the view, then "Display ▾" and the "?", then the face with the split', async () => {
    wide.value = false
    await show()
    const bar = screen.getByTestId('deck-task-bar')
    expect(bar.className).toContain('deck-task-bar-two')
    const [first, second] = bar.querySelectorAll('.deck-task-bar-line')
    expect(within(first).getByTestId('deck-task-view-list')).toBeTruthy()
    expect(within(bar).getByTestId(SCOPE)).toBeTruthy()
    expect(within(second).getByTestId('deck-task-display')).toBeTruthy()
    expect(within(second).getByTestId('deck-task-help')).toBeTruthy()
  })

  it('keeps the help of the list behind the "?", with the name tags among its rows', async () => {
    await show('list', { face: false })
    expect(screen.queryByTestId('deck-help-panel')).toBeNull()
    fireEvent.click(screen.getByTestId('deck-task-help'))
    const panel = screen.getByTestId('deck-help-panel')
    expect(panel.getAttribute('data-screen')).toBe('list')
    expect(within(panel).getAllByTestId('deck-help-row').map((node) => node.getAttribute('data-section'))).toEqual(['levels', 'level_defs', 'states', 'list_columns', 'list_marks', 'list_fold', 'list_write', 'pages', 'task_bar', 'split'])
    expect(within(panel).getAllByTestId('deck-list-level').map((node) => node.textContent)).toEqual(['Theme', 'PJ', 'Task', 'Request', 'Theme', 'PJ', 'Task', 'Request'])
    expect(panel.textContent).toContain('The five columns at the right')
    fireEvent.click(screen.getByTestId('deck-task-help'))
    expect(screen.queryByTestId('deck-help-panel')).toBeNull()
  })

  it('keeps the help of the table behind the "?", with its own rows and not the tree\'s', async () => {
    act(() => chooseSeat({ taskView: 'table' }))
    render(<TaskSeat />)
    await screen.findByTestId('deck-table-pane')
    fireEvent.click(screen.getByTestId('deck-task-help'))
    const panel = screen.getByTestId('deck-help-panel')
    expect(panel.getAttribute('data-screen')).toBe('table')
    expect(within(panel).getAllByTestId('deck-help-row').map((node) => node.getAttribute('data-section'))).toEqual(['levels', 'level_defs', 'states', 'table_columns', 'table_sort', 'table_group', 'table_closed', 'pages', 'task_bar', 'split'])
    expect(panel.textContent).toContain('The columns of the table')
  })

  it('opens the help of the view that is open, one panel at a time, behind the one "?"', async () => {
    await show()
    fireEvent.click(screen.getByTestId('deck-task-help'))
    pickView('kanban')
    await screen.findByTestId('deck-kanban-board')
    expect(screen.getAllByTestId('deck-task-help')).toHaveLength(1)
    let panel = screen.getByTestId('deck-help-panel')
    expect(panel.getAttribute('data-screen')).toBe('kanban')
    expect(within(panel).getAllByTestId('deck-help-row').map((node) => node.getAttribute('data-section'))).toEqual(['kanban_board', 'levels', 'level_defs', 'states', 'kanban_marks', 'pages', 'task_bar', 'split'])
    pickView('gantt')
    panel = screen.getByTestId('deck-help-panel')
    expect(screen.getAllByTestId('deck-help-panel')).toHaveLength(1)
    expect(panel.getAttribute('data-screen')).toBe('gantt')
    expect(within(panel).getAllByTestId('deck-help-row').map((node) => node.getAttribute('data-section'))).toEqual(['levels', 'level_defs', 'gantt_title', 'gantt_bar', 'gantt_ends', 'gantt_red', 'gantt_links', 'gantt_width', 'pages', 'task_bar', 'split'])
  })

  it('tells in the help of the gantt what red, the flag and the two lines of dependence mean', async () => {
    await show()
    pickView('gantt')
    fireEvent.click(screen.getByTestId('deck-task-help'))
    const red = screen.getByTestId('deck-help-panel').querySelector('[data-section="gantt_red"]').textContent
    expect(red).toContain('Red is only for late and for a ⚑ deadline')
    const links = screen.getByTestId('deck-help-panel').querySelector('[data-section="gantt_links"]').textContent
    expect(links).toContain('A grey solid line = an ordinary dependence')
    expect(links).toContain('A thick white dashed line with a "!"')
  })
})

describe('the tiers', () => {
  it('are "all" at first, then every tier that holds a row or stands above one, with no number on them', async () => {
    await show()
    expect(screen.getByTestId(SCOPE).value).toBe('all')
    expect(optionLabels(SCOPE)).toEqual(['All', 'AP and below', 'AP only', 'AP / Client and below', 'AP / Deck and below'])
  })

  it('are not cut to the open tab\'s tier: every row shows although a tab of a tier is open', async () => {
    act(() => {
      setSessions([{ id: 'ses_a', title: 'work', created_at: 1, agent_id: 'agent_a', tier: 'tiers/AP/tiers/Deck' }])
      setActiveId('ses_a')
    })
    await show()
    expect(screen.getByTestId(SCOPE).value).toBe('all')
    expect(shown.list()).toContain('Deploy')
  })

  it('reach the list, the kanban and the gantt', async () => {
    await show()
    pick(SCOPE, 'below:agent_a:tiers/AP/tiers/Client')
    expect(shown.list()).toContain('Deploy')
    expect(shown.list()).not.toContain('Tables and rules')
    pickView('kanban')
    expect(shown.kanban()).toContain('Doors for the tabs')
    expect(shown.kanban()).not.toContain('Tables and rules')
    pickView('gantt')
    expect(shown.gantt()).toContain('Phone signing')
    expect(shown.gantt()).not.toContain('Tables and rules')
  })

  it('have no choice of the operator\'s own rows: those are in Your turn', async () => {
    await show()
    expect([...screen.getByTestId(SCOPE).querySelectorAll('option')].map((option) => option.value)).not.toContain('you')
  })
})

describe('what the face says of done and cancelled rows', () => {
  it('reaches the tree, the kanban and the gantt: a check of cancelled rows, and done rows in the flow of the order', async () => {
    await show()
    expect(shown.list()).not.toContain('Own calendar widget')
    expect(shown.list()).not.toContain('Write the plan')
    fireEvent.click(screen.getByTestId(CANCELLED))
    expect(shown.list()).toContain('Own calendar widget')
    expect(shown.list()).not.toContain('Write the plan')
    fireEvent.click(screen.getByTestId(CLOSED_FLOW))
    expect(shown.list()).toContain('Write the plan')
    pickView('kanban')
    expect(shown.kanban()).toContain('Own calendar widget')
    pickView('gantt')
    expect(shown.gantt()).toContain('Own calendar widget')
    fireEvent.click(screen.getByTestId('deck-view-closed-hide'))
    fireEvent.click(screen.getByTestId(CANCELLED))
    expect(shown.gantt()).not.toContain('Own calendar widget')
    pickView('kanban')
    expect(shown.kanban()).not.toContain('Own calendar widget')
  })
})

describe('the check of subtasks', () => {
  it('stands in the face under "kanban only", off at first, and puts the subtasks on cards when it is checked', async () => {
    await show('kanban')
    expect(screen.getByTestId('deck-task-subtasks').checked).toBe(false)
    expect(shown.kanban()).not.toContain('Write the migration')
    fireEvent.click(screen.getByTestId('deck-task-subtasks'))
    expect(shown.kanban()).toContain('Write the migration')
    fireEvent.click(screen.getByTestId('deck-task-subtasks'))
    expect(shown.kanban()).not.toContain('Write the migration')
  })
})

describe('the check of provisional rows', () => {
  it('leaves what a tab put forward out of the list, the kanban and the gantt until it is checked, and shows it again for all three', async () => {
    await show()
    openFace()
    expect(shown.list()).not.toContain('Maybe a map screen')
    fireEvent.click(screen.getByTestId('deck-task-provisional'))
    expect(shown.list()).toContain('Maybe a map screen')
    pickView('kanban')
    expect(shown.kanban()).toContain('Maybe a map screen')
    pickView('gantt')
    expect(shown.gantt()).toContain('Maybe a map screen')
    fireEvent.click(screen.getByTestId('deck-task-provisional'))
    expect(shown.gantt()).not.toContain('Maybe a map screen')
    pickView('kanban')
    expect(shown.kanban()).not.toContain('Maybe a map screen')
    pickView('list')
    expect(shown.list()).not.toContain('Maybe a map screen')
  })
})

describe('the order', () => {
  const crowded = [
    row(1, 'project', null, 1, 'P'),
    row(2, 'task', 1, 1, 'first by hand', { rank: 1, start_actual: '2026-12-10', due: '2026-12-20' }),
    row(3, 'task', 1, 2, 'first by priority', { rank: 0, start_actual: '2026-12-10', due: '2026-12-20' }),
  ]

  beforeEach(() => api.fetchItems.mockResolvedValue({ ...ITEMS_RESPONSE, books: [{ name: 'personal', items: crowded, links: [], health_advice: {} }] }))

  const ORDER_LABELS = ['Nearest day first', 'What to do first', 'Hand\'s order', 'Newest made first', 'Oldest made first', 'Most recently moved first', 'Longest unmoved first', 'Heaviest first (estimate)']

  it('has the order of the brothers in the face of the tree, the kanban and the gantt, with the orders of the tree, what to do first at first, and the columns of the table in the face of the table', async () => {
    await show()
    expect(screen.getByTestId(ORDER).value).toBe('rank')
    expect(optionLabels(ORDER)).toEqual(ORDER_LABELS)
    pickView('kanban')
    await screen.findByTestId(READY.kanban)
    expect(screen.getByTestId(ORDER).value).toBe('rank')
    pickView('table')
    await screen.findByTestId('deck-table-pane')
    expect(screen.queryByTestId(ORDER)).toBeNull()
    expect(screen.getByTestId('deck-view-sort-1').value).toBe('state')
  })

  it('reaches the list, the kanban and the gantt', async () => {
    await show()
    expect(shown.list().slice(1)).toEqual(['first by priority', 'first by hand'])
    pickView('kanban')
    await screen.findByTestId(READY.kanban)
    openFace()
    pick(ORDER, 'hand')
    expect(shown.kanban()).toEqual(['first by hand', 'first by priority'])
    pickView('gantt')
    await screen.findByTestId(READY.gantt)
    expect(shown.gantt()).toEqual(['first by hand', 'first by priority'])
    openFace()
    pick(ORDER, 'rank')
    expect(shown.gantt()).toEqual(['first by priority', 'first by hand'])
    pickView('list')
    await screen.findByTestId(READY.list)
    expect(shown.list().slice(1)).toEqual(['first by priority', 'first by hand'])
  })

  it('stops the drag of the list when it is not the hand\'s order', async () => {
    await show()
    expect(screen.getAllByTestId('deck-list-handle').every((handle) => handle.disabled)).toBe(true)
    pickView('kanban')
    await screen.findByTestId(READY.kanban)
    openFace()
    pick(ORDER, 'hand')
    pickView('list')
    await screen.findByTestId(READY.list)
    expect(screen.getAllByTestId('deck-list-handle').every((handle) => !handle.disabled)).toBe(true)
  })
})

describe('what is chosen', () => {
  it('is kept for the seat: closed and opened again, the seat shows the view, the tiers, the order and the check as they were left', async () => {
    await show('gantt')
    pick(SCOPE, 'below:agent_a:tiers/AP/tiers/Deck')
    pick(ORDER, 'hand')
    fireEvent.click(screen.getByTestId(CLOSED_FLOW))
    cleanup()
    render(<TaskSeat />)
    await screen.findByTestId('deck-gantt-chart')
    openFace()
    expect(screen.getByTestId('deck-task-view-gantt').getAttribute('aria-pressed')).toBe('true')
    expect(screen.getByTestId(SCOPE).value).toBe('below:agent_a:tiers/AP/tiers/Deck')
    expect(screen.getByTestId(ORDER).value).toBe('hand')
    expect(screen.getByTestId(CLOSED_FLOW).checked).toBe(true)
  })

  it('shows "all" again for a tier that no row stands in any more', async () => {
    await show()
    api.fetchItems.mockResolvedValue({ ...ITEMS_RESPONSE, books: [{ name: 'personal', items: PERSONAL_ITEMS.filter((item) => item.owner !== 'agent_a:tiers/AP/tiers/Client' && item.assignee !== 'agent_a:tiers/AP/tiers/Client'), links: [], health_advice: {} }] })
    pick(SCOPE, 'below:agent_a:tiers/AP/tiers/Client')
    expect(shown.list()).toContain('Deploy')
  })
})

describe('the outlook band', () => {
  it('stands under the bar and over the view, and folds to its title', async () => {
    await show()
    const band = await screen.findByTestId('deck-outlook-fold')
    const bar = screen.getByTestId('deck-task-bar')
    const view = screen.getByTestId('deck-list')
    expect(bar.compareDocumentPosition(band) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    expect(band.compareDocumentPosition(view) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    expect(screen.getByTestId('deck-outlook')).toBeTruthy()
    fireEvent.click(screen.getByTestId('deck-outlook-fold-toggle'))
    expect(screen.queryByTestId('deck-outlook')).toBeNull()
    fireEvent.click(screen.getByTestId('deck-outlook-fold-toggle'))
    expect(screen.getByTestId('deck-outlook')).toBeTruthy()
  })

  it('stands over the kanban and the gantt as well, once', async () => {
    await show('kanban')
    expect(screen.getAllByTestId('deck-outlook-fold')).toHaveLength(1)
    pickView('gantt')
    expect(screen.getAllByTestId('deck-outlook-fold')).toHaveLength(1)
  })

  it('keeps the mark of a plan over what is left on the title when it is folded', async () => {
    api.fetchOutlook.mockResolvedValue(OVER_OUTLOOK)
    await show()
    await screen.findByTestId('deck-outlook-over')
    fireEvent.click(screen.getByTestId('deck-outlook-fold-toggle'))
    expect(screen.getByTestId('deck-outlook-fold-over').textContent).toContain('Plan is over what is left')
  })
})
