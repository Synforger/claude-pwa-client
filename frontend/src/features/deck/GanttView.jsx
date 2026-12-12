// The gantt: each project with its tasks as horizontal bars over the days from a week before today to five weeks after it, cut by the
// bar of the task seat (the tiers, the order, done and cancelled rows). It only reads; a task's days are set with `tabs deck`.

import { useMemo } from 'react'
import { useT } from '../../i18n/t.js'
import GanttChart from './GanttChart.jsx'
import { ganttGroups } from './ganttData.js'
import { taskEntries } from './taskEntries.js'
import { useBoard } from './useBoard.js'
import { keepYours } from './rowScope.js'
import { useTaskRows } from './useTaskRows.js'
import './Board.css'
import './Gantt.css'

export default function GanttView() {
  const t = useT()
  const { loaded, today, books: allBooks, readFailure, reload } = useBoard()
  const { books, scope, onlyYou, showClosed } = useTaskRows(allBooks)
  const chart = useMemo(
    () => (today ? ganttGroups(keepYours(taskEntries(books, scope), onlyYou), today, { showClosed }) : null),
    [books, scope, onlyYou, showClosed, today],
  )
  const hasRows = allBooks.some((book) => book.items.length > 0)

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
      {hasRows && chart && chart.groups.length === 0 && <p className="dim" data-testid="deck-gantt-none-shown">{t('deck.gantt_none_shown')}</p>}
      {chart && chart.groups.length > 0 && (
        <div className="deck-gantt-scroll" data-testid="deck-gantt-scroll">
          <GanttChart range={chart.range} groups={chart.groups} today={today} t={t} />
        </div>
      )}
    </div>
  )
}
