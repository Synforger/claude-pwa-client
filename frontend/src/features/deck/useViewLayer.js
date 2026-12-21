// The layer a page of a row keeps its view in (viewLayer.js): stood over the stores of the view when the page opens, dropped when the page is left or another page opens (`key` changes).

import { useLayoutEffect } from 'react'
import { popLayers, pushLayers } from './viewLayer.js'

/** @param {string} key what the page is open for: a new key drops the layer and stands a new one (a copy of what the seat holds) */
export function useViewLayer(key) {
  // a layout effect, so that the layer stands before the passive effect that puts the page's default preset in it
  useLayoutEffect(() => {
    pushLayers()
    return popLayers
  }, [key])
}
