// Lines of a ```chart block, drawn in the width the reply has. The row under the plot reads the values of one x: the
// last one at first, the one under the finger or the pointer after that. Called by the figure block.

import { useLayoutEffect, useRef, useState } from 'react'
import { fittingLabels, formatTicks, niceTicks, textWidth } from './chartScale.js'
import { seriesColor } from './seriesColor.js'

const DEFAULT_WIDTH = 320       // drawn before the width is measured (= and where nothing can measure it)
const HEIGHT = 170
const TOP = 8
const BOTTOM = 20               // room for the x labels
const SIDE = 6                  // room for a marker at either end of the plot
const TICK_GAP = 6
const MARKER_ROWS = 12          // up to this many rows every point gets a marker
const AXIS_LABEL_CHARS = 12     // longer x labels are cut on the axis; the row under the plot reads them whole

function useWidth() {
  const ref = useRef(null)
  const [width, setWidth] = useState(DEFAULT_WIDTH)
  useLayoutEffect(() => {
    const node = ref.current
    if (!node || typeof ResizeObserver === 'undefined') return undefined
    const measure = () => { if (node.clientWidth > 0) setWidth(node.clientWidth) }
    measure()
    const observer = new ResizeObserver(measure)
    observer.observe(node)
    return () => observer.disconnect()
  }, [])
  return [ref, width]
}

// The path of one series; a missing value breaks the line.
function linePath(points) {
  let path = ''
  let pen = 'M'
  for (const point of points) {
    if (point == null) { pen = 'M'; continue }
    path += `${pen}${point.x.toFixed(1)} ${point.y.toFixed(1)}`
    pen = 'L'
  }
  return path
}

export default function LineChart({ chart }) {
  const { title, xName, series, labels, values, texts, percent } = chart
  const [ref, width] = useWidth()
  const [picked, setPicked] = useState(null)
  const at = picked == null ? labels.length - 1 : Math.min(picked, labels.length - 1)

  const numbers = values.flat().filter((value) => value != null)
  const ticks = niceTicks(Math.min(...numbers), Math.max(...numbers))
  const tickTexts = formatTicks(ticks, percent)
  const left = Math.max(...tickTexts.map(textWidth)) + TICK_GAP
  const [first, last] = [left + SIDE, width - SIDE]
  const xs = labels.map((_, i) => (labels.length === 1 ? (first + last) / 2 : first + ((last - first) * i) / (labels.length - 1)))
  const y = (value) => TOP + (HEIGHT - TOP - BOTTOM) * (1 - (value - ticks[0]) / (ticks[ticks.length - 1] - ticks[0]))
  const short = labels.map((label) => (label.length > AXIS_LABEL_CHARS ? `${label.slice(0, AXIS_LABEL_CHARS)}…` : label))

  const pick = (event) => {
    const x = event.clientX - event.currentTarget.getBoundingClientRect().left
    let nearest = 0
    xs.forEach((value, i) => { if (Math.abs(value - x) < Math.abs(xs[nearest] - x)) nearest = i })
    setPicked(nearest)
  }

  return (
    <div ref={ref}>
      <svg
        className="fig-plot"
        width="100%"
        height={HEIGHT}
        viewBox={`0 0 ${width} ${HEIGHT}`}
        role="img"
        aria-label={title || `${series.join(', ')} / ${xName}`}
        onPointerDown={pick}
        onPointerMove={pick}
      >
        {ticks.map((tick, i) => (
          <g key={tick}>
            <line className="fig-grid" x1={left} x2={width} y1={y(tick)} y2={y(tick)} />
            <text className="fig-tick" x={left - TICK_GAP} y={y(tick)} textAnchor="end" dominantBaseline="middle">{tickTexts[i]}</text>
          </g>
        ))}
        {fittingLabels(xs, short, width).map(({ index, x }) => (
          <text className="fig-tick" key={index} x={x} y={HEIGHT - 5} textAnchor="middle">{short[index]}</text>
        ))}
        <line className="fig-cursor" x1={xs[at]} x2={xs[at]} y1={TOP} y2={HEIGHT - BOTTOM} />
        {series.map((_, s) => {
          const points = values.map((row, i) => (row[s] == null ? null : { x: xs[i], y: y(row[s]) }))
          return (
            <g key={s}>
              <path className="fig-line" d={linePath(points)} style={{ stroke: seriesColor(s) }} />
              {points.map((point, i) => {
                // A point with no neighbour draws no line, so it always needs its marker.
                const alone = points[i - 1] == null && points[i + 1] == null
                if (point == null || !(alone || i === at || labels.length <= MARKER_ROWS)) return null
                return <circle className="fig-marker" key={i} cx={point.x} cy={point.y} r="4" style={{ fill: seriesColor(s) }} />
              })}
            </g>
          )
        })}
      </svg>
      <div className="fig-legend fig-readout">
        <span className="fig-readout-x">{labels[at]}</span>
        {series.map((name, s) => (
          <span className="fig-key" key={s}>
            <span className="fig-swatch" style={{ background: seriesColor(s) }} />
            {series.length > 1 && <span>{name}</span>}
            <strong>{texts[at][s] ?? '–'}</strong>
          </span>
        ))}
      </div>
    </div>
  )
}
