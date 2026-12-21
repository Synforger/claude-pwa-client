// The page the screen is on, when it is on one (`pageState.js`): it reads the board, takes the page's book and row from it and draws the page of the row's kind; a row that is not there (gone, or the board
// not read yet) is said so. The page of the book is the screen's own list, so it draws nothing for it. Mounted by the Deck screen in place of its seat's view while a page of a row is open; the screen
// follows the address (`followHash`), since this is not mounted until a page is open.

import { useSyncExternalStore } from 'react'
import { useT } from '../../../i18n/t.js'
import { hasSeveralAgents } from '../tierId.js'
import { useBoard } from '../useBoard.js'
import Page from './Page.jsx'
import { getSnapshot, subscribe } from './pageState.js'

export default function PageHost() {
  const t = useT()
  const { page } = useSyncExternalStore(subscribe, getSnapshot)
  // The page reads the board itself: the views that read it are not drawn while the row of the page is not there to be drawn (an address that names a page opens the screen on it).
  const { loaded, books, today } = useBoard()
  // The page of the book is the list of the screen itself (the table unit's), not a page of this kind.
  if (!page || page.kind === 'book') return null
  const book = books.find((entry) => entry.name === page.book)
  const item = book?.items.find((row) => row.id === page.id)
  if (!book || !item) return <p className="dim deck-page-missing" data-testid="deck-page-missing">{loaded ? t('deck.page_missing') : t('deck.loading')}</p>
  return <Page key={`${page.kind}:${page.book}:${page.id}`} page={page} book={{ ...book, links: book.links ?? [] }} item={item} today={today} withAgent={hasSeveralAgents(books)} t={t} />
}
