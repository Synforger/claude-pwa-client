// @vitest-environment jsdom
//
// The week: the grid with the events of the calendars of every book and the days of the tasks together (whichever tab is open, or none), the tasks of the
// week beside it on a wide screen and under it on a narrow one (the same set the today view and the month show, for the days of the week), three days or
// the week as a list on a narrow one, one line when no book has a calendar or one cannot be read, and the events of the books that can be read still drawn.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act, waitFor, within } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchItems: vi.fn(), fetchOutlook: vi.fn(), fetchCalendar: vi.fn() }))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))
// FullCalendar's drawing is tried in a browser (the screens' pictures); here the grid only names the events it is given and says the day it shows.
const grid = vi.hoisted(() => ({ events: [] }))
vi.mock('../../../src/features/deck/WeekGrid.jsx', () => ({
  default: ({ events, narrow, onDay, onReload }) => (
    <div data-testid="deck-week-grid" data-narrow={String(narrow)} ref={() => { grid.events = events }}>
      <span data-testid="deck-week-events">{events.map((event) => event.title).join(' / ')}</span>
      <button type="button" data-testid="deck-week-next" onClick={() => onDay('2026-12-14')}>next</button>
      <button type="button" data-testid="deck-week-three" onClick={() => onDay('2026-12-13', 3)}>three days</button>
      {onReload && <button type="button" data-testid="deck-week-reload" onClick={onReload}>reload</button>}
    </div>
  ),
}))

import WeekView from '../../../src/features/deck/WeekView.jsx'
import { resetBoard } from '../../../src/features/deck/boardState.js'
import { DeckApiError } from '../../../src/features/deck/deckApi.js'
import { resetDeck } from '../../../src/features/deck/deckState.js'
import { resetFolds, toggleFold } from '../../../src/features/deck/foldState.js'
import { YOU, choose, resetSeats } from '../../../src/features/deck/seatState.js'
import { CALENDAR_RESPONSE, ITEMS_RESPONSE, OUTLOOK_RESPONSE, TIER_CLIENT, TIER_DECK } from './sampleBoard.js'

const widthOfTheView = (px) => vi.spyOn(Element.prototype, 'clientWidth', 'get').mockReturnValue(px)
const EVENTS = 'Review / (no title)'
const TASK_DAYS = 'Ship Deck / ⚑ Ship Deck / Deck core / Tables and rules / Doors for the tabs / Release notes'
const BOTH = `${EVENTS} / ${TASK_DAYS}`
const titles = () => screen.queryAllByTestId('deck-cal-title').map((node) => node.textContent)
const openSubs = () => screen.queryAllByTestId('deck-list-fold').forEach((button) => fireEvent.click(button))

beforeEach(() => {
  api.fetchItems.mockResolvedValue(ITEMS_RESPONSE)
  api.fetchOutlook.mockResolvedValue(OUTLOOK_RESPONSE)
  api.fetchCalendar.mockResolvedValue(CALENDAR_RESPONSE)
})

afterEach(() => {
  cleanup()
  act(() => { resetBoard(); resetDeck(); resetFolds(); resetSeats() })
  vi.restoreAllMocks()
  vi.resetAllMocks()
})

const gridEvents = () => grid.events
const gridText = async (text) => waitFor(() => expect(screen.getByTestId('deck-week-events').textContent).toBe(text))

