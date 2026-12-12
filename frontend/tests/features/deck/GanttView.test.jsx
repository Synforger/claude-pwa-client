// @vitest-environment jsdom
//
// The gantt: each project with its tasks as bars over the days around today, a line for today, a flag line for a deadline, an arrow where
// a bar runs past the edge, a pale done bar, and the narrowing and the check of done rows the bar of the task seat chose (set straight in seatState.js).
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, screen, act, within } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchItems: vi.fn(), fetchOutlook: vi.fn() }))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))

import GanttView from '../../../src/features/deck/GanttView.jsx'
import { resetBoard } from '../../../src/features/deck/boardState.js'
import { resetDeck } from '../../../src/features/deck/deckState.js'
import { choose, resetSeats } from '../../../src/features/deck/seatState.js'
import { setSessions } from '../../../src/state/sessions.js'
import { ITEMS_RESPONSE, OUTLOOK_RESPONSE, TODAY, row } from './sampleBoard.js'

beforeEach(() => {
  api.fetchItems.mockResolvedValue(ITEMS_RESPONSE)
  api.fetchOutlook.mockResolvedValue(OUTLOOK_RESPONSE)
})

afterEach(() => {
  cleanup()
  act(() => { resetBoard(); resetDeck(); resetSeats(); setSessions([]) })
  vi.resetAllMocks()
})

const respondWith = (items) => api.fetchItems.mockResolvedValue({ ok: true, today: TODAY, books: [{ name: 'personal', items, links: [], health_advice: {} }] })
const rowOf = (title) => screen.getAllByTestId('deck-gantt-row').find((node) => within(node).getByTestId('deck-gantt-title').textContent === title)

async function show() {
  render(<GanttView />)
  await screen.findByTestId('deck-gantt-chart')
}

describe('the chart', () => {
  it('has a header for each project with its tasks under it, one row each in the order of the list', async () => {
    await show()
    expect(screen.getAllByTestId('deck-gantt-project').map((node) => node.textContent)).toEqual(['PJDeck core', 'PJDeploy'])
    expect(screen.getAllByTestId('deck-gantt-title').map((node) => node.textContent)).toEqual([
      'Write the plan', 'Tables and rules', 'Doors for the tabs', 'Maybe a map screen', 'Check the sample', 'Phone signing', 'Release notes', 'Mirror of an outside row',
    ])
  })

  it('shows the 43 days from a week before today to five weeks after it, with a date over each Monday and a line at today', async () => {
    await show()
    const days = screen.getAllByTestId('deck-gantt-day')
    expect(days).toHaveLength(43)
    expect(days[0].getAttribute('data-day')).toBe('2026-12-05')
    expect(days[42].getAttribute('data-day')).toBe('2027-01-16')
    expect(days[2].textContent).toBe('12/7')
    expect(days[3].textContent).toBe('')
    expect(screen.getByTestId('deck-gantt-chart').style.getPropertyValue('--gantt-today')).toBe('7')
    expect(days[7].getAttribute('data-today')).toBe('true')
    expect(days.filter((day) => day.getAttribute('data-today'))).toHaveLength(1)
  })

  it('leaves out a task put away or cancelled and says nothing is drawn when there is no bar', async () => {
    await show()
    const shown = screen.getAllByTestId('deck-gantt-title').map((node) => node.textContent)
    expect(shown).not.toContain('Own calendar widget')
    expect(shown).not.toContain('Widget on the lock screen')
    cleanup()
    respondWith([row(1, 'task', null, 1, 'later', { state: 'someday' })])
    render(<GanttView />)
    expect(await screen.findByTestId('deck-gantt-none-shown')).toBeTruthy()
  })
})

