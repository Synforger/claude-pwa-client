// @vitest-environment jsdom
//
// The week's grid folds a day's events past three into "+N more", so a day with many rows due cannot push the hours out of the grid; it draws one day
// for the today view, from seven in the morning to ten at night, and says the day it shows each time it moves.
// FullCalendar's drawing is tried in a browser (the screens' pictures); here the grid names the options it hands to FullCalendar.
import { describe, it, expect, afterEach, vi } from 'vitest'
import { render, cleanup } from '@testing-library/react'

const made = vi.hoisted(() => ({ options: [] }))
vi.mock('@fullcalendar/core', () => ({
  Calendar: class {
    constructor(_host, options) { made.options.push(options) }
    render() {}
    destroy() {}
    removeAllEventSources() {}
    addEventSource() {}
  },
}))

import WeekGrid from '../../../src/features/deck/WeekGrid.jsx'

afterEach(() => {
  cleanup()
  made.options.length = 0
})

const RANGE = { start: new Date(2026, 11, 7), end: new Date(2027, 0, 11) }

describe('the all-day row', () => {
  it('folds a day past three events into "+N more"', () => {
    render(<WeekGrid events={[]} range={RANGE} />)
    expect(made.options.at(-1).dayMaxEvents).toBe(3)
  })
})

describe('the week', () => {
  it('is seven days by the hour whatever the width: no view of three days, no list, and the days headed by a short form that fits seven in a phone', () => {
    render(<WeekGrid events={[]} range={RANGE} onDay={() => {}} />)
    const options = made.options.at(-1)
    expect(options.initialView).toBe('timeGridWeek')
    expect(Object.keys(options.views)).toEqual(['timeGridWeek'])
    expect(options.plugins).toHaveLength(1)
    expect(options.headerToolbar).toEqual({ left: 'prev,next today', center: 'title', right: '' })
    expect(options.views.timeGridWeek.dayHeaderFormat).toEqual({ weekday: 'short', day: 'numeric' })
  })
})

describe('the one day of the today view', () => {
  it('opens as one day by the hour, from 7:00 to 22:00, with the buttons of a day and no switch of views', () => {
    render(<WeekGrid events={[]} range={RANGE} oneDay onDay={() => {}} />)
    const options = made.options.at(-1)
    expect([options.initialView, options.slotMinTime, options.slotMaxTime]).toEqual(['timeGridDay', '07:00:00', '22:00:00'])
    expect(options.headerToolbar).toEqual({ left: 'prev,next today', center: 'title', right: '' })
  })

})

describe('the day it shows', () => {
  it('is said to the latest function given as a local day, without the grid being built again', () => {
    const first = vi.fn()
    const second = vi.fn()
    const { rerender } = render(<WeekGrid events={[]} range={RANGE} onDay={first} />)
    rerender(<WeekGrid events={[]} range={RANGE} onDay={second} />)
    expect(made.options).toHaveLength(1)
    made.options[0].datesSet({ view: { currentStart: new Date(2026, 11, 14), currentEnd: new Date(2026, 11, 17) } })
    expect(first).not.toHaveBeenCalled()
    expect(second).toHaveBeenCalledWith('2026-12-14')
  })
})
