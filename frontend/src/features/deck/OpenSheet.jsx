// What a row's title stands in so that pressing it goes where the row is read (`openRowOnPage`: the page of a goal, a project or a milestone, the sheet of a task over the page of its project): a plain button
// around the text. Used by the list, the milestones' band and the calendar's tasks.

import { useT } from '../../i18n/t.js'
import { openRowOnPage } from './pages/pageState.js'

/** @param {{ item: { book: string, id: number, title: string, machine?: string, open_url?: string }, children: import('react').ReactNode }} props */
export default function OpenSheet({ item, children }) {
  const t = useT()
  return (
    <button type="button" className="deck-sheet-open" aria-label={t('deck.sheet_open', { title: item.title })} onClick={() => openRowOnPage(item)} data-testid="deck-sheet-open">
      {children}
    </button>
  )
}
