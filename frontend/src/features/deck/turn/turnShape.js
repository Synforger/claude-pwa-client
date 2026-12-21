// The shape of how "your turn" shows its rows as a table: the headings stacked (`turnGroup`), the order stacked (`turnSort`) and the columns shown (`turnColumns`), each taken only when it has the right shape,
// and the view a preset of the screen keeps (snake_case, `GET`/`PUT /deck/operator/view-presets` with the screen `turn`). The headings are the task table's; the columns and the orders are the ones a row that waits
// for the operator has. No screen, no request.

import { readColumnList } from '../table/columnOrder.js'
import { MILESTONE, PROJECT, THEME } from '../table/rowRelations.js'
import { filtersOf, splitOf } from '../table/presetShape.js'
import { ASC, DESC, isSaidByHeadings, readGroups } from '../table/viewShape.js'

/** The screen the presets of this table are kept for. */
export const SCREEN_TURN = 'turn'
export const TURN_KIND = 'turn'

/** The columns after the title a row can have, in their order while the choice is not made (a choice keeps the order it is made in). The way to the conversation (`go`) is always the last and is not a choice. */
export const TURN_COLUMNS = [THEME, MILESTONE, PROJECT, 'task', 'state', 'due', 'deadline', 'tab', 'assignee']
export const GO_COLUMN = 'go'
/** The columns shown when the choice is not made: the PJ the row belongs to, its state and days, the tab that asks and who holds it (the task above a request, the theme and the milestone can be chosen). */
export const DEFAULT_TURN_COLUMNS = [PROJECT, 'state', 'due', 'deadline', 'tab', 'assignee']
/** What an order can be made of: the title, the places above the row, the state, the days, the one order of what to do, how long it has waited, when it was made and moved, the tab and the holder. */
export const TURN_SORT_COLUMNS = ['name', THEME, MILESTONE, PROJECT, 'state', 'due', 'rank', 'waiting', 'created', 'moved', 'tab', 'assignee']
/** The columns whose heading is pressed to put the rows in order (the ones that are an order). */
export const TURN_PRESSABLE = TURN_SORT_COLUMNS

export const DEFAULT_TURN_VIEW = Object.freeze({
  turnGroup: Object.freeze(['due']),
  turnSort: Object.freeze([Object.freeze({ column: 'due', direction: ASC })]),
  turnColumns: null,
})

/** The headings held to what the table offers (a value that is not a list is the first one). */
const readTurnGroups = (value) => (Array.isArray(value) ? readGroups(value) : DEFAULT_TURN_VIEW.turnGroup)

/** The order held to the columns "your turn" offers: one it does not have or one twice is dropped. */
export function readTurnSort(value) {
  if (!Array.isArray(value)) return DEFAULT_TURN_VIEW.turnSort
  const seen = new Set()
  const kept = []
  for (const part of value) {
    if (!part || !TURN_SORT_COLUMNS.includes(part.column) || seen.has(part.column)) continue
    seen.add(part.column)
    kept.push({ column: part.column, direction: part.direction === DESC ? DESC : ASC })
  }
  return kept
}

const readTurnColumns = (value) => readColumnList(value, TURN_COLUMNS)

/** The choices of "your turn" out of what the device remembers (a broken or older value starts from the first one). */
export function readTurnView(saved) {
  const given = saved && typeof saved === 'object' ? saved : {}
  return { turnGroup: readTurnGroups(given.turnGroup), turnSort: readTurnSort(given.turnSort), turnColumns: readTurnColumns(given.turnColumns) }
}

/** The columns the choice wants, in the order of the choice: the choice itself, or the ones the table starts with. */
export const wantedTurnColumns = (columns) => columns ?? DEFAULT_TURN_COLUMNS

/** The columns the table draws after the title, `go` last unless `go` is false (the table of the questions keeps its way to the conversation in the line of actions of a row): the choice, in its order, without the ones the headings say. */
export const shownTurnColumns = ({ columns, groups, go = true }) => {
  const shown = wantedTurnColumns(columns).filter((column) => TURN_COLUMNS.includes(column) && !isSaidByHeadings(column, groups))
  return go ? [...shown, GO_COLUMN] : shown
}

/** The view a preset keeps, out of the split (the four filters) and the choices of the table. `columns` is null while the columns are the first ones. */
export function turnPresetOf({ split, display }) {
  return {
    kind: TURN_KIND,
    filters: filtersOf(split),
    group: [...display.turnGroup],
    sort: display.turnSort.map((part) => ({ ...part })),
    columns: display.turnColumns ? [...display.turnColumns] : null,
  }
}

/** What a preset of this screen puts back: the split and the choices of the table; null when it is not a view of this table. */
export function appliedOfTurnPreset(view) {
  if (!view || typeof view !== 'object' || view.kind !== TURN_KIND) return null
  return { split: splitOf(view.filters), display: readTurnView({ turnGroup: view.group, turnSort: view.sort, turnColumns: view.columns }) }
}
