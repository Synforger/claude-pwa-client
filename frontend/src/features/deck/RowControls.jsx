// The button at the left of a row of the list that folds its children.

import { useListBook } from './ListContext.js'

export function FoldButton({ node }) {
  const { t, toggle } = useListBook()
  const { item, open, children } = node
  if (children.length === 0) return <span className="deck-list-fold deck-list-fold-none" aria-hidden="true" />
  return (
    <button type="button" className="deck-list-fold" onClick={() => toggle(item)} aria-expanded={open} aria-label={t(open ? 'deck.fold' : 'deck.unfold', { title: item.title })} data-testid="deck-list-fold">{open ? '▾' : '▸'}</button>
  )
}
