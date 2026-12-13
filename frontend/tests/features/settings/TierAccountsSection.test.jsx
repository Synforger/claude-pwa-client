// @vitest-environment jsdom
//
// The settings screen's accounts by tier: the hierarchies on top and the single tiers under them, adding and removing a
// row, saving a hierarchy as a whole, and the counts a write answers with. The backend is a stub of fetch.
import { describe, it, expect, afterEach, beforeEach, vi } from 'vitest'
import { render, cleanup, fireEvent, waitFor, screen, within } from '@testing-library/react'
import SettingsScreen from '../../../src/features/settings/SettingsScreen.jsx'
import { setOverlay } from '../../../src/state/ui.js'
import { setSessions } from '../../../src/state/sessions.js'
import { setLang } from '../../../src/state/locale.js'
import { PERSONAL, VIEW } from './fixtures.js'

const COMPANY = 'aaaaaaaaaaaa'
const CLIENT = 'bbbbbbbbbbbb'
const TABLE = {
  default: { parent: null, child: 'personal' },
  tiers: { [COMPANY]: { label: '会社の段', parent: 'work', child: 'personal', hierarchy: false } },
  tab_marks: { ses_company: COMPANY, ses_client: CLIENT, ses_client2: CLIENT },
}
const HIERARCHY = { label: '会社', parent: 'work', child: 'personal', hierarchy: true }
const SINGLE = { label: 'client', parent: 'work', child: 'personal', hierarchy: false }
const WITH_HIERARCHY = { ...TABLE, default: { parent: 'personal', child: 'personal' },
  tiers: { [COMPANY]: HIERARCHY, [CLIENT]: SINGLE } }
const SAVED = { hierarchy: COMPANY, label: '会社', parent: 'work', child: 'personal', removed_rows: 2,
  applied: { rewritten: 2, unchanged: 3, pinned: 1, kept: 4, busy: 0 } }
const SESSIONS = [
  { id: 'ses_company', title: 'C', tier: 'tiers/company' },
  { id: 'ses_client', title: 'A', tier: 'tiers/AP/tiers/client' },
  { id: 'ses_client2', title: 'B', tier: 'tiers/AP/tiers/client' },
]
const COUNTS = { rewritten: 2, unchanged: 3, pinned: 1, kept: 4, busy: 0 }

const json = (body, status = 200) => new Response(JSON.stringify(body), { status })
const withTable = (table, extra = {}) => ({ ...VIEW, tier_accounts: table, ...extra })

let puts
let posts
/** `answer(update)` → the response of PUT /settings; `answerHierarchy(body)` → that of the write of a hierarchy, after
 *  which GET /settings gives `afterHierarchy`. */
function backend(view, answer = () => json(withTable(TABLE, { tier_accounts_applied: COUNTS })),
  answerHierarchy = () => json(SAVED), afterHierarchy = view) {
  puts = []
  posts = []
  vi.spyOn(globalThis, 'fetch').mockImplementation(async (url, options = {}) => {
    const path = new URL(String(url), 'http://localhost').pathname
    const method = options.method || 'GET'
    if (path === '/settings' && method === 'GET') return json(posts.length ? afterHierarchy : view)
    if (path === '/settings/tier-accounts/hierarchy' && method === 'POST') {
      const body = JSON.parse(options.body)
      posts.push(body)
      return answerHierarchy(body)
    }
    if (path === '/settings' && method === 'PUT') {
      const update = JSON.parse(options.body)
      puts.push(update)
      return answer(update)
    }
    return json({}, 404)
  })
}

async function open() {
  render(<SettingsScreen />)
  await screen.findByTestId('settings-accounts')
}
const card = key => within(screen.getByTestId(`settings-tier-${key}`))
const choose = (element, value) => fireEvent.change(element, { target: { value } })
const openDefaults = key => fireEvent.click(card(key).getByTestId('settings-tier-defaults-toggle'))
const NO_ONLY = { parent: null, child: null }

beforeEach(() => {
  setLang('ja')
  setSessions(SESSIONS)
})

afterEach(() => {
  setOverlay('settings', false)
  setSessions([])
  cleanup()
  vi.restoreAllMocks()
})

