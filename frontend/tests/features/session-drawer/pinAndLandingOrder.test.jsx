// @vitest-environment jsdom
//
// The order of the rows on the screen: by when each tab landed, the pinned tabs first with a mark at the left edge, the
// pin entries of a tab's ⋯ menu, and that the rows stay where they are while a finger is on the list or it scrolls.
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { render, cleanup, waitFor, fireEvent, act } from '@testing-library/react'

const posts = []
let pinAnswer = { pin: 0, pin_folder: '' }
let refusePin = false
vi.mock('../../../src/_common/api.js', () => ({
  apiFetch: (path, opts) => {
    if (opts?.method === 'POST' && path.endsWith('/pin')) {
      posts.push([path, JSON.parse(opts.body)])
      return Promise.resolve({ ok: !refusePin, status: refusePin ? 409 : 200, json: () => Promise.resolve(pinAnswer) })
    }
    if (path === '/sessions') return Promise.resolve({ ok: true, json: () => Promise.resolve(getSnapshot().sessions) })
    return Promise.resolve({ ok: true, json: () => Promise.resolve([]) })
  },
}))
vi.mock('../../../src/features/permission-window/useOpenPermissionWindows.js', () => ({ useOpenPermissionWindows: () => new Set() }))

import SessionDrawer from '../../../src/features/session-drawer/SessionDrawer.jsx'
import { setSessions, setActiveId, patchSession, getSnapshot } from '../../../src/state/sessions.js'
import { setOverlay } from '../../../src/state/ui.js'
import { TOGGLED_FOLDERS_KEY } from '../../../src/features/session-drawer/folderTree.js'
import { setLang } from '../../../src/state/locale.js'

const tab = (id, landed, extra = {}) => ({ id, agent_id: 'agent_a', title: id, created_at: 1, landed_at: landed, ...extra })
const A = tab('ses_a', 100)
const B = tab('ses_b', 300)
const C = tab('ses_c', 200)
const CHILD = tab('ses_child', 400, { parent_id: 'ses_a', child: true })

const store = new Map()
globalThis.localStorage = {
  getItem: (k) => (store.has(k) ? store.get(k) : null),
  setItem: (k, v) => { store.set(k, String(v)) },
  removeItem: (k) => { store.delete(k) },
}

beforeEach(() => {
  globalThis.sessionStorage?.clear()   // each test is a new window (= the folds a window keeps, `windowGet`)
  posts.length = 0
  pinAnswer = { pin: 0, pin_folder: '' }
  refusePin = false
  setLang('en')
  localStorage.removeItem(TOGGLED_FOLDERS_KEY)
  localStorage.setItem('cpc.drawer.opened', JSON.stringify(['ses_a']))
  setSessions([A, B, C])
  setActiveId('ses_b')
  setOverlay('drawer', true)
})
afterEach(() => {
  vi.useRealTimers()
  cleanup()
  setSessions([])
})

const rowOf = (container, sid) => container.querySelector(`[data-cpc-sid="${sid}"]`)
const order = (container) => [...container.querySelectorAll('[data-cpc-sid]')].map(el => el.getAttribute('data-cpc-sid'))
const openMenu = (container, sid) => fireEvent.click(rowOf(container, sid).querySelector('.drawer-item-menu'))
const menuEntries = (container) => [...container.querySelectorAll('.drawer-item-popup [data-testid^="session-pin-"]')]
  .map(el => el.getAttribute('data-testid').replace('session-pin-', ''))

async function drawer() {
  const view = render(<SessionDrawer />)
  await waitFor(() => expect(rowOf(view.container, 'ses_b')).not.toBeNull())
  return view.container
}

describe('the order of the rows', () => {
  it('lists the tabs of a folder with the one that landed last on top', async () => {
    expect(order(await drawer())).toEqual(['ses_b', 'ses_c', 'ses_a'])
  })

  it('keeps a child tab under its parent, and the parent moves with its newest landing', async () => {
    setSessions([A, B, C, CHILD])
    const container = await drawer()
    expect(order(container)).toEqual(['ses_a', 'ses_child', 'ses_b', 'ses_c'])
  })

  it('draws the mark at the left edge of a pinned row only, in the folder the tab is pinned in', async () => {
    setSessions([A, { ...B, pin: 0, pin_folder: '' }, { ...C, pin: 0, pin_folder: 'elsewhere' }])
    const container = await drawer()
    const marked = [...container.querySelectorAll('.drawer-item.pinned-top')].map(el => el.getAttribute('data-cpc-sid'))
    expect(marked).toEqual(['ses_b'])
  })
})

