// A project in the list: a card with a coloured line at its left, its owner, how many of its tasks are done (a bar and the number), its due day, what
// its leaves estimate and have spent and the late tasks under it; its tasks stand inside. A tag "→ <milestone>" names each milestone it works toward.

import { figuresText } from './listFormat.js'
import { useListBook } from './ListContext.js'
import LevelTag from './LevelTag.jsx'
import Progress from './Progress.jsx'
import { DragHandle, FoldButton } from './RowControls.jsx'
import { Days, HealthChips } from './RowFacts.jsx'
import { Obstacle, ProposalNotes } from './RowNotes.jsx'
import RowTitle from './RowTitle.jsx'
import { rowAttributes, rowClasses } from './rowClasses.js'
import { progressOf, totalsOf } from './listStats.js'
import { parseTierId, tierLabel } from './tierId.js'

export default function ProjectCard({ node, children }) {
  const book = useListBook()
  const { t, withAgent, facts, milestonesOf } = book
  const { item } = node
  const toward = milestonesOf?.get(item.id) || []
  const owner = parseTierId(item.owner)
  const ownerLabel = owner ? tierLabel(owner, { withAgent, machine: item.machine || null }) : ''
  const tasks = progressOf(item, facts, 'task')
  const { estimate, actual } = totalsOf(item, facts)
  return (
    <section className={rowClasses('deck-project', node, book)} {...rowAttributes(node)}>
      <div className="deck-project-head">
        <DragHandle item={item} />
        <FoldButton node={node} />
        <LevelTag level="project" />
        <RowTitle item={item} />
        {owner && <span className="deck-tag" title={ownerLabel} data-testid="deck-list-owner">{t('deck.list_owner', { tier: ownerLabel })}</span>}
        {toward.map((milestone) => <span key={milestone.id} className="deck-tag deck-tag-milestone" title={t('deck.milestone_toward', { title: milestone.title })} data-testid="deck-list-milestone-tag">{t('deck.milestone_to', { title: milestone.title })}</span>)}
        <div className="deck-project-meta">
          {item.permanent_key
            ? <span className="deck-standing" data-testid="deck-list-standing">{t('deck.list_standing')}</span>
            : (
              <>
                {tasks.total > 0 && <Progress done={tasks.done} total={tasks.total} label={t('deck.list_project_progress', tasks)} />}
                <Days item={item} />
                {(estimate || actual) && (
                  <span data-testid="deck-list-totals">
                    {estimate && <span data-testid="deck-list-estimate">{t('deck.list_estimate', { value: figuresText(estimate) })}</span>}
                    {estimate && actual && ' / '}
                    {actual && <span data-testid="deck-list-actual">{t('deck.list_actual', { value: figuresText(actual) })}</span>}
                  </span>
                )}
              </>
            )}
          <HealthChips item={item} />
        </div>
        <Obstacle item={item} />
        <ProposalNotes item={item} />
      </div>
      {children && <div className="deck-project-body">{children}</div>}
    </section>
  )
}
