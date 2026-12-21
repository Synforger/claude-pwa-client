// Where a row that waits for the operator belongs, as the table's cells name it: the themes, the milestones and the PJ it stands in and the task above a request, found in the rows of the book it is of (the same
// reading as the task table's, table/rowRelations.js), or, when the book has not been read yet, from the way the entry carries (its goal, project and task) and the milestones it names. A place is the row itself with
// its book and machine, so that a heading and a tag can tell two rows of one number in two books apart. No screen, no request.

import { MILESTONE, PROJECT, REQUEST, TASK, THEME, kindOf, relationsOf } from '../table/rowRelations.js'

const LEVEL_OF_PATH = { goal: THEME, project: PROJECT, task: TASK }

/** The name of a row across books and machines. */
export const rowKeyOf = (item) => `${item.machine || ''}:${item.book}:${item.id}`
const bookKeyOf = (machine, book) => `${machine || ''}:${book}`

/**
 * @param {{ name: string, machine?: string | null, items: object[], links?: object[] }[]} books every book read, this machine's and the others'
 * @returns {{ placesOf: (entry: { item: object, path: object[], milestones?: object[] }) => { theme: object[], milestone: object[], project: object[], task: object[] }, chainOf: (item: object) => object[], keyOf: (item: object) => string }}
 */
export function placesResolverOf(books) {
  const relations = new Map(books.map((book) => [bookKeyOf(book.machine, book.name), { book, relation: relationsOf(book) }]))
  const tagged = ({ book }, item) => ({ ...item, book: book.name, machine: book.machine || null })
  const found = (item) => relations.get(bookKeyOf(item.machine, item.book))

  const fromBook = (known, row) => {
    const { relation } = known
    const at = (kind) => relation.placesOf(row, kind).map((place) => tagged(known, place))
    const task = kindOf(row) === REQUEST ? relation.parentsOf(row).filter((parent) => kindOf(parent) === TASK).map((parent) => tagged(known, parent)) : []
    return { theme: at(THEME), milestone: at(MILESTONE), project: at(PROJECT), task }
  }
  const fromEntry = ({ item, path, milestones }) => {
    const step = (level) => (path || []).filter((one) => LEVEL_OF_PATH[one.level] === level).map((one) => ({ ...one, book: item.book, machine: item.machine || null }))
    const named = (Array.isArray(milestones) ? milestones : []).filter((one) => one && typeof one.title === 'string').map((one) => ({ ...one, level: 'milestone', book: item.book, machine: item.machine || null }))
    return { theme: step(THEME), milestone: named, project: step(PROJECT), task: step(TASK) }
  }

  return {
    placesOf: (entry) => {
      const known = found(entry.item)
      const row = known?.relation.byId.get(entry.item.id)
      return known && row ? fromBook(known, row) : fromEntry(entry)
    },
    chainOf: (item) => {
      const known = found(item)
      const row = known?.relation.byId.get(item.id)
      return known && row ? known.relation.chainOf(row).map((place) => tagged(known, place)) : []
    },
    keyOf: rowKeyOf,
  }
}