describe('the pin entries of the ⋯ menu', () => {
  it('offers only "Pin to top" for a tab that is not pinned, and pins it at once', async () => {
    const container = await drawer()
    openMenu(container, 'ses_a')
    expect(menuEntries(container)).toEqual(['add'])
    fireEvent.click(container.querySelector('[data-testid="session-pin-add"]'))
    await waitFor(() => expect(order(container)[0]).toBe('ses_a'))
    expect(posts).toEqual([['/sessions/ses_a/pin', { action: 'pin', folder: '' }]])
    expect(rowOf(container, 'ses_a').getAttribute('data-cpc-pinned')).toBe('1')
    expect(container.querySelector('.drawer-item-popup')).toBeNull()            // the menu shuts with the choice
  })

  it('leaves the rows and the mark as they were when the backend refuses the pin', async () => {
    refusePin = true
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {})
    const container = await drawer()
    openMenu(container, 'ses_a')
    fireEvent.click(container.querySelector('[data-testid="session-pin-add"]'))
    await waitFor(() => expect(posts).toHaveLength(1))
    await waitFor(() => expect(warn).toHaveBeenCalled())
    expect(order(container)).toEqual(['ses_b', 'ses_c', 'ses_a'])
    expect(rowOf(container, 'ses_a').getAttribute('data-cpc-pinned')).toBe('0')
    warn.mockRestore()
  })

  it('offers the moves a pin has room for: not up from the top, not down from the bottom, always off', async () => {
    setSessions([A, { ...B, pin: 0, pin_folder: '' }, { ...C, pin: 1, pin_folder: '' }])
    const container = await drawer()
    openMenu(container, 'ses_b')
    expect(menuEntries(container)).toEqual(['down', 'remove'])
    openMenu(container, 'ses_c')
    expect(menuEntries(container)).toEqual(['up', 'remove'])
  })

  it('sends each of the four moves with the key of the folder the tab is listed in', async () => {
    setSessions([A, { ...B, pin: 0, pin_folder: '' }, { ...C, pin: 1, pin_folder: '' }, tab('ses_d', 50, { pin: 2, pin_folder: '' })])
    const container = await drawer()
    for (const [sid, id, action] of [['ses_c', 'session-pin-up', 'up'], ['ses_c', 'session-pin-down', 'down'],
      ['ses_c', 'session-pin-remove', 'unpin']]) {
      posts.length = 0
      openMenu(container, sid)
      fireEvent.click(container.querySelector(`[data-testid="${id}"]`))
      await waitFor(() => expect(posts).toEqual([[`/sessions/${sid}/pin`, { action, folder: '' }]]))
    }
  })

  it('has no pin entry for a fork or child tab, which goes where its parent is', async () => {
    setSessions([A, B, C, CHILD])
    const container = await drawer()
    openMenu(container, 'ses_child')
    expect(menuEntries(container)).toEqual([])
  })
})

describe('while a finger is on the list', () => {
  const landed = (sid, at) => act(() => { patchSession(sid, { landed_at: at }) })

  it('keeps the rows where they are while a press lasts, and moves them one second after it ended', async () => {
    const container = await drawer()
    const list = container.querySelector('.drawer-list')
    vi.useFakeTimers()
    fireEvent.pointerDown(list)
    landed('ses_a', 999)                                            // the tab at the bottom lands
    expect(order(container)).toEqual(['ses_b', 'ses_c', 'ses_a'])
    fireEvent.pointerUp(list)
    act(() => { vi.advanceTimersByTime(999) })
    expect(order(container)).toEqual(['ses_b', 'ses_c', 'ses_a'])
    act(() => { vi.advanceTimersByTime(2) })
    expect(order(container)).toEqual(['ses_a', 'ses_b', 'ses_c'])
  })

  it('keeps the rows while the list scrolls, until one second after the last scroll', async () => {
    const container = await drawer()
    const list = container.querySelector('.drawer-list')
    vi.useFakeTimers()
    fireEvent.scroll(list)
    landed('ses_a', 999)
    act(() => { vi.advanceTimersByTime(900) })
    fireEvent.scroll(list)                                           // still moving: the wait starts again
    act(() => { vi.advanceTimersByTime(900) })
    expect(order(container)).toEqual(['ses_b', 'ses_c', 'ses_a'])
    act(() => { vi.advanceTimersByTime(200) })
    expect(order(container)).toEqual(['ses_a', 'ses_b', 'ses_c'])
  })

  it('moves the rows at once when nothing touches the list', async () => {
    const container = await drawer()
    landed('ses_a', 999)
    expect(order(container)).toEqual(['ses_a', 'ses_b', 'ses_c'])
  })

  it('still shows a rename and other changes of a row while it holds the order', async () => {
    const container = await drawer()
    const list = container.querySelector('.drawer-list')
    fireEvent.pointerDown(list)
    act(() => { patchSession('ses_a', { title: 'Renamed' }) })
    expect(rowOf(container, 'ses_a').textContent).toContain('Renamed')
  })
})
