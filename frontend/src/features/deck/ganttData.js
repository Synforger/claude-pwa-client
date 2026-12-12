// The bars of the gantt: a task's start and end days, where they fall in the days the chart shows (cut at its edges), and the tasks
// grouped by the project they stand in. No screen, no request.

import { addDays } from './todayData.js'

// The chart opens on the days before today and after it.
export const DAYS_BEFORE = 7
export const DAYS_AFTER = 35

const DAY_MS = 86_400_000
const NO_BAR_STATES = new Set(['someday', 'cancelled'])
// A cancelled task has a bar, drawn pale, when done and cancelled rows are asked for.
const NO_BAR_STATES_SHOWING_CLOSED = new Set(['someday'])

const dayOf = (moment) => (typeof moment === 'string' ? moment.slice(0, 10) : '')

const daysBetween = (from, to) => Math.round((Date.parse(`${to}T00:00:00Z`) - Date.parse(`${from}T00:00:00Z`)) / DAY_MS)

/** @returns {{ start: string, end: string, days: string[], todayAt: number }} the days the chart shows, `todayAt` the place of today among them */
export function rangeOf(today) {
  const start = addDays(today, -DAYS_BEFORE)
  const days = Array.from({ length: DAYS_BEFORE + DAYS_AFTER + 1 }, (_, at) => addDays(start, at))
  return { start, end: days[days.length - 1], days, todayAt: DAYS_BEFORE }
}

/** Whether `day` (YYYY-MM-DD) is a Monday: a week's first day, where the chart's axis names a date. */
export const isMonday = (day) => new Date(`${day}T00:00:00Z`).getUTCDay() === 1

/**
 * The days a task's bar runs over: it starts on the day it started, else the day it is planned to start, else the day it was made; it
 * ends on its due day, else its deadline; with neither it is the one day it starts on. The earlier of the two is the start.
 * @returns {{ start: string, end: string, isPoint: boolean, deadline: string | null } | null} null for a row with no day at all
 */
export function spanOf(item) {
  const first = item.start_actual || item.start_planned || dayOf(item.created_at)
  const last = item.due || item.deadline || first
  if (!first && !last) return null
  const [start, end] = (first || last) <= last ? [first || last, last] : [last, first]
  return { start, end, isPoint: start === end, deadline: item.deadline || null }
}

/**
 * Where a span falls among the days of the range. `from` and `to` are the places of its first and last day, held inside the range;
 * `cutBefore` and `cutAfter` say the bar goes on past the range's edge. A span wholly outside has `edge` (`before` or `after`) and no
 * `from`; the deadline's place is given whenever it is inside the range.
 * @returns {{ edge: 'before' | 'after' | null, from: number, to: number, cutBefore: boolean, cutAfter: boolean, deadlineAt: number | null }}
 */
export function placeBar(span, range) {
  const lastAt = range.days.length - 1
  const from = daysBetween(range.start, span.start)
  const to = daysBetween(range.start, span.end)
  const deadlineAt = span.deadline ? daysBetween(range.start, span.deadline) : null
  const edge = to < 0 ? 'before' : from > lastAt ? 'after' : null
  return {
    edge,
    from: Math.max(from, 0),
    to: Math.min(to, lastAt),
    cutBefore: from < 0,
    cutAfter: to > lastAt,
    deadlineAt: deadlineAt !== null && deadlineAt >= 0 && deadlineAt <= lastAt ? deadlineAt : null,
  }
}

/**
 * @param {import('./taskEntries.js').TaskEntry[]} entries the tasks, in the order the list draws them
 * @param {string} today YYYY-MM-DD
 * @param {{ showClosed?: boolean }} [options] `showClosed` draws the cancelled tasks and keeps the done ones that lie outside the days (an arrow at the edge)
 * @returns {{ range: ReturnType<typeof rangeOf>, groups: { key: string, project: import('./boardData.js').Item | null, book: string,
 *   rows: ({ key: string, span: NonNullable<ReturnType<typeof spanOf>>, bar: ReturnType<typeof placeBar> } & import('./taskEntries.js').TaskEntry)[] }[] }}
 *   a group for each project (its tasks one row each, in the order of the list); a task put away or cancelled has no bar, and a done task
 *   whose bar lies wholly outside the range is left out (an open task keeps its row, with an arrow at the edge)
 */
export function ganttGroups(entries, today, { showClosed = false } = {}) {
  const range = rangeOf(today)
  const noBar = showClosed ? NO_BAR_STATES_SHOWING_CLOSED : NO_BAR_STATES
  const groups = new Map()
  for (const entry of entries) {
    const { item, project, book } = entry
    const span = noBar.has(item.state) ? null : spanOf(item)
    if (!span) continue
    const bar = placeBar(span, range)
    if (item.state === 'done' && bar.edge && !showClosed) continue
    const key = `${book}:${project ? project.id : 'none'}`
    if (!groups.has(key)) groups.set(key, { key, project, book, rows: [] })
    groups.get(key).rows.push({ ...entry, key: `${book}:${item.id}`, span, bar })
  }
  return { range, groups: [...groups.values()] }
}
