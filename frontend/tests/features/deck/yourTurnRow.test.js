import { describe, it, expect } from 'vitest'
import { counterpartOf, dueMarkOf, needsOpening, rowOf, stampText, todayText } from '../../../src/features/deck/yourTurnRow.js'
import { ANSWERED, DECISION, FORK_TALK, OPEN_TALK, PROVISIONAL, QUESTION, RECHECKING, TASK_QUESTION } from './sampleYourTurn.js'
import { WAITING, realYourTurn } from './sampleRealBoard.js'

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

  it('keeps the words a row was asked in, and none for a row that has none', () => {
    expect(rowOf({ ...QUESTION, item: { ...QUESTION.item, request_text: ' Decide the place ' } }, TODAY).requestText).toBe('Decide the place')
    expect(rowOf(QUESTION, TODAY).requestText).toBe('')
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

describe('rowOf of a task that asks', () => {
  it('keeps the task\'s title and the question apart, and dates the row by the question\'s own day', () => {
    const row = rowOf(TASK_QUESTION, TODAY)
    expect(row.level).toBe('task')
    expect(row.title).toBe('Build the seat')
    expect(row.question).toBe('Which seat to buy?')
    expect(row.waiting).toBe('')
    expect(row.due).toBe('12/14')
    expect(row.needsHuman).toBe(true)
    expect(row.counterpart).toBe('tab-deck')
    expect(row.tier.names).toEqual(['AP', 'Deck'])
    expect(row.way).toEqual([{ level: 'goal', title: 'Ship Deck' }, { level: 'project', title: 'Deck core' }])
  })

  it('falls back to the task\'s own day once no question is asked, and a request made for the operator has no question apart', () => {
    expect(rowOf({ ...TASK_QUESTION, item: { ...TASK_QUESTION.item, question_due: null } }, TODAY).due).toBe('12/20')
    expect(rowOf(QUESTION, TODAY).question).toBe('')
  })
})

describe('rowOf, the maker checking', () => {
  it('says the maker is checking for a request the backend marked, and not for any other row', () => {
    expect(rowOf(RECHECKING, TODAY).recheck).toBe(true)
    expect(rowOf(QUESTION, TODAY).recheck).toBe(false)
    expect(rowOf({ ...RECHECKING, recheck: false }, TODAY).recheck).toBe(false)
    expect(rowOf({ ...RECHECKING, recheck: undefined }, TODAY).recheck).toBe(false)
  })
})

describe('counterpartOf', () => {
  it('is none for a row with no counterpart tab', () => {
    expect(counterpartOf(null, null)).toBeNull()
  })

  it('is gone, with no name (a tab\'s id is not for the operator\'s eyes), when the tab is not in the list', () => {
    expect(counterpartOf('tab-x', null)).toEqual({ id: 'tab-x', name: '', kind: 'gone', asleep: false })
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

describe('needsOpening', () => {
  it('is true for a tab that is gone from the list or sleeps, and false for one that is open and awake', () => {
    expect(needsOpening(counterpartOf('x', null))).toBe(true)
    expect(needsOpening(counterpartOf('x', { id: 'x', title: 't', asleep: true }))).toBe(true)
    expect(needsOpening(counterpartOf('x', { id: 'x', title: 't' }))).toBe(false)
    expect(needsOpening(counterpartOf('f', { id: 'f', title: 'fork', parent_id: 'p' }))).toBe(false)
  })
})

describe('what the drawer shows', () => {
  it('holds the candidates, the recommendation, who the deadline is with, why the row was asked and the proof of the operator\'s words', () => {
    const row = rowOf(QUESTION, TODAY)
    expect(row.candidates).toEqual(['Under the boundary', 'In the state folder'])
    expect(row.recommendation).toBe('Under the boundary')
    expect(row.deadlineWith).toBe('the operator')
    expect(row.why).toBe('The books must live where the guard can read them')
    expect(row.needsHuman).toBe(true)
    const said = { ...ANSWERED, item: { ...ANSWERED.item, done_evidence: 'operator said: rows' } }
    expect(rowOf(said, TODAY).evidence).toBe('operator said: rows')
  })

  it('takes the purpose when the row has no description, and nothing otherwise', () => {
    expect(rowOf({ ...QUESTION, item: { ...QUESTION.item, description: null, purpose: 'to ship' } }, TODAY).why).toBe('to ship')
    expect(rowOf(OPEN_TALK, TODAY).why).toBe('')
  })

  it('talks to the tab of the row, and to none when the row has none', () => {
    expect(rowOf(PROVISIONAL, TODAY).counterpart).toBeNull()
    expect(rowOf({ ...PROVISIONAL, item: { ...PROVISIONAL.item, counterpart_tab: 'tab-own' } }, TODAY).counterpart).toBe('tab-own')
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

describe('the way of a question under the standing rows', () => {
  const { open } = realYourTurn()

  it('shows the goal and the project above a question even when they are standing rows', () => {
    expect(open[0].path.map((step) => step.permanent_key)).toEqual(['goal:daily', expect.stringContaining('project:daily:'), expect.stringContaining('task:waiting:')])
    expect(rowOf(open[0], TODAY).way.map((step) => step.level)).toEqual(['goal', 'project', 'task'])
    expect(rowOf(open[0], TODAY).way.at(-1)).toEqual({ level: 'task', title: WAITING })
  })

  it('keeps every row of a way', () => {
    const entry = { ...QUESTION, path: [{ id: 20, level: 'goal', title: 'Standing', permanent_key: 'goal:daily' }, { id: 5, level: 'project', title: 'Real project' }, { id: 6, level: 'task', title: 'Real task' }] }
    expect(rowOf(entry, TODAY).way.map((step) => step.title)).toEqual(['Standing', 'Real project', 'Real task'])
    expect(rowOf(QUESTION, TODAY).way).toHaveLength(3)
  })
})
