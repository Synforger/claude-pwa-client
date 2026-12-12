import { describe, it, expect } from 'vitest'
import { EMPTY_TURN, booksToRead, mergeRead, moveToAnswered, takeConfirmed } from '../../../src/features/deck/yourTurnData.js'
import { ANSWERED, DECISION, PROVISIONAL, QUESTION, SAMPLE_RESPONSE, answeredVersionOf } from './sampleYourTurn.js'

const inBook = (entry, book) => ({ ...entry, item: { ...entry.item, book } })

describe('mergeRead', () => {
  it('takes a read of every book as the whole picture, the open rows by due day', () => {
    const turn = mergeRead(EMPTY_TURN, null, SAMPLE_RESPONSE)
    expect(turn.open.map((entry) => entry.item.id)).toEqual([13, 19])
    expect(turn.answered.map((entry) => entry.item.id)).toEqual([14])
    expect(turn.provisional.map((entry) => entry.item.id)).toEqual([9])
  })

  it('replaces only the books that were read again, and keeps the rows of the others', () => {
    const company = inBook(DECISION, 'company')
    const first = mergeRead(EMPTY_TURN, null, { ...SAMPLE_RESPONSE, open: [QUESTION, company] })
    const second = mergeRead(first, ['company'], { ...SAMPLE_RESPONSE, open: [], answered: [], provisional: [] })
    expect(second.open.map((entry) => entry.item.book)).toEqual(['personal'])
    expect(second.answered).toHaveLength(1)
  })

  it('puts a row with no due day last, and the newest answer first', () => {
    const later = { ...ANSWERED, item: { ...ANSWERED.item, id: 30, updated_at: '2026-12-12T09:00:00+09:00' } }
    const noDue = { ...QUESTION, item: { ...QUESTION.item, id: 40, due: null } }
    const turn = mergeRead(EMPTY_TURN, null, { ...SAMPLE_RESPONSE, open: [noDue, DECISION, QUESTION], answered: [ANSWERED, later] })
    expect(turn.open.map((entry) => entry.item.id)).toEqual([13, 19, 40])
    expect(turn.answered.map((entry) => entry.item.id)).toEqual([30, 14])
  })

  it('drops an entry that has no way, so a malformed row cannot fall the screen', () => {
    const turn = mergeRead(EMPTY_TURN, null, { ...SAMPLE_RESPONSE, open: [{ item: QUESTION.item }, DECISION] })
    expect(turn.open.map((entry) => entry.item.id)).toEqual([19])
  })
})

describe('moveToAnswered', () => {
  const turn = mergeRead(EMPTY_TURN, null, SAMPLE_RESPONSE)

  it('moves the row out of the open ones to the top of the answered ones, with its way and its answer', () => {
    const moved = moveToAnswered(turn, answeredVersionOf(QUESTION, 'Under the boundary'))
    expect(moved.open.map((entry) => entry.item.id)).toEqual([19])
    expect(moved.answered.map((entry) => entry.item.id)).toEqual([13, 14])
    expect(moved.answered[0].item.answer).toBe('Under the boundary')
    expect(moved.answered[0].path).toEqual(QUESTION.path)
  })

  it('leaves the picture as it is for a row that is not open', () => {
    expect(moveToAnswered(turn, answeredVersionOf(ANSWERED, 'items'))).toBe(turn)
  })
})

describe('takeConfirmed', () => {
  it('takes the row out of the provisional ones', () => {
    const turn = mergeRead(EMPTY_TURN, null, SAMPLE_RESPONSE)
    expect(takeConfirmed(turn, { ...PROVISIONAL.item, state: 'todo' }).provisional).toEqual([])
  })
})

describe('booksToRead', () => {
  it('names the books whose number differs from the one read, and the ones not read yet', () => {
    expect(booksToRead({ personal: 3, company: 7, new: 1 }, { personal: 3, company: 6 })).toEqual(['company', 'new'])
    expect(booksToRead({ personal: 3 }, { personal: 3 })).toEqual([])
  })
})
