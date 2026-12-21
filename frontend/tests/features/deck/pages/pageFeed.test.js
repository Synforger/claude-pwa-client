import { describe, it, expect } from 'vitest'
import { groupByDay, questionsFromRows, rowsBelow, timelineFromRows } from '../../../../src/features/deck/pages/pageFeed.js'
import { row } from '../sampleBoard.js'

const goal = row(1, 'goal', null, 1, 'Goal')
const project = row(2, 'project', 1, 1, 'Project')
const other = row(3, 'project', 1, 2, 'Other project')
const rows = [
  goal, project, other,
  row(4, 'task', 2, 1, 'Early', { state: 'done', done_at: '2026-12-20T15:30:00Z', done_evidence: '\n\nWhat it made. PR #1\nsecond line' }),
  row(5, 'task', 2, 2, 'Late', { state: 'done', done_at: '2026-12-21T12:01:00+09:00', done_evidence: 'Made it' }),
  row(6, 'task', 2, 3, 'Open', { state: 'doing' }),
  row(7, 'task', 3, 1, 'In the other', { state: 'done', done_at: '2026-12-19T10:00:00+09:00', done_evidence: 'x' }),
  row(8, 'subtask', 6, 1, 'Answered', { answer: 'Yes, go', state_at: '2026-12-20T22:29:00+09:00' }),
]
const book = { name: 'personal', items: rows, links: [] }

describe('the rows below a page', () => {
  it('are all the rows under a goal or a project, and nothing outside it', () => {
    expect(rowsBelow({ kind: 'project', book: 'personal', id: 2 }, book).map((item) => item.id)).toEqual([4, 5, 6, 8])
    expect(rowsBelow({ kind: 'goal', book: 'personal', id: 1 }, book)).toHaveLength(7)
  })
})

describe('the timeline the rows give', () => {
  it('is each done row below the page, newest first, with the first line of its proof', () => {
    const entries = timelineFromRows({ kind: 'project', book: 'personal', id: 2 }, book)
    expect(entries.map((entry) => [entry.item_id, entry.kind, entry.line])).toEqual([[5, 'done', 'Made it'], [4, 'done', 'What it made. PR #1']])
  })

  it('collects a goal\'s from all its projects', () => {
    expect(timelineFromRows({ kind: 'goal', book: 'personal', id: 1 }, book).map((entry) => entry.item_id)).toEqual([5, 4, 7])
  })
})

describe('the days of a timeline', () => {
  it('are Japan\'s days, newest first, each with its entries in the order given', () => {
    const days = groupByDay(timelineFromRows({ kind: 'goal', book: 'personal', id: 1 }, book))
    expect(days.map((day) => [day.day, day.label, day.entries.map((entry) => entry.item_id)])).toEqual([['2026-12-21', '12-21', [5, 4]], ['2026-12-19', '12-19', [7]]])
  })
})

describe('the questions the rows give', () => {
  it('are the rows below the page that hold an answer', () => {
    expect(questionsFromRows({ kind: 'project', book: 'personal', id: 2 }, book).map((question) => [question.item_id, question.answer, question.answered_at])).toEqual([[8, 'Yes, go', '2026-12-20T22:29:00+09:00']])
  })
})
