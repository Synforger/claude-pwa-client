// @vitest-environment jsdom
//
// The month: the grid with the days of the tasks at first or the events of the open tab's calendars (the operator's switch), the calendars read for
// the days the grid shows, the tiers cutting the days of the tasks only, the month as a list on a narrow screen, one line when a calendar cannot be
// read, and what each seat chose kept for the seat.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act, waitFor } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchItems: vi.fn(), fetchOutlook: vi.fn(), fetchCalendar: vi.fn() }))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))
// FullCalendar's drawing is tried in a browser (the screens' pictures); here the grid only names the events it is given and says which days it shows.
vi.mock('../../../src/features/deck/MonthGrid.jsx', () => ({
  default: ({ events, narrow, onRange, onReload }) => (
    <div data-testid="deck-month-grid" data-narrow={String(narrow)}>
      <span data-testid="deck-month-events">{events.map((event) => event.title).join(' / ')}</span>
      <button type="button" data-testid="deck-month-next" onClick={() => onRange({ start: new Date(2027, 0, 4), end: new Date(2027, 1, 1) })}>next</button>
      {onReload && <button type="button" data-testid="deck-month-reload" onClick={onReload}>reload</button>}
    </div>
  ),
}))
vi.mock('../../../src/features/deck/WeekGrid.jsx', () => ({
  default: ({ events }) => <div data-testid="deck-week-grid"><span data-testid="deck-week-events">{events.map((event) => event.title).join(' / ')}</span></div>,
}))

import MonthView from '../../../src/features/deck/MonthView.jsx'
import WeekView from '../../../src/features/deck/WeekView.jsx'
import { resetBoard } from '../../../src/features/deck/boardState.js'
import { DeckApiError } from '../../../src/features/deck/deckApi.js'
import { resetDeck } from '../../../src/features/deck/deckState.js'
import { resetViewMode } from '../../../src/features/deck/viewModeState.js'
import { setActiveId, setSessions } from '../../../src/state/sessions.js'
import { CALENDAR_RESPONSE, ITEMS_RESPONSE, OUTLOOK_RESPONSE } from './sampleBoard.js'

const widthOfTheView = (px) => vi.spyOn(Element.prototype, 'clientWidth', 'get').mockReturnValue(px)
const TASKS = 'Ship Deck / ⚑ Ship Deck / Deck core / Tables and rules / Doors for the tabs / Release notes / Where do the books live? / Spend on the extra seat?'
const EVENTS = 'Review / (no title)'
const showEvents = () => fireEvent.click(screen.getByTestId('deck-month-mode-events'))

beforeEach(() => {
  setSessions([{ id: 'ses_a', title: 'work', created_at: 1 }, { id: 'ses_b', title: 'home', created_at: 2 }])
  setActiveId('ses_a')
  api.fetchItems.mockResolvedValue(ITEMS_RESPONSE)
  api.fetchOutlook.mockResolvedValue(OUTLOOK_RESPONSE)
  api.fetchCalendar.mockResolvedValue(CALENDAR_RESPONSE)
})

afterEach(() => {
  cleanup()
  act(() => { resetBoard(); resetDeck(); resetViewMode(); setSessions([]) })
  vi.restoreAllMocks()
  vi.resetAllMocks()
})

const gridText = async (text) => waitFor(() => expect(screen.getByTestId('deck-month-events').textContent).toBe(text))

describe('the grid', () => {
  it('draws the days of the tasks at first, with no calendar read, and the rows to do today do not stand beside it', async () => {
    widthOfTheView(1280)
    render(<MonthView />)
    await gridText(TASKS)
    expect(screen.getByTestId('deck-month-mode-tasks').getAttribute('aria-pressed')).toBe('true')
    expect(api.fetchCalendar).not.toHaveBeenCalled()
    expect(screen.queryByTestId('deck-week-today')).toBeNull()
    expect(screen.queryByTestId('deck-month-reload')).toBeNull()
  })

  it('draws the events of the calendars in place of the days when "Events" is pressed, and reads the days the grid shows', async () => {
    widthOfTheView(1280)
    render(<MonthView />)
    await gridText(TASKS)
    showEvents()
    await gridText(EVENTS)
    expect(api.fetchCalendar).toHaveBeenCalledTimes(1)
    const [sessionId, range] = api.fetchCalendar.mock.calls[0]
    expect(sessionId).toBe('ses_a')
    expect([range.start.getDay(), range.end.getDay(), range.start.getHours(), range.end.getHours()]).toEqual([1, 1, 0, 0])
    expect(Math.round((range.end - range.start) / 86_400_000)).toBeLessThanOrEqual(42)
  })

  it('reads the calendars again for the days of the month it moves to', async () => {
    widthOfTheView(1280)
    render(<MonthView />)
    showEvents()
    await gridText(EVENTS)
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
    await gridText(TASKS)
    expect(screen.getByTestId('deck-month-grid').getAttribute('data-narrow')).toBe('false')
    cleanup()
    widthOfTheView(358)
    render(<MonthView />)
    await gridText(TASKS)
    expect(screen.getByTestId('deck-month-grid').getAttribute('data-narrow')).toBe('true')
  })
})

