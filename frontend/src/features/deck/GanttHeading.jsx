// A line of the gantt that is not a row: the heading the face stacks (the table's heading, with its fold and how many rows it holds, the tag of each milestone a PJ works toward, and over the days a thin bar of its level's colour that sums
// up the rows under it), the folded line of a row that stands in two places, the folded line of the requests of a task ("Requests ▸ N", with how many wait for the operator) and the name of a machine over its rows. Each is one row high,
// as a row is, with the lines of the levels above it at the left (ganttGuides.js).

import LevelTag from './LevelTag.jsx'
import MilestoneTag from './MilestoneTag.jsx'
import GanttBar from './GanttBar.jsx'
import MachineHeading from './MachineHeading.jsx'
import { guideStyle } from './ganttGuides.js'
import FoldedLine from './table/FoldedLine.jsx'
import TableHeading from './table/TableHeading.jsx'
import { useTableBook } from './table/TableContext.js'

/** The folded line of the requests of a task: the fold, how many there are and how many wait for the operator. */
function RequestsLine({ line }) {
  const { t, toggle } = useTableBook()
  const title = line.item.title
  return (
    <>
      <span className="deck-list-fold deck-list-fold-none" aria-hidden="true" />
      <LevelTag level="subtask" />
      <button type="button" className="deck-list-fold deck-gantt-fold" onClick={toggle} aria-expanded={line.open} aria-label={t(line.open ? 'deck.fold' : 'deck.unfold', { title })} data-testid="deck-gantt-fold">
        {line.open ? '▾' : '▸'} <span data-testid="deck-gantt-count">{t('deck.list_subs_count', { count: line.count })}</span>
      </button>
      {line.asked > 0 && <span className="deck-you" data-testid="deck-gantt-your-turn">{t('deck.list_your_turn', { count: line.asked })}</span>}
    </>
  )
}

/** @param {{ line: import('./ganttLines.js').GanttLine, today: string, t: Function }} props a heading, a folded line, the folded line of requests or a machine's name */
export default function GanttHeading({ line, today, t }) {
  const { type, node } = line
  const own = type === 'heading' ? line.guide : type === 'requests' ? 'subtask' : null
  return (
    <div className={`deck-gantt-row deck-gantt-row-${type}${type === 'heading' ? ` deck-gantt-row-heading-${node.group}` : ''}`} data-testid={`deck-gantt-${type}`} data-line-id={type === 'folded' ? node.id : undefined} data-group={type === 'heading' ? node.id : undefined}>
      <div className="deck-gantt-title" style={guideStyle(line.guides, own)}>
        {type === 'heading' && <TableHeading node={node} depth={0} open={line.open} />}
        {type === 'heading' && line.milestones.map((milestone) => <MilestoneTag key={milestone.id} milestone={milestone} t={t} today={today} testId="deck-gantt-milestone-tag" />)}
        {type === 'folded' && <FoldedLine node={node} />}
        {type === 'requests' && <RequestsLine line={line} />}
        {type === 'machine' && <MachineHeading machine={line.machine} t={t} />}
      </div>
      <div className="deck-gantt-track">
        {line.bar && <GanttBar line={line} />}
      </div>
    </div>
  )
}
