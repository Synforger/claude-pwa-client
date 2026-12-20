import { afterAll, beforeAll, describe, it, expect, vi } from 'vitest'
import { brothersWithRowAt, canRevert, cardCount, cardsOf, dayOf, idsByBook, revertedEventIds, revertPlan } from '../../../src/features/deck/changesTree.js'
import { CHANGES } from './sampleYourTurn.js'

// The device is in Japan (UTC+9) whatever zone the run is in.
beforeAll(() => vi.stubEnv('TZ', 'Asia/Tokyo'))
afterAll(() => vi.unstubAllEnvs())

describe('the day of a line', () => {
  it('is the day on this device, not the first ten characters of the time: a change at 02:00 in Japan is on the day after its UTC date', () => {
    expect(dayOf('2026-12-13T17:00:00+00:00')).toBe('2026-12-14')
    expect(dayOf('2026-12-14T02:00:00+09:00')).toBe('2026-12-14')
    expect(dayOf('2026-12-13T14:59:00+00:00')).toBe('2026-12-13')
    expect(dayOf('no time')).toBe('')
    expect(dayOf(undefined)).toBe('')
  })

  it('puts the changes of one night in Japan on one card, whatever offset their times were written with', () => {
    const lines = [{ ...CHANGES[0], event_id: 61, at: '2026-12-13T17:00:00+00:00' }, { ...CHANGES[1], event_id: 62, at: '2026-12-14T03:00:00+09:00' }]
    expect(cardsOf(lines).map((card) => [card.tab, card.day, card.entries.length])).toEqual([['tab-deck', '2026-12-14', 2]])
  })
})

describe('cardsOf', () => {
  it('makes one card for each tab and day, the newest day first', () => {
    const cards = cardsOf(CHANGES)
    expect(cards.map((card) => [card.tab, card.day, card.entries.length])).toEqual([['tab-deck', '2026-12-13', 4], ['tab-other', '2026-12-12', 1]])
    expect(cardCount(CHANGES)).toBe(2)
  })

  it('puts the lines of a row in one entry, with every field it changed and the ids of the lines', () => {
    const [today] = cardsOf(CHANGES)
    const tables = today.entries.find((entry) => entry.itemId === 5)
    expect(tables.diffs).toEqual([{ field: 'title', from: 'Tables and rules', to: 'Tables' }, { field: 'done_condition', from: 'Tests pass', to: 'Tests pass and are listed' }])
    expect(tables.eventIds).toEqual([31, 32])
    expect(today.lines.map((line) => line.eventId)).toEqual([31, 32, 33, 34, 35])
  })

  it('tells a cancel with its reason, a row that was made, and a new place among the brothers', () => {
    const [today] = cardsOf(CHANGES)
    const byItem = (id) => today.entries.find((entry) => entry.itemId === id)
    expect([byItem(6).cancel, byItem(6).cancelFrom]).toEqual(['Replaced by the board', 'todo'])
    expect(byItem(40).added).toBe(true)
    expect(byItem(8).order).toEqual({ from: 2, to: 0 })
  })

  it('leaves out a line that cannot be read, so that a newer backend cannot fall the screen', () => {
    expect(cardsOf([null, { book: 'personal' }, { ...CHANGES[0], kind: 'something_new' }])).toEqual([])
    expect(cardsOf(undefined)).toEqual([])
  })
})

describe('the books of a card', () => {
  const other = { ...CHANGES[3], book: 'company', event_id: 7 }

  it('make one card for one tab and day whatever the book, as the count of the band counts them, and keep each book\'s own ids apart', () => {
    const lines = [other, ...CHANGES]
    expect(cardCount(lines)).toBe(2)
    const [today] = cardsOf(lines)
    expect(today.entries.map((entry) => `${entry.book}:${entry.itemId}`).sort()).toEqual(['company:5', 'personal:40', 'personal:5', 'personal:6', 'personal:8'])
    expect(idsByBook(today.lines)).toEqual({ company: [7], personal: [31, 32, 33, 34, 35] })
  })
})

describe('revertPlan', () => {
  const [today] = cardsOf(CHANGES)
  const byItem = (id) => today.entries.find((entry) => entry.itemId === id)

  it('puts the old value of every field back in one write, a cancel back to the state before it, a made row away, a place back', () => {
    expect(revertPlan(byItem(5))).toEqual([{ op: 'patch', changes: { title: 'Tables and rules', done_condition: 'Tests pass' } }])
    expect(revertPlan(byItem(6))).toEqual([{ op: 'state', to: 'todo' }])
    expect(revertPlan(byItem(40))).toEqual([{ op: 'cancel' }])
    expect(revertPlan(byItem(8))).toEqual([{ op: 'order', from: 2 }])
    expect(canRevert(byItem(5))).toBe(true)
  })

  it('puts a cancelled row back to todo whatever state it was cancelled from, as the table of moves allows no other move out of cancelled', () => {
    const waiting = { ...byItem(6), cancelFrom: 'waiting' }
    expect(revertPlan(waiting)).toEqual([{ op: 'state', to: 'todo' }])
  })

  it('has no way back for an entry that holds nothing to undo', () => {
    expect(canRevert({ diffs: [], cancel: null, cancelFrom: null, added: false, order: null })).toBe(false)
  })
})

describe('brothersWithRowAt', () => {
  const items = [
    { id: 1, parent_id: 2, position: 0 }, { id: 2, parent_id: 2, position: 1 }, { id: 3, parent_id: 2, position: 2 }, { id: 9, parent_id: 7, position: 0 },
  ]

  it('puts the row at the place it had among its brothers, and leaves the rows of other parents out', () => {
    expect(brothersWithRowAt(items, { id: 3, parent_id: 2 }, 0)).toEqual([3, 1, 2])
    expect(brothersWithRowAt(items, { id: 1, parent_id: 2 }, 2)).toEqual([2, 3, 1])
  })

  it('keeps the row at the end for a place past the end', () => {
    expect(brothersWithRowAt(items, { id: 1, parent_id: 2 }, 9)).toEqual([2, 3, 1])
  })
})

describe('the lines a put back settles', () => {
  it('are all the lines of a row but the ones that moved its state, which have no way back', () => {
    const lines = [
      { book: 'personal', event_id: 2, item_id: 5, at: '2026-12-13T09:12:00+09:00', writer_id: 'tab-a', kind: 'state_changed', payload: { from: 'todo', to: 'doing' }, item: { id: 5, level: 'task', title: 'T' } },
      { book: 'personal', event_id: 1, item_id: 5, at: '2026-12-13T09:10:00+09:00', writer_id: 'tab-a', kind: 'fields_changed', payload: { title: { from: 'a', to: 'T' } }, item: { id: 5, level: 'task', title: 'T' } },
    ]
    const [card] = cardsOf(lines)
    const [entry] = card.entries
    expect(entry.eventIds).toEqual([1, 2])
    expect(revertedEventIds(entry)).toEqual([1])
  })
})
