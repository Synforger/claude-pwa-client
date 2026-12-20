import { describe, it, expect } from 'vitest'
import { blockersOf, bookFacts, progressOf, questionsOf, totalsOf } from '../../../src/features/deck/listStats.js'
import { row } from './sampleBoard.js'

const estimate = (head, children, hours) => ({ estimate_head_pct: head, estimate_children_pct: children, estimate_hours: hours })
const actual = (head, children, hours) => ({ actual_head_pct: head, actual_children_pct: children, actual_hours: hours })

const ITEMS = [
  row(1, 'goal', null, 1, 'Goal'),
  row(2, 'project', 1, 1, 'Project'),
  // A task that has estimated subtasks counts as its subtasks, not twice.
  row(3, 'task', 2, 1, 'With subtasks', { ...estimate(9, 9, 9) }),
  row(4, 'subtask', 3, 1, 'First', { ...estimate(1, 2, 1), ...actual(0.5, 0.25, 0.5), state: 'done' }),
  row(5, 'subtask', 3, 2, 'Second', { ...estimate(2, 3, 2) }),
  row(6, 'task', 2, 2, 'Alone', { ...estimate(4, null, 1.5), ...actual(1, null, null), state: 'done' }),
  row(7, 'task', 2, 3, 'No numbers'),
  row(8, 'task', 2, 4, 'Dropped', { state: 'cancelled' }),
  row(9, 'project', 1, 2, 'Empty project'),
]
const facts = bookFacts({ items: ITEMS, links: [] })
const at = (id) => ITEMS.find((item) => item.id === id)

describe('the totals of a row', () => {
  it('adds the leaves only: the lowest rows that hold a value, a task with estimated subtasks counting as them', () => {
    expect(totalsOf(at(2), facts)).toEqual({ estimate: { pct: 12, hours: 4.5 }, actual: { pct: 1.75, hours: 0.5 } })
    expect(totalsOf(at(3), facts).estimate).toEqual({ pct: 8, hours: 3 })
  })

  it('has null where nothing is estimated or done under the row', () => {
    expect(totalsOf(at(9), facts)).toEqual({ estimate: null, actual: null })
    expect(totalsOf(at(7), facts)).toEqual({ estimate: null, actual: null })
  })
})

describe('how many rows below are done', () => {
  it('counts the rows of one level below a row, whatever stands between, and not the cancelled', () => {
    expect(progressOf(at(2), facts, 'task')).toEqual({ done: 1, total: 3 })
    expect(progressOf(at(1), facts, 'project')).toEqual({ done: 0, total: 2 })
    expect(progressOf(at(1), facts, 'task')).toEqual({ done: 1, total: 3 })
    expect(progressOf(at(9), facts, 'task')).toEqual({ done: 0, total: 0 })
  })
})

describe('what holds a task back', () => {
  const links = [
    { id: 1, kind: 'depends', item_id: 6, other_id: 3 },
    { id: 2, kind: 'depends', item_id: 6, other_id: 4 },
    { id: 3, kind: 'depends', item_id: 7, external_db: 'company' },
    { id: 4, kind: 'related', item_id: 7, other_id: 3 },
  ]
  const linked = bookFacts({ items: ITEMS, links })

  it('names the rows it depends on that are not closed, and the book it waits for', () => {
    expect(blockersOf(at(6), linked)).toEqual([{ kind: 'row', title: 'With subtasks', holder: null }])
    expect(blockersOf(at(7), linked)).toEqual([{ kind: 'book', book: 'company' }])
    expect(blockersOf(at(3), linked)).toEqual([])
  })

  it('says who holds each row it waits for: the operator, a person or the tier, none for a row nobody holds', () => {
    const held = (assignee) => bookFacts({ items: ITEMS.map((item) => (item.id === 3 ? { ...item, assignee } : item)), links })
    expect(blockersOf(at(6), held('operator'))[0].holder).toEqual({ kind: 'operator' })
    expect(blockersOf(at(6), held('Sato'))[0].holder).toEqual({ kind: 'person', name: 'Sato' })
    expect(blockersOf(at(6), held('agent_a:tiers/AP'))[0].holder).toEqual({ kind: 'tier', tier: { id: 'agent_a:tiers/AP', agent: 'agent_a', names: ['AP'] } })
  })

  it('says what a waiting task waits for, after the lines it depends on', () => {
    const waiting = { ...at(6), state: 'waiting', wait_condition: 'the review', waiting_on: 'Apple' }
    expect(blockersOf(waiting, linked)).toEqual([{ kind: 'row', title: 'With subtasks', holder: null }, { kind: 'wait', text: 'the review / Apple' }])
    expect(blockersOf({ ...at(7), state: 'waiting' }, linked)).toEqual([{ kind: 'book', book: 'company' }])
  })
})

describe('what the subtasks ask of the operator', () => {
  const node = (id, extra) => ({ item: row(id, 'subtask', 3, id, `Q${id}`, extra) })

  it('counts the open subtasks of the operator and gives the first one\'s title, not the answered, provisional or other people\'s', () => {
    const children = [
      node(1, { assignee: 'agent_a:tiers/AP' }),
      node(2, { assignee: 'operator', state: 'done' }),
      node(3, { assignee: 'operator', state: 'provisional' }),
      node(4, { assignee: 'operator' }),
      node(5, { assignee: 'operator', state: 'waiting' }),
    ]
    expect(questionsOf(children)).toEqual({ count: 2, first: 'Q4' })
    expect(questionsOf([])).toEqual({ count: 0, first: null })
  })
})
