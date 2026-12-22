// The rows of one table, which holds the rows of every book it is given (a book is where Deck keeps a row, not a division the operator reads, so the table draws one list, set apart only by the headings the face
// chose): which kind of row the table lists (the themes, the milestones, the PJs or the tasks, or those of the row a page stands in), which of them show (done, cancelled and provisional rows by the face's choices,
// a tier by the split), each row with its facts (the state and progress Deck derives for a PJ, the open and late rows under a theme, where the row stands in the rows above it, how many of a kind are under it), the
// order, the headings and the requests that stand under their task. A table of PJs also lists the tasks that belong to no PJ (a task put straight in a theme or a milestone) after the PJs, when it is asked to: a task is
// work, and it must show whichever kind the rows are. A row is named across books by its book and number (`rowKey`). No screen, no request.

import { isHiddenProvisional, rowKey } from '../boardData.js'
import { rowMatcher } from '../rowScope.js'
import { tierResolver } from '../tierId.js'
import { groupRows, headingIds } from './groupTree.js'
import { progressOf, shownStateOf } from './progressOf.js'
import { KIND_COLUMNS, groupFits, shownColumns } from './viewShape.js'
import { MILESTONE, PROJECT, TASK, THEME, isAbove, kindOf, relationsOf } from './rowRelations.js'
import { sortRows } from './tableSort.js'

const OPERATOR = 'operator'
const NO_HOLDER = '~'

/** Whether a task belongs to no PJ: its parent is a theme or a milestone, or it has none. */
const isLooseTask = (relations, item) => relations.parentsOf(item).every((parent) => kindOf(parent) !== PROJECT)

const isClosedRow = (item) => item.state === 'done' || item.state === 'cancelled'
/** The progress of a milestone: how many of the PJs tied to it (cancelled ones apart) are done, and how many of the tasks put straight under it are (`tasks`). */
const milestoneProgress = (projects, tasks) => {
  const counted = (rows) => rows.filter((item) => item.state !== 'cancelled')
  const doneOf = (rows) => rows.filter((item) => item.state === 'done').length
  return {
    done: doneOf(counted(projects)), total: counted(projects).length, estimate_pct: null, actual_pct: null,
    tasks: { done: doneOf(counted(tasks)), total: counted(tasks).length },
  }
}
/**
 * How many provisional rows a theme holds when it shows nothing else: a theme whose rows are all still proposals would look empty while the table leaves them out. Zero when it shows a confirmed row of the
 * chosen tier (a confirmed row below a provisional one is held by the proposal), or holds no provisional row of the tier, or when the table shows the provisional rows. A row of another tier is only the way to the rows
 * under it, so the walk goes on under it; a done or cancelled row the table leaves out is left out here too, with the rows under it.
 */
function proposalCountOf(theme, { childrenOf, matches, flags }) {
  if (flags.showProvisional) return 0
  const hidden = (item) => (item.state === 'done' && flags.closedMode === 'hide') || (item.state === 'cancelled' && !flags.showCancelled)
  const seen = new Set([theme.id])
  let provisional = 0
  const walk = (row, underProposal) => {
    for (const child of childrenOf(row)) {
      if (seen.has(child.id) || hidden(child)) continue
      seen.add(child.id)
      const proposed = underProposal || child.state === 'provisional'
      const inTier = !matches || matches(child)
      if (inTier && !proposed) return true
      if (inTier && child.state === 'provisional') provisional += 1
      if (walk(child, proposed)) return true
    }
    return false
  }
  return walk(theme, false) ? 0 : provisional
}
const newerFirst = (a, b) => (a.item.updated_at < b.item.updated_at ? 1 : a.item.updated_at > b.item.updated_at ? -1 : 0)

/** Whether a row shows by the face's choices. */
const showsBy = (item, flags) => !isHiddenProvisional(item, flags.showProvisional) && (item.state !== 'done' || flags.closedMode !== 'hide') && (item.state !== 'cancelled' || flags.showCancelled)

/** The place of a row in the hand's order across parents: the places of the rows above it by the first parent each time, the highest first, then its own, each padded so that the text compares like the numbers. */
const PLACE_DIGITS = 10
function handKeyOf(item, parentsOf, bookAt) {
  const places = [String(bookAt).padStart(PLACE_DIGITS, '0')]
  const seen = new Set()
  for (let row = item; row && !seen.has(row.id); row = parentsOf(row)[0]) {
    seen.add(row.id)
    places.splice(1, 0, String(row.position).padStart(PLACE_DIGITS, '0'))
  }
  return places.join('/')
}

