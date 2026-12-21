// A line of the gantt that is not a row: the heading the face stacks (the table's heading, with its fold and how many rows it holds, and over the days a thin bar that sums up the rows under it), the folded line of a row that stands in
// two places, and the name of a machine over its rows. Each is one row high, as a row is.

import GanttBar from './GanttBar.jsx'
import MachineHeading from './MachineHeading.jsx'
import FoldedLine from './table/FoldedLine.jsx'
import TableHeading from './table/TableHeading.jsx'

/** @param {{ line: import('./ganttLines.js').GanttLine, t: Function }} props a heading, a folded line or a machine's name */
export default function GanttHeading({ line, t }) {
  const { type, node } = line
  return (
    <div className={`deck-gantt-row deck-gantt-row-${type}`} data-testid={`deck-gantt-${type}`} data-line-id={type === 'folded' ? node.id : undefined} data-group={type === 'heading' ? node.id : undefined}>
      <div className="deck-gantt-title">
        {type === 'heading' && <TableHeading node={node} depth={line.depth} open={line.open} />}
        {type === 'folded' && <FoldedLine node={node} />}
        {type === 'machine' && <MachineHeading machine={line.machine} t={t} />}
      </div>
      <div className="deck-gantt-track">
        {line.bar && <GanttBar line={line} />}
      </div>
    </div>
  )
}
