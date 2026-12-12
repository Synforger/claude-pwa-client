// One card of the kanban, a task: the name tag of its level, its title and its project's, the tier that holds it, its due day, deadline
// and marks (the due day and the deadline as the list draws them, from the list's context), and its subtasks as one count with the number of questions waiting for the operator. Nothing on it changes the task.

import LevelTag from './LevelTag.jsx'
import { describeRow } from './boardRow.js'
import { labelOr } from './labelOr.js'
import { Deadline, Due } from './RowFacts.jsx'
import TierTag from './TierTag.jsx'

export default function KanbanCard({ card, t }) {
  const { item, project, tier, subCount, asked, isProvisional } = card
  const info = describeRow(item)
  return (
    <article
      className={`deck-kanban-card${isProvisional ? ' deck-kanban-card-provisional' : ''}`}
      data-testid="deck-kanban-card"
      data-row-id={item.id}
      data-state={item.state}
    >
      <div className="deck-kanban-head">
        <LevelTag level="task" />
        {item.state === 'cancelled' && <span className="deck-kanban-provisional" data-testid="deck-kanban-cancelled">{t('deck.state_cancelled')}</span>}
        {isProvisional && <span className="deck-kanban-provisional" data-testid="deck-kanban-provisional">{t('deck.state_provisional')}</span>}
        <TierTag node={{ item, tier }} />
      </div>
      <div className="deck-kanban-title" data-testid="deck-kanban-title">{item.title}</div>
      {project && <div className="deck-kanban-project" data-testid="deck-kanban-project">{project.title}</div>}
      {(info.due || info.deadline || info.marks.length > 0) && (
        <div className="deck-kanban-facts">
          <Due item={item} />
          <Deadline item={item} />
          {info.marks.map((mark) => (
            <span key={mark} className="deck-mark" title={labelOr(t, `deck.mark_${mark}_hint`, mark)} data-testid="deck-kanban-mark" data-mark={mark}>{labelOr(t, `deck.mark_${mark}`, mark)}</span>
          ))}
        </div>
      )}
      {subCount > 0 && (
        <div className="deck-kanban-subs" data-testid="deck-kanban-subs">
          <LevelTag level="subtask" />
          <span data-testid="deck-kanban-sub-count">{t('deck.kanban_subs', { count: subCount })}</span>
          {asked.count > 0 && <span className="deck-you" data-testid="deck-kanban-your-turn">{t('deck.list_your_turn', { count: asked.count })}</span>}
        </div>
      )}
    </article>
  )
}
