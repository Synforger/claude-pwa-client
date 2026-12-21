// The title cell of a row of the gantt, the table's own parts in a line of one row's height: the mark of its state, the level tag and the title pressed to open the row (with the way up through its own kind, a theme in a theme),
// after the lines of the levels above it at the left (ganttGuides.js). A PJ wears the tag of each milestone it works toward ("→ 12/24"), a milestone names the PJs tied to it after its title.
// What the table keeps under a title (what a task does next, what it waits for) and in its other columns is left out: the gantt's row is one line, and the title is cut to "…" where the column is narrow.

import MilestoneTag from './MilestoneTag.jsx'
import { guideStyle } from './ganttGuides.js'
import { KindTag, MarkCell, TitleLine } from './table/TableCells.jsx'

/** @param {{ line: import('./ganttLines.js').GanttLine, label: string, today: string, t: Function }} props `label` is the whole title and its days, which the cell names in its title attribute whatever the column cuts */
export default function GanttTitle({ line, label, today, t }) {
  const { projects = [], milestones = [] } = line
  const names = projects.map((project) => project.title).join(' / ')
  return (
    <span className={`deck-gantt-title deck-gantt-level-${line.level}`} style={guideStyle(line.guides, line.level)} title={label} data-testid="deck-gantt-title" data-level={line.level}>
      <MarkCell row={line.row} draggable={false} />
      <KindTag row={line.row} />
      <TitleLine row={line.row} />
      {milestones.map((milestone) => <MilestoneTag key={milestone.id} milestone={milestone} t={t} today={today} testId="deck-gantt-milestone-tag" />)}
      {names && <span className="deck-gantt-milestone-projects" title={names} data-testid="deck-gantt-milestone-projects">{names}</span>}
    </span>
  )
}
