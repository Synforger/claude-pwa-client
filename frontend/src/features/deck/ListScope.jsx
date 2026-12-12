// The bar over the list, the kanban and the gantt: which tiers' rows they show (the open tab's tier and the tiers below it, or all), and
// what the name tags mean. The list also asks whether done and cancelled rows are shown: a screen that gives no `onShowClosed` has no such check.

import LevelTag from './LevelTag.jsx'
import { tierLabel } from './tierId.js'

const LEVELS = ['goal', 'project', 'task', 'subtask']

export default function ListScope({ open, withAgent, scopeAll, onScope, showClosed, onShowClosed, t }) {
  return (
    <div className="deck-list-bar" data-testid="deck-list-bar">
      {open && (
        <div className="deck-list-scope" role="group" aria-label={t('deck.list_scope')} data-testid="deck-list-scope">
          <button type="button" className="deck-choice" aria-pressed={!scopeAll} onClick={() => onScope(false)} data-testid="deck-list-scope-mine">
            {t('deck.list_scope_mine', { tier: tierLabel(open, { withAgent }) })}
          </button>
          <button type="button" className="deck-choice" aria-pressed={scopeAll} onClick={() => onScope(true)} data-testid="deck-list-scope-all">{t('deck.list_scope_all')}</button>
        </div>
      )}
      {onShowClosed && (
        <label className="deck-list-closed">
          <input type="checkbox" checked={showClosed} onChange={(event) => onShowClosed(event.target.checked)} data-testid="deck-list-closed" />
          {t('deck.list_show_closed')}
        </label>
      )}
      <span className="deck-list-legend" data-testid="deck-list-legend">
        {t('deck.list_legend')}
        {LEVELS.map((level) => <LevelTag key={level} level={level} />)}
        {t('deck.list_legend_tier')}
      </span>
    </div>
  )
}
