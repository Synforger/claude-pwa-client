// The path of one line of dependence over the gantt, in pixels: out of the end of the bar that comes first by a short stub to the right, down
// (or up) beside the waiting row's bar, and into the start of its bar from the side, with a large arrowhead. A line whose waiting bar starts
// before the first one ends (no room for the stub and the gap) goes round: out by the stub, along the line between the two rows, then down
// beside the waiting bar. No screen, no request.

export const STUB_PX = 8
export const LEAD_PX = 10
export const HEAD_LENGTH_PX = 9
export const HEAD_WIDTH_PX = 10
// The badge of a line that is broken: a small circle at the left of the waiting row's line, and never left of the layer the lines are drawn in.
export const BADGE_RADIUS_PX = 6

/**
 * @param {import('./ganttLinks.js').GanttLink} link
 * @param {{ dayWidth: number, rowHeight: number, gapHeight?: number }} size the width of a day, the height of a row and the gap between two boxes of rows (0 when none), in pixels
 * @returns {{ points: [number, number][], head: [number, number][], badge: { x: number, y: number } | null }}
 *   `points` is the line from the first bar's end to the base of the arrowhead, `head` the three corners of the arrowhead
 */
export function linkRoute(link, { dayWidth, rowHeight, gapHeight = 0 }) {
  const endX = (link.fromDay + 1) * dayWidth
  const startX = link.toDay * dayWidth
  // a row is below the gaps of the boxes above it: one for each box before its own
  const fromY = link.fromAt * rowHeight + (link.fromGroup ?? 0) * gapHeight + rowHeight / 2
  const toY = link.toAt * rowHeight + (link.toGroup ?? 0) * gapHeight + rowHeight / 2
  const sideX = startX - LEAD_PX
  const baseX = startX - HEAD_LENGTH_PX
  const hasRoom = sideX >= endX + STUB_PX
  const boundaryY = toY > fromY ? fromY + rowHeight / 2 : fromY - rowHeight / 2
  const points = hasRoom
    ? [[endX, fromY], [sideX, fromY], [sideX, toY], [baseX, toY]]
    : [[endX, fromY], [endX + STUB_PX, fromY], [endX + STUB_PX, boundaryY], [sideX, boundaryY], [sideX, toY], [baseX, toY]]
  const head = [[startX, toY], [baseX, toY - HEAD_WIDTH_PX / 2], [baseX, toY + HEAD_WIDTH_PX / 2]]
  return { points, head, badge: link.broken ? { x: Math.max(sideX - BADGE_RADIUS_PX - 3, BADGE_RADIUS_PX + 1), y: toY } : null }
}
