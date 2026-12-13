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
  it.each([[false, 'seven days'], [true, 'three days']])('folds a day past three events into "+N more" (narrow: %s, %s)', (narrow) => {
    render(<WeekGrid events={[]} range={RANGE} narrow={narrow} />)
    expect(made.options.at(-1).dayMaxEvents).toBe(3)
  })
})

describe('the one day of the today view', () => {
  it('opens as one day by the hour, from 7:00 to 22:00, with the buttons of a day and no switch of views', () => {
    render(<WeekGrid events={[]} range={RANGE} narrow={false} oneDay onDay={() => {}} />)
    const options = made.options.at(-1)
    expect([options.initialView, options.slotMinTime, options.slotMaxTime]).toEqual(['timeGridDay', '07:00:00', '22:00:00'])
    expect(options.headerToolbar).toEqual({ left: 'prev,next today', center: 'title', right: '' })
  })

  it('stays one day when the screen is narrow, where the week is three days', () => {
    render(<WeekGrid events={[]} range={RANGE} narrow oneDay onDay={() => {}} />)
    expect(made.options.at(-1).initialView).toBe('timeGridDay')
    cleanup()
    render(<WeekGrid events={[]} range={RANGE} narrow onDay={() => {}} />)
    expect(made.options.at(-1).initialView).toBe('threeDays')
  })
})

describe('the day it shows', () => {
  it('is said to the latest function given as a local day with how many days the grid shows, without the grid being built again', () => {
    const first = vi.fn()
    const second = vi.fn()
    const { rerender } = render(<WeekGrid events={[]} range={RANGE} narrow={false} onDay={first} />)
    rerender(<WeekGrid events={[]} range={RANGE} narrow={false} onDay={second} />)
    expect(made.options).toHaveLength(1)
    made.options[0].datesSet({ view: { currentStart: new Date(2026, 11, 14), currentEnd: new Date(2026, 11, 17) } })
    expect(first).not.toHaveBeenCalled()
    expect(second).toHaveBeenCalledWith('2026-12-14', 3)
  })
})
