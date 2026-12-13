// A goal in the list: a band with its term, how many of its projects are done, its health and the late tasks under it; its projects stand inside
// it, so the yellow line at its left runs down the whole of what it holds.

import { dayText } from './listFormat.js'
import { useListBook } from './ListContext.js'
import LevelTag from './LevelTag.jsx'
import { DragHandle, FoldButton } from './RowControls.jsx'
import { HealthChips } from './RowFacts.jsx'
import { Obstacle } from './RowNotes.jsx'
import { rowAttributes, rowClasses } from './rowClasses.js'
import { progressOf } from './listStats.js'

export default function GoalBand({ node, children }) {
  const book = useListBook()
  const { t, today, facts } = book
  const { item } = node
  const term = item.deadline || item.due
  const projects = progressOf(item, facts, 'project')
  return (
    <section className={rowClasses('deck-goal', node, book)} {...rowAttributes(node)}>
      <div className="deck-goal-head">
        <DragHandle item={item} />
        <FoldButton node={node} />
        <LevelTag level="goal" />
        <span className="deck-list-title" data-testid="deck-list-title">{item.title}</span>
        <div className="deck-goal-meta">
          {item.permanent_key
            ? <span className="deck-standing" data-testid="deck-list-standing">{t('deck.list_standing')}</span>
            : (
              <>
                {term && <span data-testid="deck-list-term">{t('deck.list_term', { date: dayText(term, today) })}</span>}
                {projects.total > 0 && <span data-testid="deck-list-goal-progress">{t('deck.list_goal_progress', projects)}</span>}
              </>
            )}
          <HealthChips item={item} />
        </div>
        <Obstacle item={item} />
      </div>
      {children && <div className="deck-goal-body">{children}</div>}
    </section>
  )
}
