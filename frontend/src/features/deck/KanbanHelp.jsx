// The "?" of the kanban and the panel it opens: how to read the board (columns, bands, the colour of each level, the signs of a state, the
// handle of a card the operator may move, what a refusal asks for, red and the deadline mark, the tiers' choice "you"). It stands at the
// top right of the board; the name tags of the bar's own "?" are in it too.

import { useState } from 'react'
import LevelTag from './LevelTag.jsx'

const LEVELS = ['goal', 'project', 'task', 'subtask']
// The sections of the panel, in order; each has a title and a body under `deck.kanban_help_<name>_title` / `_body`.
const SECTIONS = ['board', 'levels', 'states', 'handle', 'refused', 'marks', 'scope']

/** @param {{ t: Function }} props */
export default function KanbanHelp({ t }) {
  const [open, setOpen] = useState(false)
  return (
    <div className="deck-kanban-help" data-testid="deck-kanban-help">
      <button type="button" className="deck-task-help" aria-expanded={open} aria-label={t('deck.kanban_help')} title={t('deck.kanban_help')} onClick={() => setOpen((was) => !was)} data-testid="deck-kanban-help-button">?</button>
      {open && (
        <div className="deck-kanban-help-panel" role="note" data-testid="deck-kanban-help-panel">
          <div className="deck-kanban-help-head">
            <strong>{t('deck.kanban_help_title')}</strong>
            <button type="button" className="deck-list-fold" onClick={() => setOpen(false)} aria-label={t('common.close')} data-testid="deck-kanban-help-close">✕</button>
          </div>
          <dl>
            {SECTIONS.map((name) => (
              <div key={name} className="deck-kanban-help-row" data-testid="deck-kanban-help-row" data-section={name}>
                <dt>{t(`deck.kanban_help_${name}_title`)}</dt>
                <dd>
                  {name === 'levels'
                    ? <>{t('deck.kanban_help_levels_lead')}{LEVELS.map((level) => <LevelTag key={level} level={level} />)}{t('deck.kanban_help_levels_body')}</>
                    : t(`deck.kanban_help_${name}_body`)}
                </dd>
              </div>
            ))}
          </dl>
        </div>
      )}
    </div>
  )
}
