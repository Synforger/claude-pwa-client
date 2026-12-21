// Golden path: one machine's screen reads the other machine's Deck. Two real backends run (helpers/peer-backends.js), `home` (the one the screen is open on) and
// `company`, and each keeps a notebook of the same name `e2e`; `company` keeps a second notebook inside a boundary. "Your turn" puts the rows of `company` among
// those of `home` in one order, each with a small tag of its machine, and "Open there ›" in the place of "Talk ›"; the task table puts the books of `company` under those of
// `home`, read only; the rows of the notebook inside the boundary are on no screen of `home`. When `company` stops, its rows are gone and the screen says why in one line.
// The screens are pictures of 1280 and 390 px; with `CPC_DECK_PICTURES` set they are also written to that folder.
import { copyFileSync, mkdirSync } from 'node:fs'
import { resolve } from 'node:path'
import { test, expect } from '@playwright/test'
import { seedSession } from '../../helpers/fixture.js'
import { findOverflows } from '../../helpers/overflow.js'
import { PeerBackend } from '../../helpers/peer-backends.js'
import { openClient, openDeck } from '../../helpers/pwa.js'
import { BOOK, fillBook, fillBoundaryBook } from '../../helpers/two-machines-deck.js'

const PORT_HOME = 18867
const PORT_COMPANY = 18868
const SID = 'ses_e2echatgld'
// the name each machine's settings give it (`machine_display_name`): the other machine's screen writes it, in the place of the name of the host the backend runs on
const COMPANY_SHOWN = '会社の Mac'
const WIDTHS = [1280, 390]
const HEIGHT = 844
const PICTURES = process.env.CPC_DECK_PICTURES

const byId = (page, testid) => page.locator(`[data-testid=${testid}]`)

