// Golden path: the topbar in its most crowded form still fits a phone. Every button it can show is there at once:
// ⭐, 📋, 📑 (a plan waits for approval), 🔐 (a permission window is open), 🖥 (screen sharing is
// set up) and 🧩. The rightmost button must stay on the screen at 375 and 390 px, the widths of the phones the screen
// is used on.
//
// The plan and the permission window are put into the tab's status through the e2e doors, screen sharing through the
// e2e localStorage switch.

import { test, expect } from '@playwright/test'
import { seedSession } from '../../helpers/fixture.js'
import { openClient } from '../../helpers/pwa.js'

const SID = 'ses_e2echatgld'
const PHONE_WIDTHS = [375, 390]

test.describe('golden: topbar', () => {
  test('the most crowded topbar keeps every button on a phone screen', async ({ page, request }, testInfo) => {
    await seedSession(request, 'e2e-chat-golden')
    await openClient(page, { sid: SID })
    await page.evaluate(() => localStorage.setItem('cpc_e2e_moonlight', '1'))
    await page.reload({ waitUntil: 'domcontentloaded' })

    try {
      const plan = await request.post(`/debug/e2e/inject-pending-plan/${SID}`, {
        data: { plan: 'do step A', tool_use_id: 'tool_plan_topbar', choices: [{ key: '1', label: 'auto-accept' }] },
      })
      expect(plan.status()).toBe(200)
      const permission = await request.post(`/debug/e2e/inject-pending-permission/${SID}`, {
        data: { number: 1, input: { command: 'ls' } },
      })
      expect(permission.status()).toBe(200)

      await expect(page.locator('[data-testid=plan-approval-open-button]')).toBeVisible({ timeout: 15_000 })
      await expect(page.locator('[data-testid=permission-window-open-button]')).toBeVisible()
      await expect(page.locator('[data-testid=screenshare-toggle]')).toBeVisible()

      for (const width of PHONE_WIDTHS) {
        await page.setViewportSize({ width, height: 844 })
        const bar = page.locator('header.topbar')
        const { client, scroll } = await bar.evaluate(el => ({ client: el.clientWidth, scroll: el.scrollWidth }))
        await page.screenshot({ path: testInfo.outputPath(`topbar-crowded-${width}.png`) })
        expect(scroll, `the topbar needs ${scroll} px at ${width} px`).toBeLessThanOrEqual(client)
        const last = await bar.locator(':scope > *').last().boundingBox()
        expect(last.x + last.width).toBeLessThanOrEqual(width)
      }
    } finally {
      await seedSession(request, 'e2e-chat-golden')   // seeding the tab again drops the plan and the window it was given
    }
  })
})
