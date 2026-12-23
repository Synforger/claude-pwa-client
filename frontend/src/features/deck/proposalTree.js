// The picture of one proposal as the list draws it: the rows a bundle puts forward or changes, each under the way from the goal to the place it
// would stand in (a row that moves, under the place it moves to), and beside them, faint, the rows that are in that place now, so that the
// operator sees where each lands. The rows are real rows of the book (the screen already has the book), so the list's own parts draw them;
// what is made here is only which rows, under which parent. Also the counts and the places a bundle's heading names. Pure: the screen only
// draws it. Used by ProposalTree.jsx, ProposalCard.jsx and turn/turnSources.js.

import { isClosed, rowKey } from './boardData.js'

/** The fields a change may carry, in the order they are shown. `parent_id` is shown as the place the row moves to. */
export const CHANGE_FIELD_ORDER = ['title', 'done_condition', 'overview', 'deadline', 'deadline_with', 'parent_id']

/** How many rows that are in a place now stand beside the rows that land in it. */
export const NEIGHBOURS_SHOWN = 4

const WAY_LEVELS = new Set(['goal', 'project'])

const COUNT_ORDER = ['add', 'move', 'cancel', 'edit']
// how many row titles the heading of a bundle with no sentence names
const UNTITLED_SHOWN = 2

/** What an entry does to its row: it is put forward (`add`), cancelled, moved to another parent, or only has fields changed (`edit`). */
export function actionOf(entry) {
  if (entry.kind === 'add') return 'add'
  if (entry.cancel) return 'cancel'
  return entry.changes && 'parent_id' in entry.changes ? 'move' : 'edit'
}

/** @returns {{ add: number, move: number, cancel: number, edit: number }} how many entries of a bundle do each */
export function countsOf(entries) {
  const counts = { add: 0, move: 0, cancel: 0, edit: 0 }
  for (const entry of entries) counts[actionOf(entry)] += 1
  return counts
}

/** "足す 3・移す 1": what the bundle does, each kind it has. */
export function countsText(entries, t) {
  const counts = countsOf(entries)
  return COUNT_ORDER.filter((kind) => counts[kind] > 0).map((kind) => t(`deck.proposal_n_${kind}`, { count: counts[kind] })).join(t('deck.proposal_n_sep'))
}

/** The heading of a bundle: the sentence the tab gave it, else (a bundle made before there was one) the titles of its first rows and what it does to them; the rows of no proposal say that they are. */
export function headingOf(bundle, t) {
  const { entries } = bundle
  if (bundle.id === null) return t('deck.proposal_loose_title', { count: entries.length })
  if (bundle.summary) return bundle.summary
  const titles = entries.slice(0, UNTITLED_SHOWN).map((entry) => t('deck.proposal_quoted', { title: entry.item.title })).join('')
  const more = entries.length - UNTITLED_SHOWN
  return t('deck.proposal_untitled', { titles, more: more > 0 ? t('deck.proposal_untitled_more', { count: more }) : '', counts: countsText(entries, t) })
}

/** The goal and project steps of the way to the place an entry lands in: the way it carries, or for a move the place it moves to with what is above it in the book. */
function placeOf(entry, byId) {
  const moved = entry.changes?.parent_id
  if (!moved) return entry.path.filter((step) => WAY_LEVELS.has(step.level))
  if (!moved.to) return []
  const steps = []
  for (let row = byId.get(moved.to.id); row; row = byId.get(row.parent_id)) steps.unshift(row)
  const way = (steps.length > 0 ? steps : [moved.to]).filter((step) => WAY_LEVELS.has(step.level))
  return way.length > 0 ? way : [moved.to]
}

/**
 * The places the entries of a bundle land in, as the heading names them: for each goal (a theme) once, the projects of it; a place with no goal above it stands under none.
 * A place the entries share is named once, and the places stand in the order the entries first name them.
 * @param {import('./proposalData.js').BundleEntry[]} entries
 * @param {import('./boardData.js').Item[]} [bookRows] the book's rows, which tell the goal above a place a row moves to
 * @returns {{ goal: { id: number, level: string, title: string } | null, projects: { id: number, level: string, title: string }[] }[]}
 */
