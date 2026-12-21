// A theme in the tree: a band with its term, how many rows under it are open and late (a theme has no state and no progress), and who holds it; its projects stand inside it, so the yellow line at its left
// runs down the whole of what it holds, with a note of the done and cancelled rows kept out.

import { dayText } from './listFormat.js'
import { useListBook } from './ListContext.js'
import LevelTag from './LevelTag.jsx'
import { FoldButton } from './RowControls.jsx'
import { ProposalNotes } from './RowNotes.jsx'
import RowTitle from './RowTitle.jsx'
import { rowAttributes, rowClasses } from './rowClasses.js'
import { openProposals } from './seatState.js'
import TierTag from './TierTag.jsx'
import ThemeCounts from './ThemeCounts.jsx'
import { HiddenNote } from './TreeFacts.jsx'

export default function GoalBand({ node, children }) {
  const { t, today } = useListBook()
  const { item } = node
  const term = item.deadline || item.due
  const termText = term && t('deck.list_term', { date: dayText(term, today) })
  return (
    <section className={rowClasses('deck-goal', node)} {...rowAttributes(node)}>
      <div className="deck-goal-head">
        <FoldButton node={node} />
        <LevelTag level="goal" />
        <RowTitle item={item} />
        <div className="deck-goal-meta">
          {item.permanent_key
            ? <span className="deck-standing" data-testid="deck-list-standing">{t('deck.list_standing')}</span>
            : (
              <>
                {term && <span data-testid="deck-list-term">{termText}</span>}
                <ThemeCounts item={item} t={t} testId="deck-list-theme-counts" />
              </>
            )}
          <TierTag node={node} />
        </div>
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