/** The key the order of the holder column and the headings of holders read: the tier's id, the operator before it, a person's name, `~` for a row held by nobody. */
export function holderKeyOf(item, tier) {
  if (item.assignee === OPERATOR) return ' operator'
  if (item.assignee && !tier) return item.assignee
  return tier ? tier.id : NO_HOLDER
}

/** What the table reads of one book: its rows, how they stand to each other, the tier the split lets through and the rows the page keeps. */
function readBook(book, at, { rootId, scope }) {
  const { items } = book
  const relations = relationsOf(book)
  const tierOf = tierResolver(items)
  const matches = rowMatcher(scope, tierOf)
  const kept = matches ? relations.ancestorIds(matches) : null
  const under = rootId === null ? null : relations.underIds(rootId)
  const children = new Map(items.map((item) => [item.id, []]))
  for (const item of items) if (item.level === 'subtask' && children.has(item.parent_id)) children.get(item.parent_id).push(item)
  return { book, at, items, relations, tierOf, matches, under, stays: (item) => (!kept || kept.has(item.id)) && (!under || under.has(item.id)), children }
}

/**
 * @param {{ books: { name: string, items: object[], links?: object[] }[], rootId: number | null, rowKind: string, groups: string[], sort: { column: string, direction: string }[], columns: string[] | null, scope: object | null,
 *   flags: { closedMode: string, showCancelled: boolean, showProvisional: boolean, showRequests: boolean }, labelSplit: boolean, today: string | null, loose?: boolean, insideOrder?: string, labelOrder?: string }} input
 *   `books` are the books the table draws as one list (the name of each is the `book` of its rows, so no two share one), `rootId` the row the page stands in (null for the books; the columns its kind says are not drawn), `groups` the headings of the face,
 *   `columns` the columns the face chose (null for the ones the row kind and the headings leave), `scope` the tier the split cuts to, `loose` whether a table of PJs also lists the tasks that belong to no PJ (after the PJs),
 *   `insideOrder` and `labelOrder` the choices of the face for what stands first inside a heading and how the headings of labels stand (see groupTree.js)
 * @returns {{ rowKind: string, columns: string[], nodes: object[], headingIds: string[], grouped: boolean, wayOf: (item: object) => object[], placesOf: (item: object, kind: string) => object[], belowOf: (item: object, kind: string) => object[], count: number, looseCount: number, hiddenCount: { done: number, cancelled: number } }}
 *   `count` is the rows listed (requests apart), `looseCount` how many of them are the tasks that belong to no PJ; `hiddenCount` the done and cancelled rows the face leaves out; `wayOf` the rows of an item's own kind above it, the highest first
 */
