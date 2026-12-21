// @vitest-environment jsdom
//
// The zoom of the gantt, the kanban, the week, the today view and the month (and the hands of the screens of words, which stand in a `ZoomPane`: your turn, the table, the page and the sheet are tried in their own test files): the buttons (−, the percent, +) and Ctrl with the wheel and two fingers change the zoom the screen is drawn at
// (the CSS variable `--deck-zoom` and what it draws, `data-zoom-detail`, on the screen's own element), each screen keeps its own choice on the device and starts from it, and the screen's own
// way of drawing follows (the rows of the gantt, the buttons that cannot go further). How it looks is tried in a browser (the screens' pictures); here is what the screens are told.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act, waitFor } from '@testing-library/react'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

const api = vi.hoisted(() => ({ fetchItems: vi.fn(), fetchOutlook: vi.fn(), fetchCalendar: vi.fn() }))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))
// FullCalendar's drawing is tried in a browser; here the grids say the zoom they were told.
vi.mock('../../../src/features/deck/WeekGrid.jsx', () => ({ default: ({ zoom, oneDay }) => <div data-testid="deck-week-grid" data-told={zoom} data-one-day={oneDay ? 'true' : 'false'} /> }))
vi.mock('../../../src/features/deck/MonthGrid.jsx', () => ({ default: ({ zoom }) => <div data-testid="deck-month-grid" data-told={zoom} /> }))

import GanttView from '../../../src/features/deck/GanttView.jsx'
import { readTableView } from '../../../src/features/deck/table/viewShape.js'
import KanbanView from '../../../src/features/deck/KanbanView.jsx'
import RowsView from '../../../src/features/deck/table/RowsView.jsx'
import { useCurrentView } from '../../../src/features/deck/table/useCurrentView.js'
import MonthView from '../../../src/features/deck/MonthView.jsx'
import TodayView from '../../../src/features/deck/TodayView.jsx'
import WeekView from '../../../src/features/deck/WeekView.jsx'
import { resetBoard } from '../../../src/features/deck/boardState.js'
import { resetDeck } from '../../../src/features/deck/deckState.js'
import { resetFolds } from '../../../src/features/deck/foldState.js'
import { chooseDisplay } from '../../../src/features/deck/displayState.js'
import { resetSeats } from '../../../src/features/deck/seatState.js'
import { ZOOM_KEY } from '../../../src/features/deck/zoomState.js'
import { setSessions } from '../../../src/state/sessions.js'
import { CALENDAR_RESPONSE, ITEMS_RESPONSE, OUTLOOK_RESPONSE } from './sampleBoard.js'

const makeStorage = () => {
  const kept = new Map()
  return { getItem: (key) => kept.get(key) ?? null, setItem: (key, value) => kept.set(key, String(value)), removeItem: (key) => kept.delete(key), clear: () => kept.clear() }
}

beforeEach(() => {
  vi.stubGlobal('localStorage', makeStorage())
  act(() => chooseDisplay({ showProvisional: true }))
  api.fetchItems.mockResolvedValue(ITEMS_RESPONSE)
  api.fetchOutlook.mockResolvedValue(OUTLOOK_RESPONSE)
  api.fetchCalendar.mockResolvedValue(CALENDAR_RESPONSE)
})

afterEach(() => {
  cleanup()
  act(() => { resetBoard(); resetDeck(); resetFolds(); resetSeats(); setSessions([]) })
  vi.resetAllMocks()
  vi.unstubAllGlobals()
})

const percent = () => screen.getByTestId('deck-zoom-reset').textContent
const kept = () => JSON.parse(localStorage.getItem(ZOOM_KEY) ?? '{}')
const zoomOf = (element) => Number(element.style.getPropertyValue('--deck-zoom'))
const settled = (text) => waitFor(() => expect(percent()).toBe(text))
const touch = (clientX) => ({ clientX, clientY: 100 })
// two fingers `gap` pixels apart, as a touch event of the page
const fingers = (element, type, gap) => {
  const event = new Event(type, { bubbles: true, cancelable: true })
  const touches = gap ? [touch(100 - gap / 2), touch(100 + gap / 2)] : []
  Object.assign(event, { touches, targetTouches: touches })
  element.dispatchEvent(event)
  return event
}

const showGantt = async () => { const view = render(<GanttView view={readTableView({})} />); await screen.findByTestId('deck-gantt-chart'); return view }
const showKanban = async () => { const view = render(<KanbanView />); await screen.findByTestId('deck-kanban-board'); return view }

