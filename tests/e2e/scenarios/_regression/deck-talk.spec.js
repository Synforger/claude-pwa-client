// Regression: "Talk ›" of a question of "your turn" moves the screen at once, within a second, to the tab that asked the question (the head tab of its tier when
// that tab is gone), whether that tab sleeps, is at work or at a break, with no fork made. The screen writes the question's sentence in the input field, names the question in
// the band at the top of the conversation from the first moment, and says in that conversation that the claude is still being started and stops saying it when it
// takes input. Before this the door waited for the claude of a sleeping tab (a minute or two) and the screen gave up after ten seconds with "could not connect", so the
// press came to nothing. The "Talk ›" of a proposal is sent to the tab that put it forward, as quickly; a proposal whose tab is gone has no "Talk ›", and no tab is made for it.

import { test, expect } from '@playwright/test'
import { declareTalkDeckBook, declareTalkProposalsDeckBook, declareWithdrawProposalsDeckBook, dropTalkDeckBook, dropTalkProposalsDeckBook, dropWithdrawProposalsDeckBook } from '../../helpers/deck-sample.js'
import { seedSession, setWorking } from '../../helpers/fixture.js'
import { openClient } from '../../helpers/pwa.js'

const HOME = 'ses_e2echatgld'
const HEAD_TIER = 'tiers/AP/tiers/Deck'
const OTHER_TIER = 'tiers/AP/tiers/Client'
// A press has to reach the conversation within this, the wake taking far longer (the screen's usual wait for a request is 10 s)
const REACH_MS = 1500
const SLOW_WAKE_SECONDS = 14

const TABS = {
  sleeping: { id: 'ses_e2etalksleep', title: 'sleeping tab', tier: OTHER_TIER, asleep: true },
  working: { id: 'ses_e2etalkwork', title: 'working tab', tier: OTHER_TIER, asleep: false, working: true },
  resting: { id: 'ses_e2etalkrest', title: 'tab at a break', tier: OTHER_TIER, asleep: false },
  head: { id: 'ses_e2etalkhead', title: 'head tab of the tier', tier: HEAD_TIER, asleep: false },
}
// The questions, in the order the notebook is made: [tab the question names]
const QUESTIONS = [TABS.sleeping.id, TABS.working.id, TABS.resting.id, 'ses_e2etalkgone']
const byId = (page, testid) => page.locator(`[data-testid=${testid}]`)
const inputOf = (page) => page.locator('[data-testid=chat-input]')

/** Count what the screen sends to a tab's terminal from now on (a sentence written in the field is never sent by itself). */
function countSends(page) {
  const sent = { count: 0 }
  page.on('request', (request) => { if (request.method() === 'POST' && /\/pty\/[^/]+\/send/.test(request.url())) sent.count += 1 })
  return sent
}

async function seedTab(request, { id, title, tier, asleep, working }) {
  // a conversation with one finished turn: the point a fork is cut at
  const at = new Date(0).toISOString()
  const events = [
    { type: 'user', uuid: `u-${id}`, message: { role: 'user', content: 'the earlier job of this tab' }, timestamp: at },
    { type: 'assistant', uuid: `a-${id}`, parentUuid: `u-${id}`, timestamp: at,
      message: { id: `msg_${id}`, role: 'assistant', content: [{ type: 'text', text: 'the earlier job is done' }], stop_reason: 'end_turn', model: 'claude-opus-4-7' } },
  ]
  const res = await request.post('/debug/e2e/seed', { data: { sid: id, agent_id: 'agent_e2e', account_id: 'e2e', title, tier, jsonl_events: events } })
  if (!res.ok()) throw new Error(`seed of ${id} failed: ${res.status()} ${await res.text()}`)
  const mark = await request.post(`/debug/e2e/asleep/${id}`, { data: { asleep } })
  if (!mark.ok()) throw new Error(`asleep of ${id} failed: ${mark.status()} ${await mark.text()}`)
  await setWorking(request, id, !!working)
}

async function setWakeSeconds(request, seconds) {
  const res = await request.post('/debug/e2e/wake-delay', { data: { seconds } })
  if (!res.ok()) throw new Error(`wake-delay failed: ${res.status()} ${await res.text()}`)
}

async function sessionRows(request) {
  const res = await request.get('/sessions')
  return res.json()
}

async function openYourTurn(page, request) {
  await seedSession(request, 'e2e-chat-golden')
  for (const tab of Object.values(TABS)) await seedTab(request, tab)
  await openClient(page, { sid: HOME })
  await byId(page, 'deck-open-button').click()
  await byId(page, 'deck-screen').waitFor({ state: 'visible' })
  await byId(page, 'deck-nav-your_turn').click()
}

