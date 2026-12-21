// A sentence of a row that may name what the work made (a PR, a commit, a path, a command, another row), drawn with the refs unit's `refs/RefText.jsx`: what points at a deliverable is pressable, and the number of
// another row (`personal#325`) is the link of its title, which opens that row where it is read (`openRowOnPage`). The one place that gives `RefText` the titles of the board's rows. Used by `SheetFields.jsx`,
// `SheetQuestions.jsx`, `SheetArtifacts.jsx` and `pages/`.

import { useSyncExternalStore } from 'react'
import { getSnapshot, subscribe } from './boardState.js'
import { openRowOnPage } from './pages/pageState.js'
import RefText from './refs/RefText.jsx'

/** The row of a number a sentence names: of the book it names, or of the first book that has the number when it names none. */
function rowOf(books, id, book) {
  const shown = book ? books.filter((entry) => entry.name === book) : books
  return shown.map((entry) => entry.items.find((row) => row.id === id)).find(Boolean) ?? null
}

/** @param {{ text: string, defaultRepo?: string | null }} props */
export default function RefLine({ text, defaultRepo = null }) {
  const { books } = useSyncExternalStore(subscribe, getSnapshot)
  const titleOf = (id, book) => rowOf(books, id, book)?.title ?? null
  const onOpenRow = (id, book) => {
    const row = rowOf(books, id, book)
    if (row) openRowOnPage(row)
  }
  return <RefText text={text} titleOf={titleOf} onOpenRow={onOpenRow} defaultRepo={defaultRepo} />
}
