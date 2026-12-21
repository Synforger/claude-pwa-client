// What a page and a sheet say besides their rows, read from the rows: the rows below a page, what is moving and waiting among them, the questions answered under a row until the questions table's door
// gives them, and a timeline cut into days. No screen, no request. Used by `useFeed.js`, `PageTimeline.jsx`, `PageNow.jsx`, `PageQuestions.jsx` and `SheetQuestions.jsx`.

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

/** The questions the rows give: the row itself and each row below it that holds an answer, newest first. */
export function questionsFromRows(page, book) {
  const own = book.items.find((item) => item.id === page.id)
  return [...(own ? [own] : []), ...rowsBelow(page, book)]
    .filter((row) => !!row.answer)
    .map((row) => ({ id: row.id, item_id: row.id, title: row.title, answer: row.answer, answered_at: row.state_at ?? row.updated_at ?? null, asked_at: row.created_at ?? null, needs_human: false }))
    .sort((a, b) => (b.answered_at ?? '').localeCompare(a.answered_at ?? ''))
}

/**
 * What is moving and what waits below a page, for the head of its timeline: each task that is doing with its next step, and the tasks that wait, each with whom it waits for and the day to look again.
 * @returns {{ doing: object[], waiting: object[] }}
 */
export function nowFromRows(page, book) {
  const tasks = rowsBelow(page, book).filter((row) => row.level === 'task')
  return { doing: tasks.filter((row) => row.state === 'doing'), waiting: tasks.filter((row) => row.state === 'waiting') }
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