describe('the buttons of the gantt', () => {
  it('stand at the right of the row of the width, step the zoom by a quarter, and the percent returns it to 100%', async () => {
    await showGantt()
    const pane = screen.getByTestId('deck-gantt')
    expect(percent()).toBe('100%')
    expect(zoomOf(pane)).toBe(1)
    expect(pane.getAttribute('data-zoom-detail')).toBe('full')
    fireEvent.click(screen.getByTestId('deck-zoom-out'))
    expect(zoomOf(pane)).toBe(0.8)
    await settled('80%')
    fireEvent.click(screen.getByTestId('deck-zoom-in'))
    fireEvent.click(screen.getByTestId('deck-zoom-in'))
    await settled('125%')
    fireEvent.click(screen.getByTestId('deck-zoom-reset'))
    await settled('100%')
    expect(zoomOf(pane)).toBe(1)
  })

  it('draw the rows as high as the zoom says (the lines of dependence are drawn from the same number) and leave the words out where they are too small', async () => {
    await showGantt()
    const pane = screen.getByTestId('deck-gantt')
    const chart = screen.getByTestId('deck-gantt-chart')
    expect(chart.style.getPropertyValue('--gantt-row')).toBe('28px')
    for (let press = 0; press < 3; press += 1) fireEvent.click(screen.getByTestId('deck-zoom-out'))
    await settled('51%')
    expect(chart.style.getPropertyValue('--gantt-row')).toBe('14px')
    expect(pane.getAttribute('data-zoom-detail')).toBe('compact')
    for (let press = 0; press < 3; press += 1) fireEvent.click(screen.getByTestId('deck-zoom-out'))
    await settled('26%')
    expect(pane.getAttribute('data-zoom-detail')).toBe('dots')
    expect(chart.style.getPropertyValue('--gantt-row')).toBe('7px')
  })

  it('cannot go past the least and the most the screen allows', async () => {
    await showGantt()
    for (let press = 0; press < 20; press += 1) fireEvent.click(screen.getByTestId('deck-zoom-out'))
    await settled('5%')
    expect(screen.getByTestId('deck-zoom-out').disabled).toBe(true)
    for (let press = 0; press < 30; press += 1) fireEvent.click(screen.getByTestId('deck-zoom-in'))
    await settled('400%')
    expect(screen.getByTestId('deck-zoom-in').disabled).toBe(true)
  })
})

describe('the hands of a zoom', () => {
  it('are Ctrl with the wheel (a wheel without Ctrl scrolls as it did and is left alone), and ⌘ with it', async () => {
    await showKanban()
    const pane = screen.getByTestId('deck-kanban')
    const plain = new WheelEvent('wheel', { deltaY: 100, bubbles: true, cancelable: true })
    pane.dispatchEvent(plain)
    expect(plain.defaultPrevented).toBe(false)
    expect(zoomOf(pane)).toBe(1)
    const out = new WheelEvent('wheel', { deltaY: 100, ctrlKey: true, bubbles: true, cancelable: true })
    pane.dispatchEvent(out)
    // the page's own zoom is kept from the browser, and the screen is drawn smaller at once
    expect(out.defaultPrevented).toBe(true)
    expect(zoomOf(pane)).toBeLessThan(0.9)
    const smaller = zoomOf(pane)
    pane.dispatchEvent(new WheelEvent('wheel', { deltaY: -50, metaKey: true, bubbles: true, cancelable: true }))
    expect(zoomOf(pane)).toBeGreaterThan(smaller)
    await waitFor(() => expect(kept().kanban).toBeCloseTo(zoomOf(pane), 3))
  })

  it('are two fingers: the zoom goes with how far apart they are from where they began, one finger is left to scroll, and the choice is kept when the fingers lift', async () => {
    await showKanban()
    const pane = screen.getByTestId('deck-kanban')
    const one = new Event('touchmove', { bubbles: true, cancelable: true })
    Object.assign(one, { touches: [touch(100)] })
    pane.dispatchEvent(one)
    expect(one.defaultPrevented).toBe(false)
    fingers(pane, 'touchstart', 200)
    const move = fingers(pane, 'touchmove', 100)
    expect(move.defaultPrevented).toBe(true)
    expect(zoomOf(pane)).toBeCloseTo(0.5, 5)
    fingers(pane, 'touchmove', 400)
    expect(zoomOf(pane)).toBeCloseTo(2, 5)
    fingers(pane, 'touchend', 0)
    await settled('200%')
    expect(kept().kanban).toBeCloseTo(2, 5)
  })
})

