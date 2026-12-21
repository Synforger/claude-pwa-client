import { describe, it, expect } from 'vitest'
import { addSort, moveSort, pressHeading, effectiveSort, rankOf, removeSort, sortChoices, sortRows, sortableColumns, turnSort } from '../../../../src/features/deck/table/tableSort.js'

const line = (id, { item = {}, ...rest } = {}) => ({ item: { id, position: id, title: `row ${id}`, due: null, deadline: null, ...item }, state: 'todo', progress: null, holder: null, handKey: String(id).padStart(10, '0'), places: { theme: [], milestone: [], project: [] }, ...rest })

describe('a press on a heading of the table', () => {
  it('makes the column the first, rising; a second press turns it round', () => {
    const first = pressHeading([], 'due')
    expect(first).toEqual([{ column: 'due', direction: 'asc' }])
    expect(pressHeading(first, 'due')).toEqual([{ column: 'due', direction: 'desc' }])
    expect(pressHeading(pressHeading(first, 'due'), 'due')).toEqual([{ column: 'due', direction: 'asc' }])
  })

  it('puts another column first and lets the order before it follow, however many there are', () => {
    const byDue = pressHeading([], 'due')
    const byState = pressHeading(byDue, 'state')
    expect(byState).toEqual([{ column: 'state', direction: 'asc' }, { column: 'due', direction: 'asc' }])
    expect(pressHeading(byState, 'name').map((part) => part.column)).toEqual(['name', 'state', 'due'])
    expect(pressHeading(byState, 'due').map((part) => part.column)).toEqual(['due', 'state'])
  })

  it('says the place of a column in the order, none for a column that is not in it', () => {
    const sort = pressHeading(pressHeading([], 'due'), 'state')
    expect([rankOf(sort, 'state'), rankOf(sort, 'due'), rankOf(sort, 'name')]).toEqual([1, 2, null])
  })
})

describe('the order chosen in the face', () => {
  const sort = [{ column: 'due', direction: 'asc' }, { column: 'state', direction: 'asc' }]

  it('adds a column last and rising, once, and offers only the columns that are not in the order yet', () => {
    expect(addSort(sort, 'name')).toEqual([...sort, { column: 'name', direction: 'asc' }])
    expect(addSort(sort, 'due')).toBe(sort)
    expect(sortChoices(sort)).not.toContain('due')
    expect(sortChoices(sort)).toEqual(expect.arrayContaining(['hand', 'name', 'theme', 'milestone', 'project', 'assignee']))
  })

  it('takes a place out, turns one round and moves one to another place (the others keep their order)', () => {
    expect(removeSort(sort, 0)).toEqual([{ column: 'state', direction: 'asc' }])
    expect(turnSort(sort, 1)[1]).toEqual({ column: 'state', direction: 'desc' })
    const three = addSort(sort, 'name')
    expect(moveSort(three, 2, 0).map((part) => part.column)).toEqual(['name', 'due', 'state'])
    expect(moveSort(three, 0, 2).map((part) => part.column)).toEqual(['state', 'name', 'due'])
    expect(moveSort(three, 1, 1)).toBe(three)
    expect(moveSort(three, 5, 0)).toBe(three)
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
  const all = ['theme', 'milestone', 'project', 'assignee', 'due', 'state', 'progress', 'estimate']

  it('by the day, the rows with no day last whichever way it runs', () => {
    expect(ids(sortRows(rows, [{ column: 'due', direction: 'asc' }], all, 'task'))).toEqual([4, 2, 1, 3])
    expect(ids(sortRows(rows, [{ column: 'due', direction: 'desc' }], all, 'task'))).toEqual([1, 2, 4, 3])
  })

  it('by the state first (moving, waiting, not started) and the day second', () => {
    const sort = [{ column: 'state', direction: 'asc' }, { column: 'due', direction: 'asc' }]
    expect(ids(sortRows(rows, sort, all, 'task'))).toEqual([4, 3, 2, 1])
  })

  it('leaves out a column the table does not have, and falls to the hand\'s order', () => {
    expect(ids(sortRows(rows, [{ column: 'due', direction: 'asc' }], ['state'], 'task'))).toEqual([1, 2, 3, 4])
  })

  it('by the hand\'s order, which is the places of the rows above first, and by the title, whatever columns the table has', () => {
    const placed = [line(1, { handKey: '0000000002/0000000001' }), line(2, { handKey: '0000000001/0000000002' }), line(3, { handKey: '0000000001/0000000001' })]
    expect(ids(sortRows(placed, [{ column: 'hand', direction: 'asc' }], [], 'task'))).toEqual([3, 2, 1])
    expect(ids(sortRows(placed, [{ column: 'hand', direction: 'desc' }], [], 'task'))).toEqual([1, 2, 3])
    expect(ids(sortRows(placed, [{ column: 'name', direction: 'desc' }], [], 'task'))).toEqual([3, 2, 1])
  })

  it('by the title of the first row a row stands in, the rows that stand in none last', () => {
    const inside = [line(1, { places: { theme: [{ title: 'B' }], milestone: [], project: [] } }), line(2), line(3, { places: { theme: [{ title: 'A' }], milestone: [], project: [] } })]
    expect(ids(sortRows(inside, [{ column: 'theme', direction: 'asc' }], all, 'task'))).toEqual([3, 1, 2])
    expect(ids(sortRows(inside, [{ column: 'theme', direction: 'desc' }], all, 'task'))).toEqual([1, 3, 2])
  })
})

describe('the order that takes effect', () => {
  it('is the hand\'s order, the title, the facts and the kinds above the rows, among the columns the table draws', () => {
    expect(sortableColumns(['milestone', 'project', 'task', 'assignee', 'due', 'marks'], 'theme')).toEqual(['hand', 'name', 'assignee', 'due'])
    expect(sortableColumns(['theme', 'milestone', 'assignee', 'estimate'], 'project')).toEqual(['hand', 'name', 'theme', 'milestone', 'assignee', 'estimate'])
  })

  it('leaves out the parts of an order that stand for a column the table does not draw, a kind below its rows or the marks', () => {
    const sort = [{ column: 'project', direction: 'asc' }, { column: 'due', direction: 'desc' }, { column: 'estimate', direction: 'asc' }, { column: 'marks', direction: 'asc' }]
    expect(effectiveSort(sort, ['milestone', 'project', 'due'], 'theme')).toEqual([{ column: 'due', direction: 'desc' }])
  })
})
