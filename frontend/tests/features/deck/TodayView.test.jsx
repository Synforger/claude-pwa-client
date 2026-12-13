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
import { resetSeats } from '../../../src/features/deck/seatState.js'
import { setActiveId, setSessions } from '../../../src/state/sessions.js'
import { CALENDAR_RESPONSE, ITEMS_RESPONSE, OUTLOOK_RESPONSE } from './sampleBoard.js'

const widthOfTheView = (px) => vi.spyOn(Element.prototype, 'clientWidth', 'get').mockReturnValue(px)
const titles = () => screen.queryAllByTestId('deck-cal-title').map((node) => node.textContent)

beforeEach(() => {
  setSessions([{ id: 'ses_a', title: 'work', created_at: 1 }])
  setActiveId('ses_a')
  api.fetchItems.mockResolvedValue(ITEMS_RESPONSE)
  api.fetchOutlook.mockResolvedValue(OUTLOOK_RESPONSE)
  api.fetchCalendar.mockResolvedValue(CALENDAR_RESPONSE)
})

afterEach(() => {
  cleanup()
  act(() => { resetBoard(); resetDeck(); resetSeats(); setSessions([]) })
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

  it('lists the rows due or with a deadline today and the rows being done: with none due today, only what is being done and the rows above it', async () => {
    widthOfTheView(1280)
    render(<TodayView />)
    await waitFor(() => expect(titles()).toEqual(['Ship Deck', 'Deck core', 'Tables and rules', 'Write the migration']))
    expect(screen.getByTestId('deck-cal-tasks-title').textContent).toBe('Tasks (1)')
    expect(screen.getByTestId('deck-cal-tasks-note').textContent).toBe('Rows due or with a deadline today, and rows being done')
  })

  it('follows the day the grid moves to', async () => {
    widthOfTheView(1280)
    render(<TodayView />)
    await waitFor(() => expect(titles()).toHaveLength(4))
    fireEvent.click(screen.getByTestId('deck-today-next'))
    await waitFor(() => expect(titles()).toEqual(['Ship Deck', 'Deck core', 'Tables and rules', 'Write the migration', 'Where do the books live?']))
    expect(screen.getByTestId('deck-cal-tasks-title').textContent).toBe('Tasks (3)')
  })

  it('shows a task as a row with its level, state, days and tier, and a subtask without a name tag inside the region of its task', async () => {
    widthOfTheView(1280)
    render(<TodayView />)
    await waitFor(() => expect(titles()).toHaveLength(4))
    const task = screen.getAllByTestId('deck-cal-row').find((node) => node.getAttribute('data-level') === 'task')
    expect(task.textContent).toContain('Tables and rules')
    expect(task.querySelector('.deck-subs [data-level="subtask"]')).toBeTruthy()
    expect(task.querySelector('.deck-subs .deck-level')).toBeNull()
  })
})
