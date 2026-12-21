// What a screen's zoom must do, said once for the screens that have a `ZoomPane` (your turn, its proposals, the table, the tree, the page, the sheet): the buttons draw the screen smaller at once (the CSS
// variable `--deck-zoom` on the frame), the number is kept on the device for that screen alone, and the number kept for another screen is not its own. A test file calls these in its own render.
import { afterEach, beforeEach, expect, vi } from 'vitest'
import { fireEvent, waitFor } from '@testing-library/react'
import { ZOOM_KEY } from '../../../src/features/deck/zoomState.js'

export const frameOf = (screen) => document.querySelector(`[data-zoom-screen="${screen}"]`)
const buttonsOf = (screen) => document.querySelector(`[data-testid="deck-zoom"][data-screen="${screen}"]`)
export const press = (screen, name) => fireEvent.click(buttonsOf(screen).querySelector(`[data-testid="deck-zoom-${name}"]`))
export const percentOf = (screen) => buttonsOf(screen).querySelector('[data-testid="deck-zoom-reset"]').textContent
export const zoomOf = (screen) => Number(frameOf(screen).style.getPropertyValue('--deck-zoom'))
export const kept = () => JSON.parse(localStorage.getItem(ZOOM_KEY) ?? '{}')
export const keep = (values) => localStorage.setItem(ZOOM_KEY, JSON.stringify(values))

const makeStorage = () => {
  const held = new Map()
  return { getItem: (key) => held.get(key) ?? null, setItem: (key, value) => held.set(key, String(value)), removeItem: (key) => held.delete(key) }
}

/** Called in a `describe`: each test in it has a device storage of its own, empty, so what a screen keeps is read from nothing else. */
export function useDeviceStorage() {
  beforeEach(() => { vi.stubGlobal('localStorage', makeStorage()) })
  afterEach(() => { vi.unstubAllGlobals() })
}

/** The screen starts at 100%, the "−" draws it at 80% at once, the percent says so after a moment and the device keeps it; the percent puts it back and the device forgets it. */
export async function expectButtonsZoom(screen) {
  expect(zoomOf(screen)).toBe(1)
  expect(frameOf(screen).getAttribute('data-zoom-detail')).toBe('full')
  press(screen, 'out')
  expect(zoomOf(screen)).toBe(0.8)
  await waitFor(() => expect(percentOf(screen)).toBe('80%'))
  await waitFor(() => expect(kept()[screen]).toBe(0.8))
  press(screen, 'in')
  press(screen, 'in')
  await waitFor(() => expect(percentOf(screen)).toBe('125%'))
  press(screen, 'reset')
  await waitFor(() => expect(percentOf(screen)).toBe('100%'))
  await waitFor(() => expect(kept()[screen]).toBeUndefined())
}
