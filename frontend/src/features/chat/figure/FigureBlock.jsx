// A ```chart or ```svg block of a reply, drawn in place, with a button that shows the text it was drawn from. A block
// that cannot be drawn stays the code block it would otherwise be, with the reason under it. Called by the renderer.

import { useMemo, useState } from 'react'
import { useT } from '../../../i18n/t.js'
import { parseChart } from './parseChart.js'
import { svgImageSource } from './svgImageSource.js'
import BarChart from './BarChart.jsx'
import LineChart from './LineChart.jsx'
import StackedBarChart from './StackedBarChart.jsx'
import './figure.css'

const CHARTS = { bar: BarChart, line: LineChart, stack: StackedBarChart }

function Chart({ chart }) {
  const Plot = CHARTS[chart.type]
  // One series needs no legend: its name (= the unit, mostly) stands under the title.
  const name = chart.series.length === 1 ? chart.series[0] : ''
  return (
    <div className="fig-chart">
      {chart.title && <div className="fig-title">{chart.title}</div>}
      {name && <div className="fig-subtitle">{name}</div>}
      <Plot chart={chart} />
    </div>
  )
}

function readFigure(language, source) {
  if (language === 'chart') return parseChart(source)
  const image = svgImageSource(source)
  return image ? { image } : { error: { code: 'svg' } }
}

export default function FigureBlock({ language, source, code }) {
  const t = useT()
  const figure = useMemo(() => readFigure(language, source), [language, source])
  const [showSource, setShowSource] = useState(false)
  // The address of the image the browser refused, so that a corrected drawing is tried again.
  const [refused, setRefused] = useState(null)

  const error = figure.error ?? (figure.image && figure.image === refused ? { code: 'svg' } : null)
  if (error) {
    return (
      <div className="md-figure">
        {code}
        <div className="fig-error">{t(`figure.error.${error.code}`, { line: error.line, value: error.value })}</div>
      </div>
    )
  }
  return (
    <div className="md-figure">
      {showSource ? code : figure.image
        ? <img className="fig-svg" src={figure.image} alt="" onError={() => setRefused(figure.image)} />
        : <Chart chart={figure.chart} />}
      <button type="button" className="fig-toggle" onClick={() => setShowSource((v) => !v)}>
        {showSource ? t('figure.show_figure') : t('figure.show_source')}
      </button>
    </div>
  )
}
