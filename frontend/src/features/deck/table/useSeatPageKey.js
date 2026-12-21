// The key of the page the task seat is: the seat stands over every book the split lets through, and a view is kept in a book, so the seat's view is kept under the first book of this machine
// (`book:<name>`). The key does not follow the split, since the split is part of what the view keeps. Null while no book has been read.

import { useBoard } from '../useBoard.js'

/** @returns {string | null} */
export function useSeatPageKey() {
  const { books } = useBoard()
  return books.length > 0 ? `book:${books[0].name}` : null
}
