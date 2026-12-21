import { describe, it, expect } from 'vitest'
import { barShare, derivedStateOf, progressOf } from '../../../../src/features/deck/pages/pageProgress.js'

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