describe('the rows', () => {
  it('sit under the accounts: the hierarchies on top, then the single tiers with their name, tier and accounts', async () => {
    backend(withTable(TABLE))
    await open()
    const section = screen.getByTestId('settings-tiers')
    expect(screen.getByTestId('settings-accounts').nextElementSibling).toBe(section)
    const order = [...section.querySelectorAll('[data-testid]')].map(element => element.dataset.testid)
      .filter(id => /^settings-tiers-(hierarchies|singles)$|^settings-tier-(default|add|[0-9a-f]{12})$/.test(id))
    expect(order).toEqual(['settings-tiers-hierarchies', 'settings-tier-default', 'settings-tiers-singles',
      `settings-tier-${COMPANY}`, 'settings-tier-add'])
    expect(card('default').getByText('個人の階層 (ほかの階層の外の全部の段)')).toBeTruthy()
    // each side is chosen among the default (the row's value) and "<account> only"; the values are under a button
    for (const key of ['default', COMPANY]) {
      expect(card(key).getByTestId('settings-tier-only-parent').value).toBe('')
      expect(card(key).getByTestId('settings-tier-only-child').value).toBe('')
      expect(card(key).queryByTestId('settings-tier-defaults')).toBeNull()
    }
    expect([...card('default').getByTestId('settings-tier-only-parent').options].map(o => o.textContent))
      .toEqual(['既定 (今のまま)', 'Workのみ', '個人のみ'])
    expect([...card(COMPANY).getByTestId('settings-tier-only-parent').options].map(o => o.textContent))
      .toEqual(['既定 (Work)', 'Workのみ', '個人のみ'])
    expect([...card(COMPANY).getByTestId('settings-tier-only-child').options][0].textContent).toBe('既定 (個人)')
    openDefaults('default')
    openDefaults(COMPANY)
    expect(card('default').getByTestId('settings-tier-parent').value).toBe('')
    expect(card('default').getByTestId('settings-tier-child').value).toBe('personal')
    expect(card('default').queryByTestId('settings-tier-remove')).toBeNull()
    expect(card(COMPANY).getByTestId('settings-tier-label').value).toBe('会社の段')
    expect(card(COMPANY).getByTestId('settings-tier-parent').value).toBe('work')
    expect(card(COMPANY).getByTestId('settings-tier-child').value).toBe('personal')
    expect(section.textContent).toContain('段: tiers/company')
  })

  it('keep a hierarchy row among the hierarchies, named after its label, and a single row among the single tiers', async () => {
    backend(withTable(WITH_HIERARCHY))
    await open()
    const hierarchies = screen.getByTestId('settings-tiers-hierarchies')
    const singles = screen.getByTestId('settings-tiers-singles')
    const place = id => screen.getByTestId(id).compareDocumentPosition(singles) & Node.DOCUMENT_POSITION_FOLLOWING
    expect(hierarchies.compareDocumentPosition(screen.getByTestId('settings-tier-default'))
      & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    expect(place(`settings-tier-${COMPANY}`)).toBeTruthy()       // before the single tiers
    expect(place(`settings-tier-${CLIENT}`)).toBeFalsy()         // after them
    expect(card(COMPANY).getByText('会社の階層')).toBeTruthy()
    expect(card(CLIENT).getByText('client')).toBeTruthy()
    // only a hierarchy says what its save does
    for (const key of ['default', COMPANY]) {
      expect(card(key).getByTestId('settings-tier-overwrite').textContent)
        .toBe('この階層の中で個別に決めた段は、この値で上書きされます')
      expect(card(key).getByTestId('settings-tier-save').textContent).toBe('保存 (中の段も全部これにする)')
    }
    expect(card(CLIENT).queryByTestId('settings-tier-overwrite')).toBeNull()
    expect(card(CLIENT).getByTestId('settings-tier-save').textContent).toBe('保存')
  })

  it('are not shown with one account, nor by a backend without the table', async () => {
    backend({ ...withTable(TABLE), accounts: [PERSONAL] })
    await open()
    expect(screen.queryByTestId('settings-tiers')).toBeNull()
    cleanup()
    vi.restoreAllMocks()
    backend(VIEW)
    await open()
    expect(screen.queryByTestId('settings-tiers')).toBeNull()
  })
})

describe('writing the table', () => {
  it('saves a changed row whole and shows the four counts on its card', async () => {
    const changed = { ...TABLE, tiers: { [COMPANY]: { label: '会社', parent: 'work', child: 'work' } } }
    backend(withTable(TABLE), () => json(withTable(changed, { tier_accounts_applied: COUNTS })))
    await open()
    const save = card(COMPANY).getByTestId('settings-tier-save')
    expect(save.disabled).toBe(true)
    choose(card(COMPANY).getByTestId('settings-tier-label'), '会社 ')
    openDefaults(COMPANY)
    choose(card(COMPANY).getByTestId('settings-tier-child'), 'work')
    fireEvent.click(save)
    await waitFor(() => expect(card(COMPANY).getByTestId('settings-tiers-applied')).toBeTruthy())
    expect(puts).toEqual([{ tier_accounts: { tiers: { [COMPANY]: { label: '会社', parent: 'work', child: 'work',
      only: NO_ONLY } } } }])
    expect(card(COMPANY).getByTestId('settings-tiers-applied').textContent)
      .toBe('今あるタブ: 書き換えた 2・もう同じ 3・固定で残した 1・書かずに残した 4・作業中で飛ばした 0')
    expect(screen.queryByTestId('settings-tiers-retry')).toBeNull()
  })

  it('offers to write again when a tab was busy, and sends the same update', async () => {
    backend(withTable(TABLE), () => json(withTable(TABLE, { tier_accounts_applied: { ...COUNTS, busy: 1 } })))
    await open()
    openDefaults(COMPANY)
    choose(card(COMPANY).getByTestId('settings-tier-child'), 'work')
    fireEvent.click(card(COMPANY).getByTestId('settings-tier-save'))
    fireEvent.click(await screen.findByTestId('settings-tiers-retry'))
    await waitFor(() => expect(puts).toHaveLength(2))
    expect(puts[1]).toEqual(puts[0])
  })

  it('takes the accounts of every other tier only together with the parent one, and writes them as a hierarchy', async () => {
    backend(withTable(TABLE))
    await open()
    openDefaults('default')
    choose(card('default').getByTestId('settings-tier-child'), 'work')
    expect(card('default').getByTestId('settings-tier-save').disabled).toBe(true)
    expect(card('default').getByText('親の口座も選ぶと保存できます')).toBeTruthy()
    choose(card('default').getByTestId('settings-tier-parent'), 'personal')
    fireEvent.click(card('default').getByTestId('settings-tier-save'))
    await waitFor(() => expect(posts).toEqual([{ hierarchy: 'default', parent: 'personal', child: 'work', only: NO_ONLY }]))
    expect(puts).toEqual([])
  })

  it('does not save a row without a name', async () => {
    backend(withTable(TABLE))
    await open()
    choose(card(COMPANY).getByTestId('settings-tier-label'), '  ')
    expect(card(COMPANY).getByTestId('settings-tier-save').disabled).toBe(true)
  })

  it('removes a row, and shows the counts after its card is gone', async () => {
    backend(withTable(TABLE), () => json(withTable({ ...TABLE, tiers: {} }, { tier_accounts_applied: COUNTS })))
    await open()
    fireEvent.click(card(COMPANY).getByTestId('settings-tier-remove'))
    await waitFor(() => expect(screen.queryByTestId(`settings-tier-${COMPANY}`)).toBeNull())
    expect(puts).toEqual([{ tier_accounts: { tiers: { [COMPANY]: null } } }])
    expect(screen.getByTestId('settings-tiers-applied').textContent).toContain('書き換えた 2')
  })

  it('adds a row for a tier a tab works in, keyed by the mark of that tier', async () => {
    const added = { ...TABLE, tiers: { ...TABLE.tiers, [CLIENT]: { label: 'client', parent: 'work', child: 'personal' } } }
    backend(withTable(TABLE), () => json(withTable(added, { tier_accounts_applied: COUNTS })))
    await open()
    const add = card('add')
    const tiers = add.getByTestId('settings-tier-add-tier')
    // one entry per tier without a row: two tabs of one tier are one entry, and a tier with a row is not offered
    expect([...tiers.options].map(o => o.textContent)).toEqual(['段を選ぶ', 'tiers/AP/tiers/client'])
    expect(add.queryByTestId('settings-tier-add-save')).toBeNull()
    choose(tiers, CLIENT)
    expect(add.getByTestId('settings-tier-add-label').value).toBe('client')
    choose(add.getByTestId('settings-tier-add-parent'), 'work')
    fireEvent.click(add.getByTestId('settings-tier-add-save'))
    await waitFor(() => expect(screen.getByTestId(`settings-tier-${CLIENT}`)).toBeTruthy())
    expect(puts).toEqual([{ tier_accounts: { tiers: { [CLIENT]: { label: 'client', parent: 'work', child: 'personal' } } } }])
    expect(card(CLIENT).getByTestId('settings-tiers-applied')).toBeTruthy()
    expect(screen.queryByTestId('settings-tier-add')).toBeNull()   // no tier is left to add
  })

  it('saves a hierarchy as it is shown, also unchanged, and says how many single rows it overwrote', async () => {
    backend(withTable(WITH_HIERARCHY), undefined, () => json(SAVED),
      withTable({ ...WITH_HIERARCHY, tiers: { [COMPANY]: HIERARCHY } }))
    await open()
    const save = card(COMPANY).getByTestId('settings-tier-save')
    expect(save.disabled).toBe(false)                              // writing it again overwrites the rows inside it
    fireEvent.click(save)
    await waitFor(() => expect(card(COMPANY).getByTestId('settings-tiers-applied')).toBeTruthy())
    expect(posts).toEqual([{ hierarchy: COMPANY, parent: 'work', child: 'personal', label: '会社', only: NO_ONLY }])
    expect(puts).toEqual([])
    expect(card(COMPANY).getByTestId('settings-tiers-applied').textContent)
      .toBe('今あるタブ: 書き換えた 2・もう同じ 3・固定で残した 1・書かずに残した 4・作業中で飛ばした 0上書きして消した個別の段: 2')
    // the screen reads the settings again: the row that was overwritten is gone
    await waitFor(() => expect(screen.queryByTestId(`settings-tier-${CLIENT}`)).toBeNull())
  })

  it('does not take a hierarchy without the tab\'s account', async () => {
    backend(withTable({ ...WITH_HIERARCHY, tiers: { [COMPANY]: { ...HIERARCHY, parent: null } } }))
    await open()
    expect(card(COMPANY).getByTestId('settings-tier-save').disabled).toBe(true)
    expect(card(COMPANY).getByText('親の口座も選ぶと保存できます')).toBeTruthy()
  })

  it('offers the counts again for a hierarchy a tab was busy for, and sends the same body', async () => {
    backend(withTable(WITH_HIERARCHY), undefined, () => json({ ...SAVED, applied: { ...SAVED.applied, busy: 1 } }))
    await open()
    fireEvent.click(card(COMPANY).getByTestId('settings-tier-save'))
    fireEvent.click(await screen.findByTestId('settings-tiers-retry'))
    await waitFor(() => expect(posts).toHaveLength(2))
    expect(posts[1]).toEqual(posts[0])
  })

  it('adds a tier as a hierarchy with its name, and shows what that overwrote', async () => {
    backend(withTable(TABLE), undefined, () => json({ ...SAVED, hierarchy: CLIENT, label: 'client', removed_rows: 0 }),
      withTable({ ...TABLE, tiers: { ...TABLE.tiers, [CLIENT]: { ...SINGLE, hierarchy: true } } }))
    await open()
    const add = card('add')
    choose(add.getByTestId('settings-tier-add-tier'), CLIENT)
    expect([...add.getByTestId('settings-tier-add-kind').options].map(o => o.textContent))
      .toEqual(['個別の段として足す', '階層として足す'])
    expect(add.queryByText('この階層の中で個別に決めた段は、この値で上書きされます')).toBeNull()
    choose(add.getByTestId('settings-tier-add-kind'), 'hierarchy')
    expect(add.getByTestId('settings-tier-add-save').textContent).toBe('足す (中の段も全部これにする)')
    expect(add.getByText('この階層の中で個別に決めた段は、この値で上書きされます')).toBeTruthy()
    choose(add.getByTestId('settings-tier-add-parent'), 'work')
    fireEvent.click(add.getByTestId('settings-tier-add-save'))
    await waitFor(() => expect(posts).toEqual([{ hierarchy: CLIENT, parent: 'work', child: 'personal', label: 'client' }]))
    await waitFor(() => expect(card(CLIENT).getByText('clientの階層')).toBeTruthy())
    expect(puts).toEqual([])
  })

  it('removes a hierarchy row like any row, with the update of PUT /settings', async () => {
    backend(withTable(WITH_HIERARCHY), () => json(withTable({ ...WITH_HIERARCHY, tiers: { [CLIENT]: SINGLE } },
      { tier_accounts_applied: COUNTS })))
    await open()
    expect(card(COMPANY).getByTestId('settings-tier-remove').textContent).toBe('階層を消す')
    fireEvent.click(card(COMPANY).getByTestId('settings-tier-remove'))
    await waitFor(() => expect(puts).toEqual([{ tier_accounts: { tiers: { [COMPANY]: null } } }]))
    expect(posts).toEqual([])
  })

  it('shows why the backend refused a hierarchy, and no counts', async () => {
    backend(withTable(WITH_HIERARCHY), undefined,
      () => json({ detail: { code: 'settings_rejected', params: { reasons: ['no such account'] } } }, 400))
    await open()
    fireEvent.click(card('default').getByTestId('settings-tier-save'))
    await waitFor(() => expect(card('default').getByText('no such account')).toBeTruthy())
    expect(screen.queryByTestId('settings-tiers-applied')).toBeNull()
  })

  it('shows why the backend refused a write, and no counts', async () => {
    backend(withTable(TABLE), () => json({ detail: { code: 'settings_rejected', params: { reasons: ['no such account'] } } }, 400))
    await open()
    openDefaults(COMPANY)
    choose(card(COMPANY).getByTestId('settings-tier-child'), 'work')
    fireEvent.click(card(COMPANY).getByTestId('settings-tier-save'))
    await waitFor(() => expect(card(COMPANY).getByText('no such account')).toBeTruthy())
    expect(screen.queryByTestId('settings-tiers-applied')).toBeNull()
  })
})

describe('only: the default, or one account only', () => {
  const only = (row, onlyOf) => ({ ...row, only: onlyOf })
  const WITH_ONLY = { ...TABLE, default: { parent: 'personal', child: 'personal' },
    tiers: { [COMPANY]: only(TABLE.tiers[COMPANY], { child: 'personal' }) } }

  it('starts each card from the only the row has, and names the default value beside "default"', async () => {
    backend(withTable(WITH_ONLY))
    await open()
    expect(card(COMPANY).getByTestId('settings-tier-only-parent').value).toBe('')
    expect(card(COMPANY).getByTestId('settings-tier-only-child').value).toBe('personal')
    expect(card('default').getByTestId('settings-tier-only-parent').selectedOptions[0].textContent).toBe('既定 (個人)')
  })

  it('sends the choices of both sides every time: an account where one is chosen, null where it is the default', async () => {
    const saved = { ...WITH_ONLY, tiers: { [COMPANY]: only(TABLE.tiers[COMPANY], { parent: 'personal' }) } }
    backend(withTable(WITH_ONLY), () => json(withTable(saved, { tier_accounts_applied: COUNTS })))
    await open()
    choose(card(COMPANY).getByTestId('settings-tier-only-child'), '')
    choose(card(COMPANY).getByTestId('settings-tier-only-parent'), 'personal')
    fireEvent.click(card(COMPANY).getByTestId('settings-tier-save'))
    await waitFor(() => expect(puts).toHaveLength(1))
    expect(puts[0].tier_accounts.tiers[COMPANY]).toEqual({ label: '会社の段', parent: 'work', child: 'personal',
      only: { parent: 'personal', child: null } })
  })

  it('writes a hierarchy with both sides of its only, and a default card with an only parent needs no default value', async () => {
    backend(withTable(WITH_HIERARCHY))
    await open()
    choose(card(COMPANY).getByTestId('settings-tier-only-child'), 'work')
    fireEvent.click(card(COMPANY).getByTestId('settings-tier-save'))
    await waitFor(() => expect(posts).toHaveLength(1))
    expect(posts[0]).toEqual({ hierarchy: COMPANY, parent: 'work', child: 'personal', label: '会社',
      only: { parent: null, child: 'work' } })
    cleanup()
    vi.restoreAllMocks()
    backend(withTable(TABLE))
    await open()
    expect(card('default').getByTestId('settings-tier-save').disabled).toBe(true)          // no default parent yet
    choose(card('default').getByTestId('settings-tier-only-parent'), 'personal')
    expect(card('default').getByTestId('settings-tier-save').disabled).toBe(false)
    fireEvent.click(card('default').getByTestId('settings-tier-save'))
    await waitFor(() => expect(posts).toEqual([{ hierarchy: 'default', parent: 'personal', child: 'personal',
      only: { parent: 'personal', child: null } }]))
  })

  it('says, before saving, that an only parent is also the default value when the row has none', async () => {
    backend(withTable(TABLE))
    await open()
    expect(card('default').queryByTestId('settings-tier-writes-default')).toBeNull()
    choose(card('default').getByTestId('settings-tier-only-parent'), 'personal')
    expect(card('default').getByTestId('settings-tier-writes-default').textContent).toBe('既定の値も 個人 になります')
    choose(card('default').getByTestId('settings-tier-only-parent'), '')
    expect(card('default').queryByTestId('settings-tier-writes-default')).toBeNull()
    // a row that has its own default value says nothing
    choose(card(COMPANY).getByTestId('settings-tier-only-parent'), 'personal')
    expect(card(COMPANY).queryByTestId('settings-tier-writes-default')).toBeNull()
  })

  it('warns that an only parent loses the connectors of the account that falls back to it, and only then', async () => {
    backend(withTable(WITH_HIERARCHY))
    await open()
    expect(card(COMPANY).queryByTestId('settings-tier-only-parent-note')).toBeNull()
    choose(card(COMPANY).getByTestId('settings-tier-only-parent'), 'personal')
    expect(card(COMPANY).getByTestId('settings-tier-only-parent-note').textContent)
      .toBe('この階層の親はWorkの口座の connector を使えなくなります')
    choose(card(COMPANY).getByTestId('settings-tier-only-parent'), 'work')
    expect(card(COMPANY).queryByTestId('settings-tier-only-parent-note')).toBeNull()
  })

  it('opens the values of the row under a button, and shows them as they are', async () => {
    backend(withTable(WITH_ONLY))
    await open()
    const toggle = card(COMPANY).getByTestId('settings-tier-defaults-toggle')
    expect(toggle.textContent).toBe('既定の値を変える')
    fireEvent.click(toggle)
    expect(toggle.textContent).toBe('既定の値を閉じる')
    expect(card(COMPANY).getByTestId('settings-tier-parent').value).toBe('work')
    expect(card(COMPANY).getByTestId('settings-tier-child').value).toBe('personal')
    fireEvent.click(toggle)
    expect(card(COMPANY).queryByTestId('settings-tier-defaults')).toBeNull()
  })

  it('says, beside a pinned tab, the account it moves to at its next break once unpinned', async () => {
    const tabAccounts = { ses_p: { child_forced: null, unpin_to: 'personal' } }
    backend(withTable({ ...TABLE, tab_accounts: tabAccounts }))
    await open()
    expect(screen.getByTestId('settings-unpin-to').textContent).toBe('外すと、次の区切りで 個人 に移ります')
    cleanup()
    vi.restoreAllMocks()
    backend(withTable({ ...TABLE, tab_accounts: { ses_p: { child_forced: null, unpin_to: 'work' } } }))
    await open()
    expect(screen.queryByTestId('settings-unpin-to')).toBeNull()                       // it stays where it is
  })
})