describe('the grid', () => {
  it('draws the events of the calendars and the days of the tasks together, with no switch between them, and reads five weeks from the Monday of the week before', async () => {
    widthOfTheView(1280)
    render(<WeekView />)
    await gridText(BOTH)
    expect(screen.queryByTestId('deck-week-mode')).toBeNull()
    expect(api.fetchCalendar).toHaveBeenCalledTimes(1)
    const [range] = api.fetchCalendar.mock.calls[0]
    expect([range.start.getHours(), range.start.getDay()]).toEqual([0, 1])
    expect(Math.round((range.end - range.start) / 86_400_000)).toBe(35)
  })

  it('shows seven days with the tasks beside the grid on a wide screen', async () => {
    widthOfTheView(1280)
    const { container } = render(<WeekView />)
    await gridText(BOTH)
    expect(screen.getByTestId('deck-week-grid').getAttribute('data-narrow')).toBe('false')
    expect(container.querySelector('.deck-week-body-side')).toBeTruthy()
    expect(container.querySelector('.deck-week-body').lastElementChild).toBe(screen.getByTestId('deck-week-today'))
    expect(screen.getAllByTestId('deck-cal-row')).toHaveLength(3)
  })

  it('shows seven days with the tasks under the grid on a middle screen, and three days or the list on a narrow one (an iPhone)', async () => {
    widthOfTheView(700)
    const { container } = render(<WeekView />)
    await gridText(BOTH)
    expect(screen.getByTestId('deck-week-grid').getAttribute('data-narrow')).toBe('false')
    expect(container.querySelector('.deck-week-body-side')).toBeNull()
    // with no room beside the grid the tasks of the days stand over it, so that the work is read before the hours
    const body = container.querySelector('.deck-week-body')
    expect(body.firstElementChild).toBe(screen.getByTestId('deck-week-today'))
    expect(body.lastElementChild.className).toBe('deck-week-calendar')
    cleanup()
    widthOfTheView(358)
    render(<WeekView />)
    await gridText(BOTH)
    expect(screen.getByTestId('deck-week-grid').getAttribute('data-narrow')).toBe('true')
    expect(screen.getAllByTestId('deck-cal-row')).toHaveLength(3)
  })
})

describe('the tasks of the week', () => {
  it('are the rows due or with a deadline in the week and the rows being done, as goal → project → task → subtasks, with the count and what it counts', async () => {
    widthOfTheView(1280)
    render(<WeekView />)
    await gridText(BOTH)
    expect(titles()).toEqual(['Ship Deck', 'Deck core', 'Tables and rules'])
    expect(screen.getAllByTestId('deck-cal-row').map((node) => node.getAttribute('data-level'))).toEqual(['goal', 'project', 'task'])
    expect(screen.getByTestId('deck-cal-tasks-title').textContent).toBe('Tasks (2)')
    expect(screen.getByTestId('deck-cal-tasks-note').textContent).toBe('Rows due or with a deadline this week, and rows being done')
  })

  it('fold the subtasks of a task into one line with their count, leave out the questions to the operator, and open them one level inside the task when it is pressed', async () => {
    widthOfTheView(1280)
    render(<WeekView />)
    await gridText(BOTH)
    expect(screen.getByTestId('deck-list-count').textContent).toBe('1 sub')
    expect(screen.queryByTestId('deck-list-your-turn')).toBeNull()
    expect(screen.queryByText('Write the migration')).toBeNull()
    fireEvent.click(screen.getByTestId('deck-list-fold'))
    const rowOf = (title) => screen.getAllByTestId('deck-cal-title').find((node) => node.textContent === title).closest('[data-testid="deck-cal-row"]')
    expect(rowOf('Write the migration').parentElement.className).toBe('deck-subs')
    expect(rowOf('Tables and rules').parentElement.className).toBe('deck-project-body')
    expect(rowOf('Deck core').parentElement.className).toBe('deck-goal-body')
    fireEvent.click(screen.getByTestId('deck-list-fold'))
    expect(screen.queryByText('Write the migration')).toBeNull()
  })

  it('share the folds with the list and the gantt: a task pressed open there stands open here', async () => {
    widthOfTheView(1280)
    render(<WeekView />)
    await gridText(BOTH)
    const task = ITEMS_RESPONSE.books[0].items.find((item) => item.title === 'Tables and rules')
    act(() => toggleFold(task))
    expect(titles()).toEqual(['Ship Deck', 'Deck core', 'Tables and rules', 'Write the migration'])
    expect(screen.getByTestId('deck-list-fold').getAttribute('aria-expanded')).toBe('true')
  })

  it('follow the days the grid shows: the week it moves to has its own rows, and the rows being done', async () => {
    widthOfTheView(1280)
    render(<WeekView />)
    await gridText(BOTH)
    fireEvent.click(screen.getByTestId('deck-week-next'))
    await waitFor(() => expect(screen.getByTestId('deck-cal-tasks-title').textContent).toBe('Tasks (4)'))
    openSubs()
    expect(titles()).toEqual(['Ship Deck', 'Deck core', 'Tables and rules', 'Write the migration', 'Doors for the tabs', 'Deploy', 'Release notes'])
    expect(screen.getByTestId('deck-cal-tasks-title').textContent).toBe('Tasks (4)')
  })

  it('are those of the few days the grid shows when it shows three (a narrow screen), and say so', async () => {
    widthOfTheView(358)
    render(<WeekView />)
    await gridText(BOTH)
    fireEvent.click(screen.getByTestId('deck-week-three'))
    await waitFor(() => expect(screen.getByTestId('deck-cal-tasks-note').textContent).toBe('Rows due or with a deadline in these days, and rows being done'))
    // 12-13 to 12-15: Tables and rules (12-13), Doors for the tabs (12-14), the migration (being done); the two questions of the operator (12-13, 12-15) are not in it
    openSubs()
    expect(titles()).toEqual(['Ship Deck', 'Deck core', 'Tables and rules', 'Write the migration', 'Doors for the tabs'])
    expect(screen.getByTestId('deck-cal-tasks-questions').textContent).toBe('2 of your questions are not in this list (answer them in Your turn)')
  })

  it('say that nothing is due when nothing is, and a book with no row shows no section', async () => {
    widthOfTheView(1280)
    api.fetchItems.mockResolvedValue({ ...ITEMS_RESPONSE, books: [{ ...ITEMS_RESPONSE.books[0], items: [] }] })
    render(<WeekView />)
    expect((await screen.findByTestId('deck-cal-tasks-empty')).textContent).toBe('No tasks in this range')
    expect(screen.getByTestId('deck-cal-tasks-title').textContent).toBe('Tasks (0)')
  })
})

