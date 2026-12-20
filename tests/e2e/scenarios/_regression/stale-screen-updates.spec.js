// Regression: a screen that was left open kept running the build it was opened with.
// A new build only reached it on the next cold start, or when "Update app" was pressed.
// A screen that notices a new build while it is in front waits, and moves when it goes to the background:
// a reload is a black screen, so it is never done in front of the operator.

import { test, expect } from '@playwright/test'
import { seedSession } from '../../helpers/fixture.js'
import { openClient } from '../../helpers/pwa.js'
import { redeploy, restoreDeploy } from '../../helpers/redeploy.js'
import { setVisibility } from '../../helpers/page-visibility.js'
import { swRecords } from '../../helpers/sw-log.js'

const SID = 'ses_e2echatgld'

// 1x1 transparent PNG.
const TINY_PNG_B64 =
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4XmNgYGBgAAAABQABh6FO1AAAAABJRU5ErkJggg=='

// The build a screen is running, read off the entry script it loaded
// (null while the page is in the middle of loading again).
function runningBuild(page) {
  return page.evaluate(() => {
    const entry = document.querySelector('script[type=module][src*="/assets/index-"]')
    return entry ? entry.getAttribute('src') : null
  }).catch(() => null)
}

// The app goes to the background and comes back.
async function backgroundAndReturn(page) {
  await setVisibility(page, 'hidden')
  await setVisibility(page, 'visible')
}

// The screen has noticed a new build and waits to move (it tells the backend so).
const waitForPending = (pendingBefore) =>
  expect.poll(() => swRecords('update:pending').length, { timeout: 20_000 }).toBeGreaterThan(pendingBefore)

async function waitForServiceWorker(page) {
  await page.evaluate(() => navigator.serviceWorker.ready.then(() => true))
  await expect.poll(() => page.evaluate(() => !!navigator.serviceWorker.controller)).toBe(true)
}

test.describe('regression: an open screen moves to a newly deployed build', () => {
  test.afterEach(() => restoreDeploy())

  test('coming back to the foreground picks up the new build and keeps the half-typed message', async ({ page, request }) => {
    await seedSession(request, 'e2e-chat-golden')
    await openClient(page, { sid: SID })
    await waitForServiceWorker(page)
    const before = await runningBuild(page)
    expect(before).toBeTruthy()

    await page.locator('[data-testid=chat-input]').fill('half-typed, not sent yet')
    const pendingBefore = swRecords('update:pending').length
    const reloadsBefore = swRecords('update:reload').length
    redeploy('r2')
    // Nothing navigates: the screen is simply left open, goes to the background, comes back.
    await backgroundAndReturn(page)

    // In front, it notices the new build and waits: it does not reload while it is seen.
    await waitForPending(pendingBefore)
    await page.waitForTimeout(1000)
    expect(await runningBuild(page)).toBe(before)
    expect(swRecords('update:reload').length).toBe(reloadsBefore)

    // Going to the background is what moves it.
    await setVisibility(page, 'hidden')
    await expect.poll(() => runningBuild(page), { timeout: 20_000 }).toContain('_r2')
    await expect.poll(() => swRecords('update:reload').at(-1) ?? '').toContain('"when": "hidden"')
    await page.locator('[data-testid=chat-input]').waitFor({ state: 'visible' })
    await expect(page.locator('[data-testid=chat-input]')).toHaveValue('half-typed, not sent yet')
  })

  test('a new build waits while an attachment is picked but not sent, and arrives once it is gone', async ({ page, request }) => {
    await seedSession(request, 'e2e-chat-golden')
    await openClient(page, { sid: SID })
    await waitForServiceWorker(page)
    const before = await runningBuild(page)

    // Pick a file and leave it unsent.
    const chooser = page.waitForEvent('filechooser')
    await page.locator('[data-testid=more-menu-toggle]').click()
    await page.locator('[data-testid=more-menu-file-attach]').click()
    await (await chooser).setFiles({ name: 'tiny.png', mimeType: 'image/png', buffer: Buffer.from(TINY_PNG_B64, 'base64') })
    await expect(page.locator('[data-testid=attachments-bar]')).toBeVisible()

    // Count the moments a new service worker takes over (the moment the screen used to reload).
    await page.evaluate(() => {
      window.__takeovers = 0
      navigator.serviceWorker.addEventListener('controllerchange', () => { window.__takeovers += 1 })
    })
    const pendingBefore = swRecords('update:pending').length
    redeploy('r2')
    await backgroundAndReturn(page)

    // The new build has taken over and the screen waits for it.
    await expect.poll(() => page.evaluate(() => window.__takeovers).catch(() => null), { timeout: 20_000 }).toBe(1)
    await waitForPending(pendingBefore)

    // In the background it would move, but the file is not sent: it stays the same page with the file on it.
    await setVisibility(page, 'hidden')
    await page.waitForTimeout(1000)
    expect(await runningBuild(page)).toBe(before)
    await expect(page.locator('[data-testid=attachments-bar]')).toBeVisible()

    // Taking the file off in front of the operator does not move it either: it is seen.
    await setVisibility(page, 'visible')
    await page.locator('.attach-remove').click()
    await page.waitForTimeout(1000)
    expect(await runningBuild(page)).toBe(before)

    // The next time it goes to the background it moves to the new build.
    await setVisibility(page, 'hidden')
    await expect.poll(() => runningBuild(page), { timeout: 20_000 }).toContain('_r2')
  })

  test('a part loaded on demand still opens on a screen one build behind', async ({ page, request }) => {
    await seedSession(request, 'e2e-chat-golden')
    await openClient(page, { sid: SID })
    await waitForServiceWorker(page)
    const before = await runningBuild(page)

    // A deploy keeps the files of the build it replaces, so the drawer (not loaded
    // yet on this screen) can still be fetched under its old name.
    redeploy('r2')
    await page.locator('.hamburger').click()
    await expect(page.locator('.drawer-global-menu')).toBeVisible({ timeout: 10_000 })
    expect(await runningBuild(page)).toBe(before)
  })

  test('when the files of its build are gone, the screen moves itself to the new build', async ({ page, request }) => {
    await seedSession(request, 'e2e-chat-golden')
    await openClient(page, { sid: SID })
    await waitForServiceWorker(page)

    // Two deploys later the old files no longer exist: opening the drawer fails to
    // load, and the screen answers by refreshing itself onto the current build.
    redeploy('r3', { keepOld: false })
    await page.locator('.hamburger').click()
    await expect.poll(() => runningBuild(page), { timeout: 30_000 }).toContain('_r3')

    // On the new build the same press works.
    await page.locator('[data-testid=chat-input]').waitFor({ state: 'visible' })
    await page.locator('.hamburger').click()
    await expect(page.locator('.drawer-global-menu')).toBeVisible({ timeout: 10_000 })
  })

  test('the settings screen shows which build the screen is running', async ({ page, request }) => {
    await seedSession(request, 'e2e-chat-golden')
    await openClient(page, { sid: SID })
    const entry = await runningBuild(page)
    const id = /index-(.+)\.js$/.exec(entry)[1]

    await page.locator('.hamburger').click()
    await page.locator('.drawer-global-menu').click()
    await page.locator('[data-testid=open-settings]').click()
    await expect(page.locator('[data-testid=running-build]')).toHaveText(`build ${id}`)
  })
})
