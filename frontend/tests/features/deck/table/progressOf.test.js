import { describe, it, expect } from 'vitest'
import { progressOf, shownStateOf } from '../../../../src/features/deck/table/progressOf.js'
import { row } from '../sampleBoard.js'

const GIVEN = { done: 1, total: 2, doing: 1, waiting: 0, todo: 0, estimate_pct: 0.5, actual_pct: 0.1 }

describe('the progress of a PJ and a task', () => {
  const items = [
    row(1, 'goal', null, 1, 'G', { progress: GIVEN, derived_state: 'doing' }),
    row(2, 'project', 1, 1, 'P1', { progress: GIVEN }),
    row(3, 'project', 1, 2, 'P2'),
    row(5, 'task', 2, 1, 'T1'),
    row(8, 'subtask', 5, 1, 'S1', { state: 'doing' }),
    row(9, 'subtask', 5, 2, 'S2', { state: 'done' }),
    row(10, 'subtask', 5, 3, 'S3', { state: 'cancelled' }),
    row(11, 'subtask', 5, 4, 'S4', { state: 'waiting' }),
  ]
  const groups = new Map([[5, items.filter((item) => item.parent_id === 5)]])

  it('is what Deck gave a PJ, none for one that was given nothing and none for a theme (it has no progress)', () => {
    expect(progressOf(items[0], groups)).toBeNull()
    expect(progressOf(items[1], groups)).toBe(GIVEN)
    expect(progressOf(items[2], groups)).toBeNull()
  })

  it('counts the requests of a task by their state, a cancelled one out of the whole, and is none for a request', () => {
    expect(progressOf(items[3], groups)).toMatchObject({ done: 1, total: 3, doing: 1, waiting: 1, todo: 0 })
    expect(progressOf(items[4], groups)).toBeNull()
  })
})

describe('the state a PJ shows', () => {
  it('is the state Deck derived for an open PJ, and the row\'s own for any other row or one that is closed', () => {
    expect(shownStateOf(row(1, 'project', null, 1, 'P', { state: 'todo', derived_state: 'done_ready' }))).toBe('done_ready')
    expect(shownStateOf(row(1, 'project', null, 1, 'P', { state: 'cancelled', derived_state: 'todo' }))).toBe('cancelled')
    expect(shownStateOf(row(1, 'goal', null, 1, 'G', { state: 'doing' }))).toBe('doing')
    expect(shownStateOf(row(2, 'task', 1, 1, 'T', { state: 'waiting', derived_state: 'doing' }))).toBe('waiting')
  })
})