describe('the tiers the bar picks', () => {
  it('cut the days of the tasks and the tasks beside the grid, and never the calendar\'s events', async () => {
    widthOfTheView(1280)
    render(<WeekView />)
    await gridText(BOTH)
    act(() => choose({ calendarScope: TIER_CLIENT }))
    await gridText(`${EVENTS} / Doors for the tabs / Release notes`)
    // nothing of that tier is due this week or being done: its days are in the grid, and the week beside it has none
    expect(titles()).toEqual([])
    expect(screen.getByTestId('deck-cal-tasks-empty')).toBeTruthy()
  })

  it('keep the tasks given to the operator when "You" is picked, and none of the questions: they are in Your turn', async () => {
    widthOfTheView(1280)
    render(<WeekView />)
    await gridText(BOTH)
    act(() => choose({ calendarScope: YOU }))
    await gridText(EVENTS)
    expect(titles()).toEqual([])
    expect(screen.getByTestId('deck-cal-tasks-questions').textContent).toBe('1 of your questions are not in this list (answer them in Your turn)')
  })

  it('keep the rows of a tier and the tiers below it', async () => {
    widthOfTheView(1280)
    act(() => choose({ calendarScope: TIER_DECK }))
    render(<WeekView />)
    await gridText(`${EVENTS} / Deck core / Tables and rules`)
    openSubs()
    expect(titles()).toEqual(['Ship Deck', 'Deck core', 'Tables and rules', 'Write the migration'])
  })
})

describe('the deadlines beside the grid', () => {
  it('are plain facts: the week only shows, and pressing a deadline there writes nothing', async () => {
    widthOfTheView(1280)
    render(<WeekView />)
    await gridText(BOTH)
    const deadlines = within(screen.getByTestId('deck-week-today')).getAllByTestId('deck-list-deadline')
    expect(deadlines.length).toBeGreaterThan(0)
    expect(deadlines.map((node) => node.tagName)).toEqual(deadlines.map(() => 'SPAN'))
  })
})

