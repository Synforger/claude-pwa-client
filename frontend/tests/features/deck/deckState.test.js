import { describe, it, expect, beforeEach } from 'vitest'
import { applyAnswered, applyDeckFrame, applyRead, getSnapshot, resetDeck } from '../../../src/features/deck/deckState.js'
import { QUESTION, SAMPLE_RESPONSE, answeredVersionOf } from './sampleYourTurn.js'

beforeEach(() => resetDeck())

describe('the deck channel', () => {
  it('keeps the count of "your turn" and the revisions of the books', () => {
    applyDeckFrame({ revisions: { personal: 4 }, your_turn: 2 })
    expect(getSnapshot().count).toBe(2)
    expect(getSnapshot().revisions).toEqual({ personal: 4 })
  })

  it('knows no count before the first picture', () => {
    expect(getSnapshot().count).toBeNull()
  })

  it('leaves what is there when a picture is malformed', () => {
    applyDeckFrame({ revisions: { personal: 4 }, your_turn: 2 })
    for (const bad of [null, 'x', {}, { revisions: { personal: 5 } }, { revisions: [], your_turn: 1 }, { revisions: { personal: 'a' }, your_turn: 1 }, { revisions: {}, your_turn: -1 }]) {
      applyDeckFrame(bad)
    }
    expect(getSnapshot().count).toBe(2)
    expect(getSnapshot().revisions).toEqual({ personal: 4 })
  })
})

describe('an answered row', () => {
  it('lowers the count of the band with it, and not below none', () => {
    applyDeckFrame({ revisions: { personal: 4 }, your_turn: 1 })
    applyRead(null, { personal: 4 }, SAMPLE_RESPONSE)
    applyAnswered(answeredVersionOf(QUESTION, 'Under the boundary'))
    expect(getSnapshot().count).toBe(0)
    applyAnswered(answeredVersionOf(QUESTION, 'Under the boundary'))
    expect(getSnapshot().count).toBe(0)
  })

  it('keeps the revisions it was read at, so only a book that changed since is read again', () => {
    applyRead(null, { personal: 4, company: 2 }, SAMPLE_RESPONSE)
    expect(getSnapshot().readRevisions).toEqual({ personal: 4, company: 2 })
    applyRead(['company'], { personal: 4, company: 3 }, { ...SAMPLE_RESPONSE, open: [], answered: [], provisional: [] })
    expect(getSnapshot().readRevisions).toEqual({ personal: 4, company: 3 })
  })
})
