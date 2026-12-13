// @vitest-environment jsdom
//
// The account entries of a tab's ⋯ menu in the list: the line of the account it runs on, the choice of the account its
// child tabs start on and what that sends, and nothing of it with one account.
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { render, cleanup, waitFor, fireEvent, act } from '@testing-library/react'

const TWO = [
  { id: 'personal', display_name: '個人', is_default: true },
  { id: 'work', display_name: 'Work', is_default: false },
]

let accounts
let tabAccounts   // tier_accounts.tab_accounts of GET /settings
let refusal   // the `detail` the backend refuses a PATCH with, null when it takes it
const patches = []
vi.mock('../../../src/_common/api.js', () => ({
  apiFetch: (path, opts) => {
    if (opts?.method === 'PATCH') {
      patches.push([path, JSON.parse(opts.body)])
      return Promise.resolve({ ok: !refusal, status: refusal ? 400 : 200, json: () => Promise.resolve({ detail: refusal }) })
    }
    const body = path === '/accounts' ? accounts : path === '/settings' ? { tier_accounts: { tab_accounts: tabAccounts } } : []
    return Promise.resolve({ ok: true, json: () => Promise.resolve(body) })
  },
}))
vi.mock('../../../src/features/permission-window/useOpenPermissionWindows.js', () => ({ useOpenPermissionWindows: () => new Set() }))

import SessionDrawer from '../../../src/features/session-drawer/SessionDrawer.jsx'
import { setSessions, setActiveId, getSnapshot } from '../../../src/state/sessions.js'
import { setOverlay } from '../../../src/state/ui.js'
import { setLang } from '../../../src/state/locale.js'

const store = new Map()
globalThis.localStorage = {
  getItem: (k) => (store.has(k) ? store.get(k) : null),
  setItem: (k, v) => { store.set(k, String(v)) },
  removeItem: (k) => { store.delete(k) },
}

const tab = (over = {}) => ({ id: 'ses_a', agent_id: 'agent_a', title: 'A', created_at: 1, account_id: 'work', ...over })
const stored = () => getSnapshot().sessions[0].child_account ?? null

