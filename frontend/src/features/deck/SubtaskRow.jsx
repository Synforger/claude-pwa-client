// A subtask drawn as a row under its task: its title, its state, due day and the one that holds it (a question to the operator is marked as theirs).

import { useListBook } from './ListContext.js'
import LevelTag from './LevelTag.jsx'
import { DragHandle } from './RowControls.jsx'
import { Days, StateText } from './RowFacts.jsx'
import TierTag from './TierTag.jsx'
import { rowAttributes, rowClasses } from './rowClasses.js'

export default function SubtaskRow({ node }) {
  const book = useListBook()
  const { item } = node
  return (
    <div className={rowClasses('deck-subtask', node, book)} {...rowAttributes(node)}>
      <DragHandle item={item} />
      <LevelTag level="subtask" />
      <span className="deck-list-title" data-testid="deck-list-title">{item.title}</span>
      <div className="deck-task-right">
        <StateText item={item} />
        <Days item={item} />
        <TierTag node={node} />
      </div>
    </div>
  )
}
