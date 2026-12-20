// What the operator chose for the order, the headings and the shape of the list, your turn and the proposals: each screen has its own choice, kept on the device, and a value the screen does not offer starts from the screen's own.
import { describe, it, expect, beforeEach, vi } from 'vitest'
import { LS_DECK_SORT } from '../../../src/_common/constants.js'

const makeStorage = () => {
  const kept = new Map()
  return { getItem: (key) => kept.get(key) ?? null, setItem: (key, value) => kept.set(key, String(value)), removeItem: (key) => kept.delete(key), clear: () => kept.clear() }
}

/** The state module read as a screen loaded again would read it, from what the device holds now. */
async function loaded() {
  vi.resetModules()
  return import('../../../src/features/deck/sortState.js')
}

beforeEach(() => vi.stubGlobal('localStorage', makeStorage()))

describe('the first choices', () => {
  it('start each screen where the plan says, the list as a tree', async () => {
    const sort = await loaded()
    expect(sort.choiceOf('list')).toEqual({ order: 'rank', group: 'none', shape: 'tree' })
    expect(sort.choiceOf('turn')).toEqual({ order: 'due', group: 'band' })
    expect(sort.choiceOf('proposals')).toEqual({ order: 'waiting', group: 'none' })
  })
})

describe('what is chosen', () => {
  it('is kept for each screen and does not reach the others', async () => {
    const sort = await loaded()
    sort.chooseSort('turn', { order: 'waiting', group: 'tier' })
    expect(sort.choiceOf('turn')).toEqual({ order: 'waiting', group: 'tier' })
    expect(sort.choiceOf('proposals')).toEqual({ order: 'waiting', group: 'none' })
    expect(sort.choiceOf('list').order).toBe('rank')
  })

  it('is kept on the device, and a screen loaded again starts from it', async () => {
    const first = await loaded()
    first.chooseSort('proposals', { order: 'count', group: 'tier' })
    first.chooseSort('list', { shape: 'flat', order: 'moved_new', group: 'state' })
    expect(JSON.parse(localStorage.getItem(LS_DECK_SORT)).proposals).toEqual({ order: 'count', group: 'tier' })
    const again = await loaded()
    expect(again.choiceOf('proposals')).toEqual({ order: 'count', group: 'tier' })
    expect(again.choiceOf('list')).toEqual({ order: 'moved_new', group: 'state', shape: 'flat' })
  })

  it('is one choice for the tree and another for the flat list: the shape that is shown picks which is read and written', async () => {
    const sort = await loaded()
    sort.chooseSort('list', { order: 'heavy' })
    sort.chooseSort('list', { shape: 'flat' })
    expect(sort.choiceOf('list')).toEqual({ order: 'due', group: 'band', shape: 'flat' })
    sort.chooseSort('list', { order: 'created_new', group: 'tier' })
    sort.chooseSort('list', { shape: 'tree' })
    expect(sort.choiceOf('list')).toEqual({ order: 'heavy', group: 'none', shape: 'tree' })
    expect(sort.getSnapshot().list_flat).toEqual({ order: 'created_new', group: 'tier' })
  })

  it('puts the order of the tree among the choices of the tree whichever shape the list shows', async () => {
    const sort = await loaded()
    sort.chooseSort('list', { shape: 'flat' })
    sort.chooseTreeOrder('hand')
    expect(sort.getSnapshot().list_tree.order).toBe('hand')
    expect(sort.choiceOf('list').order).toBe('due')
  })

  it('leaves what was as it was when the screen does not offer the value', async () => {
    const sort = await loaded()
    sort.chooseSort('proposals', { order: 'heavy', group: 'band' })
    expect(sort.choiceOf('proposals')).toEqual({ order: 'waiting', group: 'none' })
    sort.chooseSort('turn', { order: 'hand' })
    expect(sort.choiceOf('turn').order).toBe('due')
  })

  it('goes back to the first choices, on the device too', async () => {
    const sort = await loaded()
    sort.chooseSort('turn', { group: 'tier' })
    sort.resetSort()
    expect(sort.choiceOf('turn')).toEqual({ order: 'due', group: 'band' })
    expect(localStorage.getItem(LS_DECK_SORT)).toBeNull()
  })
})

describe('what the device holds when it is broken', () => {
  it('starts from the first choices when it is not a record or not json', async () => {
    localStorage.setItem(LS_DECK_SORT, '{broken')
    expect((await loaded()).choiceOf('turn')).toEqual({ order: 'due', group: 'band' })
    localStorage.setItem(LS_DECK_SORT, JSON.stringify([1, 2]))
    expect((await loaded()).choiceOf('proposals')).toEqual({ order: 'waiting', group: 'none' })
  })

  it('takes each part that has the right shape and starts the others from the first: an order of another screen or a shape that is not one is not read', async () => {
    localStorage.setItem(LS_DECK_SORT, JSON.stringify({ shape: 'round', turn: { order: 'heavy', group: 'tier' }, proposals: { order: 'count', group: 'none' }, list_flat: 'nonsense' }))
    const sort = await loaded()
    expect(sort.choiceOf('turn')).toEqual({ order: 'due', group: 'tier' })
    expect(sort.choiceOf('proposals')).toEqual({ order: 'count', group: 'none' })
    expect(sort.choiceOf('list').shape).toBe('tree')
    expect(sort.getSnapshot().list_flat).toEqual({ order: 'due', group: 'band' })
  })
})
