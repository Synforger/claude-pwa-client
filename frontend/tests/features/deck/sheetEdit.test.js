import { describe, it, expect } from 'vitest'
import { editRequest, typedFrom } from '../../../src/features/deck/sheetEdit.js'
import { row } from './sampleBoard.js'

const task = row(3, 'task', 2, 1, 'Task', { description: 'was', estimate_hours: 2, deadline: '2026-12-25', deadline_with: 'the customer', candidates: ['a'], state: 'doing' })
const goal = row(1, 'goal', null, 1, 'Goal', { health: 'on_track' })

describe('what the typed form of the sheet changes', () => {
  it('changes nothing when nothing was typed', () => {
    expect(editRequest(task, typedFrom(task))).toEqual({ changes: {}, move: null, problems: [] })
  })

  it('sends only the fields that differ, a text kept to what is in it and an emptied one as none', () => {
    const typed = { ...typedFrom(task), description: '  now  ', title: 'Task', purpose: '  ', next_step: 'ship' }
    expect(editRequest(task, typed).changes).toEqual({ description: 'now', next_step: 'ship' })
    expect(editRequest(task, { ...typedFrom(task), description: '' }).changes).toEqual({ description: null })
  })

  it('reads a number and a list, and refuses a text that is not a number', () => {
    expect(editRequest(task, { ...typedFrom(task), estimate_hours: '3.5', actual_hours: '', candidates: 'a\n b \n\nc' }).changes).toEqual({ estimate_hours: 3.5, candidates: ['a', 'b', 'c'] })
    expect(editRequest(task, { ...typedFrom(task), estimate_hours: 'two' })).toMatchObject({ changes: {}, problems: ['invalid_number'] })
  })

  it('moves a deadline together with whom it was promised to, asks for the person, and takes both off together', () => {
    expect(editRequest(task, { ...typedFrom(task), deadline: '2026-12-27' }).changes).toEqual({ deadline: '2026-12-27', deadline_with: 'the customer' })
    expect(editRequest(task, { ...typedFrom(task), deadline_with: ' ' }).problems).toEqual(['deadline_with_required'])
    expect(editRequest(task, { ...typedFrom(task), deadline: '', deadline_with: '' }).changes).toEqual({ deadline: null, deadline_with: null })
  })

  it('moves the state with its reason for a cancel and its evidence for a done, and asks for the reason', () => {
    expect(editRequest(task, { ...typedFrom(task), state: 'done', evidence: ' checked ' }).move).toEqual({ to: 'done', evidence: 'checked' })
    expect(editRequest(task, { ...typedFrom(task), state: 'cancelled', reason: 'no longer' }).move).toEqual({ to: 'cancelled', reason: 'no longer' })
    expect(editRequest(task, { ...typedFrom(task), state: 'cancelled' }).problems).toEqual(['cancel_reason_required'])
  })

  it('has the health only for a goal and a project', () => {
    expect(editRequest(goal, { ...typedFrom(goal), health: 'late' }).changes).toEqual({ health: 'late' })
    expect(editRequest(task, { ...typedFrom(task), health: 'late' }).changes).toEqual({})
  })
})
