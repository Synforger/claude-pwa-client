// The small lines the table puts under a title or beside a heading, for what a column of the table does not hold: the late tasks under a theme or a PJ (by their titles), how many child tabs
// work on a request now, and why a row was cancelled. Each draws nothing when the row has none.

import { useBookReads, useTableBook } from './TableContext.js'

/** The titles of the late tasks shown at most. */
const LATE_NAMES_SHOWN = 3

/** The titles of the late tasks under a theme or a PJ (`obstacles` of its book), the first few and "N more". */
export function LateTasks({ item, className = 'deck-table-note-line' }) {
  const { t } = useTableBook()
  const titles = useBookReads(item)?.obstacles?.[String(item.id)]
  if (!titles || titles.length === 0) return null
  const more = titles.length - LATE_NAMES_SHOWN
  const names = titles.slice(0, LATE_NAMES_SHOWN).join(t('deck.table_late_join')) + (more > 0 ? ` ${t('deck.table_late_more', { count: more })}` : '')
  return <small className={className} title={titles.join('\n')} data-testid="deck-table-late-tasks">{t('deck.table_late_names', { names })}</small>
}

/** How many child tabs that took the request up are working on it now (a child tab is never written as the holder). */
export function WorkingChildren({ item }) {
  const { t } = useTableBook()
  const count = useBookReads(item)?.workingChildren?.[String(item.id)] || 0
  if (count === 0) return null
  return <small className="deck-table-note-line" data-testid="deck-table-working-children">{t('deck.list_working_children', { count })}</small>
}

/** Why a row was cancelled, under the cancelled row. */
export function CancelReason({ item }) {
  const { t } = useTableBook()
  if (item.state !== 'cancelled' || !item.cancel_reason) return null
  return <small className="deck-table-note-line" data-testid="deck-table-cancel-reason">{t('deck.list_cancel_reason', { text: item.cancel_reason })}</small>
}
