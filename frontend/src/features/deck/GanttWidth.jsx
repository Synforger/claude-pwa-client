// The switch of the gantt's width (a week, a month, three months, half a year, a year), in a row of its own at the right, over the chart.

import { WIDTH_NAMES } from './ganttRange.js'

export default function GanttWidth({ width, onWidth, t }) {
  return (
    <div className="deck-list-scope deck-gantt-width" role="group" aria-label={t('deck.gantt_width')} data-testid="deck-gantt-width">
      {WIDTH_NAMES.map((name) => (
        <button key={name} type="button" className="deck-choice" aria-pressed={width === name} onClick={() => onWidth(name)} data-testid={`deck-gantt-width-${name}`}>
          {t(`deck.gantt_width_${name}`)}
        </button>
      ))}
    </div>
  )
}