describe('what a device keeps', () => {
  it('is a zoom for each screen: the gantt that was zoomed starts at its zoom, the kanban beside it at 100%', async () => {
    localStorage.setItem(ZOOM_KEY, JSON.stringify({ gantt: 0.5 }))
    const gantt = await showGantt()
    expect(percent()).toBe('50%')
    expect(zoomOf(screen.getByTestId('deck-gantt'))).toBe(0.5)
    expect(screen.getByTestId('deck-gantt-chart').style.getPropertyValue('--gantt-row')).toBe('14px')
    gantt.unmount()
    await showKanban()
    expect(percent()).toBe('100%')
    fireEvent.click(screen.getByTestId('deck-zoom-in'))
    await waitFor(() => expect(kept()).toEqual({ gantt: 0.5, kanban: 1.25 }))
    // the percent puts a screen back at 100% and the device forgets it
    fireEvent.click(screen.getByTestId('deck-zoom-reset'))
    await waitFor(() => expect(kept()).toEqual({ gantt: 0.5 }))
  })
})

describe('the calendar', () => {
  it('zooms the week and the day by the half hour and the day, and tells the grid the zoom once it has settled', async () => {
    render(<WeekView />)
    const grid = await screen.findByTestId('deck-week-grid')
    expect(grid.getAttribute('data-told')).toBe('1')
    fireEvent.click(screen.getByTestId('deck-zoom-out'))
    await waitFor(() => expect(screen.getByTestId('deck-week-grid').getAttribute('data-told')).toBe('0.8'))
    expect(zoomOf(document.querySelector('.deck-week-calendar'))).toBe(0.8)
    expect(kept()).toEqual({ week: 0.8 })
    cleanup()
    render(<TodayView />)
    expect((await screen.findByTestId('deck-week-grid')).getAttribute('data-one-day')).toBe('true')
    // the day's zoom is its own
    expect(percent()).toBe('100%')
  })

  it('draws the month larger only: it is the whole month in one screen at 100%, so the button that makes it smaller cannot be pressed', async () => {
    render(<MonthView />)
    await screen.findByTestId('deck-month-grid')
    expect(screen.getByTestId('deck-zoom-out').disabled).toBe(true)
    fireEvent.click(screen.getByTestId('deck-zoom-in'))
    await waitFor(() => expect(screen.getByTestId('deck-month-grid').getAttribute('data-told')).toBe('1.25'))
    expect(screen.getByTestId('deck-zoom-out').disabled).toBe(false)
    // Ctrl with the wheel does not go below 100% either
    const frame = document.querySelector('.deck-week-calendar')
    fireEvent.click(screen.getByTestId('deck-zoom-reset'))
    frame.dispatchEvent(new WheelEvent('wheel', { deltaY: 300, ctrlKey: true, bubbles: true, cancelable: true }))
    expect(zoomOf(frame)).toBe(1)
  })
})

function Rows() {
  return <RowsView view={useCurrentView()} />
}

describe('the screens of words (the table stands for them: your turn, the page and the sheet are drawn in the same frame)', () => {
  const showTable = async () => { const view = render(<Rows />); await screen.findByTestId('deck-table'); return view }
  const frame = () => document.querySelector('[data-zoom-screen="table"]')

  it('are zoomed by Ctrl with the wheel and by two fingers anywhere in their frame, and what is kept is theirs alone', async () => {
    await showTable()
    const out = new WheelEvent('wheel', { deltaY: 100, ctrlKey: true, bubbles: true, cancelable: true })
    screen.getByTestId('deck-table-pane').dispatchEvent(out)
    expect(out.defaultPrevented).toBe(true)
    // a wheel of 100 pixels is a quarter
    expect(zoomOf(frame())).toBeCloseTo(0.25, 5)
    // two fingers twice as far apart as they began are twice the zoom they began at
    fingers(frame(), 'touchstart', 200)
    fingers(frame(), 'touchmove', 400)
    expect(zoomOf(frame())).toBeCloseTo(0.5, 5)
    fingers(frame(), 'touchend', 0)
    await waitFor(() => expect(kept().table).toBeCloseTo(0.5, 5))
    expect(Object.keys(kept())).toEqual(['table'])
  })

  it('draw only the part under the heading with the zoom (the buttons stay their own size), and say what they draw on the frame', async () => {
    await showTable()
    const body = screen.getByTestId('deck-table-pane')
    expect(body.className).toContain('deck-zoom-body')
    expect(body.closest('[data-zoom-screen="table"]')).toBe(frame())
    expect(screen.getByTestId('deck-zoom').closest('.deck-zoom-body')).toBeNull()
    expect(screen.queryByTestId('deck-zoom-fit')).toBeNull()
    for (let press = 0; press < 3; press += 1) fireEvent.click(screen.getByTestId('deck-zoom-out'))
    expect(frame().getAttribute('data-zoom-detail')).toBe('compact')
    for (let press = 0; press < 3; press += 1) fireEvent.click(screen.getByTestId('deck-zoom-out'))
    expect(frame().getAttribute('data-zoom-detail')).toBe('dots')
  })
})

