import { describe, it, expect } from 'vitest'
import { tierSections } from '../../../src/features/deck/listTiers.js'
import { parseTierId } from '../../../src/features/deck/tierId.js'
import { PERSONAL_ITEMS, TIER_CLIENT, TIER_DECK, row } from './sampleBoard.js'

const summary = (sections) => sections.map((section) => ({
  tier: section.tier?.id ?? null,
  ids: section.items.map((item) => item.id).sort((a, b) => a - b),
  way: [...section.wayIds].sort((a, b) => a - b),
}))

describe('the trees of the tiers of a book', () => {
  it('gives each tier the rows it is assigned and the rows above them as the way, the tiers in the tree\'s order and "no tier" last', () => {
    expect(summary(tierSections(PERSONAL_ITEMS, null))).toEqual([
      { tier: TIER_CLIENT, ids: [1, 2, 3, 6, 9, 10, 11, 15], way: [1, 2] },
      { tier: TIER_DECK, ids: [1, 2, 4, 5, 7, 8, 12, 13, 14, 16], way: [1] },
      { tier: null, ids: [19, 20, 21], way: [] },
    ])
  })

  it('puts the open tab\'s tier first', () => {
    expect(tierSections(PERSONAL_ITEMS, parseTierId(TIER_DECK)).map((section) => section.tier?.id ?? null)).toEqual([TIER_DECK, TIER_CLIENT, null])
    expect(tierSections(PERSONAL_ITEMS, parseTierId('agent_a:tiers/AP')).map((section) => section.tier?.id ?? null)).toEqual([TIER_CLIENT, TIER_DECK, null])
  })

  it('leaves a row with no tier out of "no tier" when a row of a tier is below it: it is only the way, in the trees of the tiers below it', () => {
    const sections = tierSections(PERSONAL_ITEMS, null)
    const way = sections.filter((section) => section.wayIds.has(1)).map((section) => section.tier?.id)
    expect(way).toEqual([TIER_CLIENT, TIER_DECK])
    const none = sections.find((section) => section.tier === null)
    expect(none.items.map((item) => item.id)).not.toContain(1)
  })

  it('puts a row given to the operator, or to nobody, in the tree of the tier of the row above it, as a row of its own', () => {
    const deck = tierSections(PERSONAL_ITEMS, null).find((section) => section.tier?.id === TIER_DECK)
    expect(deck.wayIds.has(13)).toBe(false)
    expect(deck.items.map((item) => item.id)).toEqual(expect.arrayContaining([7, 13]))
    const none = tierSections(PERSONAL_ITEMS, null).find((section) => section.tier === null)
    expect(none.items.map((item) => item.id)).toContain(19)
  })

  it('has no tree for a book with no row, and one tree "no tier" for a book none of whose rows has a tier', () => {
    expect(tierSections([], null)).toEqual([])
    const plain = [row(1, 'goal', null, 1, 'Alone'), row(2, 'task', 1, 1, 'Nobody', { assignee: 'operator' })]
    expect(summary(tierSections(plain, null))).toEqual([{ tier: null, ids: [1, 2], way: [] }])
  })

  it('keeps every row of the book in the trees: each is a row of one tree, or only the way', () => {
    const sections = tierSections(PERSONAL_ITEMS, null)
    const shown = new Set(sections.flatMap((section) => section.items.map((item) => item.id)))
    expect(shown).toEqual(new Set(PERSONAL_ITEMS.map((item) => item.id)))
  })
})
