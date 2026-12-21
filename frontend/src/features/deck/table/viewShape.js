// The shape of how a page shows its rows: the kind (table, tree, kanban, gantt), the filters, the order of the table's columns (up to two), the headings, the hidden columns,
// how done rows show, and whether requests, provisional and cancelled rows show. Two forms: the choices the face keeps on the device (`DEFAULT_TABLE_VIEW`, read by the views) and
// the view a page saves (`GET`/`PUT /deck/operator/views/{page_key}`, snake_case). Each value is taken only when it has the right shape. No screen, no request.

export const TABLE = 'table'
export const TREE = 'list'
export const KANBAN = 'kanban'
export const GANTT = 'gantt'

/** The kinds a page shows its rows as, in the order of the bar; the tree is the seat's `list`, the saved view calls it `tree`. */
export const KINDS = [TABLE, TREE, KANBAN, GANTT]
const SAVED_KIND = { [TABLE]: 'table', [TREE]: 'tree', [KANBAN]: 'kanban', [GANTT]: 'gantt' }

/** The page of every book the split lets through, from the goals: `{ book, rootId }` names one book (null for every book) and the row the rows stand under (null for the goals). */
export const EVERY_BOOK = Object.freeze({ book: null, rootId: null })

/** The columns the face can hide: the chips of the goal and PJ above a row, the tier that holds it, the due day, the state, the progress and the estimate with its actual. */
export const HIDEABLE_COLUMNS = ['pj', 'assignee', 'due', 'state', 'progress', 'estimate']
/** The columns an order can be made of: the title first. */
export const SORT_COLUMNS = ['name', ...HIDEABLE_COLUMNS]
export const GROUPS = ['none', 'goal', 'project', 'tier', 'state']
export const CLOSED_MODES = ['hide', 'bottom', 'flow']
export const ASC = 'asc'
export const DESC = 'desc'
/** How many columns the order can stack. */
export const MAX_SORT = 2

export const DEFAULT_TABLE_VIEW = Object.freeze({
  closedMode: 'hide',
  showCancelled: false,
  showProvisional: false,
  showRequests: true,
  hiddenColumns: Object.freeze(['estimate']),
  tableSort: Object.freeze([Object.freeze({ column: 'state', direction: ASC }), Object.freeze({ column: 'due', direction: ASC })]),
  tableGroup: 'none',
})

const isOneOf = (options, value) => options.includes(value)
const asBoolean = (value, fallback) => (typeof value === 'boolean' ? value : fallback)

/** The order held to what the table offers: a column it does not have or one twice is dropped, and no more than `MAX_SORT` stay. */
export function readSort(value) {
  if (!Array.isArray(value)) return DEFAULT_TABLE_VIEW.tableSort
  const seen = new Set()
  const kept = []
  for (const part of value) {
    if (!part || !isOneOf(SORT_COLUMNS, part.column) || seen.has(part.column)) continue
    seen.add(part.column)
    kept.push({ column: part.column, direction: part.direction === DESC ? DESC : ASC })
  }
  return kept.slice(0, MAX_SORT)
}

/** The choices of the table out of what the device remembers (also an older value, which had `showClosed` for done and cancelled rows together). */
export function readTableView(saved) {
  const given = saved && typeof saved === 'object' ? saved : {}
  const olderOpen = given.showClosed === true
  return {
    closedMode: isOneOf(CLOSED_MODES, given.closedMode) ? given.closedMode : olderOpen ? 'flow' : DEFAULT_TABLE_VIEW.closedMode,
    showCancelled: asBoolean(given.showCancelled, olderOpen),
    showProvisional: asBoolean(given.showProvisional, DEFAULT_TABLE_VIEW.showProvisional),
    showRequests: asBoolean(given.showRequests, DEFAULT_TABLE_VIEW.showRequests),
    hiddenColumns: Array.isArray(given.hiddenColumns) ? HIDEABLE_COLUMNS.filter((column) => given.hiddenColumns.includes(column)) : DEFAULT_TABLE_VIEW.hiddenColumns,
    tableSort: readSort(given.tableSort),
    tableGroup: isOneOf(GROUPS, given.tableGroup) ? given.tableGroup : DEFAULT_TABLE_VIEW.tableGroup,
  }
}

/** The view a page saves, out of the kind the seat shows, the split (the four filters) and the choices of the face. */
export function savedViewOf({ kind, split, display }) {
  return {
    kind: SAVED_KIND[kind],
    filters: { ...split },
    sort: display.tableSort.map((part) => ({ ...part })),
    group: display.tableGroup,
    hidden_columns: [...display.hiddenColumns],
    closed_mode: display.closedMode,
    show_requests: display.showRequests,
    show_provisional: display.showProvisional,
    show_cancelled: display.showCancelled,
  }
}

/**
 * What a saved view puts back: the kind of the seat, the split and the choices of the face; null when it is not a view.
 * @returns {{ kind: string, split: object | null, display: ReturnType<typeof readTableView> } | null}
 */
export function appliedOfSaved(saved) {
  if (!saved || typeof saved !== 'object') return null
  const kind = KINDS.find((one) => SAVED_KIND[one] === saved.kind)
  if (!kind) return null
  return {
    kind,
    split: saved.filters && typeof saved.filters === 'object' ? saved.filters : null,
    display: readTableView({ closedMode: saved.closed_mode, showCancelled: saved.show_cancelled, showProvisional: saved.show_provisional, showRequests: saved.show_requests, hiddenColumns: saved.hidden_columns, tableSort: saved.sort, tableGroup: saved.group }),
  }
}
