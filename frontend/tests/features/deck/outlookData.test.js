import { describe, it, expect } from 'vitest'
import { accountCells, describeFigures, resetLabel } from '../../../src/features/deck/outlookData.js'
import { OUTLOOK_RESPONSE } from './sampleBoard.js'

describe('the cells of an account', () => {
  it('gives the time the window resets, the plan, the cost and what is left, with the % when the account has a yardstick', () => {
    expect(accountCells(OUTLOOK_RESPONSE.accounts[0])).toEqual({
      name: 'personal', reset: '12/16 18:00', planned: '0.8% ($14 · 8h)', actual: '0.3% ($4.5 · 3.5h)', remaining: '62%', over: false,
    })
  })

  it('gives only the dollars and the hours, and no remaining, when the account has no yardstick', () => {
    expect(accountCells(OUTLOOK_RESPONSE.accounts[1])).toMatchObject({ planned: '$8 · 5h', actual: '$0 · 0h', remaining: null, over: false })
  })

  it('marks an account over only when the backend says true (null says nothing)', () => {
    expect(accountCells({ ...OUTLOOK_RESPONSE.accounts[0], over: true }).over).toBe(true)
    expect(accountCells({ ...OUTLOOK_RESPONSE.accounts[0], over: null }).over).toBe(false)
  })

  it('writes figures short, whole above ten, and says nothing of a time it cannot read', () => {
    expect(describeFigures({ head_usd: 40, children_usd: 80, hours: 30, pct: 6.7 })).toBe('6.7% ($120 · 30h)')
    expect(describeFigures(undefined)).toBe('$0 · 0h')
    expect([resetLabel(null), resetLabel('not a time')]).toEqual([null, null])
  })
})
