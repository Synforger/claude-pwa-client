// Loads a part of the screen the first time a reply needs it. Used for the colouring of code (code/CodeBlock.jsx), math
// (math/MathTex.jsx) and flow charts (figure/FigureBlock.jsx), so that none of them is asked for before.

import { useEffect, useState } from 'react'

const loadedByLoader = new Map() // loader → Map(key → what it loaded)

const loadedFor = (load, key) => loadedByLoader.get(load)?.get(key)

function keep(load, key, value) {
  if (!loadedByLoader.has(load)) loadedByLoader.set(load, new Map())
  loadedByLoader.get(load).set(key, value)
}

/**
 * What `load(key)` resolves to, or null while it is not there (the caller then shows what it showed before). A null key
 * asks for nothing. What was loaded is there from the first render of every later caller. A load that fails leaves null,
 * and the next caller to mount asks again. `load` has to be the same function on every render.
 */
export function useLazyModule(key, load) {
  const [, setArrived] = useState(null)
  useEffect(() => {
    if (key == null) return undefined
    let cancelled = false
    const arrived = () => { if (!cancelled) setArrived(key) }
    if (loadedFor(load, key) !== undefined) arrived()
    else {
      load(key).then((value) => { keep(load, key, value); arrived() })
        // out of reach or replaced by a newer build: the reply stays readable as it is
        .catch((error) => console.warn('a part of the screen could not be loaded', key, error))
    }
    return () => { cancelled = true }
  }, [key, load])
  return key == null ? null : loadedFor(load, key) ?? null
}
