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
let refusal   // the `detail` the backend refuses a PATCH with, null when it takes it
const patches = []
vi.mock('../../../src/_common/api.js', () => ({
  apiFetch: (path, opts) => {
    if (opts?.method === 'PATCH') {
      patches.push([path, JSON.parse(opts.body)])
      return Promise.resolve({ ok: !refusal, status: refusal ? 400 : 200, json: () => Promise.resolve({ detail: refusal }) })
    }
    return Promise.resolve({ ok: true, json: () => Promise.resolve(path === '/accounts' ? accounts : []) })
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
