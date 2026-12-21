// The title cell of a row of the gantt, the table's own parts in a line of one row's height: the mark of its state, the level tag and the title pressed to open the row (with the way up through its own kind, a theme in a theme).
// What the table keeps under a title (what a task does next, what it waits for) and in its other columns is left out: the gantt's row is one line, and the title is cut to "…" where the column is narrow.

import { KindTag, MarkCell, TitleLine } from './table/TableCells.jsx'

/** @param {{ line: import('./ganttLines.js').GanttLine, label: string }} props `label` is the whole title and its days, which the cell names in its title attribute whatever the column cuts */
export default function GanttTitle({ line, label }) {
  return (
    <span className={`deck-gantt-title deck-gantt-level-${line.level}`} title={label} data-testid="deck-gantt-title" data-level={line.level}>
      <MarkCell row={line.row} draggable={false} />
      <KindTag row={line.row} />
      <TitleLine row={line.row} />
    </span>
  )
}
