// @vitest-environment jsdom
//
// The month's grid hands FullCalendar a month of cells (the weeks the month has) on a wide screen and the month as a list on a narrow one, and says
// which days it shows each time it moves. FullCalendar's drawing is tried in a browser (the screens' pictures).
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

import MonthGrid from '../../../src/features/deck/MonthGrid.jsx'

afterEach(() => {
  cleanup()
  made.options.length = 0
})

describe('the month\'s grid', () => {
  it.each([[false, 'dayGridMonth'], [true, 'listMonth']])('opens as cells on a wide screen and a list on a narrow one (narrow: %s → %s)', (narrow, view) => {
    render(<MonthGrid events={[]} narrow={narrow} onRange={() => {}} />)
    expect(made.options.at(-1).initialView).toBe(view)
    expect(made.options.at(-1).fixedWeekCount).toBe(false)
  })

  it('says the days it shows, to the latest function given, without being built again', () => {
    const first = vi.fn()
    const second = vi.fn()
    const { rerender } = render(<MonthGrid events={[]} narrow={false} onRange={first} />)
    rerender(<MonthGrid events={[]} narrow={false} onRange={second} />)
    expect(made.options).toHaveLength(1)
    const range = { start: new Date(2026, 10, 30), end: new Date(2027, 0, 4) }
    made.options[0].datesSet({ ...range, view: { currentStart: new Date(2026, 11, 1) } })
    expect(first).not.toHaveBeenCalled()
    expect(second).toHaveBeenCalledWith(range)
  })

  it('says the month it shows, by the first day of it, to the latest function given', () => {
    const onDay = vi.fn()
    render(<MonthGrid events={[]} narrow={false} onRange={() => {}} onDay={onDay} />)
    made.options[0].datesSet({ start: new Date(2026, 10, 30), end: new Date(2027, 0, 4), view: { currentStart: new Date(2026, 11, 1) } })
    expect(onDay).toHaveBeenCalledWith('2026-12-01')
  })

  it('stands a ⟳ button in the toolbar only with a function to reload by', () => {
    const { rerender } = render(<MonthGrid events={[]} narrow={false} onRange={() => {}} />)
    expect(made.options.at(-1).headerToolbar.right).toBe('')
    rerender(<MonthGrid events={[]} narrow={false} onRange={() => {}} onReload={() => {}} />)
    expect(made.options.at(-1).headerToolbar.right).toBe('reload')
  })
})
