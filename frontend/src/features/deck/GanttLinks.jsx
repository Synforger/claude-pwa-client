// The lines of dependence over the rows of the gantt, drawn in pixels over the track (the days' side of the chart): each from the end of the
// bar of the row that comes first to the start of the bar of the row that waits (see ganttRoute.js). A line is grey and solid; one that is
// broken (the waiting row starts before the first is done, or the first ends after its deadline) is a thick bright dashed line with a "!" badge
// at the waiting row, never red, which the deadline and a late row keep.

import { useLayoutEffect, useRef, useState } from 'react'
import { linkRoute } from './ganttRoute.js'

const pointsText = (points) => points.map(([x, y]) => `${x},${y}`).join(' ')

/** The width of the layer in pixels: what it measures once it stands on the screen, else `fallback` (the days at their least width). */
function useWidth(ref, fallback) {
  const [measured, setMeasured] = useState(0)
  useLayoutEffect(() => {
    const element = ref.current
    if (!element || typeof ResizeObserver === 'undefined') return undefined
    const observer = new ResizeObserver(() => setMeasured(element.getBoundingClientRect().width))
    observer.observe(element)
    return () => observer.disconnect()
  }, [ref])
  return measured || fallback
}

export default function GanttLinks({ links, rowCount, groupCount, rowHeight, gapHeight, dayCount, dayPx }) {
  const ref = useRef(null)
  const width = useWidth(ref, dayCount * dayPx)
  const size = { dayWidth: width / dayCount, rowHeight, gapHeight }
  // The layer stands even with no line, so its width is measured from the first and a line that comes later (a fold opened, a width
  // picked) is drawn at the width on the screen.
  return (
    <div ref={ref} className="deck-gantt-links" aria-hidden="true" data-testid="deck-gantt-links">
      {links.length > 0 && (
        <svg width={width} height={rowCount * rowHeight + Math.max(0, groupCount - 1) * gapHeight}>
          {links.map((link) => {
            const { points, head, badge } = linkRoute(link, size)
            return (
              <g key={link.key} className={`deck-gantt-link${link.broken ? ' deck-gantt-link-broken' : ''}`} data-testid="deck-gantt-link" data-broken={link.broken ? 'true' : undefined}>
                <polyline className="deck-gantt-link-line" points={pointsText(points)} data-testid="deck-gantt-link-line" />
                <polygon className="deck-gantt-link-head" points={pointsText(head)} />
                {badge && (
                  <g className="deck-gantt-link-badge" data-testid="deck-gantt-link-badge">
                    <circle cx={badge.x} cy={badge.y} r="6" />
                    <text x={badge.x} y={badge.y} textAnchor="middle" dominantBaseline="central">!</text>
                  </g>
                )}
              </g>
            )
          })}
        </svg>
      )}
    </div>
  )
}
