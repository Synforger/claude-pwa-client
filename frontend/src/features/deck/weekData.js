// What the week and the month draw, worked out from the events the backend gives and the rows with a day. No screen, no request.

import { isHiddenProvisional } from './boardData.js'
import { isOnCalendar } from './calendarRows.js'
import { isEstimateDue } from './dueKind.js'
import { rowMatcher } from './rowScope.js'
import { tierResolver } from './tierId.js'

// How many weeks are read: the week before this one, this one and the three after it. The backend allows 62 days at most.
const WEEKS_BEFORE = 1
const WEEKS_READ = 5
const WEEK_DAYS = 7
const MONDAY = 1
// An event of a calendar that has no color of its own is drawn in a neutral slate, so that no level's colour is taken for an event.
const NO_COLOR = '#3a4254'
// Above this lightness (0 to 1) a color takes black text, at or below it white.
const LIGHT_FROM = 0.6
// The colours of the five levels (every level a row can have: a row of a level that is missing here has no colour for its day and stops the screen), the same as the ones Board.css sets for the name tags and the lines of the list (FullCalendar takes a colour as a
// value, not as a variable). Red is only for a day that has passed and a deadline.
export const LEVEL_COLORS = { goal: '#e0b341', milestone: '#e0679d', project: '#4fa3e0', task: '#3fb27f', subtask: '#a79ccf' }
const COLOR_RED = '#e5534b'
const DONE_STATES = new Set(['done', 'cancelled'])
const STATE_SIGNS = { doing: '▶ ', waiting: '\u23F8\uFE0E ', review: '◎ ', done: '✓ ', provisional: '仮 ' }

/** From the Monday of the week before this one to five weeks later, at the start of a day, in the device's time. */
export function rangeFrom(now) {
  const sinceMonday = (now.getDay() - MONDAY + WEEK_DAYS) % WEEK_DAYS
  const start = new Date(now.getFullYear(), now.getMonth(), now.getDate() - sinceMonday - WEEKS_BEFORE * WEEK_DAYS)
  const end = new Date(start.getFullYear(), start.getMonth(), start.getDate() + WEEKS_READ * WEEK_DAYS)
  return { start, end }
}

/**
 * The rows of the grid a month needs: from the Monday on or before the 1st to the Monday after the last day's week, at the start of a day.
 * It is what the month's grid shows when it does not pad the month to six weeks, and never more than six weeks.
 */
export function monthRange(day) {
  const first = new Date(day.getFullYear(), day.getMonth(), 1)
  const next = new Date(day.getFullYear(), day.getMonth() + 1, 1)
  const start = new Date(first.getFullYear(), first.getMonth(), first.getDate() - ((first.getDay() - MONDAY + WEEK_DAYS) % WEEK_DAYS))
  const end = new Date(next.getFullYear(), next.getMonth(), next.getDate() + ((MONDAY - next.getDay() + WEEK_DAYS) % WEEK_DAYS))
  return { start, end }
}

/** Black or white, whichever reads on `color` (`#rrggbb`). */
export function textColorOn(color) {
  const [red, green, blue] = [1, 3, 5].map((at) => parseInt(color.slice(at, at + 2), 16) / 255)
  return 0.299 * red + 0.587 * green + 0.114 * blue > LIGHT_FROM ? '#111111' : '#ffffff'
}

const colored = (color) => ({ backgroundColor: color, borderColor: color, textColor: textColorOn(color) })

/**
 * The events of the calendars as FullCalendar takes them; `noTitle` names an event that has no title. `tagOf` gives the small tag of an event's book
 * (null for no tag), so that events of several books stand apart. An id carries its book, since two books may keep an event under the same id.
 * @param {Array<{ id: string, book?: string, color: string | null, title: string, start: string, end: string, all_day: boolean }>} events
 * @param {string} noTitle
 * @param {(book: string) => string | null} [tagOf]
 */
