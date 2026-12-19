import { describe, it, expect } from 'vitest'
import { accountCells, describeFigures, resetLabel } from '../../../src/features/deck/outlookData.js'
import { OUTLOOK_RESPONSE } from './sampleBoard.js'

describe('the cells of an account', () => {
  it('gives the time the window resets, the plan, the cost and what is left, each as a % of the window with its hours', () => {
    expect(accountCells(OUTLOOK_RESPONSE.accounts[0])).toEqual({
      name: 'personal', reset: '12/16 18:00', planned: '0.75% · 8h', actual: '0.25% · 3.5h', remaining: '62.00%', over: false,
    })
  })

  it('gives no remaining when the usage of the account is not known', () => {
    expect(accountCells(OUTLOOK_RESPONSE.accounts[1])).toMatchObject({ planned: '0.80% · 5h', actual: '0.00% · 0h', remaining: null, over: false })
  })

  it('marks an account over only when the backend says true (null says nothing)', () => {
    expect(accountCells({ ...OUTLOOK_RESPONSE.accounts[0], over: true }).over).toBe(true)
    expect(accountCells({ ...OUTLOOK_RESPONSE.accounts[0], over: null }).over).toBe(false)
  })

  it('writes a % with two decimals and the hours short, and says nothing of a time it cannot read', () => {
    expect(describeFigures({ head_pct: 4, children_pct: 8.5, hours: 30, pct: 12.5 })).toBe('12.50% · 30h')
    expect(describeFigures(undefined)).toBe('0.00% · 0h')
    expect([resetLabel(null), resetLabel('not a time')]).toEqual([null, null])
  })
})
