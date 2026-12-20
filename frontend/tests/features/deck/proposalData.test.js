import { describe, it, expect } from 'vitest'
import { bundleKey, entriesIn, proposalEntryKey, takeBundle, takeEntry } from '../../../src/features/deck/proposalData.js'
import { EMPTY_TURN, mergeRead } from '../../../src/features/deck/yourTurnData.js'
import { LOOSE, PROPOSAL, SAMPLE_RESPONSE } from './sampleYourTurn.js'

const turn = mergeRead(EMPTY_TURN, null, { ...SAMPLE_RESPONSE, proposals: [PROPOSAL, LOOSE] })

describe('the keys', () => {
  it('tell a bundle by its book and id, and an entry by its id, else by its row', () => {
    expect(bundleKey(PROPOSAL)).toBe('personal:4')
    expect(bundleKey(LOOSE)).toBe('personal:loose')
    expect(proposalEntryKey(PROPOSAL.entries[0])).toBe('entry-11')
    expect(proposalEntryKey(LOOSE.entries[0])).toBe('row-10')
  })

  it('count the entries of all the bundles', () => {
    expect(entriesIn(turn.proposals)).toBe(5)
  })
})

describe('takeBundle', () => {
  it('takes the decided bundle out and keeps the others', () => {
    expect(takeBundle(turn, 'personal:4').proposals.map(bundleKey)).toEqual(['personal:loose'])
  })

  it('leaves the picture as it is for a bundle that is not there', () => {
    expect(takeBundle(turn, 'personal:99')).toBe(turn)
  })
})

describe('takeEntry', () => {
  it('takes one entry out of its bundle and keeps the rest of it', () => {
    const left = takeEntry(turn, 'personal:4', 'entry-12').proposals.find((bundle) => bundle.id === 4)
    expect(left.entries.map((entry) => entry.id)).toEqual([11, 13, 14])
  })

  it('takes the bundle out with its last entry, and tells an entry of no proposal by its row', () => {
    expect(takeEntry(turn, 'personal:loose', 'row-10').proposals.map(bundleKey)).toEqual(['personal:4'])
  })
})
