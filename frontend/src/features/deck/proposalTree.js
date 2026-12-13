// The picture of one proposal as a tree: the entries of a bundle laid under the way from the goal to each of them, so that rows that share a
// project stand under one project line, and what each entry does (a row put forward, a change with the old and the new value, a cancel).
// Pure: the screen only draws it. Used by ProposalTree.jsx.

/** The fields a change may carry, in the order they are shown. `parent_id` is shown as the place the row moves to. */
export const CHANGE_FIELD_ORDER = ['title', 'done_condition', 'deadline', 'deadline_with', 'parent_id']

/**
 * @typedef {{ id: number, level: string, title: string, entry: import('./proposalData.js').BundleEntry | null, children: Node[] }} Node
 * @param {import('./proposalData.js').BundleEntry[]} entries
 * @returns {Node[]} the steps of the way that the entries share, each with the steps and the entries inside it, in the order they were put forward
 */
export function treeOf(entries) {
  const roots = []
  const known = new Map()
  const place = (list, step) => {
    let node = known.get(step.id)
    if (!node) {
      node = { id: step.id, level: step.level, title: step.title, entry: null, children: [] }
      known.set(step.id, node)
      list.push(node)
    }
    return node
  }
  for (const entry of entries) {
    let list = roots
    for (const step of entry.path) list = place(list, step).children
    place(list, entry.item).entry = entry
  }
  return roots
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

/** How many rows of the tree the operator decides (the entries; the steps of the way that are not entries are only the way). */
export function entryCount(nodes) {
  return nodes.reduce((total, node) => total + (node.entry ? 1 : 0) + entryCount(node.children), 0)
}
