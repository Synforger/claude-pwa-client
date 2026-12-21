// The two lists a page shows besides its rows, the timeline and the questions and answers, as plain lists: what the backend gives when it answers (`pageApi.js`), and what the page's rows say of
// themselves until it does (a done row's first line of its evidence; a row that holds an answer). The body of the page does not tell which of the two it was given. No screen, no request.
// Used by `useFeed.js`, `PageTimeline.jsx` and `PageQuestions.jsx`.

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

const firstLine = (text) => (text ?? '').split('\n').find((line) => line.trim() !== '')?.trim() ?? ''

/** The timeline the rows give: each done row below the page as an entry at the time it was done, its line the first line of its evidence, newest first. */
export function timelineFromRows(page, book) {
  return rowsBelow(page, book)
    .filter((row) => row.state === 'done' && row.done_at)
    .map((row) => ({ at: row.done_at, kind: 'done', item_id: row.id, title: row.title, line: firstLine(row.done_evidence), refs: [] }))
    .sort((a, b) => b.at.localeCompare(a.at))
}

/** The questions the rows give: each row below the page that holds an answer, newest first. */
export function questionsFromRows(page, book) {
  return rowsBelow(page, book)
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
