// What a page and a sheet say besides their rows, read from the rows: the rows below a page, what is moving and waiting among them, which rows have questions to read from the questions table's door, and a
// timeline cut into days. No screen, no request. Used by `useFeed.js`, `PageTimeline.jsx`, `PageNow.jsx`, `PageQuestions.jsx` and `SheetQuestions.jsx`.

import { dayOfTime, fullDayOfTime } from '../doneDay.js'
import { descendantsOf, projectsOfMilestone } from './pageTree.js'

/** How many entries the timeline shows before "Earlier ›". */
export const TIMELINE_SHOWN = 5

/** The rows below a page, from which its timeline and its questions are made. */
export function rowsBelow(page, book) {
  const row = book.items.find((item) => item.id === page.id)
  if (!row) return []
  if (page.kind === 'milestone') return projectsOfMilestone(book, row).flatMap((project) => descendantsOf(book.items, project.id))
  return descendantsOf(book.items, row.id)
}

/**
 * What is moving and what waits below a page, for the head of its timeline: each task that is doing with its next step or in review with its reviewer, and the tasks that wait, each with whom it waits for and the day to look again.
 * @returns {{ doing: object[], waiting: object[] }} `doing` holds the tasks in review after the ones that are doing
 */
export function nowFromRows(page, book) {
  const tasks = rowsBelow(page, book).filter((row) => row.level === 'task')
  return { doing: [...tasks.filter((row) => row.state === 'doing'), ...tasks.filter((row) => row.state === 'review')], waiting: tasks.filter((row) => row.state === 'waiting') }
}

/** Whether a row shows a question in its own fields (a row shows the last question it asked there), so the questions table has questions of it. */
const showsQuestion = (row) => !!(row.answer || row.conclusion || row.recommendation || row.needs_human || (row.candidates ?? []).length > 0)

/** The rows whose questions a page or a sheet reads from the questions table's door: the row itself and the rows below it that show a question. @returns {{ book: string, id: number }[]} */
export function questionRowsOf(page, book) {
  const own = book.items.find((item) => item.id === page.id)
  return [...(own ? [own] : []), ...rowsBelow(page, book)].filter(showsQuestion).map((row) => ({ book: row.book, id: row.id }))
}

/** Entries in days, newest day first: `[{ day: '2026-12-21', label: '12-21', entries }]`. */
export function groupByDay(entries) {
  const days = new Map()
  for (const entry of entries) {
    const day = fullDayOfTime(entry.at)
    days.set(day, [...(days.get(day) ?? []), entry])
  }
  return [...days.entries()].map(([day, grouped]) => ({ day, label: dayOfTime(grouped[0].at), entries: grouped }))
}
