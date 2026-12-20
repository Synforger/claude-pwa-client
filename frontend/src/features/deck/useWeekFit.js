// The "fit" button of the week and the day. The room down the hours of a grid is what stands in its frame less what stands over the hours (the toolbar, the heads of the days and the all-day
// row), which is known only once the grid is drawn at a zoom (the words of the all-day row are as large as the zoom says, and wrap in narrow days). So the button measures again each
// time the grid has settled at the zoom it set, a few times, until the zoom stops moving.

import { useCallback, useRef } from 'react'
import { weekFitRatios } from './weekZoom.js'

// How long after the button, and how many times, a settled grid is measured again.
const REFINE_MS = 8000
const REFINE_ROUNDS_MAX = 4

/**
 * @param {{ current: HTMLElement | null }} gridRef the grid's wrapper
 * @param {(ratios: number[]) => void} fitTo `useZoom`'s `fitTo`
 * @param {{ oneDay: boolean, stacked: boolean }} shape
 * @returns {{ fit: () => void, onSettled: () => void }} `fit` is the button's; `onSettled` is told by the grid each time it has been drawn at a zoom
 */
export function useWeekFit(gridRef, fitTo, { oneDay, stacked }) {
  const refine = useRef({ until: 0, left: 0 })
  const fit = useCallback(() => {
    refine.current = { until: Date.now() + REFINE_MS, left: REFINE_ROUNDS_MAX }
    fitTo(weekFitRatios(gridRef.current, oneDay, stacked))
  }, [gridRef, fitTo, oneDay, stacked])
  const onSettled = useCallback(() => {
    if (Date.now() > refine.current.until || refine.current.left <= 0) return
    refine.current.left -= 1
    fitTo(weekFitRatios(gridRef.current, oneDay, stacked))
  }, [gridRef, fitTo, oneDay, stacked])
  return { fit, onSettled }
}
