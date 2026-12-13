// @vitest-environment jsdom
//
// The month: the grid with the days of the tasks and the events of the open tab's calendars together, the calendars read for the days the grid shows,
// the tasks of the month beside the grid (the same set as the week and today, for the month), the tiers the bar picks cutting the tasks only, the
// month as a list on a narrow screen, and one line when a calendar cannot be read.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act, waitFor } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchItems: vi.fn(), fetchOutlook: vi.fn(), fetchCalendar: vi.fn() }))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))
// FullCalendar's drawing is tried in a browser (the screens' pictures); here the grid only names the events it is given and says which days it shows.
vi.mock('../../../src/features/deck/MonthGrid.jsx', () => ({
  default: ({ events, narrow, onRange, onDay, onReload }) => (
    <div data-testid="deck-month-grid" data-narrow={String(narrow)}>
      <span data-testid="deck-month-events">{events.map((event) => event.title).join(' / ')}</span>
      <button type="button" data-testid="deck-month-next" onClick={() => { onRange({ start: new Date(2027, 0, 4), end: new Date(2027, 1, 1) }); onDay('2027-01-01') }}>next</button>
      {onReload && <button type="button" data-testid="deck-month-reload" onClick={onReload}>reload</button>}
    </div>
  ),
}))

import MonthView from '../../../src/features/deck/MonthView.jsx'
import { resetBoard } from '../../../src/features/deck/boardState.js'
import { DeckApiError } from '../../../src/features/deck/deckApi.js'
import { resetDeck } from '../../../src/features/deck/deckState.js'
import { resetFolds } from '../../../src/features/deck/foldState.js'
import { choose, resetSeats } from '../../../src/features/deck/seatState.js'
import { setActiveId, setSessions } from '../../../src/state/sessions.js'
import { CALENDAR_RESPONSE, ITEMS_RESPONSE, OUTLOOK_RESPONSE, TIER_CLIENT } from './sampleBoard.js'

const widthOfTheView = (px) => vi.spyOn(Element.prototype, 'clientWidth', 'get').mockReturnValue(px)
const TASK_DAYS = 'Ship Deck / ⚑ Ship Deck / Deck core / Tables and rules / Doors for the tabs / Release notes'
const BOTH = `Review / (no title) / ${TASK_DAYS}`
const titles = () => screen.queryAllByTestId('deck-cal-title').map((node) => node.textContent)
const openSubs = () => screen.queryAllByTestId('deck-list-fold').forEach((button) => fireEvent.click(button))

