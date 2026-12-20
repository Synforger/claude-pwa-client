// The milestones of a book, over its goals: each is a diamond ◆ and its title, the day it is due, the tier that holds it and the projects tied to it (a project is also tied to
// others: the tag "→ <milestone>" on its card says so). Drawn with the list's own parts (the name tag, the title that opens the sheet, the days) and read only.

import LevelTag from './LevelTag.jsx'
import { useListBook } from './ListContext.js'
import OpenSheet from './OpenSheet.jsx'
import { Days, StateText } from './RowFacts.jsx'
import RowTitle from './RowTitle.jsx'
import { parseTierId, tierLabel } from './tierId.js'

/** @param {{ rows: ReturnType<typeof import('./milestoneData.js').milestoneRows> }} props */
export default function MilestoneBand({ rows }) {
  const { t, withAgent } = useListBook()
  return (
    <div className="deck-milestones" role="group" aria-label={t('deck.list_milestones')} data-testid="deck-milestones">
      {rows.map(({ item, projects, isWay }) => {
        const owner = parseTierId(item.owner)
        const ownerLabel = owner ? tierLabel(owner, { withAgent, machine: item.machine || null }) : ''
        return (
          <article key={item.id} className={`deck-milestone${isWay ? ' deck-list-way' : ''}`} data-testid="deck-milestone" data-row-id={item.id} data-state={item.state}>
            <div className="deck-milestone-head">
              <span className="deck-milestone-mark" aria-hidden="true">◆</span>
              <LevelTag level="milestone" />
              <RowTitle item={item} />
              {owner && <span className="deck-tag" title={ownerLabel} data-testid="deck-milestone-owner">{t('deck.list_owner', { tier: ownerLabel })}</span>}
              <div className="deck-project-meta">
                <Days item={item} />
                {item.state !== 'todo' && <StateText item={item} />}
              </div>
            </div>
            <div className="deck-milestone-projects" data-testid="deck-milestone-projects">
              {projects.length === 0
                ? <span className="dim" data-testid="deck-milestone-none">{t('deck.milestone_no_projects')}</span>
                : projects.map((project) => (
                  <OpenSheet key={project.id} item={project}>
                    <span className="deck-milestone-project" data-testid="deck-milestone-project" data-row-id={project.id}><LevelTag level="project" /> {project.title}</span>
                  </OpenSheet>
                ))}
            </div>
          </article>
        )
      })}
    </div>
  )
}
