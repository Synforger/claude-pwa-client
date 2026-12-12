// A task in the list: a box for its state, its title, what holds it back, its state, due day or deadline and the tier that holds
// it at the right, and under it its subtasks, folded into one line or drawn as rows.

import { useListBook } from './ListContext.js'
import LevelTag from './LevelTag.jsx'
import { DragHandle } from './RowControls.jsx'
import { Days, Marks, StateText } from './RowFacts.jsx'
import SubtaskSummary from './SubtaskSummary.jsx'
import TierTag from './TierTag.jsx'
import { rowAttributes, rowClasses } from './rowClasses.js'
import { blockersOf } from './listStats.js'

function Blockers({ item }) {
  const { t, facts } = useListBook()
  return blockersOf(item, facts).map((blocker) => {
    const text = blocker.kind === 'row' ? t('deck.list_blocked_by', { title: blocker.title })
      : blocker.kind === 'book' ? t('deck.list_blocked_by_book', { book: blocker.book })
        : t('deck.list_waiting', { text: blocker.text })
    return <div key={`${blocker.kind}:${blocker.title || blocker.book || blocker.text}`} className="deck-task-note" data-testid="deck-list-blocker">{text}</div>
  })
}

export default function TaskRow({ node, children }) {
  const book = useListBook()
  const { item } = node
  return (
    <div className={rowClasses('deck-task', node, book)} {...rowAttributes(node)}>
      <DragHandle item={item} />
      <span className={`deck-box deck-box-${item.state}`} aria-hidden="true">{item.state === 'done' ? '✓' : ''}</span>
      <div className="deck-task-main">
        <span className="deck-task-name">
          <LevelTag level="task" />
          <span className="deck-list-title" data-testid="deck-list-title">{item.title}</span>
        </span>
        <Blockers item={item} />
        {item.labels.length > 0 && <div className="deck-task-note">{item.labels.map((label) => <span key={label} className="deck-row-label">#{label}</span>)}</div>}
      </div>
      <div className="deck-task-right">
        <Marks item={item} />
        <StateText item={item} />
        <Days item={item} />
        <TierTag node={node} />
      </div>
      {node.children.length > 0 && <SubtaskSummary node={node}>{children}</SubtaskSummary>}
    </div>
  )
}
