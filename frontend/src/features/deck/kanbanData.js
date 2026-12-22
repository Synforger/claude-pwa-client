// The board of the kanban: a task (and, when the bar asks for them, a subtask) is a card in the column of its state (not started, in progress, waiting, done in the last seven days), and
// the cards stand in bands, one band for each project under the band of its goal. A provisional task stands in "not started" as a dashed
// card, a done task stays only seven days after the day the record moved it into done, and a task put away or cancelled has no card. When
// done rows are asked for, a done task stays at any age, and when cancelled rows are asked for, a cancelled one stands in the done column; each is asked for on its own. The done column runs from the task done last to the one done first, or the other way round by the face's choice. No screen, no request.

import { isHiddenProvisional } from './boardData.js'
import { doneDayOf } from './doneDay.js'
import { questionsOf } from './listStats.js'
import { addDays } from './todayData.js'

/** The columns, left to right: the states of a task that is being worked, then the done ones. */
export const COLUMNS = ['todo', 'doing', 'waiting', 'done']

// A done task is shown this many days after the day it was done.
export const DONE_KEEP_DAYS = 7

const OPEN_COLUMNS = new Set(['todo', 'doing', 'waiting'])

/** The column a task stands in, null when it has none (put away, cancelled, done more than the days kept ago, or provisional while those are not asked for). */
export function columnOf(item, today, { showDone = false, showCancelled = false, showProvisional = false } = {}) {
  if (item.state === 'provisional') return showProvisional ? 'todo' : null
  if (OPEN_COLUMNS.has(item.state)) return item.state
  if (item.state === 'done') return showDone || doneDayOf(item) >= addDays(today, -DONE_KEEP_DAYS) ? 'done' : null
  return showCancelled && item.state === 'cancelled' ? 'done' : null
}

/** The day a card of the done column was done (a cancelled task has its last change), '' for a card of any other column. */
const doneDayOfCard = (item, column) => (column === 'done' ? doneDayOf(item) : '')

/** The goal above a row (null when none stands above it). */
function goalAbove(item, byId) {
  for (let row = byId.get(item.parent_id); row; row = byId.get(row.parent_id)) if (row.level === 'goal') return row
  return null
}

/** The done cards in the order the face chose: the one done last first (`newest`), or the one done first. */
const sortDone = (cells, doneOrder) => cells.find((cell) => cell.state === 'done').cards.sort((a, b) => (doneOrder === 'oldest' ? a.doneDay.localeCompare(b.doneDay) : b.doneDay.localeCompare(a.doneDay)))
const labelsOf = (card) => [...new Set(card.item.labels || [])].sort()

/**
 * The cards of a project's band cut by label, one section for each label (by name) and last the section of the tasks with none (label null); null when no card of the band has a label. A card with several labels
 * stands whole in the section of the first of its labels, and in each other one as a folded card (`alsoIn` says in how many other sections it stands), so a task is counted once.
 */
function labelSections(lane, { labelOrder, doneOrder }) {
  const found = [...new Set(lane.cells.flatMap((cell) => cell.cards.flatMap(labelsOf)))].sort()
  if (found.length === 0) return null
  const openIn = (label) => lane.cells.filter((cell) => cell.state !== 'done').reduce((sum, cell) => sum + cell.cards.filter((card) => labelsOf(card).includes(label)).length, 0)
  const names = labelOrder === 'open' ? [...found].sort((a, b) => openIn(b) - openIn(a)) : found
  const sections = [...names, null].map((label) => ({ key: `${lane.key}:label:${label ?? ''}`, label, count: 0, cells: COLUMNS.map((state) => ({ state, cards: [] })) }))
  const sectionOf = (label) => sections.find((section) => section.label === label)
  for (const cell of lane.cells) {
    for (const card of cell.cards) {
      const own = labelsOf(card)
      const homes = own.length > 0 ? own : [null]
      homes.forEach((label, at) => {
        const section = sectionOf(label)
        section.cells.find((one) => one.state === cell.state).cards.push(at === 0 ? card : { ...card, key: `${card.key}:also:${label}`, alsoIn: homes.length - 1 })
        if (at === 0) section.count += 1
      })
    }
  }
  sections.forEach((section) => sortDone(section.cells, doneOrder))
  return sections.filter((section) => section.label !== null || section.count > 0)
}

