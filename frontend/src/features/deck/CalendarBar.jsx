// The bar over the calendar of the week and the month: the switch between the calendar's events and the days of the tasks, the choice of the
// tiers the rows come from (the open tab's tier and below it, or all), and the one line a calendar that cannot be read gets.

import { EVENTS, TASKS } from './viewModeState.js'

/** @param {{ seat: 'week' | 'month', view: ReturnType<import('./useCalendarSeat.js').useCalendarSeat>, tierName: string | null, t: Function }} props
    `tierName` is the open tab's tier as the screen names it (null with no open tab: the choice of tiers is then not shown). */
export default function CalendarBar({ seat, view, tierName, t }) {
  const { mode, setMode, scopeAll, setScopeAll, calendar, note, inEvents } = view
  const id = `deck-${seat}`
  // The tiers cut the days of the tasks, and the week's column of what to do today in either mode; the calendar's events are never cut.
  const cutsRows = !inEvents || seat === 'week'
  return (
    <div className="deck-week-bar">
      <div className="deck-week-scope" role="group" aria-label={t('deck.view_mode')} data-testid={`${id}-mode`}>
        {[[EVENTS, 'deck.view_events'], [TASKS, 'deck.view_tasks']].map(([value, label]) => (
          <button key={value} type="button" className="deck-choice" aria-pressed={mode === value} onClick={() => setMode(value)} data-testid={`${id}-mode-${value}`}>{t(label)}</button>
        ))}
      </div>
      {tierName !== null && cutsRows && (
        <div className="deck-week-scope" role="group" aria-label={t('deck.week_scope')} data-testid={`${id}-scope`}>
          <button type="button" className="deck-choice" aria-pressed={!scopeAll} onClick={() => setScopeAll(false)} data-testid={`${id}-scope-mine`}>
            {t('deck.week_scope_mine', { tier: tierName })}
          </button>
          <button type="button" className="deck-choice" aria-pressed={scopeAll} onClick={() => setScopeAll(true)} data-testid={`${id}-scope-all`}>{t('deck.week_scope_all')}</button>
        </div>
      )}
      {note && (
        <span className={calendar.status === 'unreadable' ? 'deck-note deck-note-error' : 'deck-note'} data-testid={`${id}-note`} data-code={calendar.code ?? undefined}>
          {t(note, { code: calendar.code })}
        </span>
      )}
      {inEvents && calendar.unreadCount > 0 && <span className="deck-note deck-note-error" data-testid={`${id}-unread`}>{t('deck.week_unread', { count: calendar.unreadCount })}</span>}
    </div>
  )
}
