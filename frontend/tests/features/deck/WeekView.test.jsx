// @vitest-environment jsdom
//
// The week: the grid with the events of the open tab's calendars or the days of the tasks (the operator's switch, the calendars at first), the
// rows to do today beside it on a wide screen and under it on a narrow one, three days or the week as a list on a narrow one, one line when
// the tier has no calendar or it cannot be read, and never another tab's events.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act, waitFor, within } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchItems: vi.fn(), fetchOutlook: vi.fn(), fetchCalendar: vi.fn() }))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))
// FullCalendar's drawing is tried in a browser (the screens' pictures); here the grid only names the events it is given.
vi.mock('../../../src/features/deck/WeekGrid.jsx', () => ({
  default: ({ events, narrow, onReload }) => (
    <div data-testid="deck-week-grid" data-narrow={String(narrow)}>
      <span data-testid="deck-week-events">{events.map((event) => event.title).join(' / ')}</span>
      {onReload && <button type="button" data-testid="deck-week-reload" onClick={onReload}>reload</button>}
    </div>
  ),
}))

import WeekView from '../../../src/features/deck/WeekView.jsx'
import { resetBoard } from '../../../src/features/deck/boardState.js'
import { DeckApiError } from '../../../src/features/deck/deckApi.js'
import { resetDeck } from '../../../src/features/deck/deckState.js'
import { resetViewMode, setViewMode } from '../../../src/features/deck/viewModeState.js'
import { setActiveId, setSessions } from '../../../src/state/sessions.js'
import { CALENDAR_RESPONSE, ITEMS_RESPONSE, OUTLOOK_RESPONSE, OVER_OUTLOOK } from './sampleBoard.js'

const widthOfTheView = (px) => vi.spyOn(Element.prototype, 'clientWidth', 'get').mockReturnValue(px)
const TASKS = 'Ship Deck / ⚑ Ship Deck / Deck core / Tables and rules / Doors for the tabs / Release notes / Where do the books live? / Spend on the extra seat?'
const EVENTS = 'Review / (no title)'
const showTasks = () => fireEvent.click(screen.getByTestId('deck-week-mode-tasks'))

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

const gridText = async (text) => waitFor(() => expect(screen.getByTestId('deck-week-events').textContent).toBe(text))

describe('the grid', () => {
  it('draws the events of the open tab\'s calendars at first, and reads five weeks from the Monday of the week before', async () => {
    widthOfTheView(1280)
    render(<WeekView />)
    await gridText(EVENTS)
    expect(screen.getByTestId('deck-week-mode-events').getAttribute('aria-pressed')).toBe('true')
    expect(api.fetchCalendar).toHaveBeenCalledTimes(1)
    const [sessionId, range] = api.fetchCalendar.mock.calls[0]
    expect(sessionId).toBe('ses_a')
    expect([range.start.getHours(), range.start.getDay()]).toEqual([0, 1])
    expect(Math.round((range.end - range.start) / 86_400_000)).toBe(35)
  })

  it('draws the days of the tasks (due days and deadlines of goals, projects, tasks and subtasks) in place of the events when "Task days" is pressed, and the events again when "Events" is', async () => {
    widthOfTheView(1280)
    render(<WeekView />)
    await gridText(EVENTS)
    showTasks()
    await gridText(TASKS)
    expect(screen.getByTestId('deck-week-mode-tasks').getAttribute('aria-pressed')).toBe('true')
    fireEvent.click(screen.getByTestId('deck-week-mode-events'))
    await gridText(EVENTS)
  })

  it('reads no calendar while the days of the tasks are shown', async () => {
    widthOfTheView(1280)
    setViewMode('week', 'tasks')
    render(<WeekView />)
    await gridText(TASKS)
    expect(api.fetchCalendar).not.toHaveBeenCalled()
    expect(screen.queryByTestId('deck-week-reload')).toBeNull()
    expect(screen.queryByTestId('deck-week-note')).toBeNull()
  })

  it('keeps what was chosen when the week is closed and opened again', async () => {
    widthOfTheView(1280)
    render(<WeekView />)
    await gridText(EVENTS)
    showTasks()
    await gridText(TASKS)
    cleanup()
    render(<WeekView />)
    await gridText(TASKS)
  })

  it('shows seven days with the rows to do today beside the grid on a wide screen', async () => {
    widthOfTheView(1280)
    const { container } = render(<WeekView />)
    await gridText(EVENTS)
    expect(screen.getByTestId('deck-week-grid').getAttribute('data-narrow')).toBe('false')
    expect(container.querySelector('.deck-week-body-side')).toBeTruthy()
    expect(screen.getAllByTestId('deck-today-row')).toHaveLength(5)
  })

  it('shows seven days with the rows under the grid on a middle screen, and three days or the list on a narrow one (an iPhone)', async () => {
    widthOfTheView(700)
    const { container } = render(<WeekView />)
    await gridText(EVENTS)
    expect(screen.getByTestId('deck-week-grid').getAttribute('data-narrow')).toBe('false')
    expect(container.querySelector('.deck-week-body-side')).toBeNull()
    cleanup()
    widthOfTheView(358)
    render(<WeekView />)
    await gridText(EVENTS)
    expect(screen.getByTestId('deck-week-grid').getAttribute('data-narrow')).toBe('true')
    expect(screen.getAllByTestId('deck-today-row')).toHaveLength(5)
  })
})

