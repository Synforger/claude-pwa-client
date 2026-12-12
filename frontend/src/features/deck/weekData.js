// What the week's grid draws, worked out from the events the backend gives and the rows with a day. No screen, no request.

import { isInScope, tierResolver } from './tierId.js'

// How many weeks are read: the week before this one, this one and the three after it. The backend allows 62 days at most.
const WEEKS_BEFORE = 1
const WEEKS_READ = 5
const WEEK_DAYS = 7
const MONDAY = 1
// An event of a calendar that has no color of its own is drawn in the screen's accent color.
const NO_COLOR = '#7c6fff'
// Above this lightness (0 to 1) a color takes black text, at or below it white.
const LIGHT_FROM = 0.6
const COLOR_LATE = '#e5534b'
const COLOR_DOING = '#7c6fff'
const COLOR_TASK = '#4a5568'
const COLOR_DEADLINE = '#c2410c'
const TASK_LEVELS = new Set(['task', 'subtask'])
const TASK_STATES = new Set(['todo', 'doing', 'waiting'])

/** From the Monday of the week before this one to five weeks later, at the start of a day, in the device's time. */
export function rangeFrom(now) {
  const sinceMonday = (now.getDay() - MONDAY + WEEK_DAYS) % WEEK_DAYS
  const start = new Date(now.getFullYear(), now.getMonth(), now.getDate() - sinceMonday - WEEKS_BEFORE * WEEK_DAYS)
  const end = new Date(start.getFullYear(), start.getMonth(), start.getDate() + WEEKS_READ * WEEK_DAYS)
  return { start, end }
}

/** Black or white, whichever reads on `color` (`#rrggbb`). */
export function textColorOn(color) {
  const [red, green, blue] = [1, 3, 5].map((at) => parseInt(color.slice(at, at + 2), 16) / 255)
  return 0.299 * red + 0.587 * green + 0.114 * blue > LIGHT_FROM ? '#111111' : '#ffffff'
}

const colored = (color) => ({ backgroundColor: color, borderColor: color, textColor: textColorOn(color) })

/** The events of the calendars as FullCalendar takes them; `noTitle` names an event that has no title. */
export function toGridEvents(events, noTitle) {
  return events.map((event) => ({
    id: event.id,
    title: event.title || noTitle,
    start: event.start,
    end: event.end,
    allDay: event.all_day,
    ...colored(event.color || NO_COLOR),
  }))
}

/**
 * The rows with a day as all-day events: a task on its due day (red when the day is past, the accent color when it is being done),
 * and on its deadline too when that is another day. Rows that are done, cancelled, provisional or put away are left out.
 * @param {import('./boardData.js').Book[]} books
 * @param {string} today YYYY-MM-DD
 * @param {{ deadlinePrefix: string, scope?: import('./tierId.js').Tier | null }} options `scope` keeps the rows of that tier and the tiers below it (all rows when null)
 */
export function toTaskEvents(books, today, { deadlinePrefix, scope = null }) {
  const events = []
  for (const book of books) {
    const tierOf = tierResolver(book.items)
    for (const item of book.items) {
      if (!TASK_LEVELS.has(item.level) || !TASK_STATES.has(item.state)) continue
      if (scope && !isInScope(tierOf(item), scope)) continue
      if (item.due) {
        const color = item.due < today ? COLOR_LATE : item.state === 'doing' ? COLOR_DOING : COLOR_TASK
        events.push({ id: `task:${book.name}:${item.id}`, title: item.title, start: item.due, allDay: true, classNames: ['deck-week-task'], ...colored(color) })
      }
      if (item.deadline && item.deadline !== item.due) {
        events.push({ id: `deadline:${book.name}:${item.id}`, title: `${deadlinePrefix}${item.title}`, start: item.deadline, allDay: true, classNames: ['deck-week-task'], ...colored(COLOR_DEADLINE) })
      }
    }
  }
  return events
}
