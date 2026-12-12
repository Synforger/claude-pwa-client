// The gantt: the rows as the list's tree (goals down to subtasks, folded as the list is) with a bar each over the days of the width the
// operator picked, and a line from each row to the rows that wait for it. It only reads; a row's days are set with `tabs deck`.

import { useMemo, useState } from 'react'
import { useT } from '../../i18n/t.js'
import GanttChart from './GanttChart.jsx'
import { ganttChart } from './ganttData.js'
import GanttWidth from './GanttWidth.jsx'
import { DEFAULT_WIDTH } from './ganttRange.js'
import { useFolds } from './foldState.js'
import ListScope from './ListScope.jsx'
import { useBoard } from './useBoard.js'
import { useTierScope } from './useTierScope.js'
import './Board.css'
import './Gantt.css'

export default function GanttView() {
  const t = useT()
  const { loaded, today, books, readFailure, reload } = useBoard()
  const { open, scope, scopeAll, setScopeAll, withAgent } = useTierScope(books)
  const { pressed, toggle } = useFolds()
  const [width, setWidth] = useState(DEFAULT_WIDTH)
  const [showClosed, setShowClosed] = useState(false)
  const chart = useMemo(
    () => (today ? ganttChart(books, { scope, showClosed, pressed, today, width }) : null),
    [books, scope, showClosed, pressed, today, width],
  )
  const hasRows = books.some((book) => book.items.length > 0)

  return (
    <div className="deck-pane deck-pane-board deck-list deck-gantt" data-testid="deck-gantt">
      {readFailure && (
        <div className="deck-read-failure" role="alert" data-testid="deck-read-failure">
          <span>{t('deck.read_failed')}</span>
          <button type="button" className="deck-choice" onClick={reload} data-testid="deck-retry">{t('deck.retry')}</button>
        </div>
      )}
      {!loaded && !readFailure && <span className="dim" data-testid="deck-loading">{t('deck.loading')}</span>}
      {loaded && !hasRows && <p className="dim" data-testid="deck-gantt-empty">{t('deck.list_empty')}</p>}
      {hasRows && (
        <ListScope open={open} withAgent={withAgent} scopeAll={scopeAll} onScope={setScopeAll} showClosed={showClosed} onShowClosed={setShowClosed} t={t} />
      )}
      {hasRows && chart && chart.rows.length === 0 && <p className="dim" data-testid="deck-gantt-none-shown">{t('deck.gantt_none_shown')}</p>}
      {chart && chart.rows.length > 0 && (
        <>
          <div className="deck-gantt-head" data-testid="deck-gantt-head">
            <span className="deck-gantt-heading">{t('deck.pane_gantt')}</span>
            <GanttWidth width={width} onWidth={setWidth} t={t} />
          </div>
          <div className="deck-gantt-scroll" data-testid="deck-gantt-scroll">
            <GanttChart chart={chart} today={today} toggle={toggle} t={t} />
          </div>
        </>
      )}
    </div>
  )
}
