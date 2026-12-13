// @vitest-environment jsdom
//
// The task seat: one bar over the list, the kanban and the gantt (the switch of the view, the tiers' rows, the order, the check of done
// rows, the "?"), kept for the seat, and the 7-day outlook band that folds under it. Each choice of the bar reaches all three views.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act, within } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchItems: vi.fn(), fetchOutlook: vi.fn(), postReorder: vi.fn() }))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))
const wide = vi.hoisted(() => ({ value: true }))
vi.mock('../../../src/_common/useIsWide.js', () => ({ useIsWide: () => wide.value }))

import TaskSeat from '../../../src/features/deck/TaskSeat.jsx'
import { resetBoard } from '../../../src/features/deck/boardState.js'
import { resetDeck } from '../../../src/features/deck/deckState.js'
import { resetSeats } from '../../../src/features/deck/seatState.js'
import { setActiveId, setSessions } from '../../../src/state/sessions.js'
import { ITEMS_RESPONSE, OUTLOOK_RESPONSE, OVER_OUTLOOK, PERSONAL_ITEMS, row } from './sampleBoard.js'

beforeEach(() => {
  api.fetchItems.mockResolvedValue(ITEMS_RESPONSE)
  api.fetchOutlook.mockResolvedValue(OUTLOOK_RESPONSE)
  wide.value = true
})

afterEach(() => {
  cleanup()
  act(() => { resetBoard(); resetDeck(); resetSeats(); setSessions([]) })
  vi.resetAllMocks()
})

const SCOPE = 'deck-task-scope'
const ORDER = 'deck-task-order'
const CLOSED = 'deck-task-closed'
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

async function show(view = 'list') {
  render(<TaskSeat />)
  await screen.findByTestId('deck-list-book')
  if (view !== 'list') {
    pickView(view)
    await screen.findByTestId(READY[view])
  }
}

