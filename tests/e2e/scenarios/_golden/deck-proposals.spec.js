// Golden path: the proposals of "your turn" are read like a pull request, one row of the table for each. A row says what the proposal does (a sentence, never the name of the bundle), the counts
// and why and out of what conversation; the places it lands in and who put it forward (the tier and the tab's title) stand in the columns; opened it draws the rows with the list's own
// parts, and a row pressed opens its drawer. A tab that is gone shows no id anywhere, in the proposals or in the questions; the row of a proposal of a tab that is there or gone has "Talk ›" and a
// "Take back" button. The notebook is helpers/load_proposals_deck_sample.py; what sticks out of its frame is counted by helpers/overflow.js.

import { test, expect } from '@playwright/test'
import { bringBackSampleDeckBook, declareProposalsDeckBook, dropProposalsDeckBook, holdBackSampleDeckBook } from '../../helpers/deck-sample.js'
import { seedSession } from '../../helpers/fixture.js'
import { findOverflows } from '../../helpers/overflow.js'
import { openClient, openDeck } from '../../helpers/pwa.js'

const SID = 'ses_e2echatgld'
const WIDTHS = [390, 1280]
const HEIGHT = 844

const byId = (page, testid) => page.locator(`[data-testid=${testid}]`)
// A row is found by its heading (the rows stand by who has waited longest, and the one made before the bundles kept a sentence is the oldest of all).
const card = (page, heading) => page.locator('[data-testid=deck-proposal]').filter({ has: page.locator('[data-testid=deck-proposal-title]', { hasText: heading }) })
const OPEN = /提案の画面を/
const GONE = /「配備」の下に/
const OLD = /^「配備の手順書を作る」 \(足す 1\)$/
const LOOSE = /束に入っていない仮の行 1 本/

async function openProposals(page, request, width) {
  await seedSession(request, 'e2e-chat-golden')
  await page.setViewportSize({ width, height: HEIGHT })
  await openClient(page, { sid: SID })
  await openDeck(page)
  await byId(page, 'deck-screen').waitFor({ state: 'visible' })
  await byId(page, 'deck-nav-your_turn').click()
}

/** The screen as a picture, and nothing sticking out of its frame. */
async function look(page, testInfo, name, width) {
  await page.screenshot({ path: testInfo.outputPath(`${name}-${width}.png`) })
  expect(await findOverflows(page), `what sticks out of its frame in ${name} at ${width} px`).toEqual([])
}

test.describe('golden: the proposals of your turn', () => {
  // the operator reads it in Japanese
  test.use({ locale: 'ja-JP' })
  // The proposals counted here are those of this notebook alone: the sample notebook, once another scenario has filled it, holds proposals too.
  test.beforeAll(() => {
    holdBackSampleDeckBook()
    declareProposalsDeckBook(SID)
  })
  test.afterAll(() => {
    dropProposalsDeckBook()
    bringBackSampleDeckBook()
  })

  for (const width of WIDTHS) {
    test(`a proposal is read from its card and its tree, with no tab id on the screen, at ${width} px`, async ({ page, request }, testInfo) => {
      await openProposals(page, request, width)
      await byId(page, 'deck-row').first().waitFor({ state: 'visible' })
      expect(await byId(page, 'deck-your-turn').innerText(), 'the questions').not.toContain('ses_')
      await look(page, testInfo, 'questions', width)

      await byId(page, 'deck-switch-proposals').click()
      await byId(page, 'deck-proposal').first().waitFor({ state: 'visible' })
      const cards = page.locator('[data-testid=deck-proposal]')
      expect(await cards.count(), 'bundles: one of the open tab, one of the gone tab, the old one, the rows of no bundle').toBe(4)
      expect(await card(page, OPEN).locator('[data-testid=deck-proposal-counts]').innerText()).toBe('足す 2・移す 1・取りやめ 1・直す 1')
      await expect(card(page, OPEN).locator('[data-testid=deck-row-tier]')).toHaveText('AP / Deck')
      await expect(card(page, OPEN).locator('[data-testid=deck-row-tab]')).toHaveText('chat golden')
      await expect(card(page, OPEN).locator('[data-testid=deck-row-state]')).toHaveText('決め待ち')
      // the places the rows land in come from the rows of the book, which are read as the view opens: wait for them
      await expect(card(page, OPEN).locator('[data-column=project] [data-testid=deck-table-chip]'), 'each project once').toHaveText(['Deck の見え方', 'Deck を作る'])
      await look(page, testInfo, 'proposals-shut', width)
      await card(page, OPEN).screenshot({ path: testInfo.outputPath(`card-tab-alive-${width}.png`) })
      await card(page, GONE).screenshot({ path: testInfo.outputPath(`card-tab-gone-${width}.png`) })

      // the card of the open tab, opened: the list's rows with the signs of what each does, and a row pressed opens its drawer
      await card(page, OPEN).locator('[data-testid=deck-row-toggle]').click()
      await byId(page, 'deck-proposal-tree').first().waitFor({ state: 'visible' })
      await expect(card(page, OPEN).locator('[data-testid=deck-list-row][data-level=goal]')).toHaveCount(1)
      await expect(card(page, OPEN).locator('[data-testid=deck-proposal-sign]')).toHaveCount(4)
      expect((await card(page, OPEN).locator('[data-testid=deck-proposal-sign]').allInnerTexts()).sort()).toEqual(['+', '+', '→', '✕'])
      await expect(card(page, OPEN).locator('[data-testid=deck-list-condition]').first()).toBeVisible()
      await look(page, testInfo, 'proposal-open', width)
      await card(page, OPEN).locator('[data-testid=deck-proposal-row]', { hasText: '週の画面' }).click()
      await expect(card(page, OPEN).locator('[data-testid=deck-row-drawer]')).toHaveCount(1)
      await look(page, testInfo, 'proposal-row-drawer', width)

      // the bundle of a tab that is gone: its tier only, and the old bundle that has no sentence says what it holds
      await expect(card(page, GONE).locator('[data-testid=deck-row-tier]')).toHaveText('AP / Client')
      await expect(card(page, GONE).locator('[data-testid=deck-row-tab-note]')).toHaveText('開いていない')
      await expect(card(page, GONE).locator('[data-testid=deck-proposal-go]')).toHaveText('会話へ ›')
      await expect(card(page, GONE).locator('[data-testid=deck-proposal-withdraw]')).toHaveText('取り下げる')
      await expect(card(page, OPEN).locator('[data-testid=deck-proposal-go]')).toHaveText('会話へ ›')
      await expect(card(page, OPEN).locator('[data-testid=deck-proposal-withdraw]')).toHaveText('取り下げる')
      await expect(card(page, OPEN).locator('[data-testid=deck-proposal-decide]')).toHaveText('通す')
      await card(page, GONE).locator('[data-testid=deck-row-toggle]').click()
      await look(page, testInfo, 'proposal-gone-tab', width)
      await card(page, OLD).locator('[data-testid=deck-row-toggle]').click()
      await look(page, testInfo, 'proposal-old-bundle', width)
      await card(page, LOOSE).locator('[data-testid=deck-row-toggle]').click()
      await look(page, testInfo, 'proposal-no-bundle', width)

      expect(await byId(page, 'deck-your-turn').innerText(), 'the proposals').not.toContain('ses_')
    })
  }
})
