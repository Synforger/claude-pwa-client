// @vitest-environment jsdom
//
// The row of a tier's own tab on the screen: it stands in the place of the heading row, with one ▾ for the folder and
// the tab's children together, and the name opens the tab.
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { render, cleanup, waitFor, fireEvent } from '@testing-library/react'

vi.mock('../../../src/_common/api.js', () => ({
  apiFetch: () => Promise.resolve({ ok: true, json: () => Promise.resolve([]) }),
}))
vi.mock('../../../src/features/permission-window/useOpenPermissionWindows.js', () => ({ useOpenPermissionWindows: () => new Set() }))

import SessionDrawer from '../../../src/features/session-drawer/SessionDrawer.jsx'
import { setSessions, setActiveId } from '../../../src/state/sessions.js'
import { setOverlay } from '../../../src/state/ui.js'
import { TOGGLED_FOLDERS_KEY } from '../../../src/features/session-drawer/folderTree.js'
import { setLang } from '../../../src/state/locale.js'

const TIER = 'tiers/AP'
const HEAD = { id: 'ses_head', agent_id: 'agent_a', title: 'AP', created_at: 3, tier: TIER, tier_tab: TIER }
const FORK = { id: 'ses_fork', agent_id: 'agent_a', title: 'AP fork', created_at: 2, parent_id: 'ses_head', tier: TIER }
const LEAF = { id: 'ses_leaf', agent_id: 'agent_a', title: 'Leaf', created_at: 0, tier: `${TIER}/tiers/Leaf`, tier_tab: `${TIER}/tiers/Leaf` }
const PLAIN = { id: 'ses_plain', agent_id: 'agent_a', title: 'Plain', created_at: 1, tier: TIER }

const store = new Map()
globalThis.localStorage = {
  getItem: (k) => (store.has(k) ? store.get(k) : null),
  setItem: (k, v) => { store.set(k, String(v)) },
  removeItem: (k) => { store.delete(k) },
}

beforeEach(() => {
  setLang('en')
  localStorage.setItem(TOGGLED_FOLDERS_KEY, JSON.stringify(['agent_a/AP']))
  setSessions([HEAD, FORK, PLAIN, LEAF])
  setActiveId('ses_plain')
  setOverlay('drawer', true)
})
afterEach(() => {
  cleanup()
  setSessions([])
  store.clear()
})

const rowOf = (container, sid) => container.querySelector(`[data-cpc-sid="${sid}"]`)
const sidsOf = (container) => [...container.querySelectorAll('[data-cpc-sid]')].map(el => el.getAttribute('data-cpc-sid'))

async function drawer() {
  const view = render(<SessionDrawer />)
  await waitFor(() => expect(rowOf(view.container, 'ses_head')).not.toBeNull())
  return view.container
}

describe('the row of the tab of a tier', () => {
  it('stands in the place of the heading row, with one ▾ and the name once', async () => {
    const container = await drawer()
    expect(container.querySelector('[data-testid="session-folder"]')).toBeNull()
    const head = rowOf(container, 'ses_head')
    expect(head.querySelectorAll('.drawer-item-fold').length).toBe(1)
    expect(head.querySelector('.drawer-item-fold').textContent).toBe('▾')
    expect([...container.querySelectorAll('.drawer-item-title')].map(el => el.textContent)).toEqual(['AP', 'AP fork', 'Plain', 'Leaf'])
    expect(sidsOf(container)).toEqual(['ses_head', 'ses_fork', 'ses_plain', 'ses_leaf'])
  })

  it('folds the tabs of the tier with its ▾, keeps the tab itself in view with what it hides, and leaves the tier below in view', async () => {
    const container = await drawer()
    fireEvent.click(rowOf(container, 'ses_head').querySelector('.drawer-item-fold'))
    await waitFor(() => expect(rowOf(container, 'ses_plain')).toBeNull())
    const head = rowOf(container, 'ses_head')
    expect(head.querySelector('.drawer-item-fold').textContent).toBe('▸')
    expect(head.querySelector('.drawer-item-hidden').textContent).toBe('+2')
    expect(rowOf(container, 'ses_leaf')).not.toBeNull()
    expect(JSON.parse(localStorage.getItem(TOGGLED_FOLDERS_KEY))).toEqual([])
  })

  it('opens the tab by its name, without folding anything', async () => {
    const container = await drawer()
    fireEvent.click(rowOf(container, 'ses_head').querySelector('[data-testid="session-list-item-select"]'))
    expect(sidsOf(container)).toEqual(['ses_head', 'ses_fork', 'ses_plain', 'ses_leaf'])
    expect(rowOf(container, 'ses_head').getAttribute('data-cpc-active')).toBe('1')
  })

  it('has no fold mark when its folder holds nothing but the tab', async () => {
    const container = await drawer()
    expect(rowOf(container, 'ses_leaf').querySelector('button.drawer-item-fold')).toBeNull()
    expect(rowOf(container, 'ses_leaf').querySelector('span.drawer-item-fold')).not.toBeNull()   // its place is kept
  })

  it('offers no pin in its menu, as it is always the first of its folder', async () => {
    const container = await drawer()
    fireEvent.click(rowOf(container, 'ses_head').querySelector('.drawer-item-menu'))
    expect(container.querySelector('.drawer-item-popup')).not.toBeNull()
    expect(container.querySelector('[data-testid="session-pin-add"]')).toBeNull()
    fireEvent.click(rowOf(container, 'ses_plain').querySelector('.drawer-item-menu'))
    expect(container.querySelector('[data-testid="session-pin-add"]')).not.toBeNull()   // another tab of the tier has it
  })
})
