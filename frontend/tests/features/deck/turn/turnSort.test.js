// The order of the rows of "your turn" (turn/turnSort.js): each column an order is made of, a row with no value last whichever way it runs, the stack of orders, and a tie left to rank, hand's place and name.
import { describe, it, expect } from 'vitest'
import { sortTurnRows, turnSortChoices } from '../../../../src/features/deck/turn/turnSort.js'

const row = (key, extra = {}) => ({
  key, item: { title: key, rank: null, position: 0, created_at: '2026-12-10T09:00:00+09:00', updated_at: '2026-12-10T09:00:00+09:00', ...extra.item },
  places: { theme: [], milestone: [], project: [], task: [] }, state: 'todo', dueDay: null, rankKey: null, waitingSince: null, tabName: '', holder: '~', ...extra,
})
const keys = (rows) => rows.map((one) => one.key)
const asc = (column) => ({ column, direction: 'asc' })
const desc = (column) => ({ column, direction: 'desc' })

describe('one column', () => {
  it('puts the nearest day first and a row with no day last, also when the order is turned round', () => {
    const rows = [row('none'), row('far', { dueDay: '2026-12-30' }), row('near', { dueDay: '2026-12-14' })]
    expect(keys(sortTurnRows(rows, [asc('due')]))).toEqual(['near', 'far', 'none'])
    expect(keys(sortTurnRows(rows, [desc('due')]))).toEqual(['far', 'near', 'none'])
  })

  it('puts the states from the one that needs the eye first, and the rank by the list the backend keys the one order of what to do with', () => {
    const rows = [row('c', { state: 'todo', rankKey: [0, 2, 'b'] }), row('a', { state: 'waiting', rankKey: [0, 1, 10] }), row('b', { state: 'doing', rankKey: [0, 1, 9] })]
    expect(keys(sortTurnRows(rows, [asc('state')]))).toEqual(['b', 'a', 'c'])
    expect(keys(sortTurnRows(rows, [asc('rank')]))).toEqual(['b', 'a', 'c'])
    expect(keys(sortTurnRows(rows, [desc('rank')]))).toEqual(['c', 'a', 'b'])
  })

  it('orders by how long a row has waited, the title, the tab and the first place above it', () => {
    const rows = [row('b', { waitingSince: '2026-12-12', tabName: 'Zed', places: { theme: [], milestone: [], project: [{ title: 'Beta' }], task: [] } }), row('a', { waitingSince: '2026-12-01', tabName: 'Abe', places: { theme: [], milestone: [], project: [{ title: 'Alpha' }], task: [] } })]
    expect(keys(sortTurnRows(rows, [asc('waiting')]))).toEqual(['a', 'b'])
    expect(keys(sortTurnRows(rows, [asc('name')]))).toEqual(['a', 'b'])
    expect(keys(sortTurnRows(rows, [desc('tab')]))).toEqual(['b', 'a'])
    expect(keys(sortTurnRows(rows, [asc('project')]))).toEqual(['a', 'b'])
  })

  it('orders by when a row was made and when it moved last', () => {
    const rows = [row('old', { item: { created_at: '2026-12-01', updated_at: '2026-12-20' } }), row('new', { item: { created_at: '2026-12-09', updated_at: '2026-12-05' } })]
    expect(keys(sortTurnRows(rows, [desc('created')]))).toEqual(['new', 'old'])
    expect(keys(sortTurnRows(rows, [desc('moved')]))).toEqual(['old', 'new'])
  })
})

describe('a stack and a tie', () => {
  it('lets the second column part the rows the first leaves tied', () => {
    const rows = [row('x', { state: 'todo', dueDay: '2026-12-14' }), row('y', { state: 'doing', dueDay: '2026-12-14' }), row('z', { state: 'doing', dueDay: '2026-12-13' })]
    expect(keys(sortTurnRows(rows, [asc('due'), asc('state')]))).toEqual(['z', 'y', 'x'])
    expect(keys(sortTurnRows(rows, [asc('state'), desc('due')]))).toEqual(['y', 'z', 'x'])
  })

  it('leaves a tie to the rank, then the hand\'s place, then the name, so that no order leaves a tie open', () => {
    const rows = [row('c', { item: { rank: 2, position: 1 } }), row('b', { item: { rank: 1, position: 9 } }), row('a', { item: { rank: null, position: 0 } }), row('d', { item: { rank: 2, position: 0 } })]
    expect(keys(sortTurnRows(rows, []))).toEqual(['b', 'd', 'c', 'a'])
  })

  it('leaves a column it does not offer out of the order', () => {
    expect(keys(sortTurnRows([row('b'), row('a')], [asc('hand')]))).toEqual(['a', 'b'])
  })

  it('offers the columns that are not in the order yet', () => {
    expect(turnSortChoices([asc('due'), desc('rank')])).not.toContain('due')
    expect(turnSortChoices([asc('due'), desc('rank')])).not.toContain('rank')
    expect(turnSortChoices([asc('due')])).toContain('rank')
  })
})
