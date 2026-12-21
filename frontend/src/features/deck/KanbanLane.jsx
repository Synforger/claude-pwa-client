// A project's band of the kanban: its name tag, title, the tier that owns it and how many cards it holds, over its four cells (one for each
// state). The blue line at its left runs down the cells, as the project's does in the list. Pressing the fold shuts the cells; pressing the title goes to the project's page.

import KanbanColumn from './KanbanColumn.jsx'
import LevelTag from './LevelTag.jsx'
import { pressRow } from './openSheetPress.js'
import { parseTierId, tierLabel } from './tierId.js'

/** @param {{ lane: import('./kanbanData.js').KanbanLane, open: boolean, onToggle: () => void, withAgent: boolean, t: Function }} props */
export default function KanbanLane({ lane, open, onToggle, withAgent, t }) {
  const { project } = lane
  const owner = project ? parseTierId(project.owner) : null
  const ownerLabel = owner ? tierLabel(owner, { withAgent, machine: project.machine || null }) : ''
  const title = project ? project.title : t('deck.kanban_no_project')
  return (
    <section className="deck-project deck-kanban-lane" data-testid="deck-kanban-lane" data-band={lane.key}>
      <div className="deck-project-head">
        {project
          ? <button type="button" className="deck-list-fold" onClick={onToggle} aria-expanded={open} aria-label={t(open ? 'deck.fold' : 'deck.unfold', { title })} data-testid="deck-kanban-fold">{open ? '▾' : '▸'}</button>
          : <span className="deck-list-fold deck-list-fold-none" aria-hidden="true" />}
        {project && <LevelTag level="project" />}
        {project
          ? <button type="button" className="deck-list-title deck-kanban-band-title" aria-label={t('deck.kanban_open', { title })} onClick={() => pressRow(project)} data-testid="deck-kanban-lane-title">{title}</button>
          : <span className="deck-list-title" data-testid="deck-kanban-lane-title">{title}</span>}
        {owner && <span className="deck-tag" title={ownerLabel} data-testid="deck-kanban-owner">{ownerLabel}</span>}
        <span className="deck-kanban-count" data-testid="deck-kanban-lane-count">{lane.count}</span>
      </div>
      {open && (
        <div className="deck-kanban-cells">
          {lane.cells.map((cell) => <KanbanColumn key={cell.state} cell={cell} t={t} />)}
        </div>
      )}
    </section>
  )
}
