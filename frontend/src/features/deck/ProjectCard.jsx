// A project in the tree: a card with a coloured line at its left, its owner, how far its tasks have come (a bar and the number) and the state Deck derives from them, its due day, its estimate with
// the actual and how it is going when it is at risk or late; its tasks stand inside, with a note of the done and cancelled rows kept out. A tag "→ <milestone>" names each milestone it works toward.

import { useListBook } from './ListContext.js'
import LevelTag from './LevelTag.jsx'
import { DragHandle, FoldButton } from './RowControls.jsx'
import { Days } from './RowFacts.jsx'
import { ProposalNotes } from './RowNotes.jsx'
import RowTitle from './RowTitle.jsx'
import { rowAttributes, rowClasses } from './rowClasses.js'
import { progressOf } from './listStats.js'
import { milestoneTagText } from './milestoneData.js'
import { DerivedState, EstimateFigure, HiddenNote, ProgressFigure, SituationChip } from './TreeFacts.jsx'
import { parseTierId, tierLabel } from './tierId.js'

export default function ProjectCard({ node, children }) {
  const book = useListBook()
  const { t, today, withAgent, facts, milestonesOf } = book
  const { item } = node
  const toward = milestonesOf?.get(item.id) || []
  const owner = parseTierId(item.owner)
  const ownerLabel = owner ? tierLabel(owner, { withAgent, machine: item.machine || null }) : ''
  // what Deck counted under the project; a row that carries none is counted here
  const tasks = item.progress ?? progressOf(item, facts, 'task')
  return (
    <section className={rowClasses('deck-project', node, book)} {...rowAttributes(node)}>
      <div className="deck-project-head">
        <DragHandle item={item} />
        <FoldButton node={node} />
        <LevelTag level="project" />
        <RowTitle item={item} />
        {owner && <span className="deck-tag" title={ownerLabel} data-testid="deck-list-owner">{t('deck.list_owner', { tier: ownerLabel })}</span>}
        {toward.map((milestone) => <span key={milestone.id} className="deck-tag deck-tag-milestone" title={t('deck.milestone_toward', { title: milestone.title })} data-testid="deck-list-milestone-tag">{milestoneTagText(milestone, t, today)}</span>)}
        <div className="deck-project-meta">
          {item.permanent_key
            ? <span className="deck-standing" data-testid="deck-list-standing">{t('deck.list_standing')}</span>
            : (
              <>
                <ProgressFigure progress={tasks} wordsKey="deck.list_project_progress" testId="deck-list-project-progress" />
                <DerivedState item={item} />
                <Days item={item} />
                <EstimateFigure progress={item.progress} />
                <SituationChip item={item} />
              </>
            )}
        </div>
        <ProposalNotes item={item} />
      </div>
      {children && <div className="deck-project-body">{children}</div>}
      {node.open && <HiddenNote node={node} />}
    </section>
  )
}
