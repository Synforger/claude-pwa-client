// The line under a task that holds its subtasks: the fold, how many there are, how many wait for the operator with the first
// question's title; pressed open, the subtasks stand under it as rows.

import { useListBook } from './ListContext.js'
import LevelTag from './LevelTag.jsx'
import { questionsOf } from './listStats.js'

export default function SubtaskSummary({ node, children }) {
  const { t, toggle } = useListBook()
  const { item, open } = node
  const asked = questionsOf(node.children)
  return (
    <div className="deck-subs">
      <div className="deck-subs-line">
        <LevelTag level="subtask" />
        <button type="button" className="deck-list-fold deck-subs-fold" onClick={() => toggle(item)} aria-expanded={open} aria-label={t(open ? 'deck.fold' : 'deck.unfold', { title: item.title })} data-testid="deck-list-fold">
          {open ? '▾' : '▸'} <span data-testid="deck-list-count">{t('deck.list_subs_count', { count: node.children.length })}</span>
        </button>
        {asked.count > 0 && (
          <>
            <span className="deck-you" data-testid="deck-list-your-turn">{t('deck.list_your_turn', { count: asked.count })}</span>
            <span className="deck-subs-question" data-testid="deck-list-question">{t('deck.list_question', { title: asked.first })}</span>
          </>
        )}
      </div>
      {children}
    </div>
  )
}
