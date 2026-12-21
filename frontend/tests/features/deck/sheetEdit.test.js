import { describe, it, expect } from 'vitest'
import { editFieldsOf, editRequest, hasEstimateBelow, typedFrom } from '../../../src/features/deck/sheetEdit.js'
import { row } from './sampleBoard.js'

const task = row(3, 'task', 2, 1, 'Task', { description: 'was', estimate_hours: 2, deadline: '2026-12-25', deadline_with: 'the customer', candidates: ['a'], state: 'doing' })
const goal = row(1, 'goal', null, 1, 'Goal')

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

  it('does not offer the health, which Deck no longer shows or has written by hand', () => {
    expect(editFieldsOf(goal).map(({ key }) => key)).not.toContain('health')
    expect(editRequest(goal, { ...typedFrom(goal), health: 'late' }).changes).toEqual({})
  })
})

describe('the estimate of a row that has an estimate below it', () => {
  const project = row(2, 'project', 1, 1, 'Project', { estimate_hours: 5 })
  const below = row(3, 'task', 2, 1, 'Below', { estimate_hours: 5 })
  const bare = row(4, 'task', 2, 2, 'Bare')
  const ESTIMATES = ['estimate_head_pct', 'estimate_children_pct', 'estimate_hours']
  const keys = (item, rows) => editFieldsOf(item, rows).map((field) => field.key)

  it('is the sum of theirs (the backend refuses a hand-written one), so the form does not offer the three estimates', () => {
    expect(hasEstimateBelow(project, [project, below, bare])).toBe(true)
    expect(keys(project, [project, below, bare]).filter((key) => ESTIMATES.includes(key))).toEqual([])
    expect(keys(project, [project, below, bare])).toContain('actual_hours')
  })

  it('is written by hand while no row below holds one, whatever else is below, and a row of another parent does not count', () => {
    expect(hasEstimateBelow(project, [project, bare])).toBe(false)
    expect(keys(project, [project, bare]).filter((key) => ESTIMATES.includes(key))).toEqual(ESTIMATES)
    expect(hasEstimateBelow(project, [project, row(9, 'task', 8, 1, 'Elsewhere', { estimate_hours: 1 })])).toBe(false)
    expect(hasEstimateBelow(project, [row(5, 'subtask', 3, 1, 'Deeper', { estimate_head_pct: 0 })])).toBe(false)
  })

  it('counts a row below with an estimate of 0 (a value) and sends no estimate of the row, even one typed', () => {
    const zero = row(6, 'task', 2, 3, 'Zero', { estimate_hours: 0 })
    expect(hasEstimateBelow(project, [project, zero])).toBe(true)
    const typed = { ...typedFrom(project), estimate_hours: '9', description: 'now' }
    expect(editRequest(project, typed, [project, below]).changes).toEqual({ description: 'now' })
    expect(editRequest(project, typed, [project, bare]).changes).toEqual({ estimate_hours: 9, description: 'now' })
  })
})

describe('the due day, how sure it is, the next day to look and the overview of a goal', () => {
  const due = row(4, 'task', 2, 2, 'Due', { due: '2026-12-20', due_kind: 'estimate' })

  it('are fields of the form, written when they differ', () => {
    expect(editFieldsOf(due).map(({ key }) => key)).toEqual(expect.arrayContaining(['due', 'due_kind', 'next_check']))
    expect(editRequest(due, { ...typedFrom(due), due_kind: 'sure', next_check: '2026-12-22' }).changes).toEqual({ due_kind: 'sure', next_check: '2026-12-22' })
    expect(editRequest(due, { ...typedFrom(due), due_kind: '' }).changes).toEqual({ due_kind: null })
  })

  it('offer the overview to a goal only', () => {
    expect(editFieldsOf(goal).map(({ key }) => key)).toContain('overview')
    expect(editFieldsOf(due).map(({ key }) => key)).not.toContain('overview')
    expect(editRequest(goal, { ...typedFrom(goal), overview: '  what it is held up for ' }).changes).toEqual({ overview: 'what it is held up for' })
  })
})
