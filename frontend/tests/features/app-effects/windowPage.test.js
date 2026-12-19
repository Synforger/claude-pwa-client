// The Deck screen or extension a window has open over its chat: a window that is read again opens it again, a window opened
// new starts at the chat, and nothing is written to the device.
import { describe, it, expect, beforeEach, vi } from 'vitest'

const deviceStore = new Map()
globalThis.localStorage = {
  getItem: (k) => (deviceStore.has(k) ? deviceStore.get(k) : null),
  setItem: (k, v) => { deviceStore.set(k, String(v)) },
  removeItem: (k) => { deviceStore.delete(k) },
}
const windowStore = new Map()
globalThis.sessionStorage = {
  getItem: (k) => (windowStore.has(k) ? windowStore.get(k) : null),
  setItem: (k, v) => { windowStore.set(k, String(v)) },
  removeItem: (k) => { windowStore.delete(k) },
  clear: () => windowStore.clear(),
}

// A window read again: the stores load anew over the same sessionStorage, then the page is restored as AppEffects does at load.
async function readAgain() {
  vi.resetModules()
  const ui = await import('../../../src/state/ui.js')
  const page = await import('../../../src/features/app-effects/windowPage.js')
  page.restoreWindowPage()
  const overlays = () => ui.getSnapshot().overlays
  const keep = () => page.saveWindowPage({ deck: overlays().deck, extensionOpen: overlays().extensionOpen })
  return { ui, overlays, keep }
}

beforeEach(() => {
  deviceStore.clear()
  windowStore.clear()
})

describe('the page a window has open', () => {
  it('is the chat in a window that opened nothing', async () => {
    const { overlays } = await readAgain()
    expect(overlays().deck).toBe(false)
    expect(overlays().extensionOpen).toBe(null)
  })

  it('stays open when the window is read again, and a window opened new starts at the chat', async () => {
    const first = await readAgain()
    first.ui.setOverlay('deck', true)
    first.keep()

    const again = await readAgain()
    expect(again.overlays().deck).toBe(true)
    expect(again.overlays().extensionOpen).toBe(null)

    windowStore.clear()   // a window opened new
    expect((await readAgain()).overlays().deck).toBe(false)
  })

  it('brings back the extension that was open, and not the Deck screen', async () => {
    const first = await readAgain()
    first.ui.setOverlay('extensionOpen', 'tasks-board')
    first.keep()
    const again = await readAgain()
    expect(again.overlays().extensionOpen).toBe('tasks-board')
    expect(again.overlays().deck).toBe(false)
  })

  it('is the chat again once the window closed what it had open', async () => {
    const first = await readAgain()
    first.ui.setOverlay('deck', true)
    first.keep()
    first.ui.setOverlay('deck', false)
    first.keep()
    const again = await readAgain()
    expect(again.overlays().deck).toBe(false)
    expect(again.overlays().extensionOpen).toBe(null)
  })

  it('is not written to the device, so another window does not start from it', async () => {
    const first = await readAgain()
    first.ui.setOverlay('deck', true)
    first.keep()
    expect([...deviceStore.keys()].filter((key) => key.includes('page'))).toEqual([])
  })

  it('takes a value of a wrong shape as nothing open', async () => {
    windowStore.set('cpc.window.page', JSON.stringify({ deck: 'yes', extensionOpen: 5 }))
    const { overlays } = await readAgain()
    expect(overlays().deck).toBe(false)
    expect(overlays().extensionOpen).toBe(null)
  })
})
