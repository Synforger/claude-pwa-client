// The way to a page at its top: the book, the goal, the project (`Book › Goal › Project`), each but the page itself pressed to go to its page. Used by `Page.jsx`.

import { openPage } from './pageState.js'

const SEPARATOR = '›'

/** The rows above `item`, from the goal down. */
function above(item, byId) {
  const rows = []
  for (let row = byId.get(item.parent_id); row && rows.length < byId.size; row = byId.get(row.parent_id)) rows.unshift(row)
  return rows
}

/** @param {{ item: object, book: { name: string, items: object[] }, t: Function }} props `item` is the row of the page */
export default function PageCrumbs({ item, book, t }) {
  const rows = above(item, new Map(book.items.map((row) => [row.id, row])))
  return (
    <nav className="deck-page-crumbs" aria-label={t('deck.page_crumbs')} data-testid="deck-page-crumbs">
      <button type="button" onClick={() => openPage({ kind: 'book', book: book.name })} data-testid="deck-page-crumb" data-kind="book">{t('deck.page_book')}</button>
      {rows.map((row) => (
        <span key={row.id}>
          <span aria-hidden="true">{SEPARATOR}</span>{' '}
          <button type="button" onClick={() => openPage({ kind: row.level, book: row.book, id: row.id })} data-testid="deck-page-crumb" data-kind={row.level}>{row.title}</button>
        </span>
      ))}
      <span aria-hidden="true">{SEPARATOR}</span> <span aria-current="page" data-testid="deck-page-crumb-here">{item.title}</span>
    </nav>
  )
}
