// @vitest-environment jsdom
//
// The calendar seat: the switch between the month and the week over the view it picks, the 7-day outlook band that folds under the switch,
// and what was picked kept for the seat.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchItems: vi.fn(), fetchOutlook: vi.fn(), fetchCalendar: vi.fn() }))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))
// FullCalendar's drawing is tried in a browser (the screens' pictures); the grids are not drawn here.
vi.mock('../../../src/features/deck/WeekGrid.jsx', () => ({ default: () => <div data-testid="deck-week-grid" /> }))
vi.mock('../../../src/features/deck/MonthGrid.jsx', () => ({ default: () => <div data-testid="deck-month-grid" /> }))

import CalendarSeat from '../../../src/features/deck/CalendarSeat.jsx'
import { resetBoard } from '../../../src/features/deck/boardState.js'
import { resetDeck } from '../../../src/features/deck/deckState.js'
import { resetSeats } from '../../../src/features/deck/seatState.js'
import { resetViewMode } from '../../../src/features/deck/viewModeState.js'
import { setActiveId, setSessions } from '../../../src/state/sessions.js'
import { CALENDAR_RESPONSE, ITEMS_RESPONSE, OUTLOOK_RESPONSE } from './sampleBoard.js'

beforeEach(() => {
  setSessions([{ id: 'ses_a', title: 'work', created_at: 1 }])
  setActiveId('ses_a')
  api.fetchItems.mockResolvedValue(ITEMS_RESPONSE)
  api.fetchOutlook.mockResolvedValue(OUTLOOK_RESPONSE)
  api.fetchCalendar.mockResolvedValue(CALENDAR_RESPONSE)
})

afterEach(() => {
  cleanup()
  act(() => { resetBoard(); resetDeck(); resetSeats(); resetViewMode(); setSessions([]) })
  vi.resetAllMocks()
})

describe('the calendar seat', () => {
  it('opens on the week, has the month and the week in its switch, and a press fills the seat with the view', async () => {
    render(<CalendarSeat />)
    expect(await screen.findByTestId('deck-week')).toBeTruthy()
    expect([...screen.getByTestId('deck-calendar-views').querySelectorAll('button')].map((node) => node.getAttribute('data-testid'))).toEqual(['deck-calendar-view-month', 'deck-calendar-view-week'])
    expect(screen.getByTestId('deck-calendar-view-week').getAttribute('aria-pressed')).toBe('true')
    fireEvent.click(screen.getByTestId('deck-calendar-view-month'))
    expect(await screen.findByTestId('deck-month')).toBeTruthy()
    expect(screen.queryByTestId('deck-week')).toBeNull()
    expect(screen.getByTestId('deck-calendar-view-month').getAttribute('aria-pressed')).toBe('true')
  })

  it('keeps the view for the seat: closed and opened again, it shows the month', async () => {
    render(<CalendarSeat />)
    fireEvent.click(await screen.findByTestId('deck-calendar-view-month'))
    cleanup()
    render(<CalendarSeat />)
    expect(await screen.findByTestId('deck-month')).toBeTruthy()
  })

  it('has the outlook band once under the switch and over the view, for the week and for the month', async () => {
    render(<CalendarSeat />)
    const band = await screen.findByTestId('deck-outlook-fold')
    expect(screen.getByTestId('deck-calendar-bar').compareDocumentPosition(band) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    expect(band.compareDocumentPosition(screen.getByTestId('deck-week')) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    fireEvent.click(screen.getByTestId('deck-calendar-view-month'))
    await screen.findByTestId('deck-month')
    expect(screen.getAllByTestId('deck-outlook-fold')).toHaveLength(1)
  })
})
