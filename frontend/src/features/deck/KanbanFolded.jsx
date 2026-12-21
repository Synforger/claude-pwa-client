// A task that stands in a project's band under more than one label is one whole card, in the section of the first of its labels, and a folded line under each of the others: its
// title and where else it stands ("also in 1 other place"). The line counts for no card of the band. A press on the title goes where the row lives (`pressRow`).

import { pressRow } from './openSheetPress.js'

/** @param {{ card: import('./kanbanData.js').KanbanCard & { alsoIn: number }, t: Function }} props */
export default function KanbanFolded({ card, t }) {
  const { item, alsoIn } = card
  return (
    <div className="deck-kanban-folded" data-testid="deck-kanban-folded" data-row-id={item.id} data-state={item.state}>
      <button type="button" className="deck-sheet-open deck-kanban-folded-title" aria-label={t('deck.kanban_open', { title: item.title })} onClick={() => pressRow(item)} data-testid="deck-kanban-folded-open">{item.title}</button>
      <span className="dim deck-kanban-folded-note" data-testid="deck-kanban-folded-note">{t('deck.label_elsewhere', { count: alsoIn })}</span>
    </div>
  )
}
