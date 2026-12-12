// @vitest-environment jsdom
//
// The week's grid folds a day's events past three into "+N more", so a day with many rows due cannot push the hours out of the grid.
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
