// The two buttons at the left of a row of the list: the handle that drags it among its brothers, and the fold of its children.

import { useListBook } from './ListContext.js'

export function DragHandle({ item }) {
  const { t, handlers, canDrag, proposal, readOnly } = useListBook()
  if (proposal || readOnly) return null
  if (!canDrag) {
    return <button type="button" className="deck-list-handle" disabled aria-label={t('deck.drag_handle', { title: item.title })} title={t('deck.drag_off_hint')} data-testid="deck-list-handle">⠿</button>
  }
  return (
    <button type="button" className="deck-list-handle" aria-label={t('deck.drag_handle', { title: item.title })} title={t('deck.drag_hint')} data-testid="deck-list-handle" {...handlers}>⠿</button>
  )
}

export function FoldButton({ node }) {
  const { t, toggle } = useListBook()
  const { item, open, children } = node
  if (children.length === 0) return <span className="deck-list-fold deck-list-fold-none" aria-hidden="true" />
  return (
    <button type="button" className="deck-list-fold" onClick={() => toggle(item)} aria-expanded={open} aria-label={t(open ? 'deck.fold' : 'deck.unfold', { title: item.title })} data-testid="deck-list-fold">{open ? '▾' : '▸'}</button>
  )
}
