// Golden path: the choice of the tiers on the task seat's bar and what "all" shows. The choice is "全部" and a tier's name with "以下" after it (never "とその下",
// never the operator's own rows); "全部" shows the rows of every notebook (the sample's and a company's) in the table; a theme that holds only proposals says how many
// wait and goes to them. The notebooks are the sample's (backend/deck/sample/sample_deck.py) and helpers/load_tier_scope_deck_sample.py.

import { test, expect } from '@playwright/test'
import { declareTierScopeDeckBook, dropTierScopeDeckBook, loadDeckSample } from '../../helpers/deck-sample.js'
import { seedSession } from '../../helpers/fixture.js'
import { findOverflows } from '../../helpers/overflow.js'
import { openClient, openDeck } from '../../helpers/pwa.js'

const SID = 'ses_e2echatgld'
const WIDTHS = [390, 1280]
const HEIGHT = 844
const BOOKS = ['e2e', 'e2e-scope']
const EMPTY_LOOKING = 'Company goal that holds only proposals'

const byId = (page, testid) => page.locator(`[data-testid=${testid}]`)
const rowWithTitle = (page, title) => page.locator('[data-testid=deck-table-row]').filter({ has: page.locator('[data-testid=deck-table-open]', { hasText: new RegExp(`^${title}$`) }) }).last()

/** The screen as a picture, and nothing sticking out of its frame. */
async function look(page, testInfo, name, width) {
  await page.screenshot({ path: testInfo.outputPath(`${name}-${width}.png`) })
  expect(await findOverflows(page), `what sticks out of its frame in ${name} at ${width} px`).toEqual([])
}

test.describe('golden: the tiers of the bar and the theme that holds only proposals', () => {
  test.use({ locale: 'ja-JP' })
  test.beforeAll(() => {
    loadDeckSample()
    declareTierScopeDeckBook()
  })
  test.afterAll(() => dropTierScopeDeckBook())

  for (const width of WIDTHS) {
    test(`the choice is all and each tier with 以下, all shows every notebook, and the theme of proposals goes to them, at ${width} px`, async ({ page, request }, testInfo) => {
      await seedSession(request, 'e2e-chat-golden')
      await page.setViewportSize({ width, height: HEIGHT })
      await openClient(page, { sid: SID })
      await openDeck(page)
      await byId(page, 'deck-nav-tasks').click()
      // the seat opens on the table of tasks; the themes are what this scenario reads, and the filters and the kind of row stand in the face of the Display button
      await byId(page, 'deck-task-display').click()
      await byId(page, 'deck-view-row-kind-theme').check()
      await byId(page, 'deck-table-section').first().waitFor({ state: 'visible' })

      // the choices: all, then a tier's name with 以下 (and のみ for a tier with tiers below it), and nothing else
      const scope = byId(page, 'deck-task-split-tier')
      await expect(scope).toHaveValue('all')
      const options = await scope.locator('option').allInnerTexts()
      expect(options[0]).toBe('全部')
      expect(options.length).toBeGreaterThan(1)
      for (const text of options.slice(1)) expect(text).toMatch(/ (以下|のみ)$/)
      for (const word of ['とその下', 'あなた', 'サブエージェント', 'agent_sub']) expect(options.join('\n')).not.toContain(word)
      // opened as a list box, so that the picture shows the choices a native pop-up would
      await scope.evaluate((select) => { select.size = select.options.length })
      await look(page, testInfo, 'choices-open', width)
      await scope.evaluate((select) => { select.size = 0 })

      // "all": the themes of both notebooks, in one table (a notebook is not a division the screen shows)
      await expect(byId(page, 'deck-table-section')).toHaveCount(1)
      expect(await byId(page, 'deck-table-row').evaluateAll((nodes) => nodes.map((node) => node.getAttribute('data-book')))).toEqual(expect.arrayContaining(BOOKS))
      await expect(rowWithTitle(page, 'Ship Deck')).toHaveCount(1)
      await expect(rowWithTitle(page, 'Company goal with its rows')).toHaveCount(1)
      await look(page, testInfo, 'all-two-notebooks', width)

      // the theme that holds only proposals: a line in its row with the count, none under a theme that holds rows
      const line = rowWithTitle(page, EMPTY_LOOKING).locator('[data-testid=deck-table-theme-proposals]')
      await expect(line).toHaveText('提案 2 件 ›')
      await expect(byId(page, 'deck-table-theme-proposals')).toHaveCount(1)
      await line.scrollIntoViewIfNeeded()
      await look(page, testInfo, 'goal-with-proposals', width)

      // a tier narrows the table to its rows and the rows above them; the other notebook has none of them
      await scope.selectOption({ label: options.find((text) => text.includes('Guard')) })
      await expect(byId(page, 'deck-table-section')).toHaveCount(1)
      await expect(rowWithTitle(page, 'Ship Deck')).toHaveCount(0)
      await expect(rowWithTitle(page, 'Company goal with its rows')).toHaveCount(1)
      await byId(page, 'deck-view-row-kind-project').check()
      await expect(rowWithTitle(page, 'Guard project')).toHaveCount(1)
      await byId(page, 'deck-view-row-kind-theme').check()
      await scope.selectOption('all')
      expect(await byId(page, 'deck-table-row').evaluateAll((nodes) => nodes.map((node) => node.getAttribute('data-book')))).toEqual(expect.arrayContaining(BOOKS))

      // pressing the line goes to the proposals of "your turn"
      await line.click()
      await expect(byId(page, 'deck-your-turn')).toBeVisible()
      await expect(byId(page, 'deck-switch-proposals')).toHaveAttribute('aria-selected', 'true')
      await byId(page, 'deck-proposal').first().waitFor({ state: 'visible' })
      await look(page, testInfo, 'proposals-of-your-turn', width)
    })
  }
})
