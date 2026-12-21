// What each book gives the rows drawn from it (the table's and the gantt's): the lookups of the book, its late tasks and the child tabs at work, and the writes. Called by `TableView.jsx` and `../GanttView.jsx`.

import { bookFacts } from '../listStats.js'

/** What each book gives its rows: the lookups of the book, its late tasks and the child tabs at work, and the writes (none for a book of another machine, whose rows are only read, nor where `ask` is none). */
export function readsOf(books, ask) {
  return new Map(books.map((book) => [book.name, { facts: bookFacts(book), obstacles: book.obstacles, workingChildren: book.working_children, ask: book.machine ? undefined : ask }]))
}