beforeEach(() => {
  accounts = TWO
  tabAccounts = {}
  refusal = null
  patches.length = 0
  setLang('ja')
  setOverlay('drawer', true)
})
afterEach(() => {
  cleanup()
  setSessions([])
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

/** Draws the list with one tab and opens its menu. → the container, and `find(testid)`. */
async function menuOf(row) {
  setSessions([row])
  setActiveId(row.id)
  const { container } = render(<SessionDrawer />)
  await waitFor(() => expect(container.querySelector('.drawer-item-menu')).not.toBeNull())
  fireEvent.click(container.querySelector('.drawer-item-menu'))
  return { container, find: (id) => container.querySelector(`[data-testid="${id}"]`) }
}

const shown = (find, id) => waitFor(() => { expect(find(id)).not.toBeNull(); return find(id) })
const pressed = (find) => ['tier', 'personal', 'work']
  .filter(id => find(`session-child-account-${id}`).getAttribute('aria-pressed') === 'true')

describe('the account line of the menu', () => {
  it('says the account of the tab and that it is not pinned', async () => {
    const { find } = await menuOf(tab())
    await waitFor(() => expect(find('session-account-now')?.textContent).toBe('このタブの口座: Work 固定なし'))
  })

  it('says it is pinned', async () => {
    const { find } = await menuOf(tab({ account_pinned: true }))
    await waitFor(() => expect(find('session-account-now')?.textContent).toBe('このタブの口座: Work 📌 固定中'))
  })
})

describe('the account of the child tabs', () => {
  it('follows the tier until one is chosen, and sends the chosen account', async () => {
    const { find } = await menuOf(tab())
    await shown(find, 'session-child-account-tier')
    expect(pressed(find)).toEqual(['tier'])
    fireEvent.click(find('session-child-account-personal'))
    await waitFor(() => expect(patches).toEqual([['/sessions/ses_a', { child_account: 'personal' }]]))
    expect(stored()).toBe('personal')
  })

  it('sends null to follow the tier again', async () => {
    const { find } = await menuOf(tab({ child_account: 'work' }))
    await shown(find, 'session-child-account-tier')
    expect(pressed(find)).toEqual(['work'])
    fireEvent.click(find('session-child-account-tier'))
    await waitFor(() => expect(patches).toEqual([['/sessions/ses_a', { child_account: null }]]))
    expect(stored()).toBeNull()
  })

  it('is not offered on a child tab, which opens none', async () => {
    const { find } = await menuOf(tab({ child: true }))
    await shown(find, 'session-account-now')
    expect(find('session-child-account-tier')).toBeNull()
  })

  it('takes a refused choice back and says why', async () => {
    const alert = vi.fn()
    vi.stubGlobal('alert', alert)
    vi.spyOn(console, 'warn').mockImplementation(() => {})
    refusal = { code: 'unknown_account' }
    const { find } = await menuOf(tab())
    fireEvent.click(await shown(find, 'session-child-account-personal'))
    await waitFor(() => expect(alert).toHaveBeenCalledWith('口座の設定を変えられませんでした: そのアカウントは設定にありません'))
    expect(stored()).toBeNull()
  })
})

describe('a tier that forces the account of the child tabs (only)', () => {
  const forced = (account) => { tabAccounts = { ses_a: { child_forced: account, unpin_to: null } } }

  it('says a choice that differs from it has no effect, and says nothing of a choice that is it or is none', async () => {
    forced('work')
    const { find } = await menuOf(tab({ child_account: 'personal' }))
    const note = await waitFor(() => { expect(find('session-child-account-overridden')).not.toBeNull(); return find('session-child-account-overridden') })
    expect(note.textContent).toBe('この階層は Workのみなので、この選びは効きません')
    cleanup()
    forced('work')
    const same = await menuOf(tab({ child_account: 'work' }))
    await shown(same.find, 'session-child-account-tier')
    await act(() => new Promise(resolve => setTimeout(resolve, 0)))
    expect(same.find('session-child-account-overridden')).toBeNull()
    cleanup()
    forced('work')
    const none = await menuOf(tab())
    await shown(none.find, 'session-child-account-tier')
    await act(() => new Promise(resolve => setTimeout(resolve, 0)))
    expect(none.find('session-child-account-overridden')).toBeNull()
  })

  it('says nothing when the tier forces none', async () => {
    forced(null)
    const { find } = await menuOf(tab({ child_account: 'personal' }))
    await shown(find, 'session-child-account-tier')
    await act(() => new Promise(resolve => setTimeout(resolve, 0)))
    expect(find('session-child-account-overridden')).toBeNull()
  })

  it('says, under the entry that pins a tab that runs on another account than it belongs to, where the pin sends it', async () => {
    tabAccounts = { ses_a: { child_forced: null, unpin_to: null, pin_to: 'personal' } }
    const { find } = await menuOf(tab())
    const note = await waitFor(() => { expect(find('session-account-pin-to')).not.toBeNull(); return find('session-account-pin-to') })
    expect(note.textContent).toBe('固定すると 個人 に戻ります')
    cleanup()
    tabAccounts = { ses_a: { child_forced: null, unpin_to: null, pin_to: null } }
    const none = await menuOf(tab())
    await shown(none.find, 'session-account-pin-toggle')
    await act(() => new Promise(resolve => setTimeout(resolve, 0)))
    expect(none.find('session-account-pin-to')).toBeNull()
  })

  it('says, under the entry that unpins a pinned tab, the account it moves to at its next break', async () => {
    tabAccounts = { ses_a: { child_forced: null, unpin_to: 'personal' } }
    const { find } = await menuOf(tab({ account_pinned: true }))
    const note = await waitFor(() => { expect(find('session-account-unpin-to')).not.toBeNull(); return find('session-account-unpin-to') })
    expect(note.textContent).toBe('次の区切りで 個人 に移ります')
    cleanup()
    tabAccounts = { ses_a: { child_forced: null, unpin_to: 'work' } }
    const stays = await menuOf(tab({ account_pinned: true }))
    await shown(stays.find, 'session-account-pin-toggle')
    await act(() => new Promise(resolve => setTimeout(resolve, 0)))
    expect(stays.find('session-account-unpin-to')).toBeNull()                    // it runs on work already
  })
})

describe('with one account', () => {
  it('has neither the line nor the choice', async () => {
    accounts = [TWO[0]]
    const { container, find } = await menuOf(tab({ account_id: 'personal' }))
    await act(() => new Promise(resolve => setTimeout(resolve, 0)))   // the list of accounts has answered
    expect(container.querySelector('.drawer-item-popup')).not.toBeNull()
    expect(find('session-account-now')).toBeNull()
    expect(find('session-child-account-tier')).toBeNull()
  })
})
