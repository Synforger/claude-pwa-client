// The bar of one row of the gantt: the days it runs over and where they fall among the days the chart shows (cut at its edges). No screen,
// no request.

import { OPEN_BAR_MIN_PX, daysBetween } from './ganttRange.js'

const NO_BAR_STATES = new Set(['someday', 'cancelled'])
// A cancelled row has a bar, drawn pale, when cancelled rows are asked for.
const NO_BAR_STATES_SHOWING_CANCELLED = new Set(['someday'])

const hiddenStates = (showCancelled) => (showCancelled ? NO_BAR_STATES_SHOWING_CANCELLED : NO_BAR_STATES)

/** The first and the last day a row has of its own: the day it started, else the day it is planned to start; its due day, else its deadline. Either may be empty. */
const daysOf = (item) => ({ first: item.start_actual || item.start_planned || '', last: item.due || item.deadline || '' })

/**
 * The days a row's bar runs over, and the shape they make: `bar` for a row with both a start and an end, a `diamond` for a row with an end only (its due day,
 * else its deadline), `open` for a row with a start only (a bar that fades away to the right, as its end is not decided; it is drawn from the start up to today,
 * or on the start day alone when that is after today). A row with neither has no bar (see `isUndated`), nor has a row put away (someday) or a cancelled one
 * unless `showCancelled`. The day a row was made is not a day of its own and is never drawn. For `bar` the earlier of the two is the start.
 * `start` and `end` are the days the row names: for a diamond and an open bar both are the one day it names.
 * `hasStartDay` and `hasEndDay` say the row has a start and an end of its own: a line of dependence may call a row too early only by days that are not a guess.
 * `endIsDue` says the end is the due day and not the deadline, which the diamond's tag names.
 * @param {{ showCancelled?: boolean }} [options]
 * @returns {{ shape: 'bar' | 'diamond' | 'open', start: string, end: string, isPoint: boolean, hasStartDay: boolean, hasEndDay: boolean, endIsDue: boolean, deadline: string | null } | null} null for a row with no bar
 */
export function spanOf(item, { showCancelled = false } = {}) {
  if (hiddenStates(showCancelled).has(item.state)) return null
  const { first, last } = daysOf(item)
  if (!first && !last) return null
  const base = { hasStartDay: !!first, hasEndDay: !!last, endIsDue: !!item.due, deadline: item.deadline || null }
  if (!first) return { ...base, shape: 'diamond', start: last, end: last, isPoint: false }
  if (!last) return { ...base, shape: 'open', start: first, end: first, isPoint: false }
  const [start, end] = first <= last ? [first, last] : [last, first]
  return { ...base, shape: 'bar', start, end, isPoint: start === end }
}

/** Whether a row that would have a bar has no day at all, so it is drawn with no bar and a tag that says so. */
export function isUndated(item, { showCancelled = false } = {}) {
  const { first, last } = daysOf(item)
  return !hiddenStates(showCancelled).has(item.state) && !first && !last
}

/** The span that covers every span of `spans` (the least start to the greatest end), null when there is none. */
export function coverOf(spans, deadline = null) {
  const found = spans.filter(Boolean)
  if (found.length === 0) return null
  const start = found.map((span) => span.start).sort()[0]
  const end = found.map((span) => span.end).sort().at(-1)
  return { shape: 'bar', start, end, isPoint: start === end, hasStartDay: false, hasEndDay: false, endIsDue: false, deadline }
}

/**
 * Where a span falls among the days of the range. `from` and `to` are the places of its first and last day (of an `open` span, the first day and today, or the
 * first day alone when it is after today, and never fewer days than `OPEN_BAR_MIN_PX` takes at the least width of a day), held inside the range;
 * `cutBefore` and `cutAfter` say the bar goes on past the range's edge. A span wholly outside has `edge` (`before` or `after`); the
 * deadline's place is given whenever it is inside the range. `tagSide` is the side of the shape its tag stands on: to the right, unless the shape is in the
 * right half of the days, where there is no room and the tag stands to the left.
 * @returns {{ edge: 'before' | 'after' | null, from: number, to: number, cutBefore: boolean, cutAfter: boolean, deadlineAt: number | null, tagSide: 'before' | 'after' }}
 */
export function placeBar(span, range) {
  const lastAt = range.days.length - 1
  const from = daysBetween(range.start, span.start)
  const to = span.shape === 'open' ? Math.max(from + Math.ceil(OPEN_BAR_MIN_PX / range.dayPx) - 1, range.todayAt) : daysBetween(range.start, span.end)
  const deadlineAt = span.deadline ? daysBetween(range.start, span.deadline) : null
  const edge = to < 0 ? 'before' : from > lastAt ? 'after' : null
  return {
    edge,
    from: Math.max(from, 0),
    to: Math.min(to, lastAt),
    cutBefore: from < 0,
    cutAfter: to > lastAt,
    deadlineAt: deadlineAt !== null && deadlineAt >= 0 && deadlineAt <= lastAt ? deadlineAt : null,
    tagSide: Math.min(to, lastAt) * 2 >= range.days.length ? 'before' : 'after',
  }
}
