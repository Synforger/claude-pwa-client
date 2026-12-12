// The tiers the bar of the task seat offers and what a choice lets through: a tier and the tiers above it, the agent's own folder only when
// several agents hold rows, the rows given to the operator, and the order of what to do first. No screen.
import { describe, it, expect } from 'vitest'
import { orderedBooks } from '../../../src/features/deck/rowOrder.js'
import { keepYours, resolveScope, rowMatcher, tierChoices } from '../../../src/features/deck/rowScope.js'
import { ALL, HAND, PRIORITY, YOU } from '../../../src/features/deck/seatState.js'
import { tierResolver } from '../../../src/features/deck/tierId.js'
import { TIER_CLIENT, TIER_DECK, row } from './sampleBoard.js'

const book = (...items) => ({ name: 'personal', items, links: [], health_advice: {} })
const ids = (books) => tierChoices(books).map((tier) => tier.id)

describe('tierChoices', () => {
  it('lists every tier that holds a row and every tier above one, in the tree\'s order', () => {
    const books = [book(row(1, 'task', null, 1, 'a', { assignee: TIER_DECK }), row(2, 'task', null, 2, 'b', { assignee: TIER_CLIENT }))]
    expect(ids(books)).toEqual(['agent_a:tiers/AP', 'agent_a:tiers/AP/tiers/Client', 'agent_a:tiers/AP/tiers/Deck'])
  })

  it('has no choice for a book with no row that stands in a tier', () => {
    expect(tierChoices([book(row(1, 'task', null, 1, 'a', { assignee: 'operator' }))])).toEqual([])
  })

  it('names the agent\'s own folder only when several agents hold rows', () => {
    const one = [book(row(1, 'task', null, 1, 'a', { assignee: TIER_DECK }))]
    expect(ids(one)).not.toContain('agent_a:normal')
    const two = [book(row(1, 'task', null, 1, 'a', { assignee: TIER_DECK }), row(2, 'task', null, 2, 'b', { assignee: 'agent_b:tiers/Home' }))]
    expect(ids(two)).toEqual(['agent_a:normal', 'agent_a:tiers/AP', 'agent_a:tiers/AP/tiers/Deck', 'agent_b:normal', 'agent_b:tiers/Home'])
  })
})

describe('resolveScope', () => {
  const books = [book(row(1, 'task', null, 1, 'a', { assignee: TIER_DECK }))]

  it('lets every row through for "all" and for a tier no row stands in, and only the operator\'s rows for "you"', () => {
    expect(resolveScope(ALL, books)).toEqual({ tier: null, onlyYou: false })
    expect(resolveScope('agent_a:tiers/Home', books)).toEqual({ tier: null, onlyYou: false })
    expect(resolveScope(YOU, books)).toEqual({ tier: null, onlyYou: true })
  })

  it('cuts to a tier that holds a row or stands above one', () => {
    expect(resolveScope('agent_a:tiers/AP', books).tier.names).toEqual(['AP'])
    expect(resolveScope(TIER_DECK, books).tier.names).toEqual(['AP', 'Deck'])
  })
})

describe('rowMatcher and keepYours', () => {
  const items = [row(1, 'task', null, 1, 'a', { assignee: TIER_DECK }), row(2, 'subtask', 1, 1, 'q', { assignee: 'operator' })]

  it('is null when nothing is cut, and tests the tier and the operator together', () => {
    const tierOf = tierResolver(items)
    expect(rowMatcher({ tier: null, onlyYou: false }, tierOf)).toBeNull()
    const yours = rowMatcher({ tier: null, onlyYou: true }, tierOf)
    expect([yours(items[0]), yours(items[1])]).toEqual([false, true])
    const both = rowMatcher({ tier: resolveScope('agent_a:tiers/AP', [book(...items)]).tier, onlyYou: true }, tierOf)
    expect([both(items[0]), both(items[1])]).toEqual([false, true])
  })

  it('keeps the tasks of the kanban and the gantt that are the operator\'s or hold a subtask that is', () => {
    const entries = [
      { item: items[0], subtasks: [items[1]] },
      { item: row(3, 'task', null, 2, 'b', { assignee: TIER_DECK }), subtasks: [] },
      { item: row(4, 'task', null, 3, 'c', { assignee: 'operator' }), subtasks: [] },
    ]
    expect(keepYours(entries, true).map(({ item }) => item.id)).toEqual([1, 4])
    expect(keepYours(entries, false)).toBe(entries)
  })
})

describe('orderedBooks', () => {
  const books = [book(
    row(1, 'project', null, 1, 'P'),
    row(2, 'task', 1, 1, 'late', { rank: 2 }),
    row(3, 'task', 1, 2, 'no place'),
    row(4, 'task', 1, 3, 'early', { rank: 0 }),
    row(5, 'task', 1, 4, 'also no place'),
  )]
  const byPosition = (result) => [...result[0].items].filter((item) => item.parent_id === 1).sort((a, b) => a.position - b.position).map((item) => item.title)

  it('is the books themselves for the hand\'s order', () => {
    expect(orderedBooks(books, HAND)).toBe(books)
  })

  it('puts the rows with a place in the one order first, in that order, and the rest after them in the hand\'s order', () => {
    expect(byPosition(orderedBooks(books, PRIORITY))).toEqual(['early', 'late', 'no place', 'also no place'])
  })

  it('leaves the books it was given as they were', () => {
    orderedBooks(books, PRIORITY)
    expect(books[0].items.map((item) => item.position)).toEqual([1, 1, 2, 3, 4])
  })
})
