// @vitest-environment jsdom
//
// The calendar on the ticket list: beside it on a wide screen, in its place through 📅 on a narrow one, one line when the
// open tab's tier has none or it cannot be read, and never another tab's events.
import { it, expect, afterEach, beforeEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen } from '@testing-library/react'
import TicketDrawer from '../../../src/features/tickets/TicketDrawer.jsx'
import * as sessions from '../../../src/state/sessions.js'

// FullCalendar's drawing is tried in a browser (tests/e2e); here the grid only names the events it is given.
vi.mock('../../../src/features/calendar/CalendarGrid.jsx', () => ({
  default: ({ events }) => <div data-testid="calendar-grid">{events.map((event) => event.title).join(' / ')}</div>,
}))

const answer = (status, body) => new Response(JSON.stringify(body), { status })
const eventsWithUnread = (unread, ...titles) => answer(200, {
  events: titles.map((title, at) => ({
    id: `e${at}`, color: '#9fe1e7', title, start: '2026-03-02T10:00:00+09:00', end: '2026-03-02T11:00:00+09:00', all_day: false,
  })),
  unread_calendars: unread,
})
const events = (...titles) => eventsWithUnread(0, ...titles)
const notConnected = () => answer(404, { detail: { code: 'calendar_not_configured' } })
const unreachable = () => answer(502, { detail: { code: 'calendar_unreachable' } })

let snapshot
let answers
let asked

const openTab = (activeId) => { snapshot = { activeId, sessions: [{ id: 'ses_a', title: 'work' }, { id: 'ses_b', title: 'home' }] } }
const widthOfTheScreen = (px) => vi.spyOn(Element.prototype, 'clientWidth', 'get').mockReturnValue(px)

beforeEach(() => {
  openTab('ses_a')
  answers = { ses_a: () => events('review'), ses_b: notConnected }
  asked = []
  vi.spyOn(sessions, 'getSnapshot').mockImplementation(() => snapshot)
  vi.stubGlobal('fetch', vi.fn(async (url) => {
    const query = new URL(url).searchParams
    asked.push(query)
    return answers[query.get('session')]()
  }))
})

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

it('stands beside the list on a wide screen, with two weeks from today of the open tab', async () => {
  widthOfTheScreen(1280)
  const { container } = render(<TicketDrawer />)
  expect((await screen.findByTestId('calendar-grid')).textContent).toBe('review')
  expect(container.querySelector('.ticket-columns-side .ticket-list')).toBeTruthy()
  expect(screen.queryByTestId('ticket-calendar-toggle')).toBeNull()
  expect(asked).toHaveLength(1)
  expect(asked[0].get('session')).toBe('ses_a')
  const from = new Date(asked[0].get('from'))
  expect([from.getHours(), from.getMinutes(), from.toDateString()]).toEqual([0, 0, new Date().toDateString()])
  expect((new Date(asked[0].get('to')) - from) / 86_400_000).toBeCloseTo(14, 0)
})

it('takes the place of the list while 📅 is on, on a narrow screen', async () => {
  widthOfTheScreen(390)
  const { container } = render(<TicketDrawer />)
  const toggle = screen.getByTestId('ticket-calendar-toggle')
  expect(screen.queryByTestId('calendar-panel')).toBeNull()
  fireEvent.click(toggle)
  expect(toggle.getAttribute('aria-pressed')).toBe('true')
  expect((await screen.findByTestId('calendar-grid')).textContent).toBe('review')
  expect(container.querySelector('.ticket-list')).toBeNull()
  fireEvent.click(toggle)
  expect(screen.queryByTestId('calendar-panel')).toBeNull()
  expect(container.querySelector('.ticket-list')).toBeTruthy()
})

it('says in one line that it cannot read the calendar, and reads again on ⟳', async () => {
  widthOfTheScreen(1280)
  answers.ses_a = unreachable
  render(<TicketDrawer />)
  expect((await screen.findByTestId('calendar-error')).textContent).toBe('Cannot read the calendar')
  expect(screen.queryByTestId('calendar-grid')).toBeNull()
  answers.ses_a = () => events('moved review')
  fireEvent.click(screen.getByTestId('calendar-reload'))
  expect((await screen.findByTestId('calendar-grid')).textContent).toBe('moved review')
  expect(asked).toHaveLength(2)
})

it('shows the events it has under a line that counts the calendars it could not read', async () => {
  widthOfTheScreen(1280)
  answers.ses_a = () => eventsWithUnread(2, 'review')
  render(<TicketDrawer />)
  expect((await screen.findByTestId('calendar-grid')).textContent).toBe('review')
  expect(screen.getByTestId('calendar-unread').textContent).toBe('2 calendar(s) could not be read')
  answers.ses_a = () => events('review')
  fireEvent.click(screen.getByTestId('calendar-reload'))
  await vi.waitFor(() => expect(screen.queryByTestId('calendar-unread')).toBeNull())
})

it('says in a line of its own that the tier of the tab has no calendar connected', async () => {
  widthOfTheScreen(1280)
  openTab('ses_b')
  render(<TicketDrawer />)
  expect((await screen.findByTestId('calendar-unconnected')).textContent).toBe('No calendar is connected to this tier yet')
  expect(screen.queryByTestId('calendar-error')).toBeNull()
  expect(screen.queryByTestId('calendar-grid')).toBeNull()
})

it('reads again when the open tab changes, and drops the events of the tab before at once', async () => {
  widthOfTheScreen(1280)
  const { rerender } = render(<TicketDrawer />)
  await screen.findByTestId('calendar-grid')
  openTab('ses_b')
  rerender(<TicketDrawer />)
  expect(screen.queryByText('review')).toBeNull()
  await screen.findByTestId('calendar-unconnected')
  expect(asked.map((query) => query.get('session'))).toEqual(['ses_a', 'ses_b'])
})

it('shows no calendar and asks for none while no tab is open', () => {
  widthOfTheScreen(1280)
  openTab(null)
  render(<TicketDrawer />)
  expect(screen.queryByTestId('calendar-panel')).toBeNull()
  expect(screen.queryByTestId('ticket-calendar-toggle')).toBeNull()
  expect(asked).toEqual([])
})
