// The place of a page at its top: where the row of the page stands, as boxes in boxes (the box of the highest row holds the box of the row under it, down to the page's own row in bold), one line for each parent the row has
// (two lines at most, then "N more"). A row of a milestone in a milestone, or of a theme in a theme, shows the whole way up through its own kind. Each box above the page is pressed to go to its page, and "Book" at the left
// goes back to the task seat. Used by `Page.jsx`.

import { useMemo } from 'react'
import PlaceBox from '../table/PlaceBox.jsx'
import { relationsOf } from '../table/rowRelations.js'
import { openPage } from './pageState.js'

/** The lines the way shows before it says "N more". */
const LINES_SHOWN = 2

/** @param {{ item: object, book: { name: string, items: object[], links?: object[] }, t: Function }} props `item` is the row of the page */
export default function PageCrumbs({ item, book, t }) {
  const ways = useMemo(() => {
    const relations = relationsOf(book)
    return relations.parentsOf(item).map((parent) => [...relations.chainOf(parent), parent])
  }, [item, book])
  const shown = ways.length === 0 ? [[]] : ways.slice(0, LINES_SHOWN)
  const leaf = <span aria-current="page" data-testid="deck-page-crumb-here">{item.title}</span>
  return (
    <nav className="deck-page-crumbs" aria-label={t('deck.page_crumbs')} data-testid="deck-page-crumbs">
      <button type="button" className="deck-page-crumb-book" onClick={() => openPage({ kind: 'book', book: book.name })} data-testid="deck-page-crumb" data-kind="book">{t('deck.page_book')}</button>
      <span className="deck-page-crumbs-label">{t('deck.page_here')}</span>
      <div className="deck-page-crumbs-ways">
        {shown.map((way, at) => <PlaceBox key={at} way={way} leaf={leaf} leafTone={item.level} here t={t} />)}
        {ways.length > LINES_SHOWN && <span className="deck-table-more" title={ways.slice(LINES_SHOWN).map((way) => way[way.length - 1].title).join(', ')} data-testid="deck-page-crumbs-more">{t('deck.table_place_more', { count: ways.length - LINES_SHOWN })}</span>}
      </div>
    </nav>
  )
}