describe('the tiers of the month', () => {
  const openIn = (tier) => act(() => {
    setSessions([{ id: 'ses_a', title: 'work', created_at: 1, agent_id: 'agent_a', tier }, { id: 'ses_b', title: 'home', created_at: 2 }])
    setActiveId('ses_a')
  })

  it('cuts the days of the tasks by the open tab\'s tier at first, and shows every row when "All" is pressed', async () => {
    widthOfTheView(1280)
    openIn('tiers/AP/tiers/Deck')
    render(<MonthView />)
    await gridText('Deck core / Tables and rules / Where do the books live?')
    expect(screen.getByTestId('deck-month-scope-mine').textContent).toBe('AP / Deck and below')
    fireEvent.click(screen.getByTestId('deck-month-scope-all'))
    await gridText(TASKS)
    expect(screen.getByTestId('deck-month-scope-all').getAttribute('aria-pressed')).toBe('true')
  })

  it('never cuts the calendar\'s events, and so offers no choice of tiers while they are shown', async () => {
    widthOfTheView(1280)
    openIn('tiers/AP/tiers/Deck')
    render(<MonthView />)
    showEvents()
    await gridText(EVENTS)
    expect(screen.queryByTestId('deck-month-scope')).toBeNull()
  })

  it('offers no choice of tiers when no tab is open that has a tier', async () => {
    widthOfTheView(1280)
    render(<MonthView />)
    await gridText(TASKS)
    expect(screen.queryByTestId('deck-month-scope')).toBeNull()
  })
})

describe('what the calendar says', () => {
  it('says in one line, in red only when the calendar cannot be reached, and counts the calendars it could not read', async () => {
    widthOfTheView(1280)
    api.fetchCalendar.mockRejectedValue(new DeckApiError('calendar_unreachable', '', 502))
    render(<MonthView />)
    showEvents()
    const note = await screen.findByTestId('deck-month-note')
    expect(note.textContent).toBe('Cannot read the calendar')
    expect(note.className).toContain('deck-note-error')
    cleanup()
    api.fetchCalendar.mockResolvedValue({ ...CALENDAR_RESPONSE, unread_calendars: 2 })
    render(<MonthView />)
    expect((await screen.findByTestId('deck-month-unread')).textContent).toBe('2 calendar(s) could not be read')
  })

  it('says any other failure in grey with its code, and says nothing while the days of the tasks are shown', async () => {
    widthOfTheView(1280)
    for (const [error, code] of [[new DeckApiError('http_503', '', 503), 'http_503'], [new Error('no code'), 'network']]) {
      api.fetchCalendar.mockRejectedValue(error)
      render(<MonthView />)
      expect(screen.queryByTestId('deck-month-note')).toBeNull()
      showEvents()
      const note = await screen.findByTestId('deck-month-note')
      expect(note.textContent).toBe(`The calendar could not be read (${code})`)
      expect(note.className).not.toContain('deck-note-error')
      expect(note.getAttribute('data-code')).toBe(code)
      cleanup()
      act(() => resetViewMode())
    }
  })

  it('says a tab is needed when no tab is open, and asks for nothing', async () => {
    widthOfTheView(1280)
    act(() => setActiveId(null))
    render(<MonthView />)
    showEvents()
    expect((await screen.findByTestId('deck-month-note')).textContent).toBe('Open a tab to see the calendar of its tier')
    expect(api.fetchCalendar).not.toHaveBeenCalled()
  })
})

describe('what each seat chose', () => {
  it('is kept for the seat: the week and the month choose apart, and each is as it was left when its seat is opened again', async () => {
    widthOfTheView(1280)
    const { unmount } = render(<WeekView />)
    await waitFor(() => expect(screen.getByTestId('deck-week-events').textContent).toBe(EVENTS))
    fireEvent.click(screen.getByTestId('deck-week-mode-tasks'))
    unmount()
    const month = render(<MonthView />)
    await gridText(TASKS)
    showEvents()
    await gridText(EVENTS)
    month.unmount()
    render(<WeekView />)
    await waitFor(() => expect(screen.getByTestId('deck-week-events').textContent).toBe(TASKS))
    expect(screen.getByTestId('deck-week-mode-tasks').getAttribute('aria-pressed')).toBe('true')
    cleanup()
    render(<MonthView />)
    await gridText(EVENTS)
    expect(screen.getByTestId('deck-month-mode-events').getAttribute('aria-pressed')).toBe('true')
  })
})