describe('the tiers of the week', () => {
  const openIn = (tier) => act(() => {
    setSessions([{ id: 'ses_a', title: 'work', created_at: 1, agent_id: 'agent_a', tier }, { id: 'ses_b', title: 'home', created_at: 2 }])
    setActiveId('ses_a')
  })
  const todayTitles = () => screen.getAllByTestId('deck-week-today').flatMap((aside) => within(aside).queryAllByTestId('deck-today-title')).map((node) => node.textContent)

  it('cuts the days of the tasks and the rows beside the grid by the open tab\'s tier at first, and never the calendar\'s events', async () => {
    widthOfTheView(1280)
    openIn('tiers/AP/tiers/Deck')
    render(<WeekView />)
    await gridText(EVENTS)
    expect(todayTitles()).toEqual(['Tables and rules', 'Write the migration', 'Where do the books live?'])
    expect(screen.getByTestId('deck-week-scope-mine').getAttribute('aria-pressed')).toBe('true')
    expect(screen.getByTestId('deck-week-scope-mine').textContent).toBe('AP / Deck and below')
    showTasks()
    await gridText('Deck core / Tables and rules / Where do the books live?')
  })

  it('shows the rows of the tiers below the open one too, and every row when "All" is pressed', async () => {
    widthOfTheView(1280)
    openIn('tiers/AP')
    render(<WeekView />)
    showTasks()
    await gridText('Deck core / Tables and rules / Doors for the tabs / Release notes / Where do the books live?')
    fireEvent.click(screen.getByTestId('deck-week-scope-all'))
    await gridText(TASKS)
    expect(screen.getByTestId('deck-week-scope-all').getAttribute('aria-pressed')).toBe('true')
    expect(screen.getAllByTestId('deck-today-row')).toHaveLength(5)
    fireEvent.click(screen.getByTestId('deck-week-scope-mine'))
    await gridText('Deck core / Tables and rules / Doors for the tabs / Release notes / Where do the books live?')
  })

  it('groups the rows beside the grid by tier, and offers no choice of tiers when no tab is open that has a tier', async () => {
    widthOfTheView(1280)
    render(<WeekView />)
    await gridText(EVENTS)
    expect(screen.getAllByTestId('deck-today-tier-name').map((node) => node.textContent)).toEqual(['AP / Client', 'AP / Deck', 'No tier'])
    expect(screen.queryByTestId('deck-week-scope')).toBeNull()
  })
})

