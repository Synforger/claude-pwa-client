import { describe, it, expect, beforeEach } from 'vitest'
import { applyAnswered, applyChangesRead, applyChangesSeen, applyDeckFrame, applyNewsSeen, applyRead, getSnapshot, resetDeck } from '../../../src/features/deck/deckState.js'
import { CHANGES, QUESTION, SAMPLE_RESPONSE, answeredVersionOf } from './sampleYourTurn.js'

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

describe('what is only looked at, once seen', () => {
  it('leaves "your turn" and the count of the band as it is, since the band holds neither the news nor the changes (one press on "Seen all" goes through both)', () => {
    const line = { event_id: 9, at: '2026-12-13T09:00:00', writer_id: 'tab', item: { id: 3, book: 'personal' } }
    applyDeckFrame({ revisions: { personal: 4 }, your_turn: 2 })
    applyRead(null, { personal: 4 }, { ...SAMPLE_RESPONSE, news: [line] })
    applyChangesSeen([{ book: 'personal', eventId: 7 }])
    applyNewsSeen([{ book: 'personal', eventId: 9 }])
    expect(getSnapshot().turn.news).toEqual([])
    expect(getSnapshot().count).toBe(2)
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
    applyRead(['company'], { personal: 4, company: 3 }, { ...SAMPLE_RESPONSE, open: [], answered: [], proposals: [] })
    expect(getSnapshot().readRevisions).toEqual({ personal: 4, company: 3 })
  })
})

describe('the changes a tab wrote', () => {
  beforeEach(() => resetDeck())

  it('are the whole column when a read comes back, and a malformed picture leaves what is there', () => {
    applyChangesRead({ ok: true, changes: CHANGES })
    expect(getSnapshot().changes).toHaveLength(6)
    applyChangesRead({ ok: true })
    applyChangesRead(null)
    expect(getSnapshot().changes).toHaveLength(6)
  })

  it('leave the column at once when the operator looked at their lines', () => {
    applyChangesRead({ ok: true, changes: CHANGES })
    applyChangesSeen([{ book: 'personal', eventId: 31 }, { book: 'personal', eventId: 32 }, { book: 'personal', eventId: 20 }, { book: 'company', eventId: 33 }])
    expect(getSnapshot().changes.map((line) => line.event_id)).toEqual([35, 34, 33])
  })
})
