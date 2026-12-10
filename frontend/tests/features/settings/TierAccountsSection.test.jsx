// @vitest-environment jsdom
//
// The settings screen's accounts by tier: the rows it shows, adding and removing a row, and the counts a write
// answers with. The backend is a stub of fetch.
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
  tiers: { [COMPANY]: { label: '会社の段', parent: 'work', child: 'personal' } },
  tab_marks: { ses_company: COMPANY, ses_client: CLIENT, ses_client2: CLIENT },
}
const SESSIONS = [
  { id: 'ses_company', title: 'C', tier: 'projects/company' },
  { id: 'ses_client', title: 'A', tier: 'projects/AP/subprojects/client' },
  { id: 'ses_client2', title: 'B', tier: 'projects/AP/subprojects/client' },
]
const COUNTS = { rewritten: 2, unchanged: 3, pinned: 1, busy: 0 }

const json = (body, status = 200) => new Response(JSON.stringify(body), { status })
const withTable = (table, extra = {}) => ({ ...VIEW, tier_accounts: table, ...extra })

let puts
/** `answer(update)` → the response of PUT /settings. */
function backend(view, answer = () => json(withTable(TABLE, { tier_accounts_applied: COUNTS }))) {
  puts = []
  vi.spyOn(globalThis, 'fetch').mockImplementation(async (url, options = {}) => {
    const path = new URL(String(url), 'http://localhost').pathname
    const method = options.method || 'GET'
    if (path === '/settings' && method === 'GET') return json(view)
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
  it('sit under the accounts: every other tier first, then each row with its name, tier and accounts', async () => {
    backend(withTable(TABLE))
    await open()
    const section = screen.getByTestId('settings-tiers')
    expect(screen.getByTestId('settings-accounts').nextElementSibling).toBe(section)
    expect(card('default').getByText('個人の段 (ほかの全部)')).toBeTruthy()
    expect(card('default').getByTestId('settings-tier-parent').value).toBe('')
    expect(card('default').getByTestId('settings-tier-child').value).toBe('personal')
    expect(card('default').queryByTestId('settings-tier-remove')).toBeNull()
    expect(card(COMPANY).getByTestId('settings-tier-label').value).toBe('会社の段')
    expect(card(COMPANY).getByTestId('settings-tier-parent').value).toBe('work')
    expect(card(COMPANY).getByTestId('settings-tier-child').value).toBe('personal')
    expect(section.textContent).toContain('段: projects/company')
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
    choose(card(COMPANY).getByTestId('settings-tier-child'), 'work')
    fireEvent.click(save)
    await waitFor(() => expect(card(COMPANY).getByTestId('settings-tiers-applied')).toBeTruthy())
    expect(puts).toEqual([{ tier_accounts: { tiers: { [COMPANY]: { label: '会社', parent: 'work', child: 'work' } } } }])
    expect(card(COMPANY).getByTestId('settings-tiers-applied').textContent)
      .toBe('今あるタブ: 書き換えた 2・もう同じ 3・固定で残した 1・作業中で飛ばした 0')
    expect(screen.queryByTestId('settings-tiers-retry')).toBeNull()
  })

  it('offers to write again when a tab was busy, and sends the same update', async () => {
    backend(withTable(TABLE), () => json(withTable(TABLE, { tier_accounts_applied: { ...COUNTS, busy: 1 } })))
    await open()
    choose(card(COMPANY).getByTestId('settings-tier-child'), 'work')
    fireEvent.click(card(COMPANY).getByTestId('settings-tier-save'))
    fireEvent.click(await screen.findByTestId('settings-tiers-retry'))
    await waitFor(() => expect(puts).toHaveLength(2))
    expect(puts[1]).toEqual(puts[0])
  })

  it('takes the accounts of every other tier only together with the parent one', async () => {
    backend(withTable(TABLE))
    await open()
    choose(card('default').getByTestId('settings-tier-child'), 'work')
    expect(card('default').getByTestId('settings-tier-save').disabled).toBe(true)
    expect(card('default').getByText('親の口座も選ぶと保存できます')).toBeTruthy()
    choose(card('default').getByTestId('settings-tier-parent'), 'personal')
    fireEvent.click(card('default').getByTestId('settings-tier-save'))
    await waitFor(() => expect(puts).toEqual([{ tier_accounts: { default: { parent: 'personal', child: 'work' } } }]))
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
    expect([...tiers.options].map(o => o.textContent)).toEqual(['段を選ぶ', 'projects/AP/subprojects/client'])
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

  it('shows why the backend refused a write, and no counts', async () => {
    backend(withTable(TABLE), () => json({ detail: { code: 'settings_rejected', params: { reasons: ['no such account'] } } }, 400))
    await open()
    choose(card(COMPANY).getByTestId('settings-tier-child'), 'work')
    fireEvent.click(card(COMPANY).getByTestId('settings-tier-save'))
    await waitFor(() => expect(card(COMPANY).getByText('no such account')).toBeTruthy())
    expect(screen.queryByTestId('settings-tiers-applied')).toBeNull()
  })
})
