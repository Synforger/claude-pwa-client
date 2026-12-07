// 票の決め (= `decided` の `added` の件) を、 3 行と候補・経緯に分け、 戻すよう求めた件 (`overturned`) と合わせる。
import { it, expect } from 'vitest'
import { decisionsOf } from '../../../src/features/tickets/ticketDecided.js'

const added = (at, text, extra = {}) => ({ kind: 'added', at, tab: 'ses_a', tab_title: 'client work', text, ...extra })
const THREE = 'Keep the old door\nThe new one breaks the screen\nRevert PR 12'

it('splits a decision into its three lines and what follows the blank line', () => {
  const [decision] = decisionsOf([added('t1', `${THREE}\n\nCandidates: A, B.\nHow it came about.`, { decided: true })])
  expect(decision).toMatchObject({
    at: 't1', writer: 'client work', what: 'Keep the old door', why: 'The new one breaks the screen', undo: 'Revert PR 12',
    rest: 'Candidates: A, B.\nHow it came about.', overturn: null,
  })
})

it('has no rest when the three lines are all there is', () => {
  expect(decisionsOf([added('t1', THREE, { decided: true })])[0].rest).toBe('')
})

it('lists the newest decision first and leaves out lines that are not decisions', () => {
  const found = decisionsOf([
    added('t1', THREE, { decided: true }), added('t2', 'plain line'), added('t3', `${THREE}x`, { decided: true }),
    { kind: 'asked', at: 't4', text: THREE, decided: true },
  ])
  expect(found.map((decision) => decision.at)).toEqual(['t3', 't1'])
})

it.each([['two lines', 'one\ntwo'], ['four lines', 'one\ntwo\nthree\nfour'], ['nothing', ''], ['no text', undefined]])(
  'ignores a decided line whose first paragraph is not three lines (%s)', (_name, text) => {
    expect(decisionsOf([added('t1', text, { decided: true })])).toEqual([])
  })

it('attaches the line that asked for a decision to be undone, with the operator\'s word', () => {
  const [decision] = decisionsOf([
    added('t1', THREE, { decided: true }),
    { kind: 'overturned', at: 't2', decided_at: 't1', text: 'not now', tab: '' },
  ])
  expect(decision.overturn).toEqual({ at: 't2', text: 'not now' })
})

it('does not attach an overturn that names another decision', () => {
  const found = decisionsOf([added('t1', THREE, { decided: true }), { kind: 'overturned', at: 't2', decided_at: 'other', text: '' }])
  expect(found[0].overturn).toBeNull()
})

it('reads a malformed list as no decisions', () => {
  expect(decisionsOf(undefined)).toEqual([])
  expect(decisionsOf(null)).toEqual([])
})
