// The bar of one row of the gantt: the days it runs over and where they fall among the days the chart shows (cut at its edges). No screen,
// no request.

import { daysBetween } from './ganttRange.js'

const NO_BAR_STATES = new Set(['someday', 'cancelled'])
// A cancelled row has a bar, drawn pale, when done and cancelled rows are asked for.
const NO_BAR_STATES_SHOWING_CLOSED = new Set(['someday'])

const dayOf = (moment) => (typeof moment === 'string' ? moment.slice(0, 10) : '')

/**
 * The days a row's bar runs over: it starts on the day it started, else the day it is planned to start, else the day it was made; it
 * ends on its due day, else its deadline; with neither it is the one day it starts on. The earlier of the two is the start. A row put
 * away (someday) has no bar, nor has a cancelled one unless `showClosed`.
 * `hasStartDay` and `hasEndDay` say the first and the last day are the row's own (started or planned, due or deadline) and not the day it was
 * made: a line of dependence may call a row too early only by days that are not a guess.
 * @param {{ showClosed?: boolean }} [options]
 * @returns {{ start: string, end: string, isPoint: boolean, hasStartDay: boolean, hasEndDay: boolean, deadline: string | null } | null} null for a row with no bar
 */
export function spanOf(item, { showClosed = false } = {}) {
  if ((showClosed ? NO_BAR_STATES_SHOWING_CLOSED : NO_BAR_STATES).has(item.state)) return null
  const first = item.start_actual || item.start_planned || dayOf(item.created_at)
  const last = item.due || item.deadline || first
  if (!first && !last) return null
  const [start, end] = (first || last) <= last ? [first || last, last] : [last, first]
  return { start, end, isPoint: start === end, hasStartDay: !!(item.start_actual || item.start_planned), hasEndDay: !!(item.due || item.deadline), deadline: item.deadline || null }
}

/** The span that covers every span of `spans` (the least start to the greatest end), null when there is none. */
export function coverOf(spans, deadline = null) {
  const found = spans.filter(Boolean)
  if (found.length === 0) return null
  const start = found.map((span) => span.start).sort()[0]
  const end = found.map((span) => span.end).sort().at(-1)
  return { start, end, isPoint: start === end, hasStartDay: false, hasEndDay: false, deadline }
}

/**
 * Where a span falls among the days of the range. `from` and `to` are the places of its first and last day, held inside the range;
 * `cutBefore` and `cutAfter` say the bar goes on past the range's edge. A span wholly outside has `edge` (`before` or `after`); the
 * deadline's place is given whenever it is inside the range.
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
