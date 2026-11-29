// Regression: a tab opens on the latest messages only, and everything before them is read by going up.
//
// A tab that stayed closed used to be sent everything written meanwhile, on every open. It is now sent the latest
// window; the top of the list reads further back, without moving what is being read, across the conversations the tab
// went through. A line at the head says how many rollovers are above and reads back to the latest one on a press, and
// a line marks where the unread messages begin.

import { test, expect } from '@playwright/test'
import { appendFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { randomUUID } from 'node:crypto'
import { appendEvent } from '../../helpers/fixture.js'
import { openClient } from '../../helpers/pwa.js'

const PER_CONVERSATION = 80            // messages of each conversation, its rollover message included
const CONVERSATIONS = 5                // four rollovers: the three latest ended conversations are kept
const WINDOW = 100                     // what a tab opens with
const POSITION_TOLERANCE_PX = 3
const OPENING = 'Automatic session rollover, sent by the client (the operator did not type this):'

const uuidOf = (conversation, n) => `back-${conversation}-${n}`

function row(conversation, n, stamp) {
  const uuid = uuidOf(conversation, n)
  const timestamp = new Date(stamp).toISOString()
  if (n === 0) {
    return { type: 'user', uuid, timestamp, message: { role: 'user', content: `${OPENING}\n<session-rollover phase="start">\nconversation ${conversation}\n</session-rollover>` } }
  }
  return {
    type: 'assistant', uuid, timestamp,
    message: { id: uuid, role: 'assistant', model: 'claude-opus-4-7', stop_reason: 'end_turn',
      content: [{ type: 'text', text: `conversation ${conversation} message ${n}\n\nsecond line` }] },
  }
}

const history = async (request, query) => (await request.get(query)).json()

async function lastBeforeLatestRollover(request, sid) {
  const latest = (await history(request, `/jsonl/history/${sid}`)).rollovers.at(-1)
  if (!latest) return null
  const { events } = await history(request, `/jsonl/history/${sid}?before=${latest.pos}`)
  return events.filter(event => event.type === 'assistant').at(-1)?.uuid ?? null
}

// A tab that went through CONVERSATIONS conversations, switched the way Claude Code reports it (the SessionStart hook).
async function seedChain(request, sid) {
  const start = Date.now() - 3_600_000
  const rows = (conversation) => Array.from({ length: PER_CONVERSATION },
    (_, n) => row(conversation, n, start + (conversation * 1000 + n) * 100))
  const seeded = await request.post('/debug/e2e/seed', {
    data: { sid, agent_id: 'agent_e2e', account_id: 'e2e', title: sid, jsonl_events: rows(1) },
  })
  expect(seeded.ok()).toBeTruthy()
  let { jsonl_path: path } = await seeded.json()
  // the tail takes up the first record: only then does it notice that the tab left it
  await new Promise(resolve => setTimeout(resolve, 2_500))
  for (let conversation = 2; conversation <= CONVERSATIONS; conversation += 1) {
    const claudeSid = randomUUID()
    path = join(dirname(path), `${claudeSid}.jsonl`)
    appendFileSync(path, rows(conversation).map(r => JSON.stringify(r) + '\n').join(''))
    const hook = await request.post('/hooks/event', {
      headers: { 'X-PWA-SID': sid },
      data: { hook_event_name: 'SessionStart', session_id: claudeSid, transcript_path: path, source: 'startup' },
    })
    expect(hook.ok()).toBeTruthy()
    // the tail notices the switch and keeps the ended record: the message before the latest rollover is then the
    // last one of the conversation just left
    await expect.poll(() => lastBeforeLatestRollover(request, sid), { timeout: 15_000 })
      .toBe(uuidOf(conversation - 1, PER_CONVERSATION - 1))
  }
  return path
}

const bubble = (page, conversation, n) => page.locator(`.messages [data-cpc-uuid="${uuidOf(conversation, n)}"]`)

// The way a finger or a wheel ends up at the top: the touch tells the screen the reader took over.
const scrollToTop = (page) => page.evaluate(() => {
  const list = document.querySelector('.messages')
  list.dispatchEvent(new Event('touchstart', { bubbles: true }))
  list.scrollTo({ top: 0, behavior: 'instant' })
})

const offsetOf = (page, uuid) => page.evaluate((id) => {
  const list = document.querySelector('.messages')
  const node = list.querySelector(`[data-cpc-uuid="${id}"]`)
  return node ? Math.round(node.getBoundingClientRect().top - list.getBoundingClientRect().top) : null
}, uuid)

test.describe('regression: reading back', () => {
  // WebKit does not route what a service worker fetches, and the scenario holds a request back
  test.use({ serviceWorkers: 'block' })

  test('going up reaches the first message of the oldest conversation kept, without moving what is read', async ({ page, request }) => {
    const sid = 'ses_e2ebackup'
    await seedChain(request, sid)
    // each request for older messages waits until the scenario has noted where the reader stands
    let release = null
    const asked = []
    await page.route(/\/jsonl\/history\/.*before=/, async (route) => {
      asked.push(route.request().url())
      await new Promise((resolve) => { release = resolve })
      await route.continue()
    })
    await openClient(page, { sid })

    const firstShown = CONVERSATIONS * PER_CONVERSATION - WINDOW   // counted from the first message of conversation 1
    const nameAt = (index) => uuidOf(Math.floor(index / PER_CONVERSATION) + 1, index % PER_CONVERSATION)
    await expect(page.locator(`.messages [data-cpc-uuid="${nameAt(firstShown)}"]`)).toBeAttached()
    await expect(page.locator(`.messages [data-cpc-uuid="${nameAt(firstShown - 1)}"]`)).toHaveCount(0)

    const oldestKept = PER_CONVERSATION   // the first message of conversation 2
    for (let top = firstShown; top > oldestKept; top = Math.max(oldestKept, top - WINDOW)) {
      release = null
      await scrollToTop(page)
      await expect.poll(() => release !== null).toBe(true)
      await page.waitForTimeout(300)
      const before = await offsetOf(page, nameAt(top))
      release()
      await expect(page.locator(`.messages [data-cpc-uuid="${nameAt(Math.max(oldestKept, top - WINDOW))}"]`)).toBeAttached()
      await page.waitForTimeout(500)
      expect(Math.abs((await offsetOf(page, nameAt(top))) - before)).toBeLessThanOrEqual(POSITION_TOLERANCE_PX)
    }

    // the top of the record: its rollover bubbles are drawn one by one, and there is nothing more to ask for
    await expect(bubble(page, 2, 0).locator('[data-testid=rollover-label]')).toBeAttached()
    await expect(page.locator('.messages [data-testid=rollover-label]')).toHaveCount(CONVERSATIONS - 1)
    await expect(page.locator('[data-testid=history-rollovers]')).toHaveCount(0)
    const count = asked.length
    await scrollToTop(page)
    await page.waitForTimeout(800)
    expect(asked.length).toBe(count)

    // back at the bottom the list holds its usual size again
    await page.locator('.scroll-btn').click()
    await expect.poll(() => page.locator('.messages > .message').count()).toBeLessThanOrEqual(WINDOW + 1)
  })

  test('the line at the head reads back to the latest rollover above, one at a time', async ({ page, request }) => {
    const sid = 'ses_e2ebackline'
    await seedChain(request, sid)
    await openClient(page, { sid })

    const line = page.locator('[data-testid=history-rollovers]')
    await expect(line).toContainText(/2.*\d\d:\d\d/)
    await scrollToLine(page)
    await line.click()
    await expect(bubble(page, 4, 0)).toBeInViewport()
    await expect(line).toContainText(/1.*\d\d:\d\d/)
    await line.click()
    await expect(bubble(page, 3, 0)).toBeInViewport()
    await expect(line).toHaveCount(0)
  })

  test('a line marks where the messages written while the tab was closed begin', async ({ page, request, context }) => {
    const sid = 'ses_e2ebackunread'
    const path = await seedChain(request, sid)
    await openClient(page, { sid })
    const seen = CONVERSATIONS * 1000
    appendEvent(path, row(CONVERSATIONS, seen, Date.now()))
    await expect(bubble(page, CONVERSATIONS, seen)).toBeAttached()
    await expect(page.locator('[data-testid=history-unread]')).toHaveCount(0)
    await page.waitForTimeout(1500)   // the screen saves what it drew, and its position with it
    await page.close()

    for (let n = 1; n <= 3; n += 1) appendEvent(path, row(CONVERSATIONS, seen + n, Date.now() + n))
    const again = await context.newPage()
    await openClient(again, { sid })
    const mark = again.locator('[data-testid=history-unread]')
    await expect(mark).toHaveCount(1)
    expect(await mark.evaluate(node => node.nextElementSibling.getAttribute('data-cpc-uuid'))).toBe(uuidOf(CONVERSATIONS, seen + 1))

    // longer away than the window holds: the line says the unread messages begin above
    await again.close()
    for (let n = 4; n <= WINDOW + 20; n += 1) appendEvent(path, row(CONVERSATIONS, seen + n, Date.now() + n))
    const later = await context.newPage()
    await openClient(later, { sid })
    await expect(later.locator('[data-testid=history-unread-earlier]')).toHaveCount(1)
    await expect(later.locator('[data-testid=history-unread]')).toHaveCount(0)
  })
})

// Brings the head line into view, as a reader who went up to it.
const scrollToLine = (page) => page.evaluate(() => {
  const list = document.querySelector('.messages')
  list.dispatchEvent(new Event('touchstart', { bubbles: true }))
  list.scrollTo({ top: 60, behavior: 'instant' })
})
