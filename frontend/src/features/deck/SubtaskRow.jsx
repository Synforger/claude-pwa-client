// A subtask drawn as a row under its task: its title, who it waits for and how many child tabs work on it, and the same columns of facts as
// a task (a question to the operator is marked as theirs). It has no name tag: the head line of the subtasks carries it, and the grey-violet
// line at the left of the row says the level.

import { useListBook } from './ListContext.js'
import { DragHandle } from './RowControls.jsx'
import RowColumns from './RowColumns.jsx'
import { Blockers, CancelReason, ForkLine, ProposalNotes, WorkingChildren } from './RowNotes.jsx'
import RowTitle from './RowTitle.jsx'
import { rowAttributes, rowClasses } from './rowClasses.js'

export default function SubtaskRow({ node }) {
  const book = useListBook()
  const { item } = node
  return (
    <div className={rowClasses('deck-subtask', node, book)} {...rowAttributes(node)}>
      <DragHandle item={item} />
      <div className="deck-task-main">
        <RowTitle item={item} />
        <WorkingChildren item={item} />
        <ForkLine item={item} />
        <Blockers item={item} />
        <CancelReason item={item} />
        <ProposalNotes item={item} />
      </div>
      <RowColumns node={node} />
    </div>
  )
}
