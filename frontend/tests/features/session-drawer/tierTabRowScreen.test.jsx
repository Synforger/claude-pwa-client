// @vitest-environment jsdom
//
// The row of a tier's own tab on the screen: it stands in the place of the heading row, its ▾ folds the folder, its ⑂N
// its forks and its ↳N its child tabs, each apart from the others, and the name opens the tab.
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
import { OPENED_KEY } from '../../../src/features/session-drawer/sessionTree.js'
import { setLang } from '../../../src/state/locale.js'

const TIER = 'tiers/AP'
const HEAD = { id: 'ses_head', agent_id: 'agent_a', title: 'AP', created_at: 3, tier: TIER, tier_tab: TIER }
const FORK = { id: 'ses_fork', agent_id: 'agent_a', title: 'AP fork', created_at: 2, parent_id: 'ses_head', tier: TIER }
const LEAF = { id: 'ses_leaf', agent_id: 'agent_a', title: 'Leaf', created_at: 0, tier: `${TIER}/tiers/Leaf`, tier_tab: `${TIER}/tiers/Leaf` }
const KID = { id: 'ses_kid', agent_id: 'agent_a', title: 'AP kid', created_at: 2, parent_id: 'ses_head', child: true, tier: TIER }
const PLAIN = { id: 'ses_plain', agent_id: 'agent_a', title: 'Plain', created_at: 1, tier: TIER }

const store = new Map()
globalThis.localStorage = {
  getItem: (k) => (store.has(k) ? store.get(k) : null),
  setItem: (k, v) => { store.set(k, String(v)) },
  removeItem: (k) => { store.delete(k) },
}

beforeEach(() => {
  globalThis.sessionStorage?.clear()   // each test is a new window (= the folds a window keeps, `windowGet`)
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
  it('stands in the place of the heading row, with one ▾, its forks folded and the name once', async () => {
    const container = await drawer()
    expect(container.querySelector('[data-testid="session-folder"]')).toBeNull()
    const head = rowOf(container, 'ses_head')
    expect(head.querySelectorAll('.drawer-item-fold').length).toBe(1)
    expect(head.querySelector('.drawer-item-fold').textContent).toBe('▾')
    expect(head.querySelector('[data-testid="session-forks-fold"]').textContent).toBe('⑂1')
    expect([...container.querySelectorAll('.drawer-item-title')].map(el => el.textContent)).toEqual(['AP', 'Plain', 'Leaf'])
    expect(sidsOf(container)).toEqual(['ses_head', 'ses_plain', 'ses_leaf'])
  })

  it('opens and folds its forks with ⑂N, leaving the other tabs and the tier below in view', async () => {
    const container = await drawer()
    const forks = () => rowOf(container, 'ses_head').querySelector('[data-testid="session-forks-fold"]')
    expect(forks().getAttribute('aria-expanded')).toBe('false')
    fireEvent.click(forks())
    await waitFor(() => expect(rowOf(container, 'ses_fork')).not.toBeNull())
    expect(sidsOf(container)).toEqual(['ses_head', 'ses_fork', 'ses_plain', 'ses_leaf'])
    expect(forks().getAttribute('aria-expanded')).toBe('true')
    expect(JSON.parse(localStorage.getItem(OPENED_KEY))).toEqual(['ses_head'])
    expect(rowOf(container, 'ses_plain').getAttribute('data-cpc-active')).toBe('1')   // the press opened no tab
    fireEvent.click(forks())
    await waitFor(() => expect(rowOf(container, 'ses_fork')).toBeNull())
    expect(sidsOf(container)).toEqual(['ses_head', 'ses_plain', 'ses_leaf'])
  })

  it('sits right after the name, inside the row that opens the tab', async () => {
    const container = await drawer()
    const title = rowOf(container, 'ses_head').querySelector('.drawer-item-title')
    expect(title.nextElementSibling.className).toBe('drawer-item-folds')
    expect(title.nextElementSibling.firstElementChild.getAttribute('data-testid')).toBe('session-forks-fold')
  })

  it('keeps the folds of this window when the list is made again after another window changed its own', async () => {
    const view = await drawer()
    fireEvent.click(rowOf(view, 'ses_head').querySelector('[data-testid="session-forks-fold"]'))
    await waitFor(() => expect(rowOf(view, 'ses_fork')).not.toBeNull())
    cleanup()
    // another window of the device folds the forks and the folder of AP
    localStorage.setItem(OPENED_KEY, JSON.stringify([]))
    localStorage.setItem(TOGGLED_FOLDERS_KEY, JSON.stringify([]))
    const again = await drawer()
    expect(sidsOf(again)).toEqual(['ses_head', 'ses_fork', 'ses_plain', 'ses_leaf'])
  })

  it('folds the other tabs and the tier below with its ▾, keeps ⑂N, and says how many it hides', async () => {
    const container = await drawer()
    fireEvent.click(rowOf(container, 'ses_head').querySelector('.drawer-item-fold'))
    await waitFor(() => expect(rowOf(container, 'ses_plain')).toBeNull())
    const head = rowOf(container, 'ses_head')
    expect(head.querySelector('.drawer-item-fold').textContent).toBe('▸')
    expect(head.querySelector('.drawer-item-hidden').textContent).toBe('+2')
    expect(sidsOf(container)).toEqual(['ses_head'])
    expect(JSON.parse(localStorage.getItem(TOGGLED_FOLDERS_KEY))).toEqual([])
    // ⑂N stays, and opens the forks with one press while the folder stays folded
    fireEvent.click(head.querySelector('[data-testid="session-forks-fold"]'))
    await waitFor(() => expect(rowOf(container, 'ses_fork')).not.toBeNull())
    expect(sidsOf(container)).toEqual(['ses_head', 'ses_fork'])
  })

  it('opens its child tabs with ↳N apart from its forks', async () => {
    setSessions([HEAD, FORK, KID, PLAIN, LEAF])
    const container = await drawer()
    const head = rowOf(container, 'ses_head')
    expect([...head.querySelector('.drawer-item-folds').children].map(el => el.textContent)).toEqual(['⑂1', '↳1'])
    fireEvent.click(head.querySelector('[data-testid="session-children-fold"]'))
    await waitFor(() => expect(rowOf(container, 'ses_kid')).not.toBeNull())
    expect(sidsOf(container)).toEqual(['ses_head', 'ses_kid', 'ses_plain', 'ses_leaf'])
    expect(JSON.parse(localStorage.getItem(OPENED_KEY))).toEqual(['ses_head:children'])
  })

  it('opens the tab by its name, without folding anything', async () => {
    const container = await drawer()
    fireEvent.click(rowOf(container, 'ses_head').querySelector('[data-testid="session-list-item-select"]'))
    expect(sidsOf(container)).toEqual(['ses_head', 'ses_plain', 'ses_leaf'])
    expect(rowOf(container, 'ses_head').getAttribute('data-cpc-active')).toBe('1')
  })

  it('has no fold mark and no ⑂N when its folder holds nothing but the tab', async () => {
    const container = await drawer()
    expect(rowOf(container, 'ses_leaf').querySelector('button.drawer-item-fold')).toBeNull()
    expect(rowOf(container, 'ses_leaf').querySelector('span.drawer-item-fold')).not.toBeNull()   // its place is kept
    expect(rowOf(container, 'ses_leaf').querySelector('[data-testid="session-forks-fold"]')).toBeNull()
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
