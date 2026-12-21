// A task in the list: its title, what it does next and what holds it back under the title, the columns of its facts at the right, and under
// it its subtasks, folded into one line or drawn as rows. Pressing the row does nothing: it is a row to read.

import { useListBook } from './ListContext.js'
import LevelTag from './LevelTag.jsx'
import { DragHandle } from './RowControls.jsx'
import RowColumns from './RowColumns.jsx'
import { Blockers, CancelReason, NextStep, ProposalNotes, SubtaskProgress } from './RowNotes.jsx'
import SubtaskSummary from './SubtaskSummary.jsx'
import RowTitle from './RowTitle.jsx'
import { rowAttributes, rowClasses } from './rowClasses.js'
import './DoneRow.css'

export default function TaskRow({ node, children }) {
  const book = useListBook()
  const { item } = node
  return (
    <div className={`${rowClasses('deck-task', node, book)}${item.state === 'provisional' ? ' deck-task-provisional' : ''}`} {...rowAttributes(node)}>
      <DragHandle item={item} />
      <div className="deck-task-main">
        <span className="deck-task-name">
          <LevelTag level="task" />
          <RowTitle item={item} />
        </span>
        <NextStep item={item} />
        <SubtaskProgress item={item} />
        <Blockers item={item} />
        {item.labels.length > 0 && <div className="deck-task-note">{item.labels.map((label) => <span key={label} className="deck-row-label">#{label}</span>)}</div>}
        <CancelReason item={item} />
        <ProposalNotes item={item} />
      </div>
      <RowColumns node={node} />
      {node.children.length > 0 && <SubtaskSummary node={node}>{children}</SubtaskSummary>}
    </div>
  )
}
