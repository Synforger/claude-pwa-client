import { describe, it, expect } from 'vitest'
import { groupByTier } from '../../../src/features/deck/todayGroups.js'
import { pickToday } from '../../../src/features/deck/todayData.js'
import { parseTierId } from '../../../src/features/deck/tierId.js'
import { ITEMS_RESPONSE, TIER_CLIENT, TIER_DECK, TODAY } from './sampleBoard.js'

const entries = pickToday(ITEMS_RESPONSE.books, TODAY)
const shape = (groups) => groups.map(({ tier, entries: rows }) => [tier?.id ?? null, rows.map((entry) => entry.item.title)])

describe('the rows to do today cut by tier', () => {
  it('makes a group for each tier in the tree\'s order and "no tier" last, each group in the order of the one list, a question to the operator in the tier of the task it was asked under', () => {
    expect(shape(groupByTier(entries, null))).toEqual([
      [TIER_CLIENT, ['Doors for the tabs']],
      [TIER_DECK, ['Tables and rules', 'Write the migration', 'Where do the books live?']],
      [null, ['Spend on the extra seat?']],
    ])
  })

  it('puts the open tab\'s tier first', () => {
    expect(shape(groupByTier(entries, parseTierId(TIER_DECK))).map(([tier]) => tier)).toEqual([TIER_DECK, TIER_CLIENT, null])
  })

  it('has no group when there is no row', () => {
    expect(groupByTier([], null)).toEqual([])
  })
})
