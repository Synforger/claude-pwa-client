// A ```chart, ```svg or ```flow block of a reply, drawn in place, with a button that shows the text it was drawn from. A
// block that cannot be drawn stays the code block it would otherwise be, with the reason under it; a flow chart stays
// one while its part is loading. Called by the renderer.

import { createElement, useMemo, useState } from 'react'
import { useT } from '../../../i18n/t.js'
import { useLazyModule } from '../useLazyModule.js'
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

const loadFlow = () => import('./flow/flowModule.js')

// -> what to draw ({ chart }, { image } or { flow }), { error }, or null while the part that reads it is not there
function readFigure(language, source, flowModule) {
  if (language === 'chart') return parseChart(source)
  if (language === 'flow') return flowModule?.parseFlow(source) ?? null
  const image = svgImageSource(source)
  return image ? { image } : { error: { code: 'svg' } }
}

function Drawing({ figure, flowModule, onRefused }) {
  if (figure.image) return <img className="fig-svg" src={figure.image} alt="" onError={onRefused} />
  if (figure.flow) return createElement(flowModule.FlowChart, { flow: figure.flow })
  return <Chart chart={figure.chart} />
}

export default function FigureBlock({ language, source, code }) {
  const t = useT()
  const flowModule = useLazyModule(language === 'flow' ? 'flow' : null, loadFlow)
  const figure = useMemo(() => readFigure(language, source, flowModule), [language, source, flowModule])
  const [showSource, setShowSource] = useState(false)
  // The address of the image the browser refused, so that a corrected drawing is tried again.
  const [refused, setRefused] = useState(null)

  if (figure == null) return code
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
      {showSource ? code : <Drawing figure={figure} flowModule={flowModule} onRefused={() => setRefused(figure.image)} />}
      <button type="button" className="fig-toggle" onClick={() => setShowSource((v) => !v)}>
        {showSource ? t('figure.show_figure') : t('figure.show_source')}
      </button>
    </div>
  )
}
