// The choices of how rows are shown (the kind of view, the "Display" face, the split, the order of the brothers) are kept in stores that every screen reads, so a choice made on one screen shows on the
// others. The page of a row has its own copy of them: while a page stands open it has a layer over those stores, a copy of what stood when it opened, which it reads and writes alone and which is neither kept on the
// device by the stores nor seen by the seat, so that what a page chooses does not move the task seat. What the page keeps for its group is kept by `pages/pageMemory.js`; the layer is only where the page's form stands
// while it is open, and leaving the page (or opening another) drops it. A layered store answers like the store it wraps, with `push` and `pop` for the layer. No screen, no request.

const members = new Set()

const pick = (state, keys) => Object.fromEntries(keys.map((key) => [key, state[key]]))
const omit = (state, keys) => Object.fromEntries(Object.entries(state).filter(([key]) => !keys.includes(key)))

/**
 * @template T
 * @param {{ getSnapshot: () => T, setState: (next: T | ((state: T) => T)) => void, subscribe: (listener: () => void) => () => void }} base the store whose choices a layer may stand over
 * @param {string[] | null} [keys] the choices of the store the layer holds (null: all of them); the others are written to the store itself, whatever stands over it
 * @returns the same store, as a layered store: `isLayered()` says whether a layer stands over it, `baseSnapshot()` is what the store itself holds (what is to be kept on the device)
 */
export function layered(base, keys = null) {
  const stack = []
  const listeners = new Set()
  const notify = () => { for (const listener of Array.from(listeners)) listener() }
  let merged = null
  const view = () => {
    if (stack.length === 0) return base.getSnapshot()
    const layer = stack[stack.length - 1]
    if (keys === null) return layer
    const baseState = base.getSnapshot()
    if (!merged || merged.baseState !== baseState || merged.layer !== layer) merged = { baseState, layer, state: { ...baseState, ...layer } }
    return merged.state
  }
  base.subscribe(notify)
  const store = {
    getSnapshot: view,
    baseSnapshot: () => base.getSnapshot(),
    setState(next) {
      if (stack.length === 0) {
        base.setState(next)
        return
      }
      const current = view()
      const updated = typeof next === 'function' ? next(current) : next
      if (Object.is(updated, current)) return
      if (keys === null) {
        stack[stack.length - 1] = updated
        notify()
        return
      }
      const layer = pick(updated, keys)
      if (keys.some((key) => layer[key] !== stack[stack.length - 1][key])) {
        stack[stack.length - 1] = layer
        notify()
      }
      const rest = omit(updated, keys)
      base.setState((state) => (Object.keys(rest).every((key) => Object.is(rest[key], state[key])) ? state : { ...state, ...rest }))
    },
    subscribe(listener) {
      listeners.add(listener)
      return () => listeners.delete(listener)
    },
    isLayered: () => stack.length > 0,
    push() {
      stack.push(keys === null ? view() : pick(view(), keys))
      notify()
    },
    pop() {
      stack.pop()
      notify()
    },
  }
  members.add(store)
  return store
}

/** Stand a layer over every layered store (a copy of what each holds now). */
export const pushLayers = () => members.forEach((store) => store.push())

/** Drop the layer that stands over every layered store. */
export const popLayers = () => members.forEach((store) => store.pop())