/**
 * @typedef {import('./taskEntries.js').TaskEntry & {
 *   key: string, band: string, column: string, doneDay: string, isProvisional: boolean, subCount: number, isSubtask: boolean, parentTitle: string | null,
 *   asked: { count: number, first: string | null } }} KanbanCard
 *   `band` names the project band the card stands in
 * @typedef {{ state: string, cards: KanbanCard[] }} KanbanCell
 * @typedef {{ key: string, label: string | null, count: number, cells: KanbanCell[] }} KanbanSection
 *   a row of the cells of a project's band that holds the cards of one label (`label` null for the tasks with no label)
 * @typedef {{ key: string, project: import('./boardData.js').Item | null, count: number, cells: KanbanCell[], sections: KanbanSection[] | null }} KanbanLane
 *   `cells` hold every card of the project once; `sections` are the same cards cut by label, null when the band is not cut
 * @typedef {{ book: string, goal: import('./boardData.js').Item | null, lanes: KanbanLane[] }} KanbanBand
 */

/**
 * @param {import('./boardData.js').Book[]} books the rows the entries were taken from
 * @param {import('./taskEntries.js').TaskEntry[]} entries the tasks, in the order the list draws them
 * @param {string} today YYYY-MM-DD
 * @param {{ showDone?: boolean, showCancelled?: boolean, showProvisional?: boolean, labelSplit?: boolean }} [options] `showDone` shows every done task whatever its age, `showCancelled` the cancelled ones, `showProvisional` the provisional ones,
 *   `labelSplit` (on unless it is false) cuts the band of a project by label when one of its cards has a label (the sections by name, or the one with the most open cards first: `labelOrder`), `doneOrder` runs the done column from the card done last (`newest`) or first (`oldest`)
 * @returns {{ columns: { state: string, count: number }[], bands: KanbanBand[] }} how many cards each column holds, and the goals' bands in the order of the list, each with its projects' lanes of four cells; a goal or a project with no card is left out
 */
export function kanbanBoard(books, entries, today, { showDone = false, showCancelled = false, showProvisional = false, labelSplit = true, labelOrder = 'name', doneOrder = 'newest' } = {}) {
  const rowsById = new Map(books.map((book) => [book.name, new Map(book.items.map((item) => [item.id, item]))]))
  const counts = new Map(COLUMNS.map((state) => [state, 0]))
  const bands = new Map()
  const lanes = new Map()
  for (const entry of entries) {
    const column = columnOf(entry.item, today, { showDone, showCancelled, showProvisional })
    if (!column) continue
    const goal = goalAbove(entry.item, rowsById.get(entry.book))
    const bandKey = `${entry.book}:${goal ? goal.id : 'none'}`
    const laneKey = `${entry.book}:${entry.project ? entry.project.id : `none:${goal ? goal.id : 'none'}`}`
    if (!bands.has(bandKey)) bands.set(bandKey, { book: entry.book, goal, lanes: [] })
    if (!lanes.has(laneKey)) {
      const lane = { key: laneKey, project: entry.project, count: 0, cells: COLUMNS.map((state) => ({ state, cards: [] })), sections: null }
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
  // the tasks that belong to no project have no band of their own: their cells come after the bands of the projects in the band of their theme
  for (const band of bands.values()) band.lanes.sort((a, b) => Number(a.project === null) - Number(b.project === null))
  for (const lane of lanes.values()) {
    sortDone(lane.cells, doneOrder)
    if (labelSplit && lane.project) lane.sections = labelSections(lane, { labelOrder, doneOrder })
  }
  return { columns: COLUMNS.map((state) => ({ state, count: counts.get(state) })), bands: [...bands.values()] }
}
