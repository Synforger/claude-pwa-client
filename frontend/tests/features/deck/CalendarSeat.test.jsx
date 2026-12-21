// @vitest-environment jsdom
//
// The calendar seat: the bar with the switch between the month, the week and today, the tiers to show and the "?" that opens the help of the
// screen, over the view it picks, the 7-day outlook band that folds under the bar, and what was picked kept for the seat.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act, waitFor, within } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchItems: vi.fn(), fetchOutlook: vi.fn(), fetchCalendar: vi.fn() }))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))
// FullCalendar's drawing is tried in a browser (the screens' pictures); the grids are not drawn here.
vi.mock('../../../src/features/deck/WeekGrid.jsx', () => ({ default: ({ oneDay }) => <div data-testid={oneDay ? 'deck-today-grid' : 'deck-week-grid'} /> }))
vi.mock('../../../src/features/deck/MonthGrid.jsx', () => ({ default: () => <div data-testid="deck-month-grid" /> }))

import CalendarSeat from '../../../src/features/deck/CalendarSeat.jsx'
import { resetBoard } from '../../../src/features/deck/boardState.js'
import { resetDeck } from '../../../src/features/deck/deckState.js'
import { resetFolds } from '../../../src/features/deck/foldState.js'
import { getSnapshot as getDisplay } from '../../../src/features/deck/displayState.js'
import { resetSeats } from '../../../src/features/deck/seatState.js'
import { CALENDAR_RESPONSE, ITEMS_RESPONSE, OUTLOOK_RESPONSE, TIER_CLIENT } from './sampleBoard.js'

beforeEach(() => {
  api.fetchItems.mockResolvedValue(ITEMS_RESPONSE)
  api.fetchOutlook.mockResolvedValue(OUTLOOK_RESPONSE)
  api.fetchCalendar.mockResolvedValue(CALENDAR_RESPONSE)
})

afterEach(() => {
  cleanup()
  act(() => { resetBoard(); resetDeck(); resetFolds(); resetSeats() })
  vi.resetAllMocks()
})

const buttons = () => [...screen.getByTestId('deck-calendar-views').querySelectorAll('button')].map((node) => node.getAttribute('data-testid'))

