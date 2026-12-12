// The gantt: each project with its tasks as horizontal bars over the days from a week before today to five weeks after it, under the
// same bar of tiers as the list. It only reads; a task's days are set with `tabs deck`.

import { useMemo } from 'react'
import { useT } from '../../i18n/t.js'
import GanttChart from './GanttChart.jsx'
import { ganttGroups } from './ganttData.js'
import ListScope from './ListScope.jsx'
import { taskEntries } from './taskEntries.js'
import { useBoard } from './useBoard.js'
import { useTierScope } from './useTierScope.js'
import './Board.css'
import './Gantt.css'

export default function GanttView() {
  const t = useT()
  const { loaded, today, books, readFailure, reload } = useBoard()
  const { open, scope, scopeAll, setScopeAll, withAgent } = useTierScope(books)
  const chart = useMemo(() => (today ? ganttGroups(taskEntries(books, scope), today) : null), [books, scope, today])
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
      {hasRows && <ListScope open={open} withAgent={withAgent} scopeAll={scopeAll} onScope={setScopeAll} t={t} />}
      {hasRows && chart && chart.groups.length === 0 && <p className="dim" data-testid="deck-gantt-none-shown">{t('deck.gantt_none_shown')}</p>}
      {chart && chart.groups.length > 0 && (
        <div className="deck-gantt-scroll" data-testid="deck-gantt-scroll">
          <GanttChart range={chart.range} groups={chart.groups} today={today} t={t} />
        </div>
      )}
    </div>
  )
}
