import { describe, it, expect } from 'vitest'
import { barShare, derivedStateOf, progressOf, projectCountsOf, taskCountsOf } from '../../../../src/features/deck/pages/pageProgress.js'

const given = { done: 2, total: 5, doing: 1, waiting: 1, todo: 1, estimate_pct: 3.5, actual_pct: 0.5 }

describe('the progress of a row', () => {
  it('is what the backend gave on the row, and nothing for a row that carries none (nothing is counted on the screen)', () => {
    expect(progressOf({ progress: given })).toBe(given)
    expect(progressOf({ level: 'task' })).toBeNull()
    expect(progressOf({ progress: null })).toBeNull()
  })

  it('has the state the backend derived, and none for a row that has none', () => {
    expect(derivedStateOf({ derived_state: 'done_ready' })).toBe('done_ready')
    expect(derivedStateOf({ level: 'task' })).toBeNull()
  })
})

describe('the share of a bar', () => {
  it('is a whole number up to 100, and 0 over nothing', () => {
    expect([barShare(18, 25), barShare(30, 25), barShare(1, 0)]).toEqual([72, 100, 0])
  })
})

describe('how far a milestone has come', () => {
  it('counts the PJs tied to it that are done, a cancelled one outside', () => {
    const projects = [{ state: 'done' }, { state: 'doing' }, { state: 'cancelled' }, { state: 'todo' }]
    expect(projectCountsOf(projects)).toEqual({ done: 1, total: 3 })
    expect(projectCountsOf([])).toEqual({ done: 0, total: 0 })
  })

  it('reads the tasks as the backend counts them, and says none before it does', () => {
    expect(taskCountsOf({ progress: { done: 0, total: 1, tasks: { done: 1, total: 3 } } })).toEqual({ done: 1, total: 3 })
    expect(taskCountsOf({ progress: { done: 0, total: 1 } })).toBeNull()
    expect(taskCountsOf({ progress: { tasks: { done: 'x', total: 3 } } })).toBeNull()
    expect(taskCountsOf({})).toBeNull()
  })
})
