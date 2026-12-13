// The window the "?" of the calendar seat opens: what the marks and colours of the screens of today, the week and the month mean, in a few rows
// (the thing, then what it says), as the help windows of the other seats are drawn.

import LevelTag from './LevelTag.jsx'

const LEVELS = ['goal', 'project', 'task', 'subtask']
const ROWS = ['levels', 'states', 'marks', 'grid', 'tasks', 'bar']

/** @param {{ t: Function, onClose: () => void }} props */
export default function CalendarHelp({ t, onClose }) {
  return (
    <section className="deck-cal-help deck-list" aria-label={t('deck.calendar_help_title')} data-testid="deck-calendar-help-window">
      <header className="deck-cal-help-head">
        <strong>{t('deck.calendar_help_title')}</strong>
        <button type="button" className="deck-cal-help-close" aria-label={t('common.close')} onClick={onClose} data-testid="deck-calendar-help-close">✕</button>
      </header>
      <dl className="deck-cal-help-rows">
        {ROWS.map((row) => (
          <div key={row} className="deck-cal-help-row" data-testid={`deck-calendar-help-${row}`}>
            <dt>{t(`deck.calendar_help_${row}_title`)}</dt>
            <dd>
              {row === 'levels' && LEVELS.map((level) => <LevelTag key={level} level={level} />)}
              {t(`deck.calendar_help_${row}_body`)}
            </dd>
          </div>
        ))}
      </dl>
    </section>
  )
}
