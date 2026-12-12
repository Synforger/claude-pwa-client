// The cards of the kanban: a task is a card in the column of its state, a provisional task stands in "not started" as a dashed card,
// a done task stays only seven days, and a task put away or cancelled has no card. When done and cancelled rows are asked for, a done task
// stays at any age and a cancelled one stands in the done column. No screen, no request.

import { questionsOf } from './listStats.js'
import { addDays } from './todayData.js'

/** The columns, left to right: the states of a task that is being worked, then the done ones. */
export const COLUMNS = ['todo', 'doing', 'waiting', 'done']

// A done task is shown this many days after the day it was done.
export const DONE_KEEP_DAYS = 7

const OPEN_COLUMNS = new Set(['todo', 'doing', 'waiting'])

const dayOf = (moment) => (typeof moment === 'string' ? moment.slice(0, 10) : '')

/** The column a task stands in, null when it has none (put away, cancelled, or done more than the days kept ago). A row keeps no day of its own for being done, so the day of its last change stands for it. */
export function columnOf(item, today, showClosed = false) {
  if (item.state === 'provisional') return 'todo'
  if (OPEN_COLUMNS.has(item.state)) return item.state
  if (item.state === 'done') return showClosed || dayOf(item.updated_at) >= addDays(today, -DONE_KEEP_DAYS) ? 'done' : null
  return showClosed && item.state === 'cancelled' ? 'done' : null
}

/**
 * @param {import('./taskEntries.js').TaskEntry[]} entries the tasks, in the order the list draws them
 * @param {string} today YYYY-MM-DD
 * @param {{ showClosed?: boolean }} [options] `showClosed` shows every done task and the cancelled ones
 * @returns {{ state: string, cards: ({ key: string, isProvisional: boolean, subCount: number, asked: { count: number, first: string | null } } & import('./taskEntries.js').TaskEntry)[] }[]} the four columns, each card in the order of the list
 */
export function kanbanColumns(entries, today, { showClosed = false } = {}) {
  const columns = COLUMNS.map((state) => ({ state, cards: [] }))
  for (const entry of entries) {
    const state = columnOf(entry.item, today, showClosed)
    if (!state) continue
    columns.find((column) => column.state === state).cards.push({
      ...entry,
      key: `${entry.book}:${entry.item.id}`,
      isProvisional: entry.item.state === 'provisional',
      subCount: entry.subtasks.filter((sub) => sub.state !== 'cancelled').length,
      asked: questionsOf(entry.subtasks.map((item) => ({ item }))),
    })
  }
  return columns
}
