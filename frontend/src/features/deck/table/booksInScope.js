// The books a view draws for a page: the books the split lets through, cut to the page's book and, for the page of a row, to that row and the rows under it. A row of another machine is never cut
// to a row (its ids are that machine's own), so a page of a row holds this machine's books only. No screen, no request.

import { childrenByParent } from '../boardData.js'

/** The row with `rootId` and every row under it, in the order of the book. */
function subtreeOf(items, rootId) {
  const groups = childrenByParent(items)
  const kept = new Set()
  const walk = (id) => {
    kept.add(id)
    for (const child of groups.get(id) || []) walk(child.id)
  }
  walk(rootId)
  return items.filter((item) => kept.has(item.id))
}

/**
 * @param {import('../boardData.js').Book[]} books
 * @param {{ book: string | null, rootId: number | null }} page the book (null for every book) and the row the page stands in (null for the goals)
 * @returns {import('../boardData.js').Book[]}
 */
export function booksInScope(books, page) {
  const named = page.book === null ? books : books.filter((book) => book.name === page.book)
  if (page.rootId === null) return named
  return named.filter((book) => !book.machine && book.items.some((item) => item.id === page.rootId)).map((book) => ({ ...book, items: subtreeOf(book.items, page.rootId) }))
}