beforeEach(() => {
  setSessions([{ id: 'ses_a', title: 'work', created_at: 1 }, { id: 'ses_b', title: 'home', created_at: 2 }])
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

const gridText = async (text) => waitFor(() => expect(screen.getByTestId('deck-month-events').textContent).toBe(text))

describe('the grid', () => {
  it('draws the days of the tasks and the events of the calendars together, and reads the days the grid shows', async () => {
    widthOfTheView(1280)
    render(<MonthView />)
    await gridText(BOTH)
    expect(screen.queryByTestId('deck-month-mode')).toBeNull()
    expect(api.fetchCalendar).toHaveBeenCalledTimes(1)
    const [sessionId, range] = api.fetchCalendar.mock.calls[0]
    expect(sessionId).toBe('ses_a')
    expect([range.start.getDay(), range.end.getDay(), range.start.getHours(), range.end.getHours()]).toEqual([1, 1, 0, 0])
    expect(Math.round((range.end - range.start) / 86_400_000)).toBeLessThanOrEqual(42)
  })

  it('reads the calendars again for the days of the month it moves to', async () => {
    widthOfTheView(1280)
    render(<MonthView />)
    await gridText(BOTH)
    fireEvent.click(screen.getByTestId('deck-month-next'))
    await waitFor(() => expect(api.fetchCalendar).toHaveBeenCalledTimes(2))
    const range = api.fetchCalendar.mock.calls[1][1]
    expect([range.start.getFullYear(), range.start.getMonth(), range.start.getDate()]).toEqual([2027, 0, 4])
    // the same days again are not read again
    fireEvent.click(screen.getByTestId('deck-month-next'))
    await act(async () => {})
    expect(api.fetchCalendar).toHaveBeenCalledTimes(2)
  })

  it('gives the month as a list on a narrow screen (an iPhone) and as cells on a wide one', async () => {
    widthOfTheView(1280)
    render(<MonthView />)
    await gridText(BOTH)
    expect(screen.getByTestId('deck-month-grid').getAttribute('data-narrow')).toBe('false')
    cleanup()
    widthOfTheView(358)
    render(<MonthView />)
    await gridText(BOTH)
    expect(screen.getByTestId('deck-month-grid').getAttribute('data-narrow')).toBe('true')
  })
})

describe('the tasks of the month', () => {
  it('stand beside the grid on a wide screen and under it on a narrow one, as the rows due or with a deadline in the month and the rows being done', async () => {
    widthOfTheView(1280)
    const { container } = render(<MonthView />)
    await gridText(BOTH)
    expect(container.querySelector('.deck-week-body-side')).toBeTruthy()
    openSubs()
    expect(titles()).toEqual(['Ship Deck', 'Deck core', 'Tables and rules', 'Write the migration', 'Doors for the tabs', 'Deploy', 'Release notes'])
    expect(screen.getByTestId('deck-cal-tasks-title').textContent).toBe('Tasks (6)')
    expect(screen.getByTestId('deck-cal-tasks-note').textContent).toBe('Rows due or with a deadline this month, and rows being done')
    cleanup()
    widthOfTheView(700)
    const narrow = render(<MonthView />)
    await gridText(BOTH)
    expect(narrow.container.querySelector('.deck-week-body-side')).toBeNull()
    // the subtasks opened above stay open: the folds are kept above the screens. Over the grid only the first five rows are written, the rest is behind a button.
    expect(screen.getAllByTestId('deck-cal-row')).toHaveLength(5)
    expect(screen.getByTestId('deck-cal-tasks-more').textContent).toBe('Show the other 1')
    fireEvent.click(screen.getByTestId('deck-cal-tasks-more'))
    expect(screen.getAllByTestId('deck-cal-row')).toHaveLength(7)
    expect(screen.getByTestId('deck-cal-tasks-more').textContent).toBe('Fold')
    fireEvent.click(screen.getByTestId('deck-cal-tasks-more'))
    expect(screen.getAllByTestId('deck-cal-row')).toHaveLength(5)
  })

  it('follow the month the grid moves to', async () => {
    widthOfTheView(1280)
    render(<MonthView />)
    await gridText(BOTH)
    fireEvent.click(screen.getByTestId('deck-month-next'))
    await waitFor(() => expect(screen.getByTestId('deck-cal-tasks-title').textContent).toBe('Tasks (1)'))
    openSubs()
    expect(titles()).toEqual(['Ship Deck', 'Deck core', 'Tables and rules', 'Write the migration'])
  })
})

describe('the tiers the bar picks', () => {
  it('cut the days of the tasks and the tasks beside the grid, and never the calendar\'s events', async () => {
    widthOfTheView(1280)
    act(() => choose({ calendarScope: TIER_CLIENT }))
    render(<MonthView />)
    await gridText('Review / (no title) / Doors for the tabs / Release notes')
    expect(titles()).toEqual(['Ship Deck', 'Deck core', 'Doors for the tabs', 'Deploy', 'Release notes'])
  })
})

describe('what the calendar says', () => {
  it('says in one line, in red only when the calendar cannot be reached, and counts the calendars it could not read', async () => {
    widthOfTheView(1280)
    api.fetchCalendar.mockRejectedValue(new DeckApiError('calendar_unreachable', '', 502))
    render(<MonthView />)
    const note = await screen.findByTestId('deck-month-note')
    expect(note.textContent).toBe('Cannot read the calendar')
    expect(note.className).toContain('deck-note-error')
    cleanup()
    api.fetchCalendar.mockResolvedValue({ ...CALENDAR_RESPONSE, unread_calendars: 2 })
    render(<MonthView />)
    expect((await screen.findByTestId('deck-month-unread')).textContent).toBe('2 calendar(s) could not be read')
  })

  it('says any other failure in grey with its code, with the days of the tasks still drawn', async () => {
    widthOfTheView(1280)
    for (const [error, code] of [[new DeckApiError('http_503', '', 503), 'http_503'], [new Error('no code'), 'network']]) {
      api.fetchCalendar.mockRejectedValue(error)
      render(<MonthView />)
      const note = await screen.findByTestId('deck-month-note')
      expect(note.textContent).toBe(`The calendar could not be read (${code})`)
      expect(note.className).not.toContain('deck-note-error')
      expect(note.getAttribute('data-code')).toBe(code)
      await gridText(TASK_DAYS)
      cleanup()
    }
  })

  it('says a tab is needed when no tab is open, and asks for nothing', async () => {
    widthOfTheView(1280)
    act(() => setActiveId(null))
    render(<MonthView />)
    expect((await screen.findByTestId('deck-month-note')).textContent).toBe('Open a tab to see the calendar of its tier')
    await gridText(TASK_DAYS)
    expect(api.fetchCalendar).not.toHaveBeenCalled()
  })
})
