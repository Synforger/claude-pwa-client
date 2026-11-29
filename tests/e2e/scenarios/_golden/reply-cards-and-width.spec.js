// Golden path: how a reply lies in the conversation. Its bubble takes most of the width, where a message of the user
// keeps to four fifths, and its web links show as cards under the bubble, the screen asking nothing of the linked pages
// itself. What the cards show of those pages is in link-card-row.spec.js.
//
// Each run writes a picture of the reply at the size of an iPhone into the test's output folder
// (= test-results/…/link-reply.png).

import { test, expect } from '@playwright/test'
import { openClient } from '../../helpers/pwa.js'

const SID = 'ses_e2elinkcard'

const linkReply = [
  '調べた先はこの辺りです。詳しくは [WebKit の blog の、画像の遅延読み込みについての長い記事](https://webkit.example.org/blog/lazy-loading-images) を。',
  [
    '- https://developer.example.com/docs/Web/API/Intersection_Observer_API',
    '- [仕様](https://spec.example.net/multipage/images.html)',
    '- https://example.com/',
    '- https://github.example.com/owner/repo/pull/295',
    '- https://news.example.org/2026/11/chrome-decode-cache',
    '- https://blog.example.io/posts/thumbnails',
  ].join('\n'),
  '手元の確かめは http://localhost:5173/preview です。',
].join('\n\n')

const row = (type, uuid, content, second) => ({
  type,
  uuid,
  message: type === 'user'
    ? { role: 'user', content }
    : {
      id: `msg_${uuid}`, role: 'assistant', model: 'claude-opus-4-7', stop_reason: 'end_turn',
      content: [{ type: 'text', text: content }], usage: { input_tokens: 3, output_tokens: 4 },
    },
  timestamp: `2026-06-28T10:00:0${second}Z`,
})

test.use({ viewport: { width: 390, height: 844 }, locale: 'ja-JP' })

test.describe('golden: a reply in the conversation', () => {
  test.beforeAll(async ({ request }) => {
    const res = await request.post('/debug/e2e/seed', {
      data: {
        sid: SID, agent_id: 'agent_e2e', account_id: 'e2e', title: 'reply link cards', notify_mode: 'both',
        jsonl_events: [
          row('user', 'card-u1', '画像の遅延読み込みと、 復号した写しの持ち方について、 出どころをまとめて教えてください。 https://example.com/mine', 0),
          row('assistant', 'card-a1', linkReply, 1),
        ],
      },
    })
    expect(res.ok()).toBeTruthy()
  })

  test.afterAll(async ({ request }) => {
    await request.delete(`/sessions/${SID}`)
  })

  test('a long reply takes most of the width, and a long message of the user keeps to four fifths', async ({ page }) => {
    await openClient(page, { sid: SID })
    const reply = page.locator('[data-testid=message-bubble-agent] .bubble')
    await expect(reply).toBeVisible({ timeout: 15_000 })
    // the width a message has: the list without its side padding
    const room = await page.locator('.messages').evaluate((node) => {
      const style = getComputedStyle(node)
      return node.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight)
    })
    const share = async (locator) => (await locator.boundingBox()).width / room
    expect(await share(reply)).toBeGreaterThan(0.94)
    expect(await share(reply)).toBeLessThanOrEqual(0.955)
    expect(await share(page.locator('[data-testid=message-bubble-user] .bubble'))).toBeLessThanOrEqual(0.805)
  })

  test('web links show as cards in one row from inside the screen, asking nothing of their pages', async ({ page }, testInfo) => {
    const outside = []
    page.on('request', (request) => {
      if (/(^|\.)example\.(com|org|net|io)$/.test(new URL(request.url()).hostname)) outside.push(request.url())
    })
    await openClient(page, { sid: SID })
    const reply = page.locator('[data-testid=message-bubble-agent]')
    const cards = reply.locator('.link-card')
    await expect(cards).toHaveCount(5, { timeout: 15_000 })
    await expect(reply.locator('.link-cards-more')).toHaveText(/2/)
    await expect(page.locator('[data-testid=message-bubble-user] .link-card')).toHaveCount(0)

    // the row starts inside the screen and ends at its right edge; the conversation does not scroll sideways
    const width = page.viewportSize().width
    const row = await reply.locator('.link-cards-row').boundingBox()
    expect(row.x).toBeGreaterThanOrEqual(0)
    expect(row.x + row.width).toBeLessThanOrEqual(width + 0.5)
    const first = await cards.nth(0).boundingBox()
    expect(first.x).toBeGreaterThanOrEqual(0)
    expect(first.x + first.width).toBeLessThanOrEqual(width)
    expect(await page.locator('.messages').evaluate((node) => node.scrollWidth - node.clientWidth)).toBe(0)
    await expect(cards.nth(0).locator('.link-card-domain')).toHaveText('webkit.example.org')
    await expect(cards.nth(0)).toHaveAttribute('target', '_blank')

    await reply.locator('.link-cards-more').scrollIntoViewIfNeeded()
    await page.screenshot({ path: testInfo.outputPath('link-reply.png') })
    expect(outside).toEqual([])
  })
})