let talkBook = ''
const questionRow = (page, number) => page.locator(`[data-testid=deck-row][data-book=${talkBook}]`)
  .filter({ has: page.locator('[data-testid=deck-row-title]', { hasText: new RegExp(`^問い ${number}$`) }) })

/** Press the "Talk ›" of the row and return the tab the screen is on once it moved (never the tab it left), and how long that took. */
async function pressAndArrive(page, request, press) {
  const started = Date.now()
  await press()
  await expect(page.locator('.cpc-chat-panel')).not.toHaveAttribute('data-sid', HOME, { timeout: REACH_MS })
  const took = Date.now() - started
  const sid = await page.locator('.cpc-chat-panel').getAttribute('data-sid')
  const row = (await sessionRows(request)).find((session) => session.id === sid)
  return { sid, row, took }
}

test.describe('regression: Talk › reaches the tab that asked the question at once, with no fork', () => {
  test.use({ locale: 'ja-JP' })
  let count = 0
  test.beforeEach(() => {
    count += 1
    talkBook = `e2e-talk-${Date.now()}-${count}`
    declareTalkDeckBook(talkBook, QUESTIONS)
  })
  test.afterEach(async ({ request }) => {
    dropTalkDeckBook(talkBook)
    await setWakeSeconds(request, 0)
  })

  test('a question of a sleeping tab: the screen is in that tab within a second though the wake takes longer than the screen waits, says it is waking, and the wake ends', async ({ page, request }) => {
    await openYourTurn(page, request)
    const sent = countSends(page)
    const tabsBefore = (await sessionRows(request)).length
    await setWakeSeconds(request, SLOW_WAKE_SECONDS)
    const { sid, row, took } = await pressAndArrive(page, request, () => questionRow(page, 1).locator('[data-testid=deck-row-go]').click())
    expect(took, 'the press reaches the conversation').toBeLessThan(REACH_MS)
    expect(sid, 'the tab that asked, not a fork of it').toBe(TABS.sleeping.id)
    expect(row.deck_fork ?? null).toBeNull()
    await expect(inputOf(page), 'the question\'s sentence is written in the field').toHaveValue('問い『問い 1』について: ')
    expect(sent.count, 'what is written in the field is not sent').toBe(0)
    await expect(byId(page, 'tab-waking-note')).toHaveAttribute('data-wake', 'waking')
    // the band says which question the talk is about while the claude has not said a word (the old talk of the tab is not the topic)
    await expect(byId(page, 'deck-question-band-title')).toHaveText('問い『問い 1』について話しに来ました')
    await expect(byId(page, 'deck-question-band-recommendation')).toHaveText('推奨: はい')
    await expect(byId(page, 'deck-question-band-candidates')).toHaveText('候補: はい / いいえ')
    expect(await byId(page, 'deck-row-error').count(), 'no error line').toBe(0)
    // when the claude has taken input the line goes
    await expect(byId(page, 'tab-waking-note')).toHaveCount(0, { timeout: (SLOW_WAKE_SECONDS + 10) * 1000 })
    expect((await sessionRows(request)).length, 'no tab was made').toBe(tabsBefore)
  })

  for (const [name, number, tab] of [['at work', 2, TABS.working.id], ['at a break', 3, TABS.resting.id], ['gone (the head tab of its tier takes it)', 4, TABS.head.id]]) {
    test(`a question of a tab ${name}: the screen is in the tab that holds it within a second`, async ({ page, request }) => {
      await openYourTurn(page, request)
      await setWakeSeconds(request, 3)
      const tabsBefore = (await sessionRows(request)).length
      const { sid, row, took } = await pressAndArrive(page, request, () => questionRow(page, number).locator('[data-testid=deck-row-go]').click())
      expect(took).toBeLessThan(REACH_MS)
      expect(sid).toBe(tab)
      expect(row.deck_fork ?? null).toBeNull()
      await expect(byId(page, 'deck-question-band-title')).toHaveText(`問い『問い ${number}』について話しに来ました`)
      expect((await sessionRows(request)).length, 'no tab was made').toBe(tabsBefore)
    })
  }

  test('an answered row goes to the same tab and writes the answer in the field, and sends nothing', async ({ page, request }) => {
    await openYourTurn(page, request)
    const sent = countSends(page)
    const first = await pressAndArrive(page, request, () => questionRow(page, 3).locator('[data-testid=deck-row-go]').click())
    // the question's sentence stays in the field, as a field that holds words keeps them: the operator clears it before the next press
    await expect(inputOf(page)).toHaveValue('問い『問い 3』について: ')
    await inputOf(page).fill('')
    const rowRead = (await (await request.get('/deck/operator/items')).json()).books.find((book) => book.name === talkBook).items.find((item) => item.title === '問い 3')
    const answered = await request.post('/deck/operator/answer', { data: { book: talkBook, item_id: rowRead.id, recommend: true } })
    expect(answered.ok()).toBe(true)
    await byId(page, 'deck-open-button').click()
    await byId(page, 'deck-nav-your_turn').click()
    const row = page.locator(`[data-testid=deck-answered-row][data-book=${talkBook}]`)
    await row.waitFor({ state: 'visible' })
    await row.locator('[data-testid=deck-row-go]').click()
    await expect(page.locator('.cpc-chat-panel'), 'the same tab').toHaveAttribute('data-sid', first.sid)
    await expect(inputOf(page)).toHaveValue('『問い 3』の答えについて: ')
    expect(sent.count).toBe(0)
  })

  test('pressing the same question again goes to the same tab and makes no tab', async ({ page, request }) => {
    await openYourTurn(page, request)
    const first = await pressAndArrive(page, request, () => questionRow(page, 3).locator('[data-testid=deck-row-go]').click())
    const tabsBefore = (await sessionRows(request)).length
    await byId(page, 'deck-open-button').click()
    await byId(page, 'deck-nav-your_turn').click()
    await questionRow(page, 3).locator('[data-testid=deck-row-go]').click()
    await expect(page.locator('.cpc-chat-panel')).toHaveAttribute('data-sid', first.sid)
    expect((await sessionRows(request)).length).toBe(tabsBefore)
  })

  test('a question a task asks stands beside the old ones with the question under the task\'s title, and its Talk › reaches the tab that asked it', async ({ page, request }) => {
    await openYourTurn(page, request)
    const row = page.locator(`[data-testid=deck-row][data-book=${talkBook}]`).filter({ has: page.locator('[data-testid=deck-row-title]', { hasText: /^席を買う$/ }) })
    await expect(row).toBeVisible()
    await expect(row.locator('[data-testid=deck-row-question]')).toHaveText('訊いていること: どの席を買いますか')
    await expect(row.locator('[data-testid=deck-row-state]')).toHaveText('待ち')
    await expect(row.locator('[data-testid=deck-row-lock]'), 'the one mark: needs you at the PC').toHaveAttribute('aria-label', 'PC の前が要る')
    await expect(questionRow(page, 1), 'the old form stays').toBeVisible()
    await row.locator('[data-testid=deck-row-toggle]').click()
    await expect(row.locator('[data-testid=deck-drawer-summary-ask]')).toContainText('タスク『席を買う』で『どの席を買いますか』を訊いています')
    const tabsBefore = (await sessionRows(request)).length
    const { sid, row: arrived, took } = await pressAndArrive(page, request, () => row.locator('[data-testid=deck-row-go]').click())
    expect(took).toBeLessThan(REACH_MS)
    expect(sid, 'the tab that asked').toBe(TABS.resting.id)
    expect(arrived.deck_fork ?? null).toBeNull()
    await expect(inputOf(page)).toHaveValue('問い『席を買う』について: ')
    await expect(byId(page, 'deck-question-band-question')).toHaveText('問い: どの席を買いますか')
    await expect(byId(page, 'deck-question-band-recommendation')).toHaveText('推奨: 小さい方')
    expect((await sessionRows(request)).length, 'no tab was made').toBe(tabsBefore)
  })

  test('the drawer of a question opens with what it asks and why above its fields', async ({ page, request }) => {
    await openYourTurn(page, request)
    const row = questionRow(page, 1)
    await row.locator('[data-testid=deck-row-toggle]').click()
    const summary = row.locator('[data-testid=deck-drawer-summary]')
    await expect(summary).toBeVisible()
    await expect(summary.locator('[data-testid=deck-drawer-summary-ask]')).toContainText('『問い 1』を訊いています')
    await expect(summary.locator('[data-testid=deck-drawer-summary-offer]')).toContainText('推奨は『はい』')
    const order = await row.locator('[data-testid=deck-row-drawer] > *').evaluateAll((nodes) => nodes.map((node) => node.dataset.testid || node.tagName))
    expect(order[0], 'the explanation stands first').toBe('deck-drawer-summary')
  })
})

