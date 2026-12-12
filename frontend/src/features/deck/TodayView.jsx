// The today view: what to do today, a group for each tier (the open tab's tier first), from the top of the one list of what to do.

import { useMemo } from 'react'
import { useT } from '../../i18n/t.js'
import TodayList from './TodayList.jsx'
import { pickToday } from './todayData.js'
import { hasSeveralAgents } from './tierId.js'
import { useBoard } from './useBoard.js'
import { useOpenTier } from './useOpenTier.js'
import './Board.css'

export default function TodayView() {
  const t = useT()
  const { loaded, books, today, readFailure, reload } = useBoard()
  const open = useOpenTier()
  const withAgent = useMemo(() => hasSeveralAgents(books), [books])
  const entries = useMemo(() => (today ? pickToday(books, today) : []), [books, today])
  return (
    <div className="deck-pane deck-today" data-testid="deck-today">
      {readFailure && (
        <div className="deck-read-failure" role="alert" data-testid="deck-read-failure">
          <span>{t('deck.read_failed')}</span>
          <button type="button" className="deck-choice" onClick={reload} data-testid="deck-retry">{t('deck.retry')}</button>
        </div>
      )}
      {!loaded && !readFailure && <span className="dim" data-testid="deck-loading">{t('deck.loading')}</span>}
      {loaded && <div className="deck-group-title">{t('deck.today_title', { count: entries.length })}</div>}
      {loaded && <TodayList entries={entries} open={open} withAgent={withAgent} t={t} />}
    </div>
  )
}