test.describe('golden: the other machine\'s Deck on one screen', () => {
  test.use({ locale: 'ja-JP' })
  let home
  let company

  test.beforeAll(async () => {
    home = new PeerBackend({ name: 'deck-home', port: PORT_HOME, peers: [{ name: 'company', port: PORT_COMPANY }], checkIntervalSec: 300,
      extraEnv: { CPC_E2E_MACHINE_DISPLAY_NAME: '自宅の Mac' } })
    company = new PeerBackend({ name: 'deck-company', port: PORT_COMPANY, peers: [{ name: 'home', port: PORT_HOME }], checkIntervalSec: 300,
      extraEnv: { CPC_E2E_MACHINE_DISPLAY_NAME: COMPANY_SHOWN } })
    await Promise.all([home.start(), company.start()])
    await seedSession(home.api, 'e2e-chat-golden')
    await seedSession(company.api, 'e2e-chat-golden')
    fillBook(home, { label: '自宅', tab: SID })
    fillBook(company, { label: '会社', tab: SID })
    fillBoundaryBook(company, { label: '会社の境界', tab: SID })
  })

  test.afterAll(async () => {
    await Promise.all([home?.stop(), company?.stop()])
  })

  async function open(browser, width, seat, options = {}) {
    const context = await browser.newContext({ baseURL: home.baseURL, locale: 'ja-JP', viewport: { width, height: HEIGHT }, ...options })
    const page = await context.newPage()
    await openClient(page, { sid: SID })
    await openDeck(page)
    await byId(page, `deck-nav-${seat}`).click()
    return { page, context }
  }

  // The table has the handles of the hand's order only while its first order is the hand's: the face takes the orders it opens with out and puts the hand's in.
  async function byHandOrder(page) {
    await byId(page, 'deck-task-display').click()
    const remove = byId(page, 'deck-view-sort-remove')
    while ((await remove.count()) > 0) await remove.first().click()
    await byId(page, 'deck-view-sort-add').selectOption('hand')
    await byId(page, 'deck-task-display').click()
  }

  async function picture(page, testInfo, name, width) {
    const file = testInfo.outputPath(`${name}-${width}.png`)
    await page.screenshot({ path: file })
    if (PICTURES) {
      mkdirSync(PICTURES, { recursive: true })
      copyFileSync(file, resolve(PICTURES, `${name}-${width}.png`))
    }
    expect(await findOverflows(page), `what sticks out of its frame in ${name} at ${width} px`).toEqual([])
  }

  for (const width of WIDTHS) {
    test(`your turn has the rows of both machines, the other's with its tag and "Open there", read only, at ${width} px`, async ({ browser }, testInfo) => {
      const { page, context } = await open(browser, width, 'your_turn')
      await expect(page.locator('[data-testid=deck-row][data-machine=company]').first()).toBeVisible()
      const rows = page.locator('[data-testid=deck-row]')
      const titles = await rows.evaluateAll((nodes) => nodes.map((node) => [node.dataset.machine ?? 'home', node.querySelector('[data-testid=deck-row-title]').textContent]))
      expect(titles.filter(([machine]) => machine === 'company').map(([, title]) => title).every((title) => title.startsWith('会社'))).toBe(true)
      expect(titles.filter(([machine]) => machine === 'home').map(([, title]) => title).every((title) => title.startsWith('自宅'))).toBe(true)
      expect(titles.filter(([machine]) => machine === 'company')).toHaveLength(titles.filter(([machine]) => machine === 'home').length)
      const theirs = page.locator('[data-testid=deck-row][data-machine=company]').first()
      await expect(theirs.locator('[data-testid=deck-row-machine]')).toHaveText(COMPANY_SHOWN)
      await expect(theirs.locator('[data-testid=deck-row-go]')).toHaveCount(0)
      const there = theirs.locator('[data-testid=deck-row-talk-there]')
      await expect(there).toHaveText('会話へ ›')
      await expect(there).toHaveAttribute('href', new RegExp(`^http://127\\.0\\.0\\.1:${PORT_COMPANY}/\\?deck=talk&book=${BOOK}&id=\\d+&title=`))
      await expect(there).toHaveAttribute('target', '_blank')
      const own = page.locator('[data-testid=deck-row]:not([data-machine])').first()
      await expect(own.locator('[data-testid=deck-row-go]')).toHaveText('会話へ ›')
      await expect(own.locator('[data-testid=deck-row-machine]')).toHaveCount(0)
      await theirs.locator('[data-testid=deck-row-toggle]').click()
      await expect(theirs.locator('[data-testid=deck-row-drawer]')).toBeVisible()
      await expect(theirs.locator('[data-testid=deck-decide]')).toHaveCount(0)
      expect(await byId(page, 'deck-your-turn').innerText(), 'a notebook inside a boundary is on no screen of the other machine').not.toContain('会社の境界')
      await picture(page, testInfo, 'your-turn-two-machines', width)
      await context.close()
    })

    test(`the table has the other machine's books under its own, read only, at ${width} px`, async ({ browser }, testInfo) => {
      const { page, context } = await open(browser, width, 'tasks')
      await byHandOrder(page)
      const theirs = page.locator('[data-testid=deck-table-section][data-machine=company]')
      await expect(theirs).toHaveCount(1)
      await expect(theirs.locator('[data-testid=deck-table-machine]')).toHaveText(COMPANY_SHOWN)
      await expect(theirs.locator('[data-testid=deck-table-open]', { hasText: '会社のタスク' })).toHaveCount(1)
      await expect(theirs.locator('[data-testid=deck-table-handle]')).toHaveCount(0)
      await expect(theirs.locator('[data-testid=deck-goal-close-open]')).toHaveCount(0)
      await expect(page.locator('[data-testid=deck-table-section]:not([data-machine])').first().locator('[data-testid=deck-table-handle]').first()).toBeVisible()
      expect(await byId(page, 'deck-table-pane').innerText(), 'a notebook inside a boundary is on no screen of the other machine').not.toContain('会社の境界')
      await picture(page, testInfo, 'table-two-machines', width)
      await context.close()
    })
  }

  test('a machine whose tailnet record says it sleeps is one line with the time it was last seen and none of its rows', async ({ browser }, testInfo) => {
    // In WebKit the app's service worker answers the screen's requests itself and a route of the page does not see them, so the
    // made answer reached no screen there: the worker is blocked for it (as in permission-window and deck-sheet)
    const { page, context } = await open(browser, 1280, 'your_turn', { serviceWorkers: 'block' })
    await page.route('**/deck/operator/your-turn**', async (route) => {
      const real = await (await route.fetch()).json()
      const own = real.open.filter((entry) => !entry.item.machine)
      await route.fulfill({ json: { ...real, open: own, peer_unreachable: ['company'], peer_down: { company: { reason: 'asleep', last_seen: '2026-12-20T03:12:00' } } } })
    })
    await page.reload()
    await openDeck(page)
    await byId(page, 'deck-nav-your_turn').click()
    await expect(byId(page, 'deck-peer-down-line')).toHaveText(`${COMPANY_SHOWN} は眠り (最後に見た 03:12)`)
    await expect(page.locator('[data-testid=deck-row][data-machine]')).toHaveCount(0)
    await picture(page, testInfo, 'your-turn-peer-asleep', 1280)
    await context.close()
  })

  for (const width of WIDTHS) {
    test(`when the other machine stops its rows are gone and one line says its backend is stopped, at ${width} px`, async ({ browser }, testInfo) => {
      await company.stop()
      const { page, context } = await open(browser, width, 'your_turn')
      await expect(byId(page, 'deck-peer-down-line')).toHaveText('company の backend が止まっています')
      await expect(page.locator('[data-testid=deck-row][data-machine]')).toHaveCount(0)
      await expect(page.locator('[data-testid=deck-row]:not([data-machine])').first()).toBeVisible()
      await picture(page, testInfo, 'your-turn-peer-stopped', width)
      await byId(page, 'deck-nav-tasks').click()
      await expect(byId(page, 'deck-peer-down-line')).toHaveText('company の backend が止まっています')
      await expect(page.locator('[data-testid=deck-table-section][data-machine]')).toHaveCount(0)
      await picture(page, testInfo, 'table-peer-stopped', width)
      await context.close()
      await company.start({ reuse: true })
    })
  }
})
