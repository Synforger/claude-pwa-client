// How the screens of Deck put rows in order and under headings: the classes of days (past, today, coming, none), the bands, each order, the rows with no value, the headings and the order of the brothers of a tree.
import { describe, it, expect } from 'vitest'
import {
  BAND, COUNT, CREATED_NEW, CREATED_OLD, DEFAULT_CHOICE, DUE, GROUPS, HAND, HEAVY, LIST, MILESTONE, MOVED_NEW, MOVED_OLD, NONE, ORDERS, PROPOSALS, RANK, STATE, TIER, TURN, WAITING,
  bandOf, bundleRecord, dueClass, groupRecords, itemRecord, siblingOrder, sortRecords, turnRecord, validChoice,
} from '../../../src/features/deck/sortData.js'
import { parseTierId } from '../../../src/features/deck/tierId.js'
import { TIER_CLIENT, TIER_DECK, row } from './sampleBoard.js'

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
    expect(bandOf(flagged, TODAY)).toBe('overdue')
    expect(bandOf(rec('flag', { item: { due: '2026-12-14', deadline: '2026-12-30' } }), TODAY)).toBe('later')
  })

  it('has the bands past, today, within 3 days, the rest of this week (Monday to Sunday), later and none, with the edges where they are', () => {
    const band = (due) => bandOf(rec('a', { item: { due } }), TODAY)
    expect([band('2026-12-15'), band('2026-12-16'), band('2026-12-17'), band('2026-12-19'), band('2026-12-20'), band('2026-12-21'), band(null)]).toEqual(['overdue', 'today', 'soon', 'soon', 'week', 'later', 'none'])
    expect(bandOf(rec('a', { item: { due: '2026-12-10', state: 'done' } }), TODAY)).toBe('none')
  })

  it('counts the week from a Sunday as ending that day, so nothing is left of it after the 3 days', () => {
    const band = (due) => bandOf(rec('a', { item: { due } }), '2026-12-20')
    expect([band('2026-12-20'), band('2026-12-21'), band('2026-12-23'), band('2026-12-24'), band('2026-12-27'), band('2026-12-28')]).toEqual(['today', 'soon', 'soon', 'later', 'later', 'later'])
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

  it('has what to do first by the key of the one order when both have it, else by rank, a row with no place after the rest', () => {
    const records = [rec('c', { id: 1, item: { rank: null } }), rec('b', { id: 2, item: { rank: 2 } }), rec('a', { id: 3, item: { rank: 1 } })]
    expect(sorted(records, RANK)).toEqual(['a', 'b', 'c'])
    const keyed = [rec('late', { id: 1, record: { orderKey: [1, 5] } }), rec('early', { id: 2, record: { orderKey: [1, 2] } }), rec('top', { id: 3, record: { orderKey: [0, 9] } })]
    expect(sorted(keyed, RANK)).toEqual(['top', 'early', 'late'])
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

  it('has who waited longest first by the time the operator was asked (a row with no such time by when it was made), a blocked bundle last', () => {
    const records = [
      rec('asked late', { id: 1, record: { waiting_since: '2026-12-15T00:00:00Z' } }),
      rec('asked early', { id: 2, record: { waiting_since: '2026-12-01T00:00:00Z' } }),
      rec('made earliest', { id: 3, item: { created_at: '2026-11-01T00:00:00Z' } }),
    ]
    expect(sorted(records, WAITING)).toEqual(['made earliest', 'asked early', 'asked late'])
    const bundles = [bundleRecord({ book: 'personal', id: 1, created_at: '2026-12-01T00:00:00Z', blocked: true, entries: [{}] }), bundleRecord({ book: 'personal', id: 2, created_at: '2026-12-10T00:00:00Z', entries: [{}] })]
    expect(sortRecords(bundles, WAITING, TODAY).map((record) => record.ref.id)).toEqual([2, 1])
  })

  it('has the most entries first for the bundles, a blocked bundle last, and the bundle\'s own day stands in the order', () => {
    const entries = (n) => Array.from({ length: n }, () => ({}))
    const bundles = [
      bundleRecord({ book: 'personal', id: 1, created_at: '2026-12-02T00:00:00Z', entries: entries(1) }),
      bundleRecord({ book: 'personal', id: 2, created_at: '2026-12-03T00:00:00Z', entries: entries(5), blocked: true }),
      bundleRecord({ book: 'personal', id: 3, created_at: '2026-12-04T00:00:00Z', entries: entries(3) }),
    ]
    expect(sortRecords(bundles, COUNT, TODAY).map((record) => record.ref.id)).toEqual([3, 1, 2])
    expect(sortRecords(bundles, CREATED_OLD, TODAY).map((record) => record.ref.id)).toEqual([1, 2, 3])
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

describe('the records of the screens', () => {
  it('reads the question of an entry as the day of the question, the time it began to wait, the milestones and the key of the one order', () => {
    const entry = { item: row(7, 'task', null, 1, 'q', { due: '2026-12-25', question_due: '2026-12-17' }), waiting_since: '2026-12-10T00:00:00Z', order_key: [1, 2], milestones: [{ id: 4, title: 'Launch', due: '2026-12-31' }, { nope: 1 }] }
    const record = turnRecord(entry)
    expect([record.due, record.waiting_since, record.orderKey, record.milestones]).toEqual(['2026-12-17', '2026-12-10T00:00:00Z', [1, 2], [{ id: 4, title: 'Launch', due: '2026-12-31' }]])
    expect(record.ref).toBe(entry)
  })

  it('reads a bundle as how many entries it holds and whether one of them is refused now', () => {
    const record = bundleRecord({ book: 'personal', id: 3, machine: 'mac2', entries: [{}, {}], blocked: true })
    expect([record.count, record.blocked, record.key]).toEqual([2, true, 'mac2:personal:3'])
  })
})

describe('the headings', () => {
  it('is one group with no heading for none', () => {
    const records = [rec('a'), rec('b', { id: 2 })]
    expect(groupRecords(records, NONE, TODAY)).toEqual([{ id: 'all', kind: NONE, value: null, records }])
  })

  it('has the bands in the order of the days, leaves out a band that holds nothing, and keeps the order the records came in inside each', () => {
    const records = [
      rec('later', { id: 1, item: { due: '2026-12-30' } }),
      rec('today b', { id: 2, item: { due: TODAY } }),
      rec('today a', { id: 3, item: { due: TODAY } }),
      rec('past', { id: 4, item: { due: '2026-12-01' } }),
      rec('none', { id: 5 }),
    ]
    const groups = groupRecords(records, BAND, TODAY)
    expect(groups.map((group) => group.id)).toEqual(['band:overdue', 'band:today', 'band:later', 'band:none'])
    expect(titlesOf(groups[1].records)).toEqual(['today b', 'today a'])
  })

  it('has the states in the order of the work (doing first, done and cancelled last)', () => {
    const records = ['done', 'todo', 'doing', 'waiting'].map((state, at) => rec(state, { id: at + 1, item: { state } }))
    expect(groupRecords(records, STATE, TODAY).map((group) => group.value)).toEqual(['doing', 'todo', 'waiting', 'done'])
  })

  it('has the tiers in the order of the tree, and the rows of no tier last', () => {
    const tiers = { client: parseTierId(TIER_CLIENT), deck: parseTierId(TIER_DECK) }
    const records = [rec('none', { id: 1 }), rec('deck', { id: 2, record: { tier: tiers.deck } }), rec('client', { id: 3, record: { tier: tiers.client } }), rec('deck 2', { id: 4, record: { tier: tiers.deck } })]
    const groups = groupRecords(records, TIER, TODAY)
    expect(groups.map((group) => group.value?.id ?? null)).toEqual([TIER_CLIENT, TIER_DECK, null])
    expect(titlesOf(groups[1].records)).toEqual(['deck', 'deck 2'])
  })

  it('has the milestones by their day, a row under the nearest of the milestones its project works toward, and the rows of none last', () => {
    const near = { id: 2, title: 'Near', due: '2026-12-20' }
    const far = { id: 1, title: 'Far', due: '2027-01-20' }
    const records = [
      rec('far', { id: 1, record: { milestones: [far] } }),
      rec('none', { id: 2 }),
      rec('near', { id: 3, record: { milestones: [near, far] } }),
    ]
    const groups = groupRecords(records, MILESTONE, TODAY)
    expect(groups.map((group) => group.value?.title ?? null)).toEqual(['Near', 'Far', null])
    expect(titlesOf(groups[0].records)).toEqual(['near'])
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

describe('what a screen offers', () => {
  it('offers each screen only the orders that mean something there', () => {
    expect(ORDERS[LIST]).toContain(HEAVY)
    expect(ORDERS[LIST]).toContain(HAND)
    expect(ORDERS[TURN]).toContain(WAITING)
    expect(ORDERS[TURN]).not.toContain(HAND)
    expect(ORDERS[TURN]).not.toContain(HEAVY)
    expect(ORDERS[PROPOSALS]).toEqual([WAITING, CREATED_NEW, CREATED_OLD, COUNT])
    expect(GROUPS[PROPOSALS]).toEqual([NONE, TIER])
  })

  it('starts each surface where the plan says: the questions by the nearest day under bands, the proposals by who waited longest, the tree by what to do first, the flat list by the nearest day under bands', () => {
    expect(DEFAULT_CHOICE.turn).toEqual({ order: DUE, group: BAND })
    expect(DEFAULT_CHOICE.proposals).toEqual({ order: WAITING, group: NONE })
    expect(DEFAULT_CHOICE.list_tree).toEqual({ order: RANK, group: NONE })
    expect(DEFAULT_CHOICE.list_flat).toEqual({ order: DUE, group: BAND })
  })

  it('holds a choice to what the screen offers: a value it does not have, or none, becomes the start of the surface', () => {
    expect(validChoice(PROPOSALS, 'proposals', { order: HEAVY, group: BAND })).toEqual({ order: WAITING, group: NONE })
    expect(validChoice(LIST, 'list_flat', null)).toEqual({ order: DUE, group: BAND })
    expect(validChoice(LIST, 'list_tree', { order: HAND, group: STATE })).toEqual({ order: HAND, group: STATE })
  })
})