describe('what the calendar says', () => {
  it('says in one line that the tier has no calendar, and the days of the tasks are one press away', async () => {
    widthOfTheView(1280)
    api.fetchCalendar.mockRejectedValue(new DeckApiError('calendar_not_configured', '', 404))
    render(<WeekView />)
    expect((await screen.findByTestId('deck-week-note')).textContent).toBe('No calendar is connected to this tier yet')
    await gridText('')
    // the days of the tasks need no calendar: pressing "Task days" draws them and takes the line away
    showTasks()
    await gridText(TASKS)
    expect(screen.queryByTestId('deck-week-note')).toBeNull()
  })

  it('says in one line that the calendar cannot be read, and counts the calendars it could not read over the others\' events', async () => {
    widthOfTheView(1280)
    api.fetchCalendar.mockRejectedValue(new DeckApiError('calendar_unreachable', '', 502))
    render(<WeekView />)
    const note = await screen.findByTestId('deck-week-note')
    expect(note.textContent).toBe('Cannot read the calendar')
    expect(note.className).toContain('deck-note-error')
    expect(note.getAttribute('data-code')).toBe('calendar_unreachable')
    cleanup()
    api.fetchCalendar.mockResolvedValue({ ...CALENDAR_RESPONSE, unread_calendars: 2 })
    render(<WeekView />)
    expect((await screen.findByTestId('deck-week-unread')).textContent).toBe('2 calendar(s) could not be read')
  })

  it('says in one line, not in red, any other failure with its code', async () => {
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
      await gridText('')
      cleanup()
    }
  })

  it('says in one line that Deck does not know the open tab (either code)', async () => {
    widthOfTheView(1280)
    for (const [code, status] of [['deck_unknown_tab', 400], ['session_not_found', 404]]) {
      api.fetchCalendar.mockRejectedValue(new DeckApiError(code, '', status))
      render(<WeekView />)
      expect((await screen.findByTestId('deck-week-note')).textContent).toBe('Deck does not know this tab, so its calendar cannot be shown')
      await gridText('')
      cleanup()
    }
  })

  it('says in one line, not in red, that the tab\'s tier has no book yet', async () => {
    widthOfTheView(1280)
    api.fetchCalendar.mockRejectedValue(new DeckApiError('deck_unknown_book', '', 404))
    render(<WeekView />)
    const note = await screen.findByTestId('deck-week-note')
    expect(note.textContent).toBe("This tab's tier has no book yet")
    expect(note.className).not.toContain('deck-note-error')
    await gridText('')
  })

  it('asks for nothing and says a tab is needed when no tab is open', async () => {
    widthOfTheView(1280)
    act(() => setActiveId(null))
    render(<WeekView />)
    expect((await screen.findByTestId('deck-week-note')).textContent).toBe('Open a tab to see the calendar of its tier')
    await gridText('')
    expect(api.fetchCalendar).not.toHaveBeenCalled()
    expect(screen.queryByTestId('deck-week-reload')).toBeNull()
  })

  it('never shows another tab\'s events while the tab that was switched to is read', async () => {
    widthOfTheView(1280)
    render(<WeekView />)
    await gridText(EVENTS)
    api.fetchCalendar.mockReturnValue(new Promise(() => {}))
    act(() => setActiveId('ses_b'))
    await gridText('')
  })

  it('reads again with ⟳', async () => {
    widthOfTheView(1280)
    render(<WeekView />)
    await gridText(EVENTS)
    fireEvent.click(screen.getByTestId('deck-week-reload'))
    await waitFor(() => expect(api.fetchCalendar).toHaveBeenCalledTimes(2))
  })
})

describe('the outlook over the week', () => {
  it('stands over the grid, with a mark on an account whose plan is over what is left', async () => {
    widthOfTheView(1280)
    api.fetchOutlook.mockResolvedValue(OVER_OUTLOOK)
    const { container } = render(<WeekView />)
    await screen.findByTestId('deck-outlook-over')
    expect(container.firstElementChild.firstElementChild).toBe(screen.getByTestId('deck-outlook'))
  })
})
