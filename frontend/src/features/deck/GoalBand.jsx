// A goal in the list: a band with its term, how many of its projects are done, its health and the late tasks under it, and the state it has to reach to be
// done; its projects stand inside it, so the yellow line at its left runs down the whole of what it holds. A goal that is still open has a ⋯ that
// closes it, and its deadline is pressed to be moved.

import { isClosed } from './boardData.js'
import { dayText } from './listFormat.js'
import { useListBook } from './ListContext.js'
import LevelTag from './LevelTag.jsx'
import { DragHandle, FoldButton } from './RowControls.jsx'
import { HealthChips } from './RowFacts.jsx'
import { Obstacle, ProposalNotes } from './RowNotes.jsx'
import RowTitle from './RowTitle.jsx'
import { rowAttributes, rowClasses } from './rowClasses.js'
import { openProposals } from './seatState.js'
import { progressOf } from './listStats.js'
import './RowWrite.css'

export default function GoalBand({ node, children }) {
  const book = useListBook()
  const { t, today, facts, ask } = book
  const { item } = node
  const term = item.deadline || item.due
  const projects = progressOf(item, facts, 'project')
  const termText = term && t('deck.list_term', { date: dayText(term, today) })
  const canClose = ask && !item.permanent_key && !isClosed(item)
  return (
    <section className={rowClasses('deck-goal', node, book)} {...rowAttributes(node)}>
      <div className="deck-goal-head">
        <DragHandle item={item} />
        <FoldButton node={node} />
        <LevelTag level="goal" />
        <RowTitle item={item} />
        <div className="deck-goal-meta">
          {item.permanent_key
            ? <span className="deck-standing" data-testid="deck-list-standing">{t('deck.list_standing')}</span>
            : (
              <>
                {term && (item.deadline && ask
                  ? <button type="button" className="deck-goal-term-edit" aria-label={t('deck.deadline_open', { title: item.title, date: item.deadline })} onClick={() => ask.moveDeadline(item)} data-testid="deck-list-term">{termText}</button>
                  : <span data-testid="deck-list-term">{termText}</span>)}
                {projects.total > 0 && <span data-testid="deck-list-goal-progress">{t('deck.list_goal_progress', projects)}</span>}
              </>
            )}
          <HealthChips item={item} />
        </div>
        {canClose && <button type="button" className="deck-goal-close" aria-label={t('deck.goal_close_open', { title: item.title })} title={t('deck.goal_close_hint')} onClick={() => ask.closeGoal(item)} data-testid="deck-goal-close-open">⋯</button>}
        <Obstacle item={item} />
        <ProposalNotes item={item} />
        {item.done_condition && !item.permanent_key && <p className="deck-goal-condition" data-testid="deck-list-goal-condition">{t('deck.list_goal_condition', { text: item.done_condition })}</p>}
      </div>
      {node.proposalCount > 0 && (
        <button type="button" className="deck-goal-proposals" onClick={openProposals} data-testid="deck-list-goal-proposals">
          {t('deck.list_goal_proposals', { count: node.proposalCount })}
        </button>
      )}
      {children && <div className="deck-goal-body">{children}</div>}
    </section>
  )
}
