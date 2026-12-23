// How the tree of Deck puts rows in order: the classes of days (past, today, coming, none), each order, the rows with no value and the order of the brothers of a tree.
import { describe, it, expect } from 'vitest'
import {
  CREATED_NEW, CREATED_OLD, DEFAULT_CHOICE, DUE, HAND, HEAVY, LIST, MOVED_NEW, MOVED_OLD, ORDERS, RANK,
  dueClass, itemRecord, siblingOrder, sortRecords, validChoice,
} from '../../../src/features/deck/sortData.js'
import { row } from './sampleBoard.js'

// A Wednesday: the week of the calendar (Monday to Sunday) ends on the 20th, and "within 3 days" ends on the 19th.
const TODAY = '2026-12-16'
const rec = (title, extra = {}) => itemRecord(row(extra.id ?? 1, 'task', null, extra.position ?? 1, title, { due: null, ...(extra.item || {}) }), extra.record || {})
const titlesOf = (records) => records.map((record) => record.ref.title)

describe('the days', () => {
  it('is past, today, coming or no day, and a row that is done or cancelled has no day to come', () => {
    expect(dueClass(rec('a', { item: { due: '2026-12-15' } }), TODAY)).toBe(0)
    expect(dueClass(rec('a', { item: { due: TODAY } }), TODAY)).toBe(1)
    expect(dueClass(rec('a', { item: { due: '2026-12-30' } }), TODAY)).toBe(2)
    expect(dueClass(rec('a'), TODAY)).toBe(3)
    expect(dueClass(rec('a', { item: { due: '2026-12-10', state: 'done' } }), TODAY)).toBe(4)
    expect(dueClass(rec('a', { item: { due: '2026-12-10', state: 'cancelled' } }), TODAY)).toBe(4)
  })

  it('puts a row with a ⚑ deadline by the day of the deadline, not by its own day', () => {
    const flagged = rec('flag', { item: { due: '2026-12-30', deadline: '2026-12-14' } })
    expect(dueClass(flagged, TODAY)).toBe(0)
    expect(dueClass(rec('flag', { item: { due: '2026-12-14', deadline: '2026-12-30' } }), TODAY)).toBe(2)
  })
})

describe('the orders', () => {
  const sorted = (records, order) => titlesOf(sortRecords(records, order, TODAY))

  it('puts the nearest day first: past, today, coming, no day, done last; the ⚑ deadline is the day of its row, and a tie falls to the order of what to do', () => {
    const records = [
      rec('done', { id: 1, item: { due: '2026-12-01', state: 'done' } }),
      rec('none', { id: 2 }),
      rec('later', { id: 3, item: { due: '2026-12-30' } }),
      rec('flag', { id: 4, item: { due: '2026-12-30', deadline: '2026-12-15' } }),
      rec('today', { id: 5, item: { due: TODAY } }),
      rec('past', { id: 6, item: { due: '2026-12-10' } }),
      rec('twin by rank', { id: 7, item: { due: TODAY, rank: 0 } }),
    ]
    expect(sorted(records, DUE)).toEqual(['past', 'flag', 'twin by rank', 'today', 'later', 'none', 'done'])
  })

  it('has what to do first by rank, a row with no place after the rest', () => {
    const records = [rec('c', { id: 1, item: { rank: null } }), rec('b', { id: 2, item: { rank: 2 } }), rec('a', { id: 3, item: { rank: 1 } })]
    expect(sorted(records, RANK)).toEqual(['a', 'b', 'c'])
  })

  it('has the hand\'s order by the places the rows have', () => {
    expect(sorted([rec('second', { id: 1, position: 2 }), rec('first', { id: 2, position: 1 })], HAND)).toEqual(['first', 'second'])
  })

  it('has the dates, newest or oldest first, with the rows that have none after the others in both directions', () => {
    const records = [
      rec('no date', { id: 1, item: { created_at: null, updated_at: null } }),
      rec('old', { id: 2, item: { created_at: '2026-01-01T00:00:00Z', updated_at: '2026-12-01T00:00:00Z' } }),
      rec('new', { id: 3, item: { created_at: '2026-06-01T00:00:00Z', updated_at: '2026-12-10T00:00:00Z' } }),
    ]
    expect(sorted(records, CREATED_NEW)).toEqual(['new', 'old', 'no date'])
    expect(sorted(records, CREATED_OLD)).toEqual(['old', 'new', 'no date'])
    expect(sorted(records, MOVED_NEW)).toEqual(['new', 'old', 'no date'])
    expect(sorted(records, MOVED_OLD)).toEqual(['old', 'new', 'no date'])
  })

  it('has the heaviest first by the estimates added together, a row with none after the rest', () => {
    const records = [
      rec('none', { id: 1 }),
      rec('light', { id: 2, item: { estimate_head_pct: 0.5 } }),
      rec('heavy', { id: 3, item: { estimate_head_pct: 1, estimate_children_pct: 2 } }),
    ]
    expect(sorted(records, HEAVY)).toEqual(['heavy', 'light', 'none'])
  })

  it('never leaves two rows in a tie open: the same order twice, whichever way they come in, gives one answer', () => {
    const two = [rec('x', { id: 1, position: 1 }), rec('y', { id: 2, position: 1 })]
    expect(sorted(two, DUE)).toEqual(sorted([...two].reverse(), DUE))
  })

  it('leaves the records it was given as they were', () => {
    const records = [rec('b', { id: 1, position: 2 }), rec('a', { id: 2, position: 1 })]
    sortRecords(records, HAND, TODAY)
    expect(titlesOf(records)).toEqual(['b', 'a'])
  })
})

describe('the brothers of a tree', () => {
  const items = [
    row(1, 'project', null, 1, 'P'),
    row(2, 'task', 1, 1, 'b by hand', { due: '2026-12-30', rank: 1 }),
    row(3, 'task', 1, 2, 'a by day', { due: '2026-12-17', rank: 2 }),
    row(4, 'project', null, 2, 'Q'),
    row(5, 'task', 4, 1, 'q first', { due: '2026-12-29' }),
    row(6, 'task', 4, 2, 'q second', { due: '2026-12-18' }),
  ]
  const placesOf = (rows) => Object.fromEntries(rows.map((item) => [item.title, item.position]))

  it('is the rows themselves for the hand\'s order', () => {
    expect(siblingOrder(items, HAND, TODAY)).toBe(items)
  })

  it('writes the places of the brothers of each parent again by the order, each family by itself, and leaves the rows it was given as they were', () => {
    const places = placesOf(siblingOrder(items, DUE, TODAY))
    expect([places['a by day'], places['b by hand'], places['q second'], places['q first']]).toEqual([0, 1, 0, 1])
    expect(items.map((item) => item.position)).toEqual([1, 1, 2, 2, 1, 2])
  })
})

describe('what the tree offers', () => {
  it('offers the orders that mean something there, and starts by what to do first', () => {
    expect(ORDERS[LIST]).toContain(HEAVY)
    expect(ORDERS[LIST]).toContain(HAND)
    expect(DEFAULT_CHOICE).toEqual({ list_tree: { order: RANK } })
  })

  it('holds a choice to what it offers: a value it does not have, or none, becomes its start', () => {
    expect(validChoice({ order: 'count' })).toEqual({ order: RANK })
    expect(validChoice(null)).toEqual({ order: RANK })
    expect(validChoice({ order: HAND, group: 'state' })).toEqual({ order: HAND })
  })
})