export function toGridEvents(events, noTitle, tagOf = () => null) {
  return events.map((event) => ({
    id: `${event.book ?? ''}:${event.id}`,
    title: event.title || noTitle,
    start: event.start,
    end: event.end,
    allDay: event.all_day,
    extendedProps: { tag: event.book ? tagOf(event.book) : null, calendarEvent: event },
    ...colored(event.color || NO_COLOR),
  }))
}

const NO_NOTE = () => ''

const isLate = (item, today) => !!item.due && item.due < today && !DONE_STATES.has(item.state)

/** The row an event stands for, as pressing it names it: its book and id, and for a row of another machine that machine and the page of the row there (`openRow`). */
const rowOf = (book, item) => (item.machine ? { book, id: item.id, machine: item.machine, open_url: item.open_url } : { book, id: item.id })

/** The classes of an event of a row: its level, and the state that changes how it is drawn. */
const classesOf = (item, today) => [
  'deck-week-task',
  `deck-week-task-${item.level}`,
  ...(item.state === 'provisional' ? ['deck-week-task-provisional'] : []),
  ...(item.state === 'done' ? ['deck-week-task-done'] : []),
  ...(isLate(item, today) ? ['deck-week-task-late'] : []),
]

/** The classes of the event of a due day: the row's own, and `deck-week-task-estimate` when the day follows nothing, so that it is drawn pale and dashed. */
const dueClassesOf = (item, today) => [...classesOf(item, today), ...(isEstimateDue(item) ? ['deck-week-task-estimate'] : [])]

/** A day of a row in its level's colour (red when the day has passed, an outline when the row is awaiting confirmation). */
function dueEvent(book, item, today, dueNote) {
  const color = LEVEL_COLORS[item.level]
  const base = { id: `task:${book}:${item.id}`, extendedProps: { row: rowOf(book, item), dueNote: dueNote(item) }, title: `${STATE_SIGNS[item.state] || ''}${item.title}`, start: item.due, allDay: true, classNames: dueClassesOf(item, today) }
  if (isLate(item, today)) return { ...base, ...colored(COLOR_RED) }
  if (item.state === 'provisional') return { ...base, backgroundColor: 'transparent', borderColor: color, textColor: color }
  return { ...base, ...colored(color) }
}

/** The deadline of a row: a red outline, the flag in front. */
const deadlineEvent = (book, item, today, prefix) => ({
  id: `deadline:${book}:${item.id}`,
  extendedProps: { row: rowOf(book, item) },
  title: `${prefix}${item.title}`,
  start: item.deadline,
  allDay: true,
  classNames: [...classesOf(item, today), 'deck-week-task-deadline'],
  backgroundColor: 'transparent',
  borderColor: COLOR_RED,
  textColor: COLOR_RED,
})

/**
 * The days of the rows as all-day events: a row on its due day in the colour of its level (the sign of its state in front of the title, red when
 * the day is past) and on its deadline too when that is another day, a red outline with a flag. A standing row and a cancelled one are left out.
 * @param {import('./boardData.js').Book[]} books
 * @param {string} today YYYY-MM-DD
 * @param {{ deadlinePrefix: string, tier?: import('./tierId.js').Tier | null, showProvisional?: boolean, dueNote?: (item: object) => string }} options `dueNote` gives the words of how sure a due day is (what a
 *   sure day follows, that an estimate is one), which the event carries for its tooltip; `tier` keeps the rows of that tier and the tiers
 *   below it (all rows when null),
 *   `showProvisional` the provisional rows too
 */
export function toTaskEvents(books, today, { deadlinePrefix, tier = null, showProvisional = false, dueNote = NO_NOTE }) {
  const events = []
  for (const book of books) {
    const cut = rowMatcher(tier, tierResolver(book.items))
    for (const item of book.items) {
      if (!isOnCalendar(item) || isHiddenProvisional(item, showProvisional) || (cut && !cut(item))) continue
      if (item.due) events.push(dueEvent(book.name, item, today, dueNote))
      if (item.deadline && item.deadline !== item.due) events.push(deadlineEvent(book.name, item, today, deadlinePrefix))
    }
  }
  return events
}
