// Stacked horizontal bars of a ```chart block: one bar per x, its parts side by side in the order of the header, and the
// values as written under it. A bar is as long as its sum against the largest sum. Called by the figure block.

import { Fragment } from 'react'
import ChartLegend from './ChartLegend.jsx'
import { seriesColor } from './seriesColor.js'

const sumOf = (row) => row.reduce((sum, value) => sum + (value ?? 0), 0)

// The parts of one bar from the left, as [{ series, width }] in percent of `longest`; a missing or zero value takes no
// part.
const segments = (row, longest) => row.flatMap((value, series) => (value ? [{ series, width: (value / longest) * 100 }] : []))

export default function StackedBarChart({ chart }) {
  const { series, labels, values, texts } = chart
  const longest = Math.max(...values.map(sumOf)) || 1
  return (
    <>
      <ChartLegend series={series} />
      <div className="fig-stacks">
        {labels.map((label, row) => (
          <Fragment key={row}>
            <span className="fig-stack-label">{label}</span>
            <span className="fig-stack-track">
              {segments(values[row], longest).map((part) => (
                <span
                  className="fig-segment"
                  key={part.series}
                  title={`${series[part.series]}: ${texts[row][part.series]}`}
                  style={{ width: `${part.width}%`, background: seriesColor(part.series) }}
                />
              ))}
            </span>
            <span className="fig-stack-values">
              {texts[row].map((text, s) => (
                <span className="fig-key" key={s}>
                  {series.length > 1 && <span className="fig-swatch" style={{ background: seriesColor(s) }} />}
                  {text ?? '–'}
                </span>
              ))}
            </span>
          </Fragment>
        ))}
      </div>
    </>
  )
}
