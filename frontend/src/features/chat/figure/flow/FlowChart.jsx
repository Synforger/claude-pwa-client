// A flow chart drawn as SVG at its own size: boxes with their words, arrows, and the text on an arrow. Called by the
// figure block through flowModule.js.

import { useId, useMemo } from 'react'
import { ARROW_FONT_PX, ARROW_TEXT_HEIGHT_PX, BOX_FONT_PX, HEAD_PX, LINE_PX, layoutFlow } from './layoutFlow.js'
import './flow.css'

// Lowers a baseline from the middle of a line, so the letters stand centred on it (WebKit does not hand
// `dominant-baseline` down to a tspan).
const BASELINE_SHIFT = '0.35em'

// the middle of the `row`-th line of a box, whose lines stand centred in it
const lineMiddle = (box, row) => box.y + (box.height - box.lines.length * LINE_PX) / 2 + LINE_PX * (row + 0.5)

export default function FlowChart({ flow }) {
  const layout = useMemo(() => layoutFlow(flow), [flow])
  // `url(#…)` takes no punctuation of the ids React makes
  const head = `fig-flow-head-${useId().replace(/[^A-Za-z0-9]/g, '')}`
  return (
    <div className="fig-flow">
      <svg width={layout.width} height={layout.height} viewBox={`0 0 ${layout.width} ${layout.height}`}>
        <defs>
          <marker id={head} markerWidth={HEAD_PX} markerHeight={HEAD_PX} refX={HEAD_PX - 1} refY={HEAD_PX / 2} orient="auto"
            markerUnits="userSpaceOnUse">
            <path className="fig-flow-head" d={`M0 0L${HEAD_PX} ${HEAD_PX / 2}L0 ${HEAD_PX}z`} />
          </marker>
        </defs>
        {layout.arrows.map((arrow, i) => (
          <path className="fig-flow-arrow" key={i} d={arrow.path} markerEnd={`url(#${head})`} />
        ))}
        {layout.boxes.map((box, i) => (
          <g className="fig-flow-box" key={i}>
            <rect x={box.x} y={box.y} width={box.width} height={box.height} rx="6" />
            <text textAnchor="middle" fontSize={BOX_FONT_PX}>
              {box.lines.map((line, row) => (
                <tspan key={row} x={box.x + box.width / 2} y={lineMiddle(box, row)} dy={BASELINE_SHIFT}>
                  {line}
                </tspan>
              ))}
            </text>
          </g>
        ))}
        {/* last, so that no arrow runs over the text of another */}
        {layout.arrows.map(({ text }, i) => text && (
          <g className="fig-flow-text" key={i}>
            <rect x={text.x - text.width / 2} y={text.y - ARROW_TEXT_HEIGHT_PX / 2} width={text.width}
              height={ARROW_TEXT_HEIGHT_PX} rx="3" />
            <text x={text.x} y={text.y} dy={BASELINE_SHIFT} textAnchor="middle" fontSize={ARROW_FONT_PX}>{text.text}</text>
          </g>
        ))}
      </svg>
    </div>
  )
}
