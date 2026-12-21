// The title of a goal or a project in a group heading of the table, pressed to open it as the title of its own row is.

import { openRowTarget } from './openRowTarget.js'

/** @param {{ item: { book: string, id: number, title: string, level: string } }} props */
export function OpenGroupTitle({ item }) {
  return <button type="button" className="deck-table-title-button" onClick={() => openRowTarget(item)} data-testid="deck-table-group-open">{item.title}</button>
}
