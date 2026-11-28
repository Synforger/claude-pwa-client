// Horizontal bars of a ```chart block: one group per x, one bar per series, the value as written beside each bar.
// Called by the figure block. The bars are plain boxes, so long labels wrap like any text.

import { Fragment } from 'react'
import { seriesColor } from './seriesColor.js'

const percentOf = (part, whole) => `${(part / whole) * 100}%`

export default function BarChart({ chart }) {
  const { series, labels, values, texts } = chart
  const numbers = values.flat().filter((value) => value != null)
  // Bars always start at zero; negative values grow to the left of it.
  const low = Math.min(0, ...numbers)
  const range = Math.max(0, ...numbers) - low || 1
  return (
    <>
      {series.length > 1 && (
        <div className="fig-legend">
          {series.map((name, s) => (
            <span className="fig-key" key={s}>
              <span className="fig-swatch" style={{ background: seriesColor(s) }} />{name}
            </span>
          ))}
        </div>
      )}
      <div className="fig-bars">
        {labels.map((label, row) => (
          <Fragment key={row}>
            <span className="fig-bar-label" style={{ gridRow: `span ${series.length}` }}>{label}</span>
            {values[row].map((value, s) => (
              <Fragment key={s}>
                <span className="fig-bar-track">
                  {low < 0 && <span className="fig-bar-zero" style={{ left: percentOf(-low, range) }} />}
                  {value != null && value !== 0 && (
                    <span
                      className={value < 0 ? 'fig-bar negative' : 'fig-bar'}
                      title={series.length > 1 ? `${series[s]}: ${texts[row][s]}` : texts[row][s]}
                      style={{
                        left: percentOf(Math.min(value, 0) - low, range),
                        width: percentOf(Math.abs(value), range),
                        background: seriesColor(s),
                      }}
                    />
                  )}
                </span>
                <span className="fig-bar-value">{texts[row][s] ?? '–'}</span>
              </Fragment>
            ))}
          </Fragment>
        ))}
      </div>
    </>
  )
}
