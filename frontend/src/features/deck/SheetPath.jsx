// The way to a row in its open sheet, from the goal down (`Goal › Project`): a goal and a project are pressed to go to their page, a task (above a subtask) opens its own sheet. Used by `ItemSheet.jsx`.

import { openRowSheet } from './sheetState.js'
import { openPage } from './pages/pageState.js'

const SEPARATOR = ' › '
const PAGE_LEVELS = new Set(['goal', 'project'])

/** The rows above `item`, from the goal down. */
export function rowsAbove(item, byId) {
  const above = []
  for (let row = byId.get(item.parent_id); row && above.length < byId.size; row = byId.get(row.parent_id)) above.unshift(row)
  return above
}

/** @param {{ item: object, byId: Map<number, object>, t: Function }} props */
export default function SheetPath({ item, byId, t }) {
  const above = rowsAbove(item, byId)
  if (above.length === 0) return null
  const open = (row) => (PAGE_LEVELS.has(row.level) ? openPage({ kind: row.level, book: row.book, id: row.id }) : openRowSheet(row.book, row.id))
  return (
    <nav className="deck-sheet-path" aria-label={t('deck.sheet_f_path')} data-testid="deck-sheet-path">
      <span className="dim">{t('deck.sheet_f_path')}:</span>{' '}
      {above.map((row, at) => (
        <span key={row.id}>
          {at > 0 && SEPARATOR}
          <button type="button" className="deck-sheet-open deck-sheet-path-link" onClick={() => open(row)} data-testid="deck-sheet-path-link" data-level={row.level}>{row.title}</button>
        </span>
      ))}
    </nav>
  )
}
