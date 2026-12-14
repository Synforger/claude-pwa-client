// @vitest-environment jsdom
//
// The folder "Other" on the screen: its row under its name, and the entry of a tab's ⋯ menu that moves the tab into
// it or back above it.
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { render, cleanup, waitFor, fireEvent } from '@testing-library/react'

const patches = []
let refuse = false
vi.mock('../../../src/_common/api.js', () => ({
  apiFetch: (path, opts) => {
    if (opts?.method === 'PATCH') {
      patches.push([path, JSON.parse(opts.body)])
      return Promise.resolve({ ok: !refuse, status: refuse ? 400 : 200 })
    }
    return Promise.resolve({ ok: true, json: () => Promise.resolve([]) })
  },
}))
vi.mock('../../../src/features/permission-window/useOpenPermissionWindows.js', () => ({ useOpenPermissionWindows: () => new Set() }))

import SessionDrawer from '../../../src/features/session-drawer/SessionDrawer.jsx'
import { setSessions, setActiveId, getSnapshot } from '../../../src/state/sessions.js'
import { setOverlay } from '../../../src/state/ui.js'
import { OTHER_FOLDER_KEY, TOGGLED_FOLDERS_KEY } from '../../../src/features/session-drawer/folderTree.js'
import { setLang } from '../../../src/state/locale.js'

const DESK = { id: 'ses_desk', agent_id: 'agent_a', title: 'Desk', created_at: 3 }
const AWAY = { id: 'ses_away', agent_id: 'agent_a', title: 'Away', created_at: 2, list_in_other: true }
const CHILD = { id: 'ses_child', agent_id: 'agent_a', title: 'Child', created_at: 1, parent_id: 'ses_desk', child: true }

const store = new Map()
globalThis.localStorage = {
  getItem: (k) => (store.has(k) ? store.get(k) : null),
  setItem: (k, v) => { store.set(k, String(v)) },
  removeItem: (k) => { store.delete(k) },
}

beforeEach(() => {
  globalThis.sessionStorage?.clear()   // each test is a new window (= the folds a window keeps, `windowGet`)
  patches.length = 0
  refuse = false
  setLang('en')
  localStorage.removeItem(TOGGLED_FOLDERS_KEY)
  localStorage.setItem('cpc.drawer.opened', JSON.stringify(['ses_desk']))
  setSessions([DESK, AWAY, CHILD])
  setActiveId('ses_desk')
  setOverlay('drawer', true)
})
afterEach(() => {
  cleanup()
  setSessions([])
})

const rowOf = (container, sid) => container.querySelector(`[data-cpc-sid="${sid}"]`)
const otherFolder = (container) => container.querySelector(`[data-cpc-folder="${OTHER_FOLDER_KEY}"]`)
const openMenu = (container, sid) => fireEvent.click(rowOf(container, sid).querySelector('.drawer-item-menu'))
const entry = (container) => container.querySelector('[data-testid="session-list-other-toggle"]')
const stored = (sid) => getSnapshot().sessions.find(s => s.id === sid).list_in_other

async function drawer() {
  const view = render(<SessionDrawer />)
  await waitFor(() => expect(rowOf(view.container, 'ses_desk')).not.toBeNull())
  return view.container
}

describe('the folder "Other" in the list', () => {
  it('lies last, folded, under its name and the number it holds', async () => {
    const container = await drawer()
    const folder = otherFolder(container)
    expect(folder.querySelector('.drawer-folder-name').textContent).toBe('Other')
    expect(folder.getAttribute('aria-expanded')).toBe('false')
    expect(folder.querySelector('.drawer-item-hidden').textContent).toBe('1')
    expect(folder.nextElementSibling).toBeNull()
    expect(rowOf(container, 'ses_away')).toBeNull()
  })

  it('moves a tab in from its menu at once', async () => {
    const container = await drawer()
    openMenu(container, 'ses_desk')
    expect(entry(container).textContent).toBe('Move to Other')
    fireEvent.click(entry(container))
    await waitFor(() => expect(rowOf(container, 'ses_desk')).toBeNull())
    expect(entry(container)).toBeNull()                            // the menu shuts with the choice
    expect(patches).toEqual([['/sessions/ses_desk', { list_in_other: true }]])
    expect(otherFolder(container).querySelector('.drawer-item-hidden').textContent).toBe('3')
  })

  it('moves a tab back from its menu inside "Other"', async () => {
    const container = await drawer()
    fireEvent.click(otherFolder(container))
    openMenu(container, 'ses_away')
    expect(entry(container).textContent).toBe('Move back up')
    fireEvent.click(entry(container))
    await waitFor(() => expect(otherFolder(container)).toBeNull())   // empty, so no row
    expect(patches).toEqual([['/sessions/ses_away', { list_in_other: false }]])
    expect(rowOf(container, 'ses_away')).not.toBeNull()
  })

  it('takes the move back when the backend refuses it', async () => {
    vi.spyOn(console, 'warn').mockImplementation(() => {})
    refuse = true
    const container = await drawer()
    openMenu(container, 'ses_desk')
    fireEvent.click(entry(container))
    await waitFor(() => expect(rowOf(container, 'ses_desk')).not.toBeNull())
    await waitFor(() => expect(stored('ses_desk')).toBeNull())
  })

  it('offers no move for a tab under a parent, which goes where the parent is', async () => {
    const container = await drawer()
    openMenu(container, 'ses_child')
    expect(container.querySelector('.drawer-item-popup')).not.toBeNull()
    expect(entry(container)).toBeNull()
  })
})
