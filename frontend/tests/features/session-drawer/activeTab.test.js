// The tab each window has open: two windows of one device keep their own, and a value an older build left on the device
// (the id itself, not JSON) is still read.
import { describe, it, expect, beforeEach } from 'vitest'
import { loadActiveId, saveActiveId } from '../../../src/features/session-drawer/activeTab.js'
import { LS_ACTIVE_SESSION } from '../../../src/_common/constants.js'

// One localStorage for the device, and one sessionStorage per window; `inWindow` makes a window the one that reads and writes.
const deviceStore = new Map()
globalThis.localStorage = {
  getItem: (k) => (deviceStore.has(k) ? deviceStore.get(k) : null),
  setItem: (k, v) => { deviceStore.set(k, String(v)) },
  removeItem: (k) => { deviceStore.delete(k) },
}

const newWindow = () => {
  const store = new Map()
  return {
    getItem: (k) => (store.has(k) ? store.get(k) : null),
    setItem: (k, v) => { store.set(k, String(v)) },
    removeItem: (k) => { store.delete(k) },
  }
}
const inWindow = (win, run) => {
  globalThis.sessionStorage = win
  return run()
}

beforeEach(() => {
  deviceStore.clear()
})

describe('the tab a window has open', () => {
  it('goes back to the window\'s own tab when every window is read again, not to the last one written on the device', () => {
    const first = newWindow()
    const second = newWindow()
    inWindow(first, () => saveActiveId('ses_a'))
    expect(inWindow(second, loadActiveId)).toBe('ses_a')   // a new window starts from the device's last
    inWindow(second, () => saveActiveId('ses_b'))

    // a new build reads both windows again: each has the tab it had
    expect(inWindow(first, loadActiveId)).toBe('ses_a')
    expect(inWindow(second, loadActiveId)).toBe('ses_b')
    // and a window opened now starts from the one written last
    expect(inWindow(newWindow(), loadActiveId)).toBe('ses_b')
  })

  it('is none when neither the window nor the device has one', () => {
    expect(inWindow(newWindow(), loadActiveId)).toBe(null)
  })

  it('reads the id an older build left on the device as it was, and keeps it as JSON for the next window', () => {
    deviceStore.set(LS_ACTIVE_SESSION, 'ses_bare')
    expect(inWindow(newWindow(), loadActiveId)).toBe('ses_bare')
    expect(deviceStore.get(LS_ACTIVE_SESSION)).toBe(JSON.stringify('ses_bare'))
    expect(inWindow(newWindow(), loadActiveId)).toBe('ses_bare')
  })

  it('keeps its own tab when a window of the older build writes a bare id on the device afterwards', () => {
    const own = newWindow()
    inWindow(own, () => saveActiveId('ses_own'))
    deviceStore.set(LS_ACTIVE_SESSION, 'ses_old_build')
    expect(inWindow(own, loadActiveId)).toBe('ses_own')
    expect(inWindow(newWindow(), loadActiveId)).toBe('ses_old_build')
  })

  it('takes a value that is not an id as none', () => {
    deviceStore.set(LS_ACTIVE_SESSION, JSON.stringify({ id: 'ses_x' }))
    expect(inWindow(newWindow(), loadActiveId)).toBe(null)
  })
})
