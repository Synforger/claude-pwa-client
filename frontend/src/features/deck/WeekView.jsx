// The week view (Fantastical's form): the week's grid by the hour with the events of the calendars and the rows that have a day, the
// rows to do today beside it (the rows are those of the open tab's tier and below it, or all of them as the operator picks; the
// calendars' events are not cut), and the 7-day outlook over it all. Seven days need about 640 px of grid: a narrower screen (an iPhone)
// gets three days or the week as a list, and the rows to do today go under the grid when there is no room beside it.

import { Suspense, lazy, useMemo, useRef, useState, useSyncExternalStore } from 'react'
import { useT } from '../../i18n/t.js'
import { getSnapshot as getSessionsSnapshot, subscribe as subscribeSessions } from '../../state/sessions.js'
import { useIsWide } from '../tickets/useIsWide.js'
import OutlookBand from './OutlookBand.jsx'
import TodayList from './TodayList.jsx'
import { pickToday } from './todayData.js'
import { hasSeveralAgents, isInScope, tierLabel } from './tierId.js'
import { useBoard } from './useBoard.js'
import { useOpenTier } from './useOpenTier.js'
import { rangeFrom, toGridEvents, toTaskEvents } from './weekData.js'
import { useWeekEvents } from './useWeekEvents.js'
import './Board.css'
import './Week.css'

const WeekGrid = lazy(() => import('./WeekGrid.jsx'))

// From these widths of the view: the grid shows seven days, and the rows to do today stand beside the grid.
const SEVEN_DAYS_PX = 640
const SIDE_BY_SIDE_PX = 960
const DEADLINE_PREFIX = '⚑ '

const calendarNote = (status) => ({ unconnected: 'deck.week_not_connected', unreadable: 'deck.week_load_error', failed: 'deck.week_load_failed', no_tab: 'deck.week_no_tab', unknown_tab: 'deck.week_unknown_tab', no_book: 'deck.week_no_book' })[status]

export default function WeekView() {
  const t = useT()
  const paneRef = useRef(null)
  const sevenDays = useIsWide(paneRef, SEVEN_DAYS_PX)
  const sideBySide = useIsWide(paneRef, SIDE_BY_SIDE_PX)
  const { activeId } = useSyncExternalStore(subscribeSessions, getSessionsSnapshot)
  const open = useOpenTier()
  const [scopeAll, setScopeAll] = useState(false)
  const { loaded, books, today, outlook, outlookFailed, readFailure, reload } = useBoard()
  const range = useMemo(() => rangeFrom(new Date()), [])
  const calendar = useWeekEvents(activeId, range)
  // Without an open tab there is no tier to cut by.
  const scope = open && !scopeAll ? open : null
  const withAgent = useMemo(() => hasSeveralAgents(books), [books])
  const events = useMemo(() => [
    ...toGridEvents(calendar.events, t('deck.week_no_title')),
    ...(today ? toTaskEvents(books, today, { deadlinePrefix: DEADLINE_PREFIX, scope }) : []),
  ], [calendar.events, books, today, scope, t])
  const entries = useMemo(
    () => (today ? pickToday(books, today).filter(({ tier }) => !scope || isInScope(tier, scope)) : []),
    [books, today, scope],
  )
  const note = calendarNote(calendar.status)

  return (
    <div className="deck-pane deck-pane-board deck-week" ref={paneRef} data-testid="deck-week">
      <OutlookBand outlook={outlook} failed={loaded && outlookFailed} t={t} />
      {readFailure && (
        <div className="deck-read-failure" role="alert" data-testid="deck-read-failure">
          <span>{t('deck.read_failed')}</span>
          <button type="button" className="deck-choice" onClick={reload} data-testid="deck-retry">{t('deck.retry')}</button>
        </div>
      )}
      {(open || note || calendar.unreadCount > 0) && (
        <div className="deck-week-bar">
          {open && (
            <div className="deck-week-scope" role="group" aria-label={t('deck.week_scope')} data-testid="deck-week-scope">
              <button type="button" className="deck-choice" aria-pressed={!scopeAll} onClick={() => setScopeAll(false)} data-testid="deck-week-scope-mine">
                {t('deck.week_scope_mine', { tier: tierLabel(open, { withAgent }) })}
              </button>
              <button type="button" className="deck-choice" aria-pressed={scopeAll} onClick={() => setScopeAll(true)} data-testid="deck-week-scope-all">{t('deck.week_scope_all')}</button>
            </div>
          )}
          {note && (
            <span className={calendar.status === 'unreadable' ? 'deck-note deck-note-error' : 'deck-note'} data-testid="deck-week-note" data-code={calendar.code ?? undefined}>
              {t(note, { code: calendar.code })}
            </span>
          )}
          {calendar.unreadCount > 0 && <span className="deck-note deck-note-error" data-testid="deck-week-unread">{t('deck.week_unread', { count: calendar.unreadCount })}</span>}
        </div>
      )}
      <div className={`deck-week-body${sideBySide ? ' deck-week-body-side' : ''}`}>
        <div className="deck-week-calendar">
          <Suspense fallback={<span className="dim">{t('deck.loading')}</span>}>
            <WeekGrid events={events} range={range} narrow={!sevenDays} onReload={calendar.status === 'no_tab' ? undefined : calendar.reload} />
          </Suspense>
        </div>
        <aside className="deck-week-today" aria-label={t('deck.week_today')} data-testid="deck-week-today">
          <div className="deck-group-title">{t('deck.today_title', { count: entries.length })}</div>
          <TodayList entries={entries} open={open} withAgent={withAgent} t={t} />
        </aside>
      </div>
    </div>
  )
}
