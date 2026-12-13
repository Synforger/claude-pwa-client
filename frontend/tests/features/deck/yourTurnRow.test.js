import { describe, it, expect } from 'vitest'
import { answerBodyOf, answerDraftOf, counterpartOf, dueMarkOf, rowOf, stampText, todayText } from '../../../src/features/deck/yourTurnRow.js'
import { ANSWERED, DECISION, FORK_TALK, OPEN_TALK, PROVISIONAL, QUESTION } from './sampleYourTurn.js'

const TODAY = '2026-12-13'

describe('rowOf', () => {
  it('puts the way from the goal as steps with their levels, above the subtask, with the conclusion and the due day', () => {
    const row = rowOf(QUESTION, TODAY)
    expect(row.way).toEqual([
      { level: 'goal', title: 'Ship Deck' }, { level: 'project', title: 'Deck core' }, { level: 'task', title: 'Tables and rules' },
    ])
    expect(row.title).toBe('Where do the books live?')
    expect(row.conclusion).toBe('One file for each boundary')
    expect(row.due).toBe('12/13')
    expect(row.state).toBe('todo')
    expect(row.counterpart).toBe('tab-deck')
    expect(row.isOperator).toBe(true)
  })

  it('writes a day of another year with its year, and the deadline apart from the due day', () => {
    expect(rowOf(FORK_TALK, TODAY).deadline).toBe('12/15')
    expect(rowOf(FORK_TALK, '2027-01-02').due).toBe('2026/12/13')
  })

  it('has no conclusion, no deadline and no answer for a row that has none', () => {
    const row = rowOf(OPEN_TALK, TODAY)
    expect(row.conclusion).toBe('')
    expect(row.deadline).toBe('')
    expect(row.answer).toBe('')
  })

  it('reads the time an answered row was written, and its answer', () => {
    const row = rowOf(ANSWERED, TODAY)
    expect(row.answeredAt).toBe('12/11 10:00')
    expect(row.answer).toBe('items')
  })

  it('has the tier of a provisional row that holds one, and none for a row that holds none', () => {
    const owned = { ...PROVISIONAL, item: { ...PROVISIONAL.item, owner: 'agent_a:tiers/AP/tiers/Deck' } }
    expect(rowOf(owned, TODAY).tier.names).toEqual(['AP', 'Deck'])
    expect(rowOf(PROVISIONAL, TODAY).tier).toBeNull()
    expect(rowOf(PROVISIONAL, TODAY).isOperator).toBe(false)
  })
})

describe('counterpartOf', () => {
  it('is none for a row with no counterpart tab', () => {
    expect(counterpartOf(null, null)).toBeNull()
  })

  it('is gone, with the id for a name, when the tab is not in the list', () => {
    expect(counterpartOf('tab-x', null)).toEqual({ id: 'tab-x', name: 'tab-x', kind: 'gone', asleep: false })
  })

  it('is a fork when the tab was made from another tab and is no child tab, else a plain tab', () => {
    expect(counterpartOf('f', { id: 'f', title: 'fork', parent_id: 'p' }).kind).toBe('fork')
    expect(counterpartOf('c', { id: 'c', title: 'child', parent_id: 'p', child: true }).kind).toBe('tab')
    expect(counterpartOf('t', { id: 't', title: 'tab' }).kind).toBe('tab')
  })

  it('carries whether the tab sleeps', () => {
    expect(counterpartOf('t', { id: 't', title: 'tab', asleep: true }).asleep).toBe(true)
    expect(counterpartOf('t', { id: 't', title: 'tab' }).asleep).toBe(false)
  })
})

describe('the answer field of a human-only row', () => {
  it('opens with the recommendation of the row, and empty when the row has none', () => {
    expect(answerDraftOf(DECISION.item)).toBe('Yes')
    expect(answerDraftOf({ recommendation: '  ' })).toBe('')
    expect(answerDraftOf({ recommendation: null })).toBe('')
  })

  it('sends the recommendation as the recommendation while the words are still it, and the words once they differ', () => {
    expect(answerBodyOf('Yes', 'Yes')).toEqual({ recommend: true })
    expect(answerBodyOf('Yes', ' Yes ')).toEqual({ recommend: true })
    expect(answerBodyOf('Yes', 'Yes, once')).toEqual({ text: 'Yes, once' })
    expect(answerBodyOf('', 'No')).toEqual({ text: 'No' })
  })

  it('has nothing to send for an empty field', () => {
    expect(answerBodyOf('Yes', '')).toBeNull()
    expect(answerBodyOf('Yes', '   ')).toBeNull()
    expect(answerBodyOf('', '')).toBeNull()
  })
})

describe('the days', () => {
  it('writes the month, the day and the clock time of a stamp, and nothing for a text that is none', () => {
    expect(stampText('2026-12-02T08:05:00+09:00')).toBe('12/2 08:05')
    expect(stampText('yesterday')).toBe('')
    expect(stampText(null)).toBe('')
  })

  it('writes the day of a machine as YYYY-MM-DD', () => {
    expect(todayText(new Date(2026, 0, 5))).toBe('2026-01-05')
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
