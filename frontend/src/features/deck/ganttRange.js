// The days the gantt shows for each width the operator picks (a week, a month, three months, half a year, a year): where the chart
// starts, how many days it holds, which days carry a date on the axis, and how wide a day is drawn. No screen, no request.

import { addDays } from './todayData.js'

const DAY_MS = 86_400_000

/**
 * The widths in the order of the switch. `before` is how many days before today the chart opens on; `tick` is which days carry a date
 * over them (every day, each Monday, each first of a month); `dayPx` is the least a day is drawn wide, so a narrow screen scrolls
 * sideways where the days do not fit.
 */
export const WIDTHS = {
  week: { days: 7, before: 1, tick: 'day', dayPx: 56 },
  month: { days: 31, before: 3, tick: 'week', dayPx: 20 },
  quarter: { days: 91, before: 7, tick: 'week', dayPx: 8 },
  half: { days: 182, before: 14, tick: 'month', dayPx: 4 },
  year: { days: 365, before: 28, tick: 'month', dayPx: 2 },
}

// The height of a row of the chart in pixels (the CSS's `--gantt-row` is this).
export const GANTT_ROW_PX = 28
// The least a bar that fades away (a row with a start day and no end) is drawn long in pixels: a day is as narrow as 2 px on the year, and it is still seen.
export const OPEN_BAR_MIN_PX = 28

export const WIDTH_NAMES = Object.keys(WIDTHS)
export const DEFAULT_WIDTH = 'quarter'

export const daysBetween = (from, to) => Math.round((Date.parse(`${to}T00:00:00Z`) - Date.parse(`${from}T00:00:00Z`)) / DAY_MS)

/**
 * @param {string} today YYYY-MM-DD
 * @param {keyof typeof WIDTHS} width
 * @returns {{ width: string, start: string, end: string, days: string[], todayAt: number, tick: 'day' | 'week' | 'month', dayPx: number }}
 *   the days the chart shows, `todayAt` the place of today among them
 */
export function rangeOf(today, width = DEFAULT_WIDTH) {
  const { days: count, before, tick, dayPx } = WIDTHS[width]
  const start = addDays(today, -before)
  const days = Array.from({ length: count }, (_, at) => addDays(start, at))
  return { width, start, end: days[count - 1], days, todayAt: before, tick, dayPx }
}

/** Whether `day` (YYYY-MM-DD) carries a date over it on an axis whose dates are `tick`. */
export function isTick(day, tick) {
  if (tick === 'day') return true
  if (tick === 'week') return new Date(`${day}T00:00:00Z`).getUTCDay() === 1
  return day.endsWith('-01')
}
