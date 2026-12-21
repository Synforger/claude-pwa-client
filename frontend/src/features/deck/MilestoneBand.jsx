// The milestones of a book, over its goals: each is one line, the diamond ◆, "Milestone", its title (pressed to open it), then what is known of it in quiet words: the day it is due, how
// many days are left, how many projects work toward it and the tier that holds it (a project is also tied to others: the tag "→ ◆ <day>" on its card says so). Drawn with the list's own
// parts (the title that opens the sheet) and read only.

import { Fragment } from 'react'
import { useListBook } from './ListContext.js'
import { milestoneLeftText } from './milestoneData.js'
import { dayText } from './listFormat.js'
import RowTitle from './RowTitle.jsx'
import { StateText } from './RowFacts.jsx'
import { parseTierId, tierLabel } from './tierId.js'

/** The quiet facts of a milestone, in the order the line says them: its day, the days left (or its state when it is not open), the projects, the holder. */
function factsOf({ item, projects }, { t, today, withAgent }) {
  const owner = parseTierId(item.owner)
  const ownerLabel = owner ? tierLabel(owner, { withAgent, machine: item.machine || null }) : ''
  const left = milestoneLeftText(item, t, today)
  return [
    item.due && { id: 'due', text: dayText(item.due, today) },
    left && { id: 'left', text: left },
    item.state !== 'todo' && { id: 'state', node: <StateText item={item} /> },
    projects.length === 0
      ? { id: 'none', text: t('deck.milestone_no_projects') }
      : { id: 'projects', text: t('deck.milestone_projects_count', { count: projects.length }), title: t('deck.milestone_projects', { titles: projects.map((project) => project.title).join(', ') }) },
    owner && { id: 'owner', text: t('deck.list_owner', { tier: ownerLabel }), title: ownerLabel },
  ].filter(Boolean)
}

/** @param {{ rows: ReturnType<typeof import('./milestoneData.js').milestoneRows> }} props */
export default function MilestoneBand({ rows }) {
  const { t, today, withAgent } = useListBook()
  return (
    <div className="deck-milestones" role="group" aria-label={t('deck.list_milestones')} data-testid="deck-milestones">
      {rows.map((row) => (
        <article key={row.item.id} className={`deck-milestone${row.isWay ? ' deck-list-way' : ''}`} data-testid="deck-milestone" data-row-id={row.item.id} data-state={row.item.state}>
          <span className="deck-milestone-mark" aria-hidden="true">◆</span>
          <b className="deck-milestone-name" data-testid="deck-milestone-name">{t('deck.list_level_milestone')}</b>
          <RowTitle item={row.item} />
          <span className="deck-milestone-facts dim" data-testid="deck-milestone-facts">
            {factsOf(row, { t, today, withAgent }).map((fact, at) => (
              <Fragment key={fact.id}>
                {at > 0 && ' · '}
                {fact.node || <span title={fact.title} data-testid={`deck-milestone-${fact.id}`}>{fact.text}</span>}
              </Fragment>
            ))}
          </span>
        </article>
      ))}
    </div>
  )
}
