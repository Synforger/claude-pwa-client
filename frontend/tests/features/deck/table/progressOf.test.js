import { describe, it, expect } from 'vitest'
import { childrenByParent } from '../../../../src/features/deck/boardData.js'
import { progressOf, shownStateOf } from '../../../../src/features/deck/table/progressOf.js'
import { row } from '../sampleBoard.js'

const groupsOf = (items) => childrenByParent(items)

describe('the progress of a goal, a project and a task', () => {
  const items = [
    row(1, 'goal', null, 1, 'G'),
    row(2, 'project', 1, 1, 'P1', { state: 'doing', estimate_head_pct: 0.2, estimate_children_pct: 0.3, actual_head_pct: 0.1 }),
    row(3, 'project', 1, 2, 'P2', { state: 'done' }),
    row(4, 'project', 1, 3, 'P3', { state: 'cancelled' }),
    row(5, 'task', 2, 1, 'T1', { state: 'done' }),
    row(6, 'task', 2, 2, 'T2', { state: 'waiting' }),
    row(7, 'task', 2, 3, 'T3', { state: 'cancelled' }),
    row(8, 'subtask', 6, 1, 'S1', { state: 'doing' }),
  ]
  const groups = groupsOf(items)

  it('counts what is under the row by its state and leaves the cancelled ones out of the whole', () => {
    expect(progressOf(items[0], groups)).toMatchObject({ done: 1, total: 2, doing: 1, waiting: 0, todo: 0 })
    expect(progressOf(items[1], groups)).toMatchObject({ done: 1, total: 2, waiting: 1, estimate_pct: 0.5, actual_pct: 0.1 })
    expect(progressOf(items[5], groups)).toMatchObject({ done: 0, total: 1, doing: 1 })
    expect(progressOf(items[7], groups)).toBeNull()
  })

  it('keeps the progress Deck gave the row', () => {
    const given = { done: 9, total: 10, doing: 0, waiting: 0, todo: 1, estimate_pct: null, actual_pct: null }
    expect(progressOf({ ...items[0], progress: given }, groups)).toBe(given)
  })
})

describe('the state a goal or a project shows', () => {
  const under = (...states) => [row(1, 'project', null, 1, 'P', { state: 'todo' }), ...states.map((state, at) => row(10 + at, 'task', 1, at + 1, `T${at}`, { state }))]
  const stateOf = (items) => shownStateOf(items[0], groupsOf(items))

  it('is not started when everything under it is, in progress when one thing moves or is done, and can be closed when everything is done', () => {
    expect(stateOf(under('todo', 'todo'))).toBe('todo')
    expect(stateOf(under('todo', 'doing'))).toBe('doing')
    expect(stateOf(under('todo', 'done'))).toBe('doing')
    expect(stateOf(under('done', 'done', 'cancelled'))).toBe('done_ready')
    expect(stateOf(under())).toBe('todo')
  })

  it('takes what Deck derived, keeps its own state when it is closed, and does not derive for a task', () => {
    const [project, ...tasks] = under('doing')
    expect(shownStateOf({ ...project, derived_state: 'done_ready' }, groupsOf([project, ...tasks]))).toBe('done_ready')
    expect(shownStateOf({ ...project, state: 'cancelled' }, groupsOf([project, ...tasks]))).toBe('cancelled')
    expect(shownStateOf(tasks[0], groupsOf([project, ...tasks]))).toBe('doing')
  })
})
