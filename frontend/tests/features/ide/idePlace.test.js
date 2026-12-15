// @vitest-environment jsdom
import { describe, it, expect, vi } from 'vitest'
import { useSyncExternalStore } from 'react'
import { renderHook } from '@testing-library/react'

const PLACE = { window: 'w-1', name: 'proj', file: '/home/me/proj/a.py', selection: { start: 3, end: 9 }, visible: { start: 1, end: 40 }, preview: false }

const post = (data, source) => window.dispatchEvent(new MessageEvent('message', { data, source }))

describe('the place in the editor', () => {
  it('is taken from the page that frames the screen, and from nothing else', async () => {
    // jsdom has no frame around its window, so the window is its own parent: another source is a frame inside it
    window.history.replaceState({}, '', '/?ide_window=w-1&ide_name=proj')
    const { getIdePlace, subscribeIdePlace } = await import('../../../src/features/ide/index.js')
    const told = vi.fn()
    subscribeIdePlace(told)
    const inner = document.body.appendChild(document.createElement('iframe')).contentWindow

    post({ type: 'ide-place', ...PLACE }, inner)
    post({ type: 'something-else', ...PLACE }, window.parent)
    expect(getIdePlace()).toBeNull()
    expect(told).not.toHaveBeenCalled()

    post({ type: 'ide-place', ...PLACE }, window.parent)
    expect(getIdePlace()).toEqual(PLACE)
    expect(told).toHaveBeenCalledTimes(1)
  })

  it('is no preview when the extension, an older one, says nothing of it', async () => {
    vi.resetModules()
    window.history.replaceState({}, '', '/?ide_window=w-1&ide_name=proj')
    const { getIdePlace } = await import('../../../src/features/ide/index.js')
    const { preview: _preview, ...older } = PLACE
    post({ type: 'ide-place', ...older }, window.parent)
    expect(getIdePlace().preview).toBe(false)
    post({ type: 'ide-place', ...older, preview: true }, window.parent)
    expect(getIdePlace().preview).toBe(true)
  })

  it('is there for what is drawn later, when it arrived before anything on the screen mounted', async () => {
    vi.resetModules()
    window.history.replaceState({}, '', '/?ide_window=w-1&ide_name=proj')
    const { getIdePlace, subscribeIdePlace } = await import('../../../src/features/ide/index.js')
    post({ type: 'ide-place', ...PLACE }, window.parent)
    const { result } = renderHook(() => useSyncExternalStore(subscribeIdePlace, getIdePlace))
    expect(result.current).toEqual(PLACE)
  })

  it('is not listened for on a screen outside VS Code', async () => {
    vi.resetModules()
    sessionStorage.clear()
    window.history.replaceState({}, '', '/')
    const listened = vi.spyOn(window, 'addEventListener')
    await import('../../../src/features/ide/index.js')
    expect(listened.mock.calls.filter(([type]) => type === 'message')).toEqual([])
    listened.mockRestore()
  })
})