export function buildTable({ books, rootId, rowKind, groups: asked, sort, columns: chosen, scope, flags, labelSplit, today, loose = false, insideOrder, labelOrder }) {
  const read = books.map((book, at) => readBook(book, at, { rootId, scope }))
  const readOf = new Map(read.map((one) => [one.book.name, one]))
  const groups = asked.filter((group) => groupFits(group, rowKind))
  const root = rootId === null ? null : read.map((one) => one.relations.byId.get(rootId)).find(Boolean)
  const columns = shownColumns({ columns: chosen, rowKind, groups, pageKind: root ? kindOf(root) : null })
  const belowKindsOf = (kind) => KIND_COLUMNS.filter((column) => columns.includes(column) && isAbove(kind, column))
  const alsoTasks = loose && rowKind === PROJECT
  const isListed = (one, item) => kindOf(item) === rowKind || (alsoTasks && kindOf(item) === TASK && isLooseTask(one.relations, item))

  const listedWith = (one, ruleFlags) => one.items.filter((item) => isListed(one, item) && showsBy(item, ruleFlags) && one.stays(item))
  const hiddenCount = { done: 0, cancelled: 0 }
  const listedBy = read.map((one) => {
    const listed = listedWith(one, flags)
    const shown = new Set(listed.map((item) => item.id))
    for (const item of listedWith(one, { closedMode: 'flow', showCancelled: true, showProvisional: flags.showProvisional })) {
      if (shown.has(item.id)) continue
      if (item.state === 'done') hiddenCount.done += 1
      else if (item.state === 'cancelled') hiddenCount.cancelled += 1
    }
    return { one, listed }
  })

  const belowOf = (one, item, kind) => one.relations.belowOf(item, kind).filter((row) => showsBy(row, { ...flags, closedMode: 'flow' }))

  const rowOf = (one, item) => {
    const { relations, tierOf } = one
    const tier = tierOf(item)
    const kind = kindOf(item)
    return {
      item,
      kind,
      tier,
      holder: holderKeyOf(item, tier),
      handKey: handKeyOf(item, relations.parentsOf, one.at),
      state: kind === THEME ? null : shownStateOf(item),
      progress: kind === MILESTONE ? milestoneProgress(relations.belowOf(item, PROJECT), relations.childrenOf(item).filter((child) => kindOf(child) === TASK)) : progressOf(item, one.children),
      labels: Array.isArray(item.labels) ? item.labels : [],
      proposalCount: kind === THEME ? proposalCountOf(item, { childrenOf: relations.childrenOf, matches: one.matches, flags }) : 0,
      places: { theme: relations.placesOf(item, 'theme'), milestone: relations.placesOf(item, 'milestone'), project: relations.placesOf(item, 'project') },
      below: Object.fromEntries(belowKindsOf(kind).map((belowKind) => [belowKind, belowOf(one, item, belowKind)])),
      tasks: rowKind === TASK ? [] : one.relations.belowOf(item, TASK).filter((task) => showsBy(task, flags) && one.stays(task)),
    }
  }
  /** The rows in the order of the face, the rows of the kind the table lists before the tasks that belong to no PJ. */
  const arrange = (rows) => {
    const ordered = sortRows(rows, sort, columns, rowKind)
    const closedAtFoot = flags.closedMode === 'bottom' ? [...ordered.filter((row) => !isClosedRow(row.item)), ...ordered.filter((row) => isClosedRow(row.item)).sort(newerFirst)] : ordered
    return alsoTasks ? [...closedAtFoot.filter((row) => row.kind === rowKind), ...closedAtFoot.filter((row) => row.kind !== rowKind)] : closedAtFoot
  }
  const heldRequestsOf = (one, row) => {
    if (row.item.level !== 'task') return []
    return arrange((one.children.get(row.item.id) || []).filter((item) => showsBy(item, flags) && one.stays(item)).map((item) => rowOf(one, item)))
  }
  const lineIdOf = (row) => `row:${rowKey(row.item)}`
  const lineOf = (row) => {
    const one = readOf.get(row.item.book)
    const held = heldRequestsOf(one, row)
    return { type: 'line', id: lineIdOf(row), row, requests: flags.showRequests ? held : [], held }
  }
  /** The rows of an item's own kind above it, in the book the item is of. */
  const wayOf = (item) => readOf.get(item.book)?.relations.chainOf(item) ?? []

  const rows = listedBy.flatMap(({ one, listed }) => listed.map((item) => rowOf(one, item)))
  /** The row of the table a heading stands for, with the cells of its own kind. */
  const headingRowOf = (item) => rowOf(readOf.get(item.book), item)
  // on a page only the rows below the page's row are headings: the row itself, the rows above it and beside it are what the page says in its head
  const isBelowPage = rootId === null ? undefined : (value) => {
    const one = value && typeof value === 'object' ? readOf.get(value.book) : undefined
    return !one || !one.relations.byId.has(rootId) || one.under.has(value.id)
  }
  const nodes = groupRows(rows, groups, { arrange, lineOf, today, labelSplit, rowKind, chainOf: wayOf, headingRowOf, insideOrder, labelOrder, keyOf: rowKey, lineIdOf, isBelowPage })
  /** The rows of `kind` an item stands in, or lies below: what a screen that draws a tag for them (the gantt's "→ milestone") asks. */
  const placesOf = (item, kind) => readOf.get(item.book)?.relations.placesOf(item, kind) ?? []
  const belowOfItem = (item, kind) => (readOf.get(item.book)?.relations.belowOf(item, kind) ?? []).filter((row) => showsBy(row, { ...flags, closedMode: 'flow' }))
  return { rowKind, columns, nodes, headingIds: headingIds(nodes), grouped: groups.length > 0, wayOf, placesOf, belowOf: belowOfItem, count: rows.length, looseCount: rows.filter((row) => row.kind !== rowKind).length, hiddenCount }
}
