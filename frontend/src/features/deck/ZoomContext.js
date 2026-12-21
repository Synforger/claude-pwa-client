// What a screen's frame (`ZoomPane.jsx`) tells what stands in it: the screen's name and its zoom, so that the zoomed part (`ZoomBody.jsx`) and the buttons (`ZoomControl.jsx`) need no props from the screen.

import { createContext, useContext } from 'react'

export const ZoomContext = createContext(null)

/** The zoom of the frame this is in: `{ screen, zoom }`, where `zoom` is what `useZoom` gives. */
export function useZoomPane() {
  const value = useContext(ZoomContext)
  if (!value) throw new Error('ZoomBody and ZoomControl stand inside a ZoomPane')
  return value
}
