// A goal in the tree: a band with its term, how far its projects have come and the state Deck derives from them, and who holds it; its projects stand inside it, so the yellow line at its left
// runs down the whole of what it holds, with a note of the done and cancelled rows kept out. A goal that is still open has a ⋯ that closes it, and its deadline is pressed to be moved.

import { isClosed } from './boardData.js'
import { dayText } from './listFormat.js'
import { useListBook } from './ListContext.js'
import LevelTag from './LevelTag.jsx'
import { DragHandle, FoldButton } from './RowControls.jsx'
import { ProposalNotes } from './RowNotes.jsx'
import RowTitle from './RowTitle.jsx'
import { rowAttributes, rowClasses } from './rowClasses.js'
import { openProposals } from './seatState.js'
import { progressOf } from './listStats.js'
import TierTag from './TierTag.jsx'
import { DerivedState, HiddenNote, ProgressFigure } from './TreeFacts.jsx'
import './RowWrite.css'

export default function GoalBand({ node, children }) {
  const book = useListBook()
  const { t, today, facts, ask } = book
  const { item } = node
  const term = item.deadline || item.due
  // what Deck counted under the goal; a row that carries none is counted here
  const projects = item.progress ?? progressOf(item, facts, 'project')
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
                <ProgressFigure progress={projects} wordsKey="deck.list_goal_progress" testId="deck-list-goal-progress" />
                <DerivedState item={item} />
              </>
            )}
          <TierTag node={node} />
        </div>
        {canClose && <button type="button" className="deck-goal-close" aria-label={t('deck.goal_close_open', { title: item.title })} title={t('deck.goal_close_hint')} onClick={() => ask.closeGoal(item)} data-testid="deck-goal-close-open">⋯</button>}
        <ProposalNotes item={item} />
      </div>
      {node.proposalCount > 0 && (
        <button type="button" className="deck-goal-proposals" onClick={openProposals} data-testid="deck-list-goal-proposals">
          {t('deck.list_goal_proposals', { count: node.proposalCount })}
        </button>
      )}
      {children && <div className="deck-goal-body">{children}</div>}
      {node.open && <HiddenNote node={node} />}
    </section>
  )
}
