// The board of the kanban: a task (and, when the bar asks for them, a subtask) is a card in the column of its state (not started, in progress, waiting, done in the last seven days), and
// the cards stand in bands, one band for each project under the band of its goal. A provisional task stands in "not started" as a dashed
// card, a done task stays only seven days after the day the record moved it into done, and a task put away or cancelled has no card. When
// done and cancelled rows are asked for, a done task stays at any age and a cancelled one stands in the done column. The done column runs from the task done last to the one done first. No screen, no request.

import { isHiddenProvisional } from './boardData.js'
import { questionsOf } from './listStats.js'
import { addDays } from './todayData.js'

/** The columns, left to right: the states of a task that is being worked, then the done ones. */
export const COLUMNS = ['todo', 'doing', 'waiting', 'done']

// A done task is shown this many days after the day it was done.
export const DONE_KEEP_DAYS = 7

const OPEN_COLUMNS = new Set(['todo', 'doing', 'waiting'])

const dayOf = (moment) => (typeof moment === 'string' ? moment.slice(0, 10) : '')

/** The day a done task was done: the day of the line of its record that moved it into done; a row with no such line (one made done) has its last change. */
const doneDayOf = (item) => dayOf(item.done_at || item.updated_at)

/** The column a task stands in, null when it has none (put away, cancelled, done more than the days kept ago, or provisional while those are not asked for). */
export function columnOf(item, today, { showClosed = false, showProvisional = false } = {}) {
  if (item.state === 'provisional') return showProvisional ? 'todo' : null
  if (OPEN_COLUMNS.has(item.state)) return item.state
  if (item.state === 'done') return showClosed || doneDayOf(item) >= addDays(today, -DONE_KEEP_DAYS) ? 'done' : null
  return showClosed && item.state === 'cancelled' ? 'done' : null
}

/** The day a card of the done column was done (a cancelled task has its last change), '' for a card of any other column. */
const doneDayOfCard = (item, column) => (column === 'done' ? doneDayOf(item) : '')

/** The goal above a row (null when none stands above it). */
function goalAbove(item, byId) {
  for (let row = byId.get(item.parent_id); row; row = byId.get(row.parent_id)) if (row.level === 'goal') return row
  return null
}

/**
 * @typedef {import('./taskEntries.js').TaskEntry & {
 *   key: string, band: string, column: string, doneDay: string, isProvisional: boolean, subCount: number, isSubtask: boolean, parentTitle: string | null,
 *   asked: { count: number, first: string | null } }} KanbanCard
 *   `band` names the project band the card stands in
 * @typedef {{ key: string, project: import('./boardData.js').Item | null, count: number, cells: { state: string, cards: KanbanCard[] }[] }} KanbanLane
 * @typedef {{ book: string, goal: import('./boardData.js').Item | null, lanes: KanbanLane[] }} KanbanBand
 */

/**
 * @param {import('./boardData.js').Book[]} books the rows the entries were taken from
 * @param {import('./taskEntries.js').TaskEntry[]} entries the tasks, in the order the list draws them
 * @param {string} today YYYY-MM-DD
 * @param {{ showClosed?: boolean, showProvisional?: boolean }} [options] `showClosed` shows every done task and the cancelled ones, `showProvisional` the provisional ones
 * @returns {{ columns: { state: string, count: number }[], bands: KanbanBand[] }} how many cards each column holds, and the goals' bands in the order of the list, each with its projects' lanes of four cells; a goal or a project with no card is left out
 */
export function kanbanBoard(books, entries, today, { showClosed = false, showProvisional = false } = {}) {
  const rowsById = new Map(books.map((book) => [book.name, new Map(book.items.map((item) => [item.id, item]))]))
  const counts = new Map(COLUMNS.map((state) => [state, 0]))
  const bands = new Map()
  const lanes = new Map()
  for (const entry of entries) {
    const column = columnOf(entry.item, today, { showClosed, showProvisional })
    if (!column) continue
    const goal = goalAbove(entry.item, rowsById.get(entry.book))
    const bandKey = `${entry.book}:${goal ? goal.id : 'none'}`
    const laneKey = `${entry.book}:${entry.project ? entry.project.id : `none:${goal ? goal.id : 'none'}`}`
    if (!bands.has(bandKey)) bands.set(bandKey, { book: entry.book, goal, lanes: [] })
    if (!lanes.has(laneKey)) {
      const lane = { key: laneKey, project: entry.project, count: 0, cells: COLUMNS.map((state) => ({ state, cards: [] })) }
      lanes.set(laneKey, lane)
      bands.get(bandKey).lanes.push(lane)
    }
    const lane = lanes.get(laneKey)
    lane.cells.find((cell) => cell.state === column).cards.push({
      ...entry,
      key: `${entry.book}:${entry.item.id}`,
      band: laneKey,
      column,
      doneDay: doneDayOfCard(entry.item, column),
      isProvisional: entry.item.state === 'provisional',
      isSubtask: entry.item.level === 'subtask',
      parentTitle: entry.parent ? entry.parent.title : null,
      subCount: entry.subtasks.filter((sub) => sub.state !== 'cancelled' && !isHiddenProvisional(sub, showProvisional)).length,
      asked: questionsOf(entry.subtasks.map((item) => ({ item }))),
    })
    lane.count += 1
    counts.set(column, counts.get(column) + 1)
  }
  for (const lane of lanes.values()) lane.cells.find((cell) => cell.state === 'done').cards.sort((a, b) => b.doneDay.localeCompare(a.doneDay))
  return { columns: COLUMNS.map((state) => ({ state, count: counts.get(state) })), bands: [...bands.values()] }
}
