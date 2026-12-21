// The layer a page of a row keeps its view in: a copy of the stores of the view that is read and written alone, dropped when the page is left.
import { describe, it, expect } from 'vitest'
import { createStore } from '../../../src/state/_store.js'
import { layered, popLayers, pushLayers } from '../../../src/features/deck/viewLayer.js'

describe('a layered store', () => {
  it('is the store it wraps until a layer stands over it', () => {
    const base = createStore({ a: 1 }, { name: 'layer-test-plain' })
    const store = layered(base)
    store.setState({ a: 2 })
    expect(base.getSnapshot()).toEqual({ a: 2 })
    expect(store.getSnapshot()).toEqual({ a: 2 })
    expect(store.isLayered()).toBe(false)
  })

  it('reads and writes a copy while a layer stands, leaves the store alone, and shows it again as it was when the layer is dropped', () => {
    const base = createStore({ a: 1, b: 1 }, { name: 'layer-test-all' })
    const store = layered(base)
    const seen = []
    store.subscribe(() => seen.push(store.getSnapshot()))
    store.push()
    expect(store.isLayered()).toBe(true)
    expect(store.getSnapshot()).toEqual({ a: 1, b: 1 })
    store.setState((state) => ({ ...state, a: 9 }))
    expect(store.getSnapshot()).toEqual({ a: 9, b: 1 })
    expect(base.getSnapshot()).toEqual({ a: 1, b: 1 })
    store.pop()
    expect(store.getSnapshot()).toEqual({ a: 1, b: 1 })
    expect(seen.map((state) => state.a)).toEqual([1, 9, 1])
  })

  it('layers only the choices it was given, and a choice it was not given is written to the store whatever stands over it', () => {
    const base = createStore({ view: 'table', pane: 'tasks' }, { name: 'layer-test-keys' })
    const store = layered(base, ['view'])
    store.push()
    store.setState((state) => ({ ...state, view: 'gantt', pane: 'your_turn' }))
    expect(store.getSnapshot()).toEqual({ view: 'gantt', pane: 'your_turn' })
    expect(base.getSnapshot()).toEqual({ view: 'table', pane: 'your_turn' })
    expect(store.getSnapshot()).toBe(store.getSnapshot())
    expect(store.baseSnapshot()).toEqual({ view: 'table', pane: 'your_turn' })
    store.pop()
    expect(store.getSnapshot()).toEqual({ view: 'table', pane: 'your_turn' })
  })

  it('is stood over and dropped together with the other layered stores', () => {
    const one = layered(createStore(1, { name: 'layer-test-one' }))
    const two = layered(createStore({ x: 1 }, { name: 'layer-test-two' }), ['x'])
    pushLayers()
    expect([one.isLayered(), two.isLayered()]).toEqual([true, true])
    popLayers()
    expect([one.isLayered(), two.isLayered()]).toEqual([false, false])
  })
})
