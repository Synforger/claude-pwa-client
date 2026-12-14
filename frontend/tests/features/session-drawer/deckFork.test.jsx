// @vitest-environment jsdom
//
// The conversation list marks a fork of Deck (a fork made to hold a question of the operator's) with its own ⑂, apart from a fork the
// operator made and from a child tab, which has ↳.
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { render, cleanup, waitFor } from '@testing-library/react'

vi.mock('../../../src/_common/api.js', () => ({ apiFetch: () => Promise.resolve({ ok: true, json: () => Promise.resolve([]) }) }))
vi.mock('../../../src/features/permission-window/useOpenPermissionWindows.js', () => ({ useOpenPermissionWindows: () => new Set() }))

import SessionDrawer from '../../../src/features/session-drawer/SessionDrawer.jsx'
import { setSessions, setActiveId } from '../../../src/state/sessions.js'
import { setOverlay } from '../../../src/state/ui.js'
import { TOGGLED_FOLDERS_KEY } from '../../../src/features/session-drawer/folderTree.js'
import { setLang } from '../../../src/state/locale.js'

const DESK = { id: 'ses_desk', agent_id: 'agent_a', title: 'Desk', created_at: 4 }
const DECK_FORK = { id: 'ses_deck_fork', agent_id: 'agent_a', title: 'fork-Where do the books live?', created_at: 3, parent_id: 'ses_desk', deck_fork: 'personal:13' }
const OWN_FORK = { id: 'ses_own_fork', agent_id: 'agent_a', title: 'Desk fork', created_at: 2, parent_id: 'ses_desk' }
const CHILD = { id: 'ses_child', agent_id: 'agent_a', title: 'Child', created_at: 1, parent_id: 'ses_desk', child: true }

const store = new Map()
globalThis.localStorage = {
  getItem: (k) => (store.has(k) ? store.get(k) : null),
  setItem: (k, v) => { store.set(k, String(v)) },
  removeItem: (k) => { store.delete(k) },
}

beforeEach(() => {
  globalThis.sessionStorage?.clear()   // each test is a new window (= the folds a window keeps, `windowGet`)
  setLang('en')
  localStorage.removeItem(TOGGLED_FOLDERS_KEY)
  localStorage.setItem('cpc.drawer.opened', JSON.stringify(['ses_desk']))
  setSessions([DESK, DECK_FORK, OWN_FORK, CHILD])
  setActiveId('ses_desk')
  setOverlay('drawer', true)
})
afterEach(() => {
  cleanup()
  setSessions([])
})

const rowOf = (container, sid) => container.querySelector(`[data-cpc-sid="${sid}"]`)

describe('the mark of a fork in the conversation list', () => {
  it('gives a fork of Deck its own ⑂, a fork of the operator the plain ⑂, and a child tab ↳', async () => {
    const { container } = render(<SessionDrawer />)
    await waitFor(() => expect(rowOf(container, 'ses_deck_fork')).not.toBeNull())
    const deck = rowOf(container, 'ses_deck_fork').querySelector('[data-testid="session-deck-fork-mark"]')
    expect(deck.textContent).toBe('⑂')
    expect(deck.className).toContain('drawer-item-fork-mark-deck')
    expect(deck.getAttribute('title')).toContain('Deck')
    const own = rowOf(container, 'ses_own_fork').querySelector('[data-testid="session-fork-mark"]')
    expect(own.textContent).toBe('⑂')
    expect(own.className).not.toContain('drawer-item-fork-mark-deck')
    expect(rowOf(container, 'ses_child').querySelector('.drawer-item-fork-mark').textContent).toBe('↳')
    expect(rowOf(container, 'ses_child').querySelector('[data-testid="session-deck-fork-mark"]')).toBeNull()
  })
})
