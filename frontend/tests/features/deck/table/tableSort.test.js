import { describe, it, expect } from 'vitest'
import { pressHeading, rankOf, setSortAt, sortRows } from '../../../../src/features/deck/table/tableSort.js'

const line = (id, { item = {}, ...rest } = {}) => ({ item: { id, position: id, title: `row ${id}`, due: null, deadline: null, ...item }, state: 'todo', progress: null, holder: null, pj: null, ...rest })

describe('a press on a heading of the table', () => {
  it('makes the column the first, rising; a second press turns it round', () => {
    const first = pressHeading([], 'due')
    expect(first).toEqual([{ column: 'due', direction: 'asc' }])
    expect(pressHeading(first, 'due')).toEqual([{ column: 'due', direction: 'desc' }])
    expect(pressHeading(pressHeading(first, 'due'), 'due')).toEqual([{ column: 'due', direction: 'asc' }])
  })

  it('puts another column first and the one that was first second, and never holds more than two', () => {
    const byDue = pressHeading([], 'due')
    const byState = pressHeading(byDue, 'state')
    expect(byState).toEqual([{ column: 'state', direction: 'asc' }, { column: 'due', direction: 'asc' }])
    expect(pressHeading(byState, 'name').map((part) => part.column)).toEqual(['name', 'state'])
    expect(pressHeading(byState, 'due').map((part) => part.column)).toEqual(['due', 'state'])
  })

  it('says the place of a column in the order, none for a column that is not in it', () => {
    const sort = pressHeading(pressHeading([], 'due'), 'state')
    expect([rankOf(sort, 'state'), rankOf(sort, 'due'), rankOf(sort, 'name')]).toEqual([1, 2, null])
  })
})

describe('the order chosen in the face', () => {
  it('sets a place, takes it out, and keeps a column once', () => {
    const sort = [{ column: 'due', direction: 'asc' }]
    expect(setSortAt(sort, 1, { column: 'state', direction: 'desc' })).toEqual([...sort, { column: 'state', direction: 'desc' }])
    expect(setSortAt(sort, 1, { column: 'due', direction: 'desc' })).toEqual(sort)
    expect(setSortAt(sort, 0, null)).toEqual([])
  })
})

describe('the rows put in order', () => {
  const rows = [
    line(1, { item: { due: '2026-12-24' }, state: 'todo' }),
    line(2, { item: { due: '2026-12-22' }, state: 'waiting' }),
    line(3, { item: { due: null }, state: 'doing' }),
    line(4, { item: { due: '2026-12-21' }, state: 'doing' }),
  ]
  const ids = (sorted) => sorted.map((row) => row.item.id)
  const all = ['name', 'pj', 'assignee', 'due', 'state', 'progress', 'estimate']

  it('by the day, the rows with no day last whichever way it runs', () => {
    expect(ids(sortRows(rows, [{ column: 'due', direction: 'asc' }], all))).toEqual([4, 2, 1, 3])
    expect(ids(sortRows(rows, [{ column: 'due', direction: 'desc' }], all))).toEqual([1, 2, 4, 3])
  })

  it('by the state first (moving, waiting, not started) and the day second', () => {
    const sort = [{ column: 'state', direction: 'asc' }, { column: 'due', direction: 'asc' }]
    expect(ids(sortRows(rows, sort, all))).toEqual([4, 3, 2, 1])
  })

  it('leaves out a column the table does not have, and falls to the hand\'s order', () => {
    expect(ids(sortRows(rows, [{ column: 'due', direction: 'asc' }], ['name', 'state']))).toEqual([1, 2, 3, 4])
  })
})
