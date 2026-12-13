// @vitest-environment jsdom
//
// Today: one day's grid with the events of the calendars and the days of the tasks of that day, and the tasks of the day beside it (the same set the week and
// the month show, for one day): the rows due or with a deadline that day and the rows being done, as goal → project → task → subtask.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act, waitFor } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchItems: vi.fn(), fetchOutlook: vi.fn(), fetchCalendar: vi.fn() }))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))
// FullCalendar's drawing is tried in a browser (the screens' pictures); here the grid only names what it is given and says the day it shows.
vi.mock('../../../src/features/deck/WeekGrid.jsx', () => ({
  default: ({ events, oneDay, narrow, onDay }) => (
    <div data-testid="deck-today-grid" data-one-day={String(oneDay)} data-narrow={String(narrow)}>
      <span data-testid="deck-today-events">{events.map((event) => event.title).join(' / ')}</span>
      <button type="button" data-testid="deck-today-next" onClick={() => onDay('2026-12-13')}>next</button>
    </div>
  ),
}))

import TodayView from '../../../src/features/deck/TodayView.jsx'
import { resetBoard } from '../../../src/features/deck/boardState.js'
import { resetDeck } from '../../../src/features/deck/deckState.js'
import { resetFolds } from '../../../src/features/deck/foldState.js'
import { resetSeats } from '../../../src/features/deck/seatState.js'
import { setActiveId, setSessions } from '../../../src/state/sessions.js'
import { CALENDAR_RESPONSE, ITEMS_RESPONSE, OUTLOOK_RESPONSE, PERSONAL_ITEMS, row } from './sampleBoard.js'

const widthOfTheView = (px) => vi.spyOn(Element.prototype, 'clientWidth', 'get').mockReturnValue(px)
const titles = () => screen.queryAllByTestId('deck-cal-title').map((node) => node.textContent)
const openSubs = () => screen.queryAllByTestId('deck-list-fold').forEach((button) => fireEvent.click(button))

beforeEach(() => {
  setSessions([{ id: 'ses_a', title: 'work', created_at: 1 }])
  setActiveId('ses_a')
  api.fetchItems.mockResolvedValue(ITEMS_RESPONSE)
  api.fetchOutlook.mockResolvedValue(OUTLOOK_RESPONSE)
  api.fetchCalendar.mockResolvedValue(CALENDAR_RESPONSE)
})

afterEach(() => {
  cleanup()
  act(() => { resetBoard(); resetDeck(); resetFolds(); resetSeats(); setSessions([]) })
  vi.restoreAllMocks()
  vi.resetAllMocks()
})

describe('today', () => {
  it('draws the one day of the grid, and the tasks of the day beside it on a wide screen and under it on a narrow one', async () => {
    widthOfTheView(1280)
    const { container } = render(<TodayView />)
    expect((await screen.findByTestId('deck-today-grid')).getAttribute('data-one-day')).toBe('true')
    expect(container.querySelector('.deck-week-body-side')).toBeTruthy()
    cleanup()
    widthOfTheView(390)
    const narrow = render(<TodayView />)
    await screen.findByTestId('deck-today-grid')
    expect(narrow.container.querySelector('.deck-week-body-side')).toBeNull()
  })

  it('puts the events of the calendars and the days of the tasks into the one grid', async () => {
    widthOfTheView(1280)
    render(<TodayView />)
    await waitFor(() => expect(screen.getByTestId('deck-today-events').textContent).toContain('Review / (no title) / Ship Deck'))
  })

  it('lists the rows due or with a deadline today and the rows being done: with none due today, only what is being done and the rows above it, the subtasks folded', async () => {
    widthOfTheView(1280)
    render(<TodayView />)
    await waitFor(() => expect(titles()).toEqual(['Ship Deck', 'Deck core', 'Tables and rules']))
    expect(screen.getByTestId('deck-cal-tasks-title').textContent).toBe('Tasks (1)')
    expect(screen.getByTestId('deck-cal-tasks-note').textContent).toBe('Rows due or with a deadline today, late rows, and rows being done')
    // the line counts the subtasks of the set that stand under the task: the question is due tomorrow, so it is not among them
    expect(screen.getByTestId('deck-list-count').textContent).toBe('1 sub')
    openSubs()
    expect(titles()).toEqual(['Ship Deck', 'Deck core', 'Tables and rules', 'Write the migration'])
  })

  it('lists the rows that are late too: not done, with a due day or a deadline before today, whatever the other day, and not a done or cancelled one', async () => {
    widthOfTheView(1280)
    const late = [
      row(31, 'task', 2, 7, 'Late by its due day', { due: '2026-12-10', rank: 7 }),
      row(32, 'task', 2, 8, 'Late by its deadline', { due: '2026-12-20', deadline: '2026-12-11', deadline_with: 'the operator', rank: 8 }),
      row(33, 'task', 2, 9, 'Done long ago', { state: 'done', due: '2026-12-01' }),
      row(34, 'task', 2, 10, 'Cancelled long ago', { state: 'cancelled', due: '2026-12-01' }),
      row(35, 'task', 2, 11, 'Due tomorrow', { due: '2026-12-13', rank: 9 }),
    ]
    api.fetchItems.mockResolvedValue({ ...ITEMS_RESPONSE, books: [{ ...ITEMS_RESPONSE.books[0], items: [...PERSONAL_ITEMS, ...late] }] })
    render(<TodayView />)
    await waitFor(() => expect(titles()).toEqual(['Ship Deck', 'Deck core', 'Tables and rules', 'Late by its due day', 'Late by its deadline']))
    expect(screen.getByTestId('deck-cal-tasks-title').textContent).toBe('Tasks (3)')
  })

  it('leaves the late rows to the day that is today: another day the grid moves to has its own rows, and says so', async () => {
    widthOfTheView(1280)
    api.fetchItems.mockResolvedValue({ ...ITEMS_RESPONSE, books: [{ ...ITEMS_RESPONSE.books[0], items: [...PERSONAL_ITEMS, row(31, 'task', 2, 7, 'Late by its due day', { due: '2026-12-10', rank: 7 })] }] })
    render(<TodayView />)
    await waitFor(() => expect(titles()).toContain('Late by its due day'))
    fireEvent.click(screen.getByTestId('deck-today-next'))
    await waitFor(() => expect(screen.getByTestId('deck-cal-tasks-note').textContent).toBe('Rows due or with a deadline that day, and rows being done'))
    expect(titles()).not.toContain('Late by its due day')
  })

  it('follows the day the grid moves to', async () => {
    widthOfTheView(1280)
    render(<TodayView />)
    await waitFor(() => expect(titles()).toHaveLength(3))
    fireEvent.click(screen.getByTestId('deck-today-next'))
    await waitFor(() => expect(screen.getByTestId('deck-cal-tasks-title').textContent).toBe('Tasks (3)'))
    openSubs()
    expect(titles()).toEqual(['Ship Deck', 'Deck core', 'Tables and rules', 'Write the migration', 'Where do the books live?'])
  })

  it('shows a task as a row with its level, state, days and tier, and a subtask without a name tag inside the region of its task once it is pressed open', async () => {
    widthOfTheView(1280)
    render(<TodayView />)
    await waitFor(() => expect(titles()).toHaveLength(3))
    openSubs()
    const task = screen.getAllByTestId('deck-cal-row').find((node) => node.getAttribute('data-level') === 'task')
    expect(task.textContent).toContain('Tables and rules')
    expect(task.querySelector('.deck-subs [data-level="subtask"]')).toBeTruthy()
    expect(task.querySelectorAll('.deck-subs .deck-level')).toHaveLength(1)
  })
})
