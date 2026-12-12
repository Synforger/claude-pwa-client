import { describe, it, expect } from 'vitest'
import { answerChoicesOf, dueMarkOf, rowOf } from '../../../src/features/deck/yourTurnRow.js'
import { DECISION, OPEN_TALK, QUESTION } from './sampleYourTurn.js'

describe('rowOf', () => {
  it('puts the way from the goal above the subtask, with the conclusion, the recommendation and the due day', () => {
    const row = rowOf(QUESTION)
    expect(row.way).toEqual(['Ship Deck', 'Deck core', 'Tables and rules'])
    expect(row.title).toBe('Where do the books live?')
    expect(row.conclusion).toBe('One file for each boundary')
    expect(row.recommendation).toBe('Under the boundary')
    expect(row.due).toBe('2026-12-13')
    expect(row.state).toBe('todo')
    expect(row.counterpart).toBe('tab-deck')
  })

  it('has no choice for a row with no candidate, which is answered in the conversation', () => {
    const row = rowOf(OPEN_TALK)
    expect(row.choices).toEqual([])
    expect(row.conclusion).toBe('')
  })
})

describe('answerChoicesOf', () => {
  it('has one button for each candidate, in order, and marks the one that is the recommendation', () => {
    expect(answerChoicesOf(QUESTION.item)).toEqual([
      { label: 'Under the boundary', recommended: true, recommend: false },
      { label: 'In the state folder', recommended: false, recommend: false },
    ])
  })

  it('puts a recommendation that is no candidate first, answered as the recommendation of the row', () => {
    const choices = answerChoicesOf({ ...DECISION.item, recommendation: 'Ask later', candidates: ['Yes', 'No'] })
    expect(choices[0]).toEqual({ label: 'Ask later', recommended: true, recommend: true })
    expect(choices.slice(1).map((choice) => choice.label)).toEqual(['Yes', 'No'])
  })

  it('leaves out an empty candidate', () => {
    expect(answerChoicesOf({ candidates: ['A', ' ', ''], recommendation: null }).map((choice) => choice.label)).toEqual(['A'])
  })
})

describe('dueMarkOf', () => {
  it('reads the marks of the backend: a day past is late, a day close is soon, anything else is none', () => {
    expect(dueMarkOf(['overdue'])).toBe('late')
    expect(dueMarkOf(['due_passed'])).toBe('late')
    expect(dueMarkOf(['date_soon'])).toBe('soon')
    expect(dueMarkOf(['deadline_soon'])).toBe('soon')
    expect(dueMarkOf(['deadline_soon', 'date_soon'])).toBe('soon')
    expect(dueMarkOf(['date_soon', 'overdue'])).toBe('late')
    expect(dueMarkOf(['deadline_soon', 'due_passed'])).toBe('late')
    expect(dueMarkOf(['due_after_parent_due', 'too_many_goals'])).toBeNull()
    expect(dueMarkOf([])).toBeNull()
    expect(dueMarkOf(undefined)).toBeNull()
  })
})
