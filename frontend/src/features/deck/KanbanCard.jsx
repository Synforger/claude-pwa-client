// One card of the kanban, a task or (when the bar asks for them) a subtask: the name tag of its level, its labels, the tier that holds it, its title, who it waits for, its due day,
// deadline and marks (as the list draws them, from the list's context), and its subtasks as one count with the number of questions waiting
// for the operator. A subtask's card has the tag of a subtask and, small at its head, the title of the task it belongs to. A card given to the operator has a handle at its left, the one place that drags it to another column.

import LevelTag from './LevelTag.jsx'
import OpenSheet from './OpenSheet.jsx'
import { describeRow } from './boardRow.js'
import { labelOr } from './labelOr.js'
import { Deadline, Due } from './RowFacts.jsx'
import { Blockers } from './RowNotes.jsx'
import TierTag from './TierTag.jsx'

export default function KanbanCard({ card, t, busy, dragging, handlers }) {
  const { item, tier, subCount, asked, isProvisional, canMove, isSubtask, parentTitle } = card
  const info = describeRow(item)
  return (
    <article
      className={`deck-kanban-card${isProvisional ? ' deck-kanban-card-provisional' : ''}${isSubtask ? ' deck-kanban-card-sub' : ''}${canMove ? ' deck-kanban-card-movable' : ''}${dragging ? ' deck-list-dragging' : ''}`}
      data-testid="deck-kanban-card"
      data-row-id={item.id}
      data-state={item.state}
      data-level={item.level}
    >
      {isSubtask && parentTitle && <div className="deck-kanban-parent" data-testid="deck-kanban-parent">{parentTitle}</div>}
      <div className="deck-kanban-head">
        {canMove && (
          <button
            type="button"
            className="deck-list-handle deck-kanban-handle"
            disabled={busy}
            aria-label={t('deck.kanban_handle', { title: item.title })}
            title={t('deck.kanban_handle_hint')}
            data-testid="deck-kanban-handle"
            {...handlers}
          >⠿</button>
        )}
        <LevelTag level={item.level} />
        {item.state === 'cancelled' && <span className="deck-kanban-provisional" data-testid="deck-kanban-cancelled">{t('deck.state_cancelled')}</span>}
        {isProvisional && <span className="deck-kanban-provisional" data-testid="deck-kanban-provisional">{t('deck.state_provisional')}</span>}
        {info.labels.map((label) => <span key={label} className="deck-kanban-label" data-testid="deck-kanban-label">#{label}</span>)}
        <TierTag node={{ item, tier }} />
      </div>
      <div className="deck-kanban-title" data-testid="deck-kanban-title"><OpenSheet item={item}>{item.title}</OpenSheet></div>
      <Blockers item={item} />
      {(info.due || info.deadline) && (
        <div className="deck-kanban-facts">
          <Due item={item} />
          <Deadline item={item} />
        </div>
      )}
      {info.marks.length > 0 && (
        <div className="deck-kanban-marks">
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