export function routeOf(entries, bookRows = []) {
  const byId = new Map(bookRows.map((row) => [row.id, row]))
  const goals = new Map()
  for (const entry of entries) {
    const way = placeOf(entry, byId)
    const goal = way.find((step) => step.level === 'goal') ?? null
    const key = goal ? goal.id : ''
    if (!goals.has(key)) goals.set(key, { goal, projects: [] })
    const group = goals.get(key)
    for (const step of way.filter((one) => one.level !== 'goal')) if (!group.projects.some((known) => known.id === step.id)) group.projects.push(step)
  }
  return [...goals.values()].filter(({ goal, projects }) => goal || projects.length > 0)
}

const textOf = (value) => (typeof value === 'string' && value.trim() ? value.trim() : null)

/**
 * What a change entry writes, field by field. A parent is told by its title (null when there is none above).
 * @param {import('./proposalData.js').BundleEntry} entry
 * @returns {{ field: string, from: string | null, to: string | null }[]}
 */
export function diffOf(entry) {
  const changes = entry.changes || {}
  return CHANGE_FIELD_ORDER.filter((field) => field in changes).map((field) => {
    const { from, to } = changes[field] || {}
    return field === 'parent_id'
      ? { field, from: from ? from.title : null, to: to ? to.title : null }
      : { field, from: textOf(from), to: textOf(to) }
  })
}

/** A row the book does not have (the screen has not read it yet): the step of a path made into a row, so that the way is drawn all the same. */
const stepRow = (book, step, parentId) => ({
  id: step.id, book, level: step.level, title: step.title, parent_id: parentId, state: 'todo', labels: [], marks: [], position: 0,
  permanent_key: step.permanent_key ?? null, owner: null, assignee: null,
})

/**
 * The rows to draw for a bundle.
 * @param {{ book: string, entries: import('./proposalData.js').BundleEntry[] }} bundle
 * @param {import('./boardData.js').Item[]} bookRows every row of the book as the screen has them (empty before they are read)
 * @returns {{ items: import('./boardData.js').Item[], entryOf: Map<number, object>, faint: Set<number>, openKeys: Set<string>, hidden: number }}
 *   `items` are the rows (an entry's row with the parent it would have), `entryOf` the entry of each row it is about, `faint` the rows that only stand
 *   beside them, `openKeys` the folds to open (every row that holds one of them), `hidden` how many of the rows beside are left out
 */
export function proposalRows(bundle, bookRows) {
  const known = new Map(bookRows.map((row) => [row.id, row]))
  const items = new Map()
  const entryOf = new Map()
  for (const entry of bundle.entries) {
    const moved = entry.changes?.parent_id
    const base = known.get(entry.item.id) ?? entry.item
    items.set(base.id, moved ? { ...base, parent_id: moved.to ? moved.to.id : null } : base)
    entryOf.set(base.id, entry)
  }
  // the way: from the book when it has the rows, else from what the entry carries
  for (const entry of bundle.entries) {
    const moved = entry.changes?.parent_id
    if (moved?.to && !items.has(moved.to.id) && !known.has(moved.to.id)) items.set(moved.to.id, stepRow(bundle.book, moved.to, null))
    let up = known.get(moved ? moved.to?.id : entry.item.parent_id)
    while (up && !items.has(up.id)) {
      items.set(up.id, up)
      up = known.get(up.parent_id)
    }
    if (!moved && !known.has(entry.item.parent_id)) {
      entry.path.forEach((step, at) => { if (!items.has(step.id)) items.set(step.id, stepRow(bundle.book, step, at === 0 ? null : entry.path[at - 1].id)) })
    }
  }
  const faint = new Set()
  let hidden = 0
  for (const parentId of new Set([...items.values()].map((row) => row.parent_id).filter((id) => id !== null))) {
    const beside = bookRows.filter((row) => row.parent_id === parentId && !items.has(row.id) && !isClosed(row))
    for (const row of beside.slice(0, NEIGHBOURS_SHOWN)) {
      items.set(row.id, row)
      faint.add(row.id)
    }
    hidden += Math.max(0, beside.length - NEIGHBOURS_SHOWN)
  }
  const rows = [...items.values()]
  const parents = new Set(rows.map((row) => row.parent_id))
  return { items: rows, entryOf, faint, openKeys: new Set(rows.filter((row) => parents.has(row.id)).map((row) => rowKey(row))), hidden }
}

/** The tree's nodes with the rows that only stand beside the entries marked as the way (the list draws those faint). */
export function marked(nodes, faint) {
  return nodes.map((node) => ({ ...node, isWay: faint.has(node.item.id), children: marked(node.children, faint) }))
}
