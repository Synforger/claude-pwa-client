// A subtask drawn as a row under its task: its title and the same columns of facts as a task (a question to the operator is marked as theirs).

import { useListBook } from './ListContext.js'
import LevelTag from './LevelTag.jsx'
import { DragHandle } from './RowControls.jsx'
import RowColumns from './RowColumns.jsx'
import { rowAttributes, rowClasses } from './rowClasses.js'

export default function SubtaskRow({ node }) {
  const book = useListBook()
  const { item } = node
  return (
    <div className={rowClasses('deck-subtask', node, book)} {...rowAttributes(node)}>
      <DragHandle item={item} />
      <LevelTag level="subtask" />
      <span className="deck-list-title" data-testid="deck-list-title">{item.title}</span>
      <RowColumns node={node} />
    </div>
  )
}
