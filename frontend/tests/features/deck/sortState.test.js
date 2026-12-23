// What the operator chose for the order of the tree: kept on the device, and a value the tree does not offer starts from its own.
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

const orderOf = (sort) => sort.getSnapshot().list_tree.order

describe('the order of the tree', () => {
  it('starts by what to do first', async () => {
    expect(orderOf(await loaded())).toBe('rank')
  })

  it('is kept on the device, and a screen loaded again starts from it', async () => {
    const first = await loaded()
    first.chooseTreeOrder('moved_new')
    expect(JSON.parse(localStorage.getItem(LS_DECK_SORT))).toEqual({ list_tree: { order: 'moved_new' } })
    expect(orderOf(await loaded())).toBe('moved_new')
  })

  it('reads a value the tree does not offer as its start', async () => {
    const sort = await loaded()
    sort.chooseTreeOrder('hand')
    sort.chooseTreeOrder('count')
    expect(orderOf(sort)).toBe('rank')
  })

  it('goes back to the first choice, on the device too', async () => {
    const sort = await loaded()
    sort.chooseTreeOrder('hand')
    sort.resetSort()
    expect(orderOf(sort)).toBe('rank')
    expect(localStorage.getItem(LS_DECK_SORT)).toBeNull()
  })
})

describe('what the device holds when it is broken or older', () => {
  it('starts from the first choice when it is not a record or not json', async () => {
    localStorage.setItem(LS_DECK_SORT, '{broken')
    expect(orderOf(await loaded())).toBe('rank')
    localStorage.setItem(LS_DECK_SORT, JSON.stringify([1, 2]))
    expect(orderOf(await loaded())).toBe('rank')
  })

  it('reads the order of the tree of an older value, and nothing else of it', async () => {
    localStorage.setItem(LS_DECK_SORT, JSON.stringify({ proposals: { order: 'count', group: 'tier' }, list_tree: { order: 'hand', group: 'none' } }))
    expect((await loaded()).getSnapshot()).toEqual({ list_tree: { order: 'hand' } })
  })
})
