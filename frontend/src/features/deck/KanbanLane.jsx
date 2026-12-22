// A project's band of the kanban: its name tag, title, the tier that owns it and how many cards it holds, over its four cells (one for each
// state). The blue line at its left runs down the cells, as the project's does in the list. Pressing the fold shuts the cells; pressing the title goes to the project's page.
// A band whose tasks carry labels is cut across into one section for each label (its name over the four cells, the tasks with no label last under "No label"), see `kanbanData.js`.
// The tasks that belong to no project have no band of their own (a band named "no project" would be read as a project of that name): their four cells stand as they are, last in the band of their theme.
// On the page of the project itself (`bare`) the band has no head either, for the head of the page already says the project: its cells (or its sections by label) stand under the page's head.

import KanbanColumn from './KanbanColumn.jsx'
import LevelTag from './LevelTag.jsx'
import { pressRow } from './openSheetPress.js'
import { parseTierId, tierLabel } from './tierId.js'

/** @param {{ lane: import('./kanbanData.js').KanbanLane, open: boolean, bare?: boolean, onToggle: () => void, withAgent: boolean, t: Function }} props */
export default function KanbanLane({ lane, open, bare = false, onToggle, withAgent, t }) {
  const { project } = lane
  if (!project) return <div className="deck-kanban-cells deck-kanban-loose-cells" data-testid="deck-kanban-loose" data-band={lane.key}>{lane.cells.map((cell) => <KanbanColumn key={cell.state} cell={cell} t={t} />)}</div>
  const { title } = project
  const owner = parseTierId(project.owner)
  const ownerLabel = owner ? tierLabel(owner, { withAgent, machine: project.machine || null }) : ''
  return (
    <section className={bare ? 'deck-kanban-lane deck-kanban-lane-bare' : 'deck-project deck-kanban-lane'} data-testid="deck-kanban-lane" data-band={lane.key}>
      {!bare && <div className="deck-project-head">
        <button type="button" className="deck-list-fold" onClick={onToggle} aria-expanded={open} aria-label={t(open ? 'deck.fold' : 'deck.unfold', { title })} data-testid="deck-kanban-fold">{open ? '▾' : '▸'}</button>
        <LevelTag level="project" />
        <button type="button" className="deck-list-title deck-kanban-band-title" aria-label={t('deck.kanban_open', { title })} onClick={() => pressRow(project)} data-testid="deck-kanban-lane-title">{title}</button>
        {owner && <span className="deck-tag" title={ownerLabel} data-testid="deck-kanban-owner">{ownerLabel}</span>}
        <span className="deck-kanban-count" data-testid="deck-kanban-lane-count">{lane.count}</span>
      </div>}
      {open && !lane.sections && (
        <div className="deck-kanban-cells">
          {lane.cells.map((cell) => <KanbanColumn key={cell.state} cell={cell} t={t} />)}
        </div>
      )}
      {open && lane.sections && lane.sections.map((section) => (
        <div key={section.key} className="deck-kanban-section" data-testid="deck-kanban-section" data-label={section.label ?? ''}>
          <div className="deck-kanban-section-head">
            <span className={`deck-kanban-section-name${section.label === null ? ' dim' : ''}`} data-testid="deck-kanban-section-name">{section.label === null ? t('deck.label_none') : `#${section.label}`}</span>
            <span className="deck-kanban-count" data-testid="deck-kanban-section-count">{section.count}</span>
          </div>
          <div className="deck-kanban-cells">
            {section.cells.map((cell) => <KanbanColumn key={cell.state} cell={cell} t={t} />)}
          </div>
        </div>
      ))}
    </section>
  )
}
