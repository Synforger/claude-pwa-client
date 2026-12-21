import { describe, it, expect } from 'vitest'
import { barShare, countedProgress, derivedStateOf, progressOf } from '../../../../src/features/deck/pages/pageProgress.js'
import { row } from '../sampleBoard.js'

const project = row(2, 'project', 1, 1, 'Project', { estimate_head_pct: 1, estimate_children_pct: 2.5, actual_head_pct: 0.5 })
const tasks = [
  row(3, 'task', 2, 1, 'Done', { state: 'done' }),
  row(4, 'task', 2, 2, 'Done too', { state: 'done' }),
  row(5, 'task', 2, 3, 'Doing', { state: 'doing' }),
  row(6, 'task', 2, 4, 'Waiting', { state: 'waiting' }),
  row(7, 'task', 2, 5, 'Not begun'),
  row(8, 'task', 2, 6, 'Cancelled', { state: 'cancelled' }),
  row(9, 'subtask', 5, 1, 'Under a task', { state: 'done' }),
]

describe('the progress counted from below', () => {
  it('counts the rows right below, leaves the cancelled one out of the whole, and adds the head and the children for the shares', () => {
    expect(countedProgress(project, [project, ...tasks])).toEqual({ done: 2, total: 5, doing: 1, waiting: 1, todo: 1, estimate_pct: 3.5, actual_pct: 0.5 })
  })

  it('has no share for what is not estimated', () => {
    expect(countedProgress(row(1, 'goal', null, 1, 'Goal'), [])).toMatchObject({ total: 0, estimate_pct: null, actual_pct: null })
  })

  it('reads what the backend gave when the row carries it', () => {
    const given = { done: 9, total: 9, doing: 0, waiting: 0, todo: 0, estimate_pct: 1, actual_pct: 1 }
    expect(progressOf({ ...project, progress: given }, [project, ...tasks])).toBe(given)
  })
})

describe('the state derived from below', () => {
  it('is not begun when nothing below has begun, doing when one is moving or done, and can be closed when all are done', () => {
    expect(derivedStateOf(project, [project, tasks[4]])).toBe('todo')
    expect(derivedStateOf(project, [project, ...tasks])).toBe('doing')
    expect(derivedStateOf(project, [project, tasks[0], tasks[1], tasks[5]])).toBe('done_ready')
  })

  it('is what the backend gave when the row carries it', () => {
    expect(derivedStateOf({ ...project, derived_state: 'todo' }, [project, ...tasks])).toBe('todo')
  })
})

describe('the share of a bar', () => {
  it('is a whole number up to 100, and 0 over nothing', () => {
    expect([barShare(18, 25), barShare(30, 25), barShare(1, 0)]).toEqual([72, 100, 0])
  })
})
