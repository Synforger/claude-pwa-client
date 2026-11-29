// Golden path: the list keeps the tabs the operator does not work in under one folder, "Other", at the bottom.
//
// A backend of its own runs with two API tabs (`CPC_E2E_API_TABS=1`) and an agent a program asks (`ask: true`) beside
// the two agents of every test backend, each with the tab it starts with. The list opens with "Other" last and folded,
// holding the API tabs and the asked agent's tab. A tab is moved in from its ⋯ menu, is still there after a reload, and
// is moved back.
import { resolve } from 'node:path'
import { test, expect } from '@playwright/test'
import { PeerBackend } from '../../helpers/peer-backends.js'
import { keepDrawerOverlaid } from '../../helpers/pwa.js'

const PORT = 18874
const ASKED = 'agent_e2e_asked'

test.describe('golden: drawer-other', () => {
  let backend

  test.beforeAll(async () => {
    backend = new PeerBackend({ name: 'drawer-other', port: PORT })
    const cwd = resolve(backend.runtimeDir, 'agent')
    backend.extraEnv = {
      CPC_E2E_API_TABS: '1',
      CPC_E2E_AGENTS: JSON.stringify({ [ASKED]: { cwd, model: 'Opus', display_name: 'E2E Asked Agent', ask: true } }),
    }
    await backend.start()
  })

  test.afterAll(async () => {
    await backend?.stop()
  })

  const tabs = async () => (await backend.api.get('/sessions')).json()

  test('lists "Other" last and folded, and moves a tab into it and back', async ({ page }) => {
    const listed = await tabs()
    const desk = listed.find(s => s.agent_id === 'agent_e2e' && s.kind !== 'api').id
    const asked = listed.find(s => s.agent_id === ASKED).id
    const row = sid => page.locator(`[data-testid=session-list-item][data-cpc-sid="${sid}"]`)
    const other = page.locator('[data-testid=session-folder][data-cpc-folder="~other"]')
    // The rows of the list from the top, by the folder's key or the tab's id
    const order = () => page.locator('[data-testid=session-folder], [data-testid=session-list-item]').evaluateAll(
      nodes => nodes.map(n => n.dataset.cpcFolder || n.dataset.cpcSid))
    const isInOther = async sid => {
      const rows = await order()
      return rows.indexOf(sid) > rows.indexOf('~other')
    }
    const openList = async () => {
      await page.locator('[data-testid=chat-input]').waitFor({ state: 'visible', timeout: 20_000 })
      await page.locator('[data-testid=drawer-toggle]').click()
      await expect(page.locator('[data-testid=session-drawer]')).toBeVisible()
    }
    const move = async (sid, wording) => {
      await row(sid).locator('.drawer-item-menu').click()
      const entry = page.locator('[data-testid=session-list-other-toggle]')
      await expect(entry).toHaveText(wording)
      await entry.click()
    }

    await keepDrawerOverlaid(page)
    await page.goto(`${backend.baseURL}/?ses=${desk}`, { waitUntil: 'domcontentloaded' })
    await openList()

    await expect(other).toHaveAttribute('aria-expanded', 'false')
    await expect(other.locator('.drawer-folder-name')).toHaveText('Other')
    await expect(other.locator('.drawer-item-hidden')).toHaveText('3')
    await expect(row(desk)).toBeVisible()
    await expect(row(asked)).toHaveCount(0)
    await expect(row('api_support-bot')).toHaveCount(0)
    expect((await order()).at(-1)).toBe('~other')
    await page.screenshot({ path: test.info().outputPath('other-folded.png') })

    await other.click()
    for (const sid of [asked, 'api_support-bot', 'api_g-trip']) {
      await expect(row(sid)).toBeVisible()
      expect(await isInOther(sid)).toBe(true)
    }

    await move(desk, 'Move to Other')
    await expect.poll(() => isInOther(desk)).toBe(true)
    await expect.poll(async () => (await tabs()).find(s => s.id === desk).list_in_other).toBe(true)
    await page.screenshot({ path: test.info().outputPath('other-moved-in.png') })

    // Where the tab is comes from the backend, and the folder stays open on this device.
    await page.reload({ waitUntil: 'domcontentloaded' })
    await openList()
    await expect(other).toHaveAttribute('aria-expanded', 'true')
    await expect(row(desk)).toBeVisible()
    expect(await isInOther(desk)).toBe(true)

    await move(desk, 'Move back up')
    await expect.poll(() => isInOther(desk)).toBe(false)
    // The operator's choice also takes a tab out that is in "Other" by what it is.
    await move(asked, 'Move back up')
    await expect.poll(() => isInOther(asked)).toBe(false)
    await expect.poll(async () => (await tabs()).find(s => s.id === asked).list_in_other).toBe(false)
  })
})