test.describe('regression: Talk › of a proposal reaches the tab that put it forward at once, with no fork', () => {
  test.use({ locale: 'ja-JP' })
  test.beforeAll(() => declareTalkProposalsDeckBook(TABS.sleeping.id))
  test.afterAll(() => dropTalkProposalsDeckBook())
  test.afterEach(async ({ request }) => { await setWakeSeconds(request, 0) })

  const card = (page, summary) => page.locator('[data-testid=deck-proposal]').filter({ has: page.locator('[data-testid=deck-proposal-title]', { hasText: summary }) })

  test('the card of a proposal of a sleeping tab: the screen is in that tab within a second though the wake takes longer than the screen waits, and says it is waking', async ({ page, request }) => {
    await openYourTurn(page, request)
    await byId(page, 'deck-switch-proposals').click()
    await byId(page, 'deck-proposal').first().waitFor({ state: 'visible' })
    const sent = countSends(page)
    await setWakeSeconds(request, SLOW_WAKE_SECONDS)
    const { sid, row, took } = await pressAndArrive(page, request, () => card(page, /提案の画面を/).locator('[data-testid=deck-proposal-go]').click())
    expect(took).toBeLessThan(REACH_MS)
    expect(sid, 'the tab that put the proposal forward, not a fork').toBe(TABS.sleeping.id)
    expect(row.deck_fork ?? null).toBeNull()
    await expect(byId(page, 'deck-question-band'), 'a proposal has no question band').toHaveCount(0)
    await expect(inputOf(page)).toHaveValue(/^提案『提案の画面を「見出し・理由・木」の形に直す仕事を 2 本足し、「票からの移し」を『Deck を作る』へ移す』について: $/)
    expect(sent.count, 'what is written in the field is not sent').toBe(0)
    await expect(byId(page, 'tab-waking-note')).toHaveAttribute('data-wake', 'waking')
    await expect(byId(page, 'tab-waking-note')).toHaveCount(0, { timeout: (SLOW_WAKE_SECONDS + 10) * 1000 })
  })

  test('the card of a proposal of a tab that is gone has no "Talk ›" but "Take back", and the card of a tab that is there has "Talk ›" only', async ({ page, request }) => {
    await openYourTurn(page, request)
    await byId(page, 'deck-switch-proposals').click()
    await byId(page, 'deck-proposal').first().waitFor({ state: 'visible' })
    const before = (await sessionRows(request)).length
    await expect(card(page, /「配備」の下に/).locator('[data-testid=deck-proposal-go]')).toHaveCount(0)
    await expect(card(page, /「配備」の下に/).locator('[data-testid=deck-proposal-withdraw]')).toHaveCount(1)
    await expect(card(page, /提案の画面を/).locator('[data-testid=deck-proposal-go]')).toHaveCount(1)
    await expect(card(page, /提案の画面を/).locator('[data-testid=deck-proposal-withdraw]')).toHaveCount(0)
    expect((await sessionRows(request)).length, 'no tab was made').toBe(before)
  })
})

