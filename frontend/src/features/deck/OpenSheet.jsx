// What a row's title stands in so that pressing it opens the sheet of the row: a plain button around the text. Used by the list, the calendar's tasks and the kanban.

import { useT } from '../../i18n/t.js'
import { openRow } from './sheetState.js'

/** @param {{ item: { book: string, id: number, title: string, machine?: string, open_url?: string }, children: import('react').ReactNode }} props */
export default function OpenSheet({ item, children }) {
  const t = useT()
  return (
    <button type="button" className="deck-sheet-open" aria-label={t('deck.sheet_open', { title: item.title })} onClick={() => openRow(item)} data-testid="deck-sheet-open">
      {children}
    </button>
  )
}