describe('the stylesheets', () => {
  const css = (name) => readFileSync(resolve(import.meta.dirname, `../../../src/features/deck/${name}`), 'utf-8')

  it('draw the sizes of each screen from the zoom, with a floor under each so that a mark is never lost', () => {
    expect(css('Gantt.css')).toContain('--gantt-title: max(44px, calc(268px * var(--deck-zoom, 1)))')
    expect(css('Gantt.css')).toContain('height: max(3px, calc(14px * var(--deck-zoom, 1)))')
    expect(css('Kanban.css')).toContain('zoom: var(--deck-zoom, 1)')
    expect(css('Week.css')).toContain('height: calc(var(--deck-week-slot-px, 18px) * var(--deck-zoom, 1))')
    expect(css('Week.css')).toContain('width: max(100%, calc(var(--deck-week-day-px) * 7 * var(--deck-zoom, 1) + var(--deck-week-axis-px)))')
  })

  it('leave the words of a screen that is too small for them out, and keep the boxes and what a press on them opens', () => {
    expect(css('Gantt.css')).toContain('.deck-gantt[data-zoom-detail="dots"] .deck-gantt-tag')
    expect(css('Kanban.css')).toContain('.deck-kanban[data-zoom-detail="dots"] .deck-kanban-facts')
    expect(css('Week.css')).toContain('.deck-week-calendar[data-zoom-detail="dots"] .fc-event-title')
    expect(css('Week.css')).toContain('.deck-week-calendar[data-zoom-detail="dots"] .fc-event { min-height: 5px; }')
    expect(css('Week.css')).toContain('.deck-week-calendar[data-zoom-detail="dots"] .fc-timegrid-slot { font-size: 0; line-height: 0; }')
    expect(css('Week.css')).toContain('.deck-week-calendar[data-zoom-detail="dots"] .fc-timegrid-slot-label-cushion { display: block; height: 0;')
  })

  it('draw the part of a screen of words under its heading with CSS zoom, and keep the title of a row where the words are too small for the rest', () => {
    expect(css('Zoom.css')).toContain('.deck-zoom-body { zoom: var(--deck-zoom, 1);')
    expect(css('table/Table.css')).toContain('.deck-zoom-pane[data-zoom-screen="table"][data-zoom-detail="dots"] .deck-table-cell:not([data-column="name"])')
    expect(css('table/Table.css')).toContain('--deck-table-template: 24px minmax(0, 1fr) !important')
    // the one column asks for no width of the columns it does not draw (or the table would be sent sideways)
    expect(css('table/Table.css')).toContain('--deck-table-min: 0 !important')
    expect(css('YourTurn.css')).toContain('.deck-zoom-pane[data-zoom-screen="turn"][data-zoom-detail="dots"] .deck-turn-table .deck-table-cell:not([data-column="name"])')
    expect(css('YourTurn.css')).toContain('.deck-zoom-pane[data-zoom-screen="turn"][data-zoom-detail="dots"] .deck-turn-table { --deck-table-template: 24px minmax(0, 1fr) !important; --deck-table-min: 0 !important; }')
    expect(css('pages/Page.css')).toContain('.deck-zoom-pane[data-zoom-screen="page"][data-zoom-detail="dots"] .deck-page-facts')
  })

  it('leave the words out only by the zoom of the screen they stand in, not by the zoom of a page round it (the table under a page keeps its own)', () => {
    for (const name of ['table/Table.css', 'Board.css', 'YourTurn.css', 'pages/Page.css']) {
      expect(css(name)).not.toMatch(/\.deck-zoom-pane\[data-zoom-detail=/)
    }
  })

  it('take the pinch from the browser (so that it does not zoom the page) and leave one finger to scroll', () => {
    expect(css('Zoom.css')).toContain('.deck-zoomable { touch-action: pan-x pan-y; }')
    expect(css('Week.css')).toContain('.deck-week-calendar { touch-action: pan-x pan-y; }')
  })
})