describe('a bar', () => {
  it('runs from the day the task was made to its due day when nothing says it started, and is placed by the days', async () => {
    await show()
    // made 12-10 (place 5), due 12-13 (place 8)
    const bar = within(rowOf('Tables and rules')).getByTestId('deck-gantt-bar')
    expect(bar.getAttribute('data-from')).toBe('5')
    expect(bar.getAttribute('data-to')).toBe('8')
    expect(bar.style.getPropertyValue('--span')).toBe('4')
  })

  it('names the whole title in the title attribute of its row, whatever the title column cuts', async () => {
    await show()
    expect(within(rowOf('Doors for the tabs')).getByTestId('deck-gantt-title').getAttribute('title')).toContain('Doors for the tabs')
  })

  it('is a dot for a task with no end day, and pale for a done task', async () => {
    await show()
    expect(within(rowOf('Check the sample')).getByTestId('deck-gantt-bar').className).toContain('deck-gantt-bar-point')
    expect(within(rowOf('Write the plan')).getByTestId('deck-gantt-bar').className).toContain('deck-gantt-bar-done')
  })

  it('has a flag line on the deadline\'s day', async () => {
    await show()
    const flag = within(rowOf('Doors for the tabs')).getByTestId('deck-gantt-deadline')
    expect(flag.getAttribute('data-at')).toBe('9')
    expect(within(rowOf('Tables and rules')).queryByTestId('deck-gantt-deadline')).toBeNull()
  })

  it('is cut at the edge with an arrow when it runs past the range, and is an arrow alone when it lies wholly outside', async () => {
    respondWith([
      row(1, 'project', null, 1, 'P'),
      row(2, 'task', 1, 1, 'runs on', { start_actual: '2026-12-10', due: '2027-03-01' }),
      row(3, 'task', 1, 2, 'came before', { start_actual: '2026-11-01', due: '2026-11-20' }),
      row(4, 'task', 1, 3, 'from before', { start_actual: '2026-11-01', due: '2026-12-08' }),
    ])
    await show()
    const cut = within(rowOf('runs on')).getByTestId('deck-gantt-bar')
    expect(cut.className).toContain('deck-gantt-bar-cut-after')
    expect(cut.getAttribute('data-to')).toBe('42')
    expect(within(rowOf('from before')).getByTestId('deck-gantt-bar').className).toContain('deck-gantt-bar-cut-before')
    const edge = within(rowOf('came before')).getByTestId('deck-gantt-edge')
    expect(edge.getAttribute('data-edge')).toBe('before')
    expect(within(rowOf('came before')).queryByTestId('deck-gantt-bar')).toBeNull()
  })
})

describe('the tiers', () => {
  it('narrow the rows to the chosen tier and the tiers below it until "all" is chosen', async () => {
    act(() => choose({ scope: 'agent_a:tiers/AP/tiers/Deck' }))
    await show()
    expect(screen.getAllByTestId('deck-gantt-project').map((node) => node.textContent)).toEqual(['PJDeck core'])
    act(() => choose({ scope: 'all' }))
    expect(screen.getAllByTestId('deck-gantt-project')).toHaveLength(2)
  })

  it('keep the tasks given to the operator and the tasks with a subtask given to the operator when "you" is chosen', async () => {
    act(() => choose({ scope: 'you' }))
    await show()
    expect(screen.getAllByTestId('deck-gantt-title').map((node) => node.textContent)).toEqual(['Tables and rules'])
  })

  it('draw a cancelled task pale, and keep a done task that lies outside the days, when done and cancelled rows are asked for', async () => {
    respondWith([
      row(1, 'project', null, 1, 'P'),
      row(2, 'task', 1, 1, 'put away', { state: 'cancelled', start_actual: '2026-12-10', due: '2026-12-20' }),
      row(3, 'task', 1, 2, 'done long ago', { state: 'done', start_actual: '2026-11-01', due: '2026-11-20' }),
    ])
    render(<GanttView />)
    await screen.findByTestId('deck-gantt-none-shown')
    act(() => choose({ showClosed: true }))
    expect(within(rowOf('put away')).getByTestId('deck-gantt-bar').className).toContain('deck-gantt-bar-cancelled')
    expect(within(rowOf('done long ago')).getByTestId('deck-gantt-edge').getAttribute('data-edge')).toBe('before')
  })
})