describe('the calendar seat', () => {
  it('opens on the week, has the month, the week and today in its switch, and a press fills the seat with the view', async () => {
    render(<CalendarSeat />)
    expect(await screen.findByTestId('deck-week')).toBeTruthy()
    expect(buttons()).toEqual(['deck-calendar-view-month', 'deck-calendar-view-week', 'deck-calendar-view-today'])
    expect(screen.getByTestId('deck-calendar-view-week').getAttribute('aria-pressed')).toBe('true')
    fireEvent.click(screen.getByTestId('deck-calendar-view-month'))
    expect(await screen.findByTestId('deck-month')).toBeTruthy()
    expect(screen.queryByTestId('deck-week')).toBeNull()
    expect(screen.getByTestId('deck-calendar-view-month').getAttribute('aria-pressed')).toBe('true')
    fireEvent.click(screen.getByTestId('deck-calendar-view-today'))
    expect(await screen.findByTestId('deck-today')).toBeTruthy()
    expect(screen.queryByTestId('deck-month')).toBeNull()
    expect(screen.getByTestId('deck-calendar-view-today').getAttribute('aria-pressed')).toBe('true')
  })

  it('has no switch between the events and the tasks: the three views each show both', async () => {
    render(<CalendarSeat />)
    await screen.findByTestId('deck-week')
    expect(screen.queryByTestId('deck-week-mode')).toBeNull()
    expect(screen.getByTestId('deck-week-today')).toBeTruthy()
  })

  it('keeps the view for the seat: closed and opened again, it shows what was picked', async () => {
    render(<CalendarSeat />)
    fireEvent.click(await screen.findByTestId('deck-calendar-view-today'))
    cleanup()
    render(<CalendarSeat />)
    expect(await screen.findByTestId('deck-today')).toBeTruthy()
  })

  it('has the outlook band once under the bar and over the view, for each of the three views', async () => {
    render(<CalendarSeat />)
    const band = await screen.findByTestId('deck-outlook-fold')
    expect(screen.getByTestId('deck-calendar-bar').compareDocumentPosition(band) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    expect(band.compareDocumentPosition(screen.getByTestId('deck-week')) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    for (const [view, shown] of [['month', 'deck-month'], ['today', 'deck-today']]) {
      fireEvent.click(screen.getByTestId(`deck-calendar-view-${view}`))
      await screen.findByTestId(shown)
      expect(screen.getAllByTestId('deck-outlook-fold')).toHaveLength(1)
    }
  })
})

describe('the check of provisional rows', () => {
  it('stands in the bar and is the same choice as the task seat\'s: a press on it is kept for the seat', async () => {
    render(<CalendarSeat />)
    await screen.findByTestId('deck-week')
    const bar = within(screen.getByTestId('deck-calendar-bar'))
    expect(bar.queryByTestId('deck-task-provisional')).toBeNull()
    fireEvent.click(bar.getByTestId('deck-calendar-display'))
    // the calendar's face has the check of provisional rows alone
    const face = within(screen.getByTestId('deck-display-face'))
    expect(face.queryByTestId('deck-task-closed')).toBeNull()
    expect(face.queryByTestId('deck-task-order')).toBeNull()
    expect(face.queryByTestId('deck-open-goal')).toBeNull()
    const check = face.getByTestId('deck-task-provisional')
    expect(check.checked).toBe(false)
    fireEvent.click(check)
    expect(getDisplay().showProvisional).toBe(true)
    fireEvent.click(screen.getByTestId('deck-calendar-view-month'))
    await screen.findByTestId('deck-month')
    expect(within(screen.getByTestId('deck-display-face')).getByTestId('deck-task-provisional').checked).toBe(true)
  })
})

describe('the tiers of the bar', () => {
  it('are picked as in the task seat: all at first (not the open tab\'s tier), then each tier and the tiers below it', async () => {
    render(<CalendarSeat />)
    const select = await screen.findByTestId('deck-calendar-split-tier')
    await waitFor(() => expect([...select.querySelectorAll('option')].map((node) => node.textContent)).toEqual(['All', 'AP and below', 'AP only', 'AP / Client and below', 'AP / Deck and below']))
    expect(select.value).toBe('all')
  })

  it('narrow the tasks beside the grid and keep the choice for the seat, a change of the view leaving it as it is', async () => {
    render(<CalendarSeat />)
    const select = await screen.findByTestId('deck-calendar-split-tier')
    await waitFor(() => expect(screen.getAllByTestId('deck-cal-row')).toHaveLength(2))
    fireEvent.change(select, { target: { value: `below:${TIER_CLIENT}` } })
    await waitFor(() => expect(screen.queryAllByTestId('deck-cal-row')).toHaveLength(0))
    fireEvent.click(screen.getByTestId('deck-calendar-view-today'))
    await screen.findByTestId('deck-today')
    expect(screen.getByTestId('deck-calendar-split-tier').value).toBe(`below:${TIER_CLIENT}`)
  })
})

describe('the "?" of the bar', () => {
  it('opens the help that says what the colours, the signs and the red of the screen mean, and shuts it with the "?" again', async () => {
    render(<CalendarSeat />)
    const help = await screen.findByTestId('deck-calendar-help')
    expect(screen.queryByTestId('deck-help-panel')).toBeNull()
    fireEvent.click(help)
    const panel = screen.getByTestId('deck-help-panel')
    expect(help.getAttribute('aria-expanded')).toBe('true')
    expect(panel.getAttribute('data-screen')).toBe('calendar')
    expect(within(panel).getAllByTestId('deck-help-row').map((node) => node.getAttribute('data-section'))).toEqual(['levels', 'level_defs', 'level_sums', 'states', 'calendar_marks', 'calendar_grid', 'calendar_tasks', 'calendar_bar', 'split'])
    expect(within(panel).getAllByTestId('deck-list-level').map((node) => node.textContent)).toEqual(['Theme', 'Milestone', 'PJ', 'Task', 'Request', 'Theme', 'Milestone', 'PJ', 'Task', 'Request'])
    expect(panel.textContent).toContain('Red is only for being late and for a ⚑ deadline')
    fireEvent.click(help)
    expect(screen.queryByTestId('deck-help-panel')).toBeNull()
  })

  it('stands in the bar, at the right of it, for each of the three views', async () => {
    render(<CalendarSeat />)
    for (const view of ['week', 'month', 'today']) {
      fireEvent.click(await screen.findByTestId(`deck-calendar-view-${view}`))
      expect(within(screen.getByTestId('deck-calendar-bar')).getByTestId('deck-calendar-help')).toBeTruthy()
    }
  })
})
