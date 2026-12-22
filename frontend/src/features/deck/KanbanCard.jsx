// One card of the kanban, a task or (when the bar asks for them) a subtask: the name tag of its level, its labels, the tier that holds it, its title, who it waits for, its due day,
// deadline and marks (as the list draws them, from the list's context), and its subtasks as one count with the number of questions waiting
// for the operator. A subtask's card has the tag of a subtask and, small at its head, the title of the task it belongs to. The board only looks: a press on the title goes where the row lives
// (`pressRow`), and a card is not moved from here.

import LevelTag from './LevelTag.jsx'
import PlacesMark from './table/PlacesMark.jsx'
import { describeRow } from './boardRow.js'
import { labelOr } from './labelOr.js'
import { pressRow } from './openSheetPress.js'
import { dayText } from './listFormat.js'
import { useListBook } from './ListContext.js'
import { Deadline, Due } from './RowFacts.jsx'
import { Blockers } from './RowNotes.jsx'
import TierTag from './TierTag.jsx'

export default function KanbanCard({ card, t }) {
  const { item, tier, subCount, asked, isProvisional, isSubtask, parentTitle, doneDay, places } = card
  const { today } = useListBook()
  const info = describeRow(item)
  return (
    <article
      className={`deck-kanban-card${isProvisional ? ' deck-kanban-card-provisional' : ''}${isSubtask ? ' deck-kanban-card-sub' : ''}${item.state === 'done' ? ' deck-kanban-card-done' : ''}`}
      data-testid="deck-kanban-card"
      data-row-id={item.id}
      data-state={item.state}
      data-level={item.level}
    >
      {isSubtask && parentTitle && <div className="deck-kanban-parent" data-testid="deck-kanban-parent">{parentTitle}</div>}
      <div className="deck-kanban-head">
        <LevelTag level={item.level} />
        {item.state === 'cancelled' && <span className="deck-kanban-provisional" data-testid="deck-kanban-cancelled">{t('deck.state_cancelled')}</span>}
        {isProvisional && <span className="deck-kanban-provisional" data-testid="deck-kanban-provisional">{t('deck.state_provisional')}</span>}
        {info.labels.map((label) => <span key={label} className="deck-kanban-label" data-testid="deck-kanban-label">#{label}</span>)}
        <TierTag node={{ item, tier }} />
        <PlacesMark count={places} />
      </div>
      <div className="deck-kanban-title" data-testid="deck-kanban-title"><button type="button" className="deck-sheet-open" aria-label={t('deck.kanban_open', { title: item.title })} onClick={() => pressRow(item)} data-testid="deck-kanban-open">{item.title}</button></div>
      <Blockers item={item} />
      {item.state === 'done' && doneDay && <div className="deck-kanban-facts"><span className="deck-kanban-done-on" data-testid="deck-kanban-done-on">{t('deck.kanban_done_on', { date: dayText(doneDay, today) })}</span></div>}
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
