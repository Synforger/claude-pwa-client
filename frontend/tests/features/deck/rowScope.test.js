// The tiers the bar of the task seat offers and what a choice lets through: a tier and the tiers above it, the agent's own folder only when
// several agents hold rows, and the order of what to do first. No screen.
import { describe, it, expect } from 'vitest'
import { orderedBooks } from '../../../src/features/deck/rowOrder.js'
import { rowMatcher, tierChoices } from '../../../src/features/deck/rowScope.js'
import { resolveTier } from '../../../src/features/deck/splitScope.js'
import { HAND, RANK } from '../../../src/features/deck/sortData.js'
import { tierResolver } from '../../../src/features/deck/tierId.js'
import { TIER_CLIENT, TIER_DECK, TODAY, row } from './sampleBoard.js'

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

describe('resolveTier', () => {
  const books = [book(row(1, 'task', null, 1, 'a', { assignee: TIER_DECK }))]

  it('lets every row through for "all" and for a tier no row stands in', () => {
    expect(resolveTier('all', books)).toBeNull()
    expect(resolveTier('below:agent_a:tiers/Home', books)).toBeNull()
    expect(resolveTier('agent_a:tiers/AP', books)).toBeNull()
  })

  it('cuts to a tier that holds a row or stands above one', () => {
    expect(resolveTier('below:agent_a:tiers/AP', books)).toMatchObject({ names: ['AP'], only: false })
    expect(resolveTier(`below:${TIER_DECK}`, books)).toMatchObject({ names: ['AP', 'Deck'], only: false })
    expect(resolveTier(`only:${TIER_DECK}`, books)).toMatchObject({ names: ['AP', 'Deck'], only: true })
  })
})

describe('rowMatcher', () => {
  const items = [row(1, 'task', null, 1, 'a', { assignee: TIER_DECK }), row(2, 'task', null, 2, 'b', { assignee: TIER_CLIENT })]

  it('is null when nothing is cut, and tests the tier and the tiers below it otherwise', () => {
    const tierOf = tierResolver(items)
    expect(rowMatcher(null, tierOf)).toBeNull()
    const inDeck = rowMatcher(resolveTier(`below:${TIER_DECK}`, [book(...items)]), tierOf)
    expect([inDeck(items[0]), inDeck(items[1])]).toEqual([true, false])
    const inAp = rowMatcher(resolveTier('below:agent_a:tiers/AP', [book(...items)]), tierOf)
    expect([inAp(items[0]), inAp(items[1])]).toEqual([true, true])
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
    expect(orderedBooks(books, HAND, TODAY)).toBe(books)
  })

  it('puts the rows with a place in the one order first, in that order, and the rest after them in the hand\'s order', () => {
    expect(byPosition(orderedBooks(books, RANK, TODAY))).toEqual(['early', 'late', 'no place', 'also no place'])
  })

  it('leaves the books it was given as they were', () => {
    orderedBooks(books, RANK, TODAY)
    expect(books[0].items.map((item) => item.position)).toEqual([1, 1, 2, 3, 4])
  })
})
