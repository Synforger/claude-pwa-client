import { describe, it, expect } from 'vitest'
import { amountOf, canEnter, dropOutcome, entryRequest, readRefusal } from '../../../src/features/deck/kanbanMove.js'

const card = { band: 'personal:2', column: 'todo' }

describe('where a drop lands', () => {
  it('is a move in the same band and another column, and nothing in the cell the card is in', () => {
    expect(dropOutcome(card, { band: 'personal:2', state: 'doing' })).toBe('move')
    expect(dropOutcome(card, { band: 'personal:2', state: 'todo' })).toBe('stay')
  })

  it('is a refusal on another project\'s band, whatever the column', () => {
    expect(dropOutcome(card, { band: 'personal:3', state: 'doing' })).toBe('elsewhere')
    expect(dropOutcome(card, { band: 'personal:3', state: 'todo' })).toBe('elsewhere')
  })
})

describe('what a refusal asks for', () => {
  it('sorts the codes into the estimates, the actuals, the proof, the rows it waits for and the codes with no field', () => {
    const refusal = readRefusal(['dependency_open:7', 'missing_field:estimate_head_pct', 'missing_field:estimate_hours', 'missing_field:actual_hours', 'evidence_required', 'waiting_on_left', 'missing_field:wait_condition'])
    expect(refusal).toEqual({ estimates: true, actuals: true, evidence: true, dependencies: [7], others: ['waiting_on_left', 'missing_field:wait_condition'] })
  })

  it('does not count the line that says why the actuals could not be filled in as a code of its own', () => {
    expect(readRefusal(['missing_field:actual_head_pct', 'actuals_not_filled:no_stretch']).others).toEqual([])
  })

  it('asks for nothing from a refusal of a move the table does not allow', () => {
    const refusal = readRefusal(['move_not_allowed:done>todo'])
    expect(refusal).toMatchObject({ estimates: false, actuals: false, evidence: false, others: ['move_not_allowed:done>todo'] })
  })
})

describe('the typed values', () => {
  it('are amounts of 0 or more (0 is a value) and nothing else', () => {
    expect(['0', '1.5', ' 2 '].map(amountOf)).toEqual([0, 1.5, 2])
    expect(['', 'abc', '-1', '1,5', undefined].map(amountOf)).toEqual([null, null, null, null, null])
  })

  it('make the write when every field that is asked for is typed, and none while one is empty', () => {
    const refusal = readRefusal(['missing_field:estimate_head_pct', 'missing_field:estimate_children_pct', 'missing_field:estimate_hours', 'evidence_required'])
    const typed = { estimate_head_pct: '1', estimate_children_pct: '2.5', estimate_hours: '0', done_evidence: ' PR 12 ' }
    expect(entryRequest(refusal, typed)).toEqual({ changes: { estimate_head_pct: 1, estimate_children_pct: 2.5, estimate_hours: 0 }, evidence: 'PR 12' })
    expect(entryRequest(refusal, { ...typed, estimate_hours: '' })).toBeNull()
    expect(entryRequest(refusal, { ...typed, done_evidence: '  ' })).toBeNull()
  })

  it('send no proof when none is asked for', () => {
    const refusal = readRefusal(['missing_field:actual_head_pct', 'missing_field:actual_children_pct', 'missing_field:actual_hours'])
    expect(entryRequest(refusal, { actual_head_pct: '1', actual_children_pct: '1', actual_hours: '1', done_evidence: 'x' }).evidence).toBeUndefined()
  })
})

describe('whether the typed values can meet the refusal', () => {
  const typed = { estimate_head_pct: '1', estimate_children_pct: '1', estimate_hours: '1' }

  it('is yes for the estimates typed', () => {
    expect(canEnter(readRefusal(['missing_field:estimate_head_pct', 'missing_field:estimate_children_pct', 'missing_field:estimate_hours']), typed)).toBe(true)
  })

  it('is no while a dependency is not done, whatever is typed', () => {
    expect(canEnter(readRefusal(['dependency_open:7', 'missing_field:estimate_head_pct', 'missing_field:estimate_children_pct', 'missing_field:estimate_hours']), typed)).toBe(false)
  })

  it('is no for a refusal with nothing to type, and for a code this screen has no field for', () => {
    expect(canEnter(readRefusal(['dependency_open:7']), {})).toBe(false)
    expect(canEnter(readRefusal(['waiting_on_left', 'evidence_required']), { done_evidence: 'x' })).toBe(false)
  })
})
