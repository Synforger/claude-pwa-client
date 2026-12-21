// The name of the parent a dragged row stands under. Two books both have a row 5, and the rows of one table are the rows of several books, so a row's brothers (the rows of one parent) are named with the book:
// `<book>|<parent id or root>`. The row's handle carries it (`data-parent`) and the drop reads the book and the parent back from it. No screen, no request.

const SEPARATOR = '|'

/** @param {{ book: string, parent_id?: number | null }} item @returns {string} */
export const parentKeyOf = (item) => `${item.book}${SEPARATOR}${item.parent_id ?? 'root'}`

/** @param {string} key a name `parentKeyOf` made @returns {{ book: string, parentId: number | null }} */
export function readParentKey(key) {
  const at = key.lastIndexOf(SEPARATOR)
  const parent = key.slice(at + 1)
  return { book: key.slice(0, at), parentId: parent === 'root' ? null : Number(parent) }
}
