// The lines of a table in the order they are drawn, each with the lanes at its left: a lane is a thin line for one step of heading, in the colour of the heading's kind, that runs from the heading down through every line
// under it (the outermost heading's lane stands the furthest left). A heading that is folded has no lines under it, so its lane is its own line. The width the lanes take is the same for every line of a table, so the
// columns after them stand in one place. No screen, no request.

/** The width of one lane, the space between two, and the space before the first (px). */
export const LANE_PX = 2
export const LANE_GAP_PX = 3
export const LANE_PAD_PX = 4

/** The width of the area of `count` lanes (px); none for a table with no headings. */
export const laneWidthPx = (count) => (count === 0 ? 0 : LANE_PAD_PX + count * LANE_PX + (count - 1) * LANE_GAP_PX + LANE_GAP_PX)

/** How many headings stand inside each other at the deepest (the number of lanes a table needs). */
export const headingDepth = (nodes) => nodes.reduce((deepest, node) => (node.type === 'heading' ? Math.max(deepest, 1 + headingDepth(node.nodes)) : deepest), 0)

/**
 * @typedef {{ group: string, start: boolean, end: boolean }} Lane
 * @param {import('./groupTree.js').Node[]} nodes
 * @param {Set<string>} shut the ids of the headings that are folded
 * @returns {{ node: import('./groupTree.js').Node, lanes: Lane[] }[]} each line with the lane of every heading it stands under (the outermost first); `start` is the line a lane begins at, `end` the line it ends at
 */
export function laneRowsOf(nodes, shut) {
  const out = []
  const spans = []
  const walk = (list, groups) => {
    for (const node of list) {
      if (node.type !== 'heading') {
        out.push({ node, groups })
        continue
      }
      const own = [...groups, node.group]
      const start = out.length
      out.push({ node, groups: own })
      if (!shut.has(node.id)) walk(node.nodes, own)
      spans.push({ depth: groups.length, start, end: out.length - 1 })
    }
  }
  walk(nodes, [])
  const rows = out.map(({ node, groups }) => ({ node, lanes: groups.map((group) => ({ group, start: false, end: false })) }))
  for (const { depth, start, end } of spans) {
    rows[start].lanes[depth].start = true
    rows[end].lanes[depth].end = true
  }
  return rows
}
