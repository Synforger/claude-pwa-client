// How the rows of a book stand to each other as the table reads them: the kind of a row (theme, milestone, PJ, task, request), the rows above it of a kind (its places: the themes it is in,
// the milestones it works toward, the PJ it is a task of), the rows of a kind below it, and the way up through the rows of its own kind (a theme in a theme). A theme, a PJ and a milestone have
// several parents (`theme_ids`, `milestone_ids` of the row); a task and a request have one (`parent_id`). A row with no `theme_ids` (a machine that does not send them) has its parent as the one theme,
// and no `milestone_ids` is read from its parent (a PJ under a milestone) and the lines of the book. No screen, no request.

export const THEME = 'theme'
export const MILESTONE = 'milestone'
export const PROJECT = 'project'
export const TASK = 'task'
export const REQUEST = 'request'

/** The kinds a table can take its rows from, the ones above first. */
export const ROW_KINDS = [THEME, MILESTONE, PROJECT, TASK]

const KIND_OF_LEVEL = { goal: THEME, milestone: MILESTONE, project: PROJECT, task: TASK, subtask: REQUEST }
const RANK = { [THEME]: 0, [MILESTONE]: 1, [PROJECT]: 2, [TASK]: 3, [REQUEST]: 4 }
const MILESTONE_LINE = 'milestone'

/** @param {{ level: string }} item @returns {string | null} the kind of the row, null for a level the table does not know */
export const kindOf = (item) => KIND_OF_LEVEL[item.level] ?? null

/** Whether `kind` stands above `other` (a theme above a PJ). */
export const isAbove = (kind, other) => RANK[kind] < RANK[other]

const unique = (rows) => [...new Set(rows)]

/**
 * @param {{ items: object[], links?: { kind: string, item_id: number, other_id: number | null }[] }} book
 * @returns {{
 *   byId: Map<number, object>,
 *   parentsOf: (item: object) => object[],
 *   placesOf: (item: object, kind: string) => object[],
 *   belowOf: (item: object, kind: string) => object[],
 *   childrenOf: (item: object) => object[],
 *   chainOf: (item: object) => object[],
 *   underIds: (rootId: number) => Set<number>,
 *   ancestorIds: (matching: (item: object) => boolean) => Set<number>,
 * }}
 */
export function relationsOf(book) {
  const { items } = book
  const byId = new Map(items.map((item) => [item.id, item]))
  const lineMilestones = new Map()
  for (const link of book.links || []) {
    if (link.kind !== MILESTONE_LINE || link.other_id == null) continue
    lineMilestones.set(link.item_id, [...(lineMilestones.get(link.item_id) || []), link.other_id])
  }
  const themeIds = (item) => (Array.isArray(item.theme_ids) ? item.theme_ids : byId.get(item.parent_id)?.level === 'goal' ? [item.parent_id] : [])
  const milestoneIds = (item) => {
    if (Array.isArray(item.milestone_ids)) return item.milestone_ids
    const first = item.level === 'project' && byId.get(item.parent_id)?.level === 'milestone' ? [item.parent_id] : []
    return unique([...first, ...(lineMilestones.get(item.id) || [])])
  }

  const parentCache = new Map()
  /** The rows directly above a row: the themes then the milestones of a theme, a milestone or a PJ, the one parent of a task or a request. */
  const parentsOf = (item) => {
    if (!parentCache.has(item.id)) {
      const kind = kindOf(item)
      const ids = kind === TASK || kind === REQUEST ? [item.parent_id] : [...themeIds(item), ...milestoneIds(item)]
      parentCache.set(item.id, unique(ids.map((id) => byId.get(id)).filter(Boolean)))
    }
    return parentCache.get(item.id)
  }

  const children = new Map()
  for (const item of items) for (const parent of parentsOf(item)) children.set(parent.id, [...(children.get(parent.id) || []), item])

  const placeCache = new Map()
  /**
   * The rows of `kind` a row stands in: its direct parents of that kind, else (through the parents that stand between) theirs. A PJ with no theme of its own is in the theme of its milestone;
   * a task is in the themes and milestones of its PJ. Nothing for a kind that is not above the row's (a theme has no PJ), and for the kind of the row itself only its parents of that kind (a theme in a theme).
   */
  const placesOf = (item, kind) => {
    const key = `${item.id}:${kind}`
    if (!placeCache.has(key)) {
      const own = kindOf(item)
      let found = []
      if (own && !isAbove(own, kind)) {
        const direct = parentsOf(item)
        found = direct.filter((parent) => kindOf(parent) === kind)
        if (found.length === 0) found = unique(direct.filter((parent) => isAbove(kind, kindOf(parent))).flatMap((parent) => placesOf(parent, kind)))
      }
      placeCache.set(key, found)
    }
    return placeCache.get(key)
  }

  /** The rows of `kind` (every row when it is null) anywhere below a row, the rows under the rows under it too, each once, the row itself left out. */
  const belowOf = (item, kind) => {
    const seen = new Set([item.id])
    const found = []
    const walk = (row) => {
      for (const child of children.get(row.id) || []) {
        if (seen.has(child.id)) continue
        seen.add(child.id)
        if (kind === null || kindOf(child) === kind) found.push(child)
        walk(child)
      }
    }
    walk(item)
    return found
  }

  /** The rows of the item's own kind above it by the first parent of that kind each time, the highest first (the way a nested heading goes down). A loop is cut. */
  const chainOf = (item) => {
    const chain = []
    const seen = new Set([item.id])
    for (let row = placesOf(item, kindOf(item))[0]; row && !seen.has(row.id); row = placesOf(row, kindOf(row))[0]) {
      seen.add(row.id)
      chain.unshift(row)
    }
    return chain
  }

  const underIds = (rootId) => {
    const root = byId.get(rootId)
    return root ? new Set(belowOf(root, null).map((row) => row.id)) : new Set()
  }

  /** The ids of the rows `matching` and of every row above them. */
  const ancestorIds = (matching) => {
    const kept = new Set()
    const raise = (row) => {
      if (kept.has(row.id)) return
      kept.add(row.id)
      for (const parent of parentsOf(row)) raise(parent)
    }
    for (const item of items) if (matching(item)) raise(item)
    return kept
  }

  const childrenOf = (item) => children.get(item.id) || []

  return { byId, parentsOf, placesOf, belowOf, childrenOf, chainOf, underIds, ancestorIds }
}
