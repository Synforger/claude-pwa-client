// The legend of a chart with two or more series: a swatch and the name of each, in the order of the header. Called by
// the bar charts.

import { seriesColor } from './seriesColor.js'

export default function ChartLegend({ series }) {
  if (series.length < 2) return null
  return (
    <div className="fig-legend">
      {series.map((name, s) => (
        <span className="fig-key" key={s}>
          <span className="fig-swatch" style={{ background: seriesColor(s) }} />{name}
        </span>
      ))}
    </div>
  )
}
