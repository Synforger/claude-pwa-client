// Golden path: the drawer lists each tab in the folder of its tier, and every name of the tier's path is a folder of
// its own, nested in the one above (`tiers/Agent Platform/tiers/Client` -> Agent Platform / Client, #501). Seed tabs
// started in different tiers (and one whose tier is not known), open the drawer, and assert the folders and what sits
// in them; a folder below the agent's starts folded, and folding one hides its tabs and says how many it holds.
// A tab keeps the name the user gave it, and its account label.

import { test, expect } from '@playwright/test'
import { openClient } from '../../helpers/pwa.js'

const TABS = [
  { sid: 'ses_e2etiernrm', title: 'Plain tab', tier: 'normal' },
  { sid: 'ses_e2etierprj', title: 'Named by the user', tier: 'tiers/Agent Platform' },
  { sid: 'ses_e2etiersub', title: 'Deep tab', tier: 'tiers/Agent Platform/tiers/Client' },
  { sid: 'ses_e2etierunk', title: 'Tier not known' },
]
const PROJECT = 'agent_e2e/Agent Platform'
const SUBPROJECT = `${PROJECT}/Client`

const row = (page, sid) => page.locator(`[data-testid=session-list-item][data-cpc-sid="${sid}"]`)
const folder = (page, key) => page.locator(`[data-testid=session-folder][data-cpc-folder="${key}"]`)

test.describe('golden: session-tier', () => {
  test('each tab sits in the folder of its project, and a folder folds', async ({ page, request }) => {
    for (const tab of TABS) {
      const res = await request.post('/debug/e2e/seed', { data: { agent_id: 'agent_e2e', account_id: 'e2e', jsonl_events: [], ...tab } })
      expect(res.ok()).toBeTruthy()
    }
    const listed = Object.fromEntries((await (await request.get('/sessions')).json()).map(s => [s.id, s.tier]))
    expect(listed).toMatchObject({
      ses_e2etiernrm: 'normal',
      ses_e2etierprj: 'tiers/Agent Platform',
      ses_e2etiersub: 'tiers/Agent Platform/tiers/Client',
      ses_e2etierunk: null,
    })

    await openClient(page, { sid: 'ses_e2etiernrm' })
    await page.locator('[data-testid=drawer-toggle]').click()
    await expect(page.locator('[data-testid=session-drawer]')).toBeVisible()

    await expect(folder(page, PROJECT)).toContainText('Agent Platform')
    await expect(folder(page, PROJECT)).toHaveAttribute('aria-expanded', 'false')
    await folder(page, PROJECT).click()
    // A subproject has a folder of its own inside its project's, folded, with the count of the tabs it holds.
    await expect(folder(page, SUBPROJECT)).toContainText('Client')
    await expect(folder(page, SUBPROJECT)).toHaveAttribute('aria-expanded', 'false')
    await expect(folder(page, SUBPROJECT)).toContainText('1')
    await expect(row(page, 'ses_e2etiersub')).toHaveCount(0)
    await folder(page, SUBPROJECT).click()
    await expect(folder(page, SUBPROJECT)).toHaveAttribute('aria-expanded', 'true')
    await expect(row(page, 'ses_e2etiersub')).toBeVisible()
    const order = await page.locator('[data-testid=session-folder], [data-testid=session-list-item]').evaluateAll(
      nodes => nodes.map(n => n.dataset.cpcFolder || n.dataset.cpcSid),
    )
    const at = id => order.indexOf(id)
    expect(at(PROJECT)).toBeLessThan(at('ses_e2etierprj'))
    // The tabs of a folder come before its subfolders, and a subfolder's tab comes under the subfolder's row.
    expect(at('ses_e2etierprj')).toBeLessThan(at(SUBPROJECT))
    expect(at(SUBPROJECT)).toBeLessThan(at('ses_e2etiersub'))
    // A tab in the agent's own folder (or whose tier is not known) stays before every folder.
    expect(at('ses_e2etiernrm')).toBeLessThan(at(PROJECT))
    expect(at('ses_e2etierunk')).toBeLessThan(at(PROJECT))
    // The account label stays, and the name of the tab is the one it was given.
    await expect(row(page, 'ses_e2etierprj')).toContainText('E2E')
    await expect(row(page, 'ses_e2etierprj').locator('.drawer-item-title')).toHaveText('Named by the user')
    if (process.env.CPC_E2E_SHOT) {
      await page.screenshot({ path: process.env.CPC_E2E_SHOT })
    }

    await folder(page, PROJECT).click()
    await expect(folder(page, PROJECT)).toHaveAttribute('aria-expanded', 'false')
    await expect(folder(page, PROJECT)).toContainText('2')
    await expect(row(page, 'ses_e2etierprj')).toHaveCount(0)
    await expect(row(page, 'ses_e2etiersub')).toHaveCount(0)
    await expect(row(page, 'ses_e2etiernrm')).toBeVisible()
    if (process.env.CPC_E2E_SHOT_FOLDED) {
      await page.screenshot({ path: process.env.CPC_E2E_SHOT_FOLDED })
    }
  })
})
