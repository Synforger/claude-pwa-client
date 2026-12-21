import { describe, it, expect } from 'vitest'
import { booksInScope } from '../../../../src/features/deck/table/booksInScope.js'
import { EVERY_BOOK } from '../../../../src/features/deck/table/viewShape.js'
import { PERSONAL_ITEMS, row } from '../sampleBoard.js'
import { CLIENT_APP, DECK_TABLE, KINDS_BOOK, UPKEEP, WRITE_TABLE } from './kindsBoard.js'

const personal = { name: 'personal', items: PERSONAL_ITEMS }
const company = { name: 'company', items: [row(31, 'goal', null, 1, 'Company goal', { book: 'company' })] }
const theirs = { name: 'personal', machine: 'other', items: PERSONAL_ITEMS }
const titles = (books) => books.map((book) => book.items.map((item) => item.title))

describe('the books a page draws', () => {
  it('are every book for the page of every book, and the named one for the page of a book', () => {
    expect(booksInScope([personal, company], EVERY_BOOK)).toHaveLength(2)
    expect(booksInScope([personal, company], { book: 'company', rootId: null }).map((book) => book.name)).toEqual(['company'])
  })

  it('are cut to the row of a page of a row and the rows under it, this machine\'s books only', () => {
    const [cut] = booksInScope([personal, company, theirs], { book: null, rootId: 3 })
    expect(cut.items.map((item) => item.title)).toEqual(['Deploy', 'Phone signing', 'Widget on the lock screen', 'Release notes', 'Mirror of an outside row'])
    expect(booksInScope([personal, company, theirs], { book: null, rootId: 3 })).toHaveLength(1)
    expect(titles(booksInScope([personal], { book: 'personal', rootId: 9999 }))).toEqual([])
  })

  it('hold the PJ that stands in a second theme under that theme too, with its tasks', () => {
    const [cut] = booksInScope([KINDS_BOOK], { book: 'personal', rootId: UPKEEP })
    const ids = cut.items.map((item) => item.id)
    expect(ids).toContain(DECK_TABLE)
    expect(ids).toContain(WRITE_TABLE)
    expect(ids).not.toContain(CLIENT_APP)
  })
})
