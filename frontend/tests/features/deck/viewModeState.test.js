import { afterEach, describe, expect, it } from 'vitest'
import { EVENTS, TASKS, getSnapshot, resetViewMode, setViewMode } from '../../../src/features/deck/viewModeState.js'

afterEach(() => resetViewMode())

describe('what each calendar seat shows', () => {
  it('opens the week on the events and the month on the days of the tasks', () => {
    expect(getSnapshot()).toEqual({ week: EVENTS, month: TASKS })
  })

  it('changes one seat and leaves the other, and goes back to the start on a reset', () => {
    setViewMode('week', TASKS)
    expect(getSnapshot()).toEqual({ week: TASKS, month: TASKS })
    setViewMode('month', EVENTS)
    expect(getSnapshot()).toEqual({ week: TASKS, month: EVENTS })
    resetViewMode()
    expect(getSnapshot()).toEqual({ week: EVENTS, month: TASKS })
  })
})
