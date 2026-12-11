// Golden path: the calendar of a tab's tier on the ticket list. On a wide screen it stands to the right of the list, with
// three days by the hour from today or the week as a list; on a narrow one 📅 puts it in the list's place. A tab whose tier
// has no calendar says so in one line.
//
// The test backend has one calendar, of the tier `tiers/e2e-calendar` (helpers/run-backend.mjs); the requests to Google are
// answered with sample events (helpers/e2e_backend.py). The tier, the key and the events go through the backend as in
// production.

import { test, expect } from '@playwright/test'
import { openClient } from '../../helpers/pwa.js'

const WITH_CALENDAR = { sid: 'ses_e2ecalendar', title: 'calendar tier', tier: 'tiers/e2e-calendar/tiers/below' }
const WITHOUT = { sid: 'ses_e2enocalendar', title: 'another tier', tier: 'tiers/e2e-other' }
const WIDE = { width: 1280, height: 800 }
const NARROW = { width: 390, height: 844 }

test.use({ locale: 'ja-JP' })

async function openTicketList(page, { sid }, viewport) {
  await page.setViewportSize(viewport)
  await openClient(page, { sid })
  await page.locator('[data-testid=tickets-open-button]').click()
  await expect(page.locator('[data-testid=ticket-drawer]')).toBeVisible()
}

test.describe('golden: the calendar on the ticket list', () => {
  test.beforeAll(async ({ request }) => {
    for (const tab of [WITH_CALENDAR, WITHOUT]) {
      const res = await request.post('/debug/e2e/seed', {
        data: { ...tab, agent_id: 'agent_e2e', account_id: 'e2e', notify_mode: 'both', jsonl_events: [] },
      })
      expect(res.ok()).toBeTruthy()
    }
  })

  test.afterAll(async ({ request }) => {
    for (const { sid } of [WITH_CALENDAR, WITHOUT]) await request.delete(`/sessions/${sid}`)
  })

  test('stands beside the list on a wide screen and takes its place through 📅 on a narrow one', async ({ page }) => {
    await openTicketList(page, WITH_CALENDAR, WIDE)
    const panel = page.locator('[data-testid=calendar-panel]')
    const list = page.locator('[data-testid=ticket-drawer] .ticket-list')
    const event = panel.locator('.fc-event', { hasText: '設計レビュー (見本)' })
    await expect(event).toBeVisible()
    await expect(panel.locator('.fc-timegrid-col[data-date]')).toHaveCount(3)
    const [listBox, panelBox] = [await list.boundingBox(), await panel.boundingBox()]
    expect(panelBox.x).toBeGreaterThanOrEqual(listBox.x + listBox.width - 1)
    expect(panelBox.width).toBeGreaterThanOrEqual(500)
    expect(panelBox.width).toBeLessThanOrEqual(600)
    await expect(page.locator('[data-testid=ticket-calendar-toggle]')).toHaveCount(0)

    await panel.locator('.fc-listWeek-button').click()
    await expect(panel.locator('.fc-list-event', { hasText: '設計レビュー (見本)' })).toBeVisible()

    await page.setViewportSize(NARROW)
    await expect(panel).toHaveCount(0)
    await expect(list).toBeVisible()
    await page.locator('[data-testid=ticket-calendar-toggle]').click()
    await expect(event).toBeVisible()
    await expect(list).toHaveCount(0)
    expect((await panel.boundingBox()).width).toBeLessThanOrEqual(NARROW.width)
  })

  test('says in one line that the tier of the tab has no calendar connected', async ({ page }) => {
    await openTicketList(page, WITHOUT, WIDE)
    await expect(page.locator('[data-testid=calendar-unconnected]')).toHaveText('この段の暦はまだ繋がっていません')
    await expect(page.locator('.fc')).toHaveCount(0)
  })
})