test.describe('regression: Take back of a proposal whose tab is gone takes it away, and makes no tab or fork', () => {
  test.use({ locale: 'ja-JP' })
  test.beforeAll(() => declareWithdrawProposalsDeckBook(TABS.sleeping.id))
  test.afterAll(() => dropWithdrawProposalsDeckBook())

  test('the card goes from the screen and from the backend, the proposal of the tab that is there stays, and no tab is made', async ({ page, request }) => {
    await openYourTurn(page, request)
    await byId(page, 'deck-switch-proposals').click()
    await byId(page, 'deck-proposal').first().waitFor({ state: 'visible' })
    const before = (await sessionRows(request)).length
    const gone = page.locator('[data-testid=deck-proposal]').filter({ has: page.locator('[data-testid=deck-proposal-title]', { hasText: /「配備」の下に/ }) })
    await gone.locator('[data-testid=deck-proposal-withdraw]').click()
    await expect(gone).toHaveCount(0)
    await page.reload()
    await openYourTurn(page, request)
    await byId(page, 'deck-switch-proposals').click()
    await byId(page, 'deck-proposal').first().waitFor({ state: 'visible' })
    await expect(gone, 'still gone after a reload: the backend took it back').toHaveCount(0)
    await expect(page.locator('[data-testid=deck-proposal]').filter({ has: page.locator('[data-testid=deck-proposal-title]', { hasText: /提案の画面を/ }) })).toHaveCount(1)
    expect((await sessionRows(request)).length, 'no tab was made').toBe(before)
  })
})
