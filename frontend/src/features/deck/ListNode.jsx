// One row of the list and, when it is open, the rows under it: each level is drawn by its own kind of row and the kinds do not know each other.

import GoalBand from './GoalBand.jsx'
import ProjectCard from './ProjectCard.jsx'
import SubtaskRow from './SubtaskRow.jsx'
import TaskRow from './TaskRow.jsx'

const KINDS = { goal: GoalBand, project: ProjectCard, task: TaskRow, subtask: SubtaskRow }

export default function ListNode({ node }) {
  const Kind = KINDS[node.item.level] || TaskRow
  const drawn = node.open && node.children.length > 0 ? node.children.map((child) => <ListNode key={child.item.id} node={child} />) : null
  return <Kind node={node}>{drawn}</Kind>
}