describe('the bar', () => {
  it('has the switch of the view (list, kanban, gantt), the tiers, the order, the check of done rows and the "?", in one line when wide', async () => {
    await show()
    const bar = screen.getByTestId('deck-task-bar')
    expect(bar.className).not.toContain('deck-task-bar-two')
    expect([...bar.querySelectorAll('[data-testid^="deck-task-view-"]')].map((node) => node.getAttribute('data-testid'))).toEqual(['deck-task-view-list', 'deck-task-view-kanban', 'deck-task-view-gantt'])
    for (const id of [SCOPE, ORDER, CLOSED, 'deck-task-help']) expect(within(bar).getByTestId(id)).toBeTruthy()
  })

  it('opens on the list, and a press on a view fills the seat with it and paints it', async () => {
    await show()
    expect(screen.getByTestId('deck-task-view-list').getAttribute('aria-pressed')).toBe('true')
    expect(screen.getByTestId('deck-list')).toBeTruthy()
    for (const view of ['kanban', 'gantt', 'list']) {
      pickView(view)
      expect(screen.getByTestId(`deck-task-view-${view}`).getAttribute('aria-pressed')).toBe('true')
      expect(screen.getByTestId(`deck-${view}`)).toBeTruthy()
    }
    expect(screen.getAllByTestId('deck-list')).toHaveLength(1)
  })

  it('stands in two lines on a narrow bar: the view and the check, then the tiers, the order and the "?"', async () => {
    wide.value = false
    await show()
    const bar = screen.getByTestId('deck-task-bar')
    expect(bar.className).toContain('deck-task-bar-two')
    const [first, second] = bar.querySelectorAll('.deck-task-bar-line')
    expect(within(first).getByTestId('deck-task-view-list')).toBeTruthy()
    expect(within(first).getByTestId(CLOSED)).toBeTruthy()
    expect(within(second).getByTestId(SCOPE)).toBeTruthy()
    expect(within(second).getByTestId(ORDER)).toBeTruthy()
    expect(within(second).getByTestId('deck-task-help')).toBeTruthy()
  })

  it('keeps the help of the list behind the "?", with the name tags among its rows', async () => {
    await show()
    expect(screen.queryByTestId('deck-help-panel')).toBeNull()
    fireEvent.click(screen.getByTestId('deck-task-help'))
    const panel = screen.getByTestId('deck-help-panel')
    expect(panel.getAttribute('data-screen')).toBe('list')
    expect(within(panel).getAllByTestId('deck-help-row').map((node) => node.getAttribute('data-section'))).toEqual(['levels', 'states', 'list_columns', 'list_marks', 'list_fold', 'list_write', 'task_bar'])
    expect(within(panel).getAllByTestId('deck-list-level').map((node) => node.textContent)).toEqual(['Goal', 'PJ', 'Task', 'Sub'])
    expect(panel.textContent).toContain('The five columns at the right')
    fireEvent.click(screen.getByTestId('deck-task-help'))
    expect(screen.queryByTestId('deck-help-panel')).toBeNull()
  })

  it('opens the help of the view that is open, one panel at a time, behind the one "?"', async () => {
    await show()
    fireEvent.click(screen.getByTestId('deck-task-help'))
    pickView('kanban')
    await screen.findByTestId('deck-kanban-board')
    expect(screen.getAllByTestId('deck-task-help')).toHaveLength(1)
    let panel = screen.getByTestId('deck-help-panel')
    expect(panel.getAttribute('data-screen')).toBe('kanban')
    expect(within(panel).getAllByTestId('deck-help-row').map((node) => node.getAttribute('data-section'))).toEqual(['kanban_board', 'levels', 'states', 'kanban_handle', 'kanban_refused', 'kanban_marks', 'task_bar'])
    pickView('gantt')
    panel = screen.getByTestId('deck-help-panel')
    expect(screen.getAllByTestId('deck-help-panel')).toHaveLength(1)
    expect(panel.getAttribute('data-screen')).toBe('gantt')
    expect(within(panel).getAllByTestId('deck-help-row').map((node) => node.getAttribute('data-section'))).toEqual(['levels', 'gantt_title', 'gantt_bar', 'gantt_red', 'gantt_links', 'gantt_width', 'task_bar'])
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
  it('are "all" at first, then "you", then every tier that holds a row or stands above one, with no number on them', async () => {
    await show()
    expect(screen.getByTestId(SCOPE).value).toBe('all')
    expect(optionLabels(SCOPE)).toEqual(['All', 'You', 'AP and below', 'AP / Client and below', 'AP / Deck and below'])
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
    pick(SCOPE, 'agent_a:tiers/AP/tiers/Client')
    expect(shown.list()).toContain('Deploy')
    expect(shown.list()).not.toContain('Tables and rules')
    pickView('kanban')
    expect(shown.kanban()).toContain('Doors for the tabs')
    expect(shown.kanban()).not.toContain('Tables and rules')
    pickView('gantt')
    expect(shown.gantt()).toContain('Phone signing')
    expect(shown.gantt()).not.toContain('Tables and rules')
  })

  it('"you" keeps only the rows given to the operator in the list, and in the kanban and the gantt the tasks that hold such a row', async () => {
    await show()
    pick(SCOPE, 'you')
    expect(shown.list()).toEqual(['Ship Deck', 'Deck core', 'Tables and rules', 'Standing: deck tab', 'Questions to the operator', 'Spend on the extra seat?'])
    pickView('kanban')
    expect(shown.kanban()).toEqual(['Tables and rules'])
    pickView('gantt')
    expect(shown.gantt()).toEqual(['Tables and rules'])
  })
})

describe('the check of done and cancelled rows', () => {
  it('reaches the list, the kanban and the gantt', async () => {
    await show()
    expect(shown.list()).not.toContain('Own calendar widget')
    fireEvent.click(screen.getByTestId(CLOSED))
    expect(shown.list()).toContain('Own calendar widget')
    pickView('kanban')
    expect(shown.kanban()).toContain('Own calendar widget')
    pickView('gantt')
    expect(shown.gantt()).toContain('Own calendar widget')
    fireEvent.click(screen.getByTestId(CLOSED))
    expect(shown.gantt()).not.toContain('Own calendar widget')
    pickView('kanban')
    expect(shown.kanban()).not.toContain('Own calendar widget')
  })
})

describe('the check of subtasks', () => {
  it('stands in the bar of the kanban only, off at first, and puts the subtasks on cards when it is checked', async () => {
    await show()
    expect(screen.queryByTestId('deck-task-subtasks')).toBeNull()
    pickView('gantt')
    expect(screen.queryByTestId('deck-task-subtasks')).toBeNull()
    pickView('kanban')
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

  it('has the hand\'s order and the priority order only, the hand\'s at first', async () => {
    await show()
    expect(screen.getByTestId(ORDER).value).toBe('hand')
    expect(optionLabels(ORDER)).toEqual(['Hand\'s order', 'Priority order'])
  })

  it('reaches the list, the kanban and the gantt', async () => {
    await show()
    expect(shown.list().slice(1)).toEqual(['first by hand', 'first by priority'])
    pick(ORDER, 'priority')
    expect(shown.list().slice(1)).toEqual(['first by priority', 'first by hand'])
    pickView('kanban')
    expect(shown.kanban()).toEqual(['first by priority', 'first by hand'])
    pickView('gantt')
    expect(shown.gantt()).toEqual(['first by priority', 'first by hand'])
    pick(ORDER, 'hand')
    expect(shown.gantt()).toEqual(['first by hand', 'first by priority'])
  })

  it('stops the drag of the list when it is not the hand\'s order', async () => {
    await show()
    expect(screen.getAllByTestId('deck-list-handle').every((handle) => !handle.disabled)).toBe(true)
    pick(ORDER, 'priority')
    expect(screen.getAllByTestId('deck-list-handle').every((handle) => handle.disabled)).toBe(true)
    pick(ORDER, 'hand')
    expect(screen.getAllByTestId('deck-list-handle').every((handle) => !handle.disabled)).toBe(true)
  })
})

describe('what is chosen', () => {
  it('is kept for the seat: closed and opened again, the seat shows the view, the tiers, the order and the check as they were left', async () => {
    await show('gantt')
    pick(SCOPE, 'agent_a:tiers/AP/tiers/Deck')
    pick(ORDER, 'priority')
    fireEvent.click(screen.getByTestId(CLOSED))
    cleanup()
    render(<TaskSeat />)
    await screen.findByTestId('deck-gantt-chart')
    expect(screen.getByTestId('deck-task-view-gantt').getAttribute('aria-pressed')).toBe('true')
    expect(screen.getByTestId(SCOPE).value).toBe('agent_a:tiers/AP/tiers/Deck')
    expect(screen.getByTestId(ORDER).value).toBe('priority')
    expect(screen.getByTestId(CLOSED).checked).toBe(true)
  })

  it('shows "all" again for a tier that no row stands in any more', async () => {
    await show()
    api.fetchItems.mockResolvedValue({ ...ITEMS_RESPONSE, books: [{ name: 'personal', items: PERSONAL_ITEMS.filter((item) => item.owner !== 'agent_a:tiers/AP/tiers/Client' && item.assignee !== 'agent_a:tiers/AP/tiers/Client'), links: [], health_advice: {} }] })
    pick(SCOPE, 'agent_a:tiers/AP/tiers/Client')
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