describe('the books', () => {
  const TWO_BOOKS = {
    events: [
      { id: 'p1', book: 'personal', color: '#9fe1e7', title: 'Dentist', start: '2026-12-14T10:00:00+09:00', end: '2026-12-14T11:00:00+09:00', all_day: false },
      { id: 'p1', book: 'company', color: null, title: 'Board', start: '2026-12-15T10:00:00+09:00', end: '2026-12-15T11:00:00+09:00', all_day: false },
    ],
    unread_calendars: 0,
    books: [{ book: 'personal', unread_calendars: 0, error: null }, { book: 'company', unread_calendars: 0, error: null }],
  }

  it('reads every book with no tab open and draws the events of all of them, each in its own id even when two books keep the same one', async () => {
    widthOfTheView(1280)
    api.fetchCalendar.mockResolvedValue(TWO_BOOKS)
    render(<WeekView />)
    await gridText(`Dentist / Board / ${TASK_DAYS}`)
    expect(screen.queryByTestId('deck-week-note')).toBeNull()
    expect(api.fetchCalendar).toHaveBeenCalledTimes(1)
    expect(api.fetchCalendar.mock.calls[0]).toHaveLength(2)
    expect(gridEvents().filter((event) => event.title === 'Dentist' || event.title === 'Board').map((event) => event.id)).toEqual(['personal:p1', 'company:p1'])
  })

  it('tags each event with the name of its book when there are several books, and leaves a single book untagged', async () => {
    widthOfTheView(1280)
    api.fetchCalendar.mockResolvedValue(TWO_BOOKS)
    render(<WeekView />)
    await gridText(`Dentist / Board / ${TASK_DAYS}`)
    expect(gridEvents().filter((event) => event.extendedProps?.tag).map((event) => [event.title, event.extendedProps?.tag])).toEqual([['Dentist', 'Personal'], ['Board', 'Work']])
    cleanup()
    api.fetchCalendar.mockResolvedValue(CALENDAR_RESPONSE)
    render(<WeekView />)
    await gridText(BOTH)
    expect(gridEvents().some((event) => event.extendedProps?.tag)).toBe(false)
  })

  it('draws the events of the books it can read and names, in red, the book it cannot reach; a book with no calendar is left quiet', async () => {
    widthOfTheView(1280)
    api.fetchCalendar.mockResolvedValue({
      ...TWO_BOOKS,
      events: [TWO_BOOKS.events[0]],
      books: [{ book: 'personal', unread_calendars: 0, error: null }, { book: 'company', unread_calendars: 0, error: 'calendar_unreachable' },
        { book: 'spare', unread_calendars: 0, error: 'calendar_not_configured' }],
    })
    render(<WeekView />)
    const note = await screen.findByTestId('deck-week-note')
    expect(note.textContent).toBe('Cannot read the calendar (Work)')
    expect(note.className).toContain('deck-note-error')
    await gridText(`Dentist / ${TASK_DAYS}`)
  })
})

describe('what the calendar says', () => {
  it('says in one line that no book has a calendar, and the days of the tasks stay in the grid', async () => {
    widthOfTheView(1280)
    api.fetchCalendar.mockResolvedValue({ events: [], unread_calendars: 0, books: [{ book: 'personal', unread_calendars: 0, error: 'calendar_not_configured' }] })
    render(<WeekView />)
    const note = await screen.findByTestId('deck-week-note')
    expect(note.textContent).toBe('No calendar is connected to any book yet')
    expect(note.className).not.toContain('deck-note-error')
    await gridText(TASK_DAYS)
    expect(within(screen.getByTestId('deck-week-today')).getAllByTestId('deck-cal-row')).toHaveLength(3)
  })

  it('counts the calendars it could not read over the others\' events', async () => {
    widthOfTheView(1280)
    api.fetchCalendar.mockResolvedValue({ ...CALENDAR_RESPONSE, unread_calendars: 2 })
    render(<WeekView />)
    expect((await screen.findByTestId('deck-week-unread')).textContent).toBe('2 calendar(s) could not be read')
  })

  it('says in one line, not in red, a failure of the read itself with its code', async () => {
    widthOfTheView(1280)
    const failures = [
      [new DeckApiError('calendar_bad_range', '', 400), 'calendar_bad_range'],
      [new DeckApiError('http_503', '', 503), 'http_503'],
      [new DeckApiError('network', '', 0), 'network'],
      [new Error('no code'), 'network'],
    ]
    for (const [error, code] of failures) {
      api.fetchCalendar.mockRejectedValue(error)
      render(<WeekView />)
      const note = await screen.findByTestId('deck-week-note')
      expect(note.textContent).toBe(`The calendar could not be read (${code})`)
      expect(note.className).not.toContain('deck-note-error')
      expect(note.getAttribute('data-code')).toBe(code)
      await gridText(TASK_DAYS)
      cleanup()
    }
  })

  it('reads again with ⟳', async () => {
    widthOfTheView(1280)
    render(<WeekView />)
    await gridText(BOTH)
    fireEvent.click(screen.getByTestId('deck-week-reload'))
    await waitFor(() => expect(api.fetchCalendar).toHaveBeenCalledTimes(2))
  })
})
