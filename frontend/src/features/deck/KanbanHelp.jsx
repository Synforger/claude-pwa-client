// How to read the kanban: columns, bands, the colour of each level, the signs of a state, the handle of a card the operator may move, what a
// refusal asks for, red and the deadline mark, the tiers' choice "you". The "?" of the bar of the task seat opens it under the name tags'
// legend while the kanban is the open view (TaskBar.jsx); it has no button of its own.

import LevelTag from './LevelTag.jsx'
import './Kanban.css'

const LEVELS = ['goal', 'project', 'task', 'subtask']
// The sections of the panel, in order; each has a title and a body under `deck.kanban_help_<name>_title` / `_body`.
const SECTIONS = ['board', 'levels', 'states', 'handle', 'refused', 'marks', 'scope']

/** @param {{ t: Function }} props */
export default function KanbanHelp({ t }) {
  return (
    <div className="deck-kanban-help-panel" role="note" data-testid="deck-kanban-help-panel">
      <strong className="deck-kanban-help-head">{t('deck.kanban_help_title')}</strong>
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
  )
}
