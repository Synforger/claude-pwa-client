// Regression: "Talk ›" of a question of "your turn" moves the screen at once, within a second, to a conversation of that question only (a fork made now of the
// conversation of the question's tab, or of the head tab of its tier when its own is gone), whether that tab sleeps, is at work or at a break, and the screen
// says in that conversation that the claude is still being started and stops saying it when it takes input. Before this the door waited for the claude of a
// sleeping tab (a minute or two) and the screen gave up after ten seconds with "could not connect", so the press came to nothing. The fork's first message
// says what the question is (that text is the backend's: backend/tests/deck/test_row_conversation.py reads it; the test backend has no claude, so a fork's conversation is not
// drawn here). The "Talk ›" of a proposal is sent to the tab that put it forward with no fork, as quickly; a proposal whose tab is gone has no "Talk ›", and no tab or fork is made for it.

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

test.describe('regression: Talk › reaches a conversation of its question at once', () => {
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

  test('a question of a sleeping tab: the screen is in a fork of it within a second though the wake takes longer than the screen waits, says it is waking, and the wake ends', async ({ page, request }) => {
    await openYourTurn(page, request)
    const sent = countSends(page)
    await setWakeSeconds(request, SLOW_WAKE_SECONDS)
    const { sid, row, took } = await pressAndArrive(page, request, () => questionRow(page, 1).locator('[data-testid=deck-row-go]').click())
    expect(took, 'the press reaches the conversation').toBeLessThan(REACH_MS)
    await expect(inputOf(page), 'a question writes nothing in the field: its fork opens with the question').toHaveValue('')
    expect(sent.count, 'nothing was sent').toBe(0)
    expect(row.parent_id, 'a fork of the sleeping tab').toBe(TABS.sleeping.id)
    expect(row.deck_fork, 'the fork is the question\'s').toMatch(new RegExp(`^${talkBook}:\\d+$`))
    expect(row.title).toBe('押したら移る › 問い 1')
    await expect(byId(page, 'tab-waking-note')).toHaveAttribute('data-wake', 'waking')
    // the fork says which question it is for while its claude has not said a word (the old talk of the tab it was made from is not the topic)
    await expect(byId(page, 'deck-question-band-title')).toHaveText('問い『問い 1』のための会話')
    await expect(byId(page, 'deck-question-band-recommendation')).toHaveText('推奨: はい')
    await expect(byId(page, 'deck-question-band-candidates')).toHaveText('候補: はい / いいえ')
    expect(await byId(page, 'deck-row-error').count(), 'no error line').toBe(0)
    // when the claude has taken input the line goes
    await expect(byId(page, 'tab-waking-note')).toHaveCount(0, { timeout: (SLOW_WAKE_SECONDS + 10) * 1000 })
    expect(sid).not.toBe(TABS.sleeping.id)
  })

  for (const [name, number, parent] of [['at work', 2, TABS.working.id], ['at a break', 3, TABS.resting.id], ['gone (the head tab of its tier is forked)', 4, TABS.head.id]]) {
    test(`a question of a tab ${name}: the screen is in a fork of it within a second`, async ({ page, request }) => {
      await openYourTurn(page, request)
      await setWakeSeconds(request, 3)
      const { row, took } = await pressAndArrive(page, request, () => questionRow(page, number).locator('[data-testid=deck-row-go]').click())
      expect(took).toBeLessThan(REACH_MS)
      expect(row.parent_id).toBe(parent)
      expect(row.deck_fork).toMatch(new RegExp(`^${talkBook}:\\d+$`))
      expect(row.title).toBe(`押したら移る › 問い ${number}`)
      await expect(byId(page, 'deck-question-band-title')).toHaveText(`問い『問い ${number}』のための会話`)
    })
  }

  test('an answered row goes to the fork of its question and writes the answer in the field, and sends nothing', async ({ page, request }) => {
    await openYourTurn(page, request)
    const sent = countSends(page)
    const first = await pressAndArrive(page, request, () => questionRow(page, 3).locator('[data-testid=deck-row-go]').click())
    const rowId = Number(first.row.deck_fork.split(':')[1])
    const answered = await request.post('/deck/operator/answer', { data: { book: talkBook, item_id: rowId, recommend: true } })
    expect(answered.ok()).toBe(true)
    await byId(page, 'deck-open-button').click()
    await byId(page, 'deck-nav-your_turn').click()
    const row = page.locator(`[data-testid=deck-answered-row][data-book=${talkBook}]`)
    await row.waitFor({ state: 'visible' })
    await row.locator('[data-testid=deck-row-go]').click()
    await expect(page.locator('.cpc-chat-panel'), 'the same fork').toHaveAttribute('data-sid', first.sid)
    await expect(inputOf(page)).toHaveValue('『問い 3』の答えについて: ')
    expect(sent.count).toBe(0)
  })

  test('pressing the same question again goes to the same fork and makes no second', async ({ page, request }) => {
    await openYourTurn(page, request)
    const first = await pressAndArrive(page, request, () => questionRow(page, 3).locator('[data-testid=deck-row-go]').click())
    await byId(page, 'deck-open-button').click()
    await byId(page, 'deck-nav-your_turn').click()
    await questionRow(page, 3).locator('[data-testid=deck-row-go]').click()
    await expect(page.locator('.cpc-chat-panel')).toHaveAttribute('data-sid', first.sid)
    const forks = (await sessionRows(request)).filter((session) => session.deck_fork && session.deck_fork.startsWith(`${talkBook}:`) && session.parent_id === TABS.resting.id)
    expect(forks.length).toBe(1)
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
