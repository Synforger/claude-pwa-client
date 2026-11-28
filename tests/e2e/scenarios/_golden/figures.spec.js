// Golden path: figures in a reply. A ```chart and a ```svg block are drawn in place at the width of the reply, and
// nothing inside a drawing runs or loads.
//
// Each run writes pictures of the sample figures into the test's output folder (= test-results/…/*.png).

import { test, expect } from '@playwright/test'
import { openClient } from '../../helpers/pwa.js'

const SID = 'ses_e2efigure'
const OUTSIDE = 'https://example.invalid/outside.png'

const bars = `bar Open items by area
area, open, closed
Chat, 12, 30
File preview, 4, 18
Voice conversation, 7, 9`

const line = `line Response time
day, p50 ms, p95 ms
Mon, 120, 340
Tue, 135, 360
Wed, 118, 290
Thu, 160, 520
Fri, 125, 310`

const drawing = `<svg viewBox="0 0 320 110" font-family="sans-serif" font-size="12" text-anchor="middle">
  <defs><marker id="head" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0 0L8 4L0 8z"/></marker></defs>
  <g fill="#eef4ff" stroke="#1b64be"><rect x="6" y="35" width="76" height="40" rx="6"/><rect x="122" y="35" width="76" height="40" rx="6"/><rect x="238" y="35" width="76" height="40" rx="6"/></g>
  <g stroke="#191919" marker-end="url(#head)"><path d="M82 55H120"/><path d="M198 55H236"/></g>
  <text x="44" y="59">Phone</text><text x="160" y="59">Backend</text><text x="276" y="59">Claude</text>
  <script>parent.__figureRan = true</script>
  <image href="${OUTSIDE}" width="1" height="1" onload="parent.__figureRan = true"/>
</svg>`

const fence = (language, body) => `\`\`\`${language}\n${body}\n\`\`\``

const reply = (uuid, text, second) => ({
  type: 'assistant',
  uuid,
  message: {
    id: `msg_${uuid}`, role: 'assistant', model: 'claude-opus-4-7', stop_reason: 'end_turn',
    content: [{ type: 'text', text }], usage: { input_tokens: 3, output_tokens: 4 },
  },
  timestamp: `2026-06-28T10:00:0${second}Z`,
})

test.describe('golden: figures', () => {
  test.beforeAll(async ({ request }) => {
    const res = await request.post('/debug/e2e/seed', {
      data: {
        sid: SID, agent_id: 'agent_e2e', account_id: 'e2e', title: 'figures golden', notify_mode: 'both',
        jsonl_events: [
          { type: 'user', uuid: 'fig-u1', message: { role: 'user', content: 'Show me.' }, timestamp: '2026-06-28T10:00:00Z' },
          reply('fig-a1', `The shape of it:\n\n${fence('svg', drawing)}`, 1),
          reply('fig-a2', `Where the work is:\n\n${fence('chart', bars)}`, 2),
          reply('fig-a3', `And the trend:\n\n${fence('chart', line)}`, 3),
        ],
      },
    })
    expect(res.ok()).toBeTruthy()
  })

  test.afterAll(async ({ request }) => {
    await request.delete(`/sessions/${SID}`)
  })

  test('drawn in place, inside the width of the reply, running nothing', async ({ page }, testInfo) => {
    const requested = []
    page.on('request', (request) => requested.push(request.url()))
    await openClient(page, { sid: SID })

    const bubbles = page.locator('[data-testid=message-bubble-agent]')
    await expect(bubbles).toHaveCount(3, { timeout: 15_000 })

    const image = bubbles.nth(0).locator('img.fig-svg')
    await expect(image).toBeVisible()
    await expect.poll(() => image.evaluate((node) => node.naturalWidth)).toBe(320)
    expect((await image.boundingBox()).width).toBeGreaterThan(200)

    await expect(bubbles.nth(1).locator('.fig-bar')).toHaveCount(6)
    const widest = await bubbles.nth(1).locator('.fig-bar').evaluateAll((nodes) => Math.max(...nodes.map((n) => n.getBoundingClientRect().width)))
    expect(widest).toBeGreaterThan(60)

    const plot = bubbles.nth(2).locator('.fig-plot')
    await expect(plot.locator('.fig-line')).toHaveCount(2)
    expect((await plot.boundingBox()).width).toBeGreaterThan(200)
    await expect(bubbles.nth(2).locator('.fig-readout')).toContainText('Fri')
    await plot.click({ position: { x: 4, y: 40 } })
    await expect(bubbles.nth(2).locator('.fig-readout')).toContainText('Mon')

    // Nothing sticks out of its reply sideways.
    for (const bubble of await bubbles.all()) {
      expect(await bubble.evaluate((node) => node.scrollWidth - node.clientWidth)).toBeLessThanOrEqual(0)
    }

    expect(await page.evaluate(() => window.__figureRan)).toBeUndefined()
    expect(requested.filter((url) => url.startsWith(OUTSIDE))).toEqual([])

    for (const [index, name] of ['drawing', 'bar-chart', 'line-chart'].entries()) {
      await bubbles.nth(index).screenshot({ path: testInfo.outputPath(`${name}.png`) })
    }
    await bubbles.nth(2).scrollIntoViewIfNeeded()
    await page.screenshot({ path: testInfo.outputPath('screen.png') })

    // The text a figure was drawn from stays one tap away.
    await bubbles.nth(1).locator('.fig-toggle').click()
    await expect(bubbles.nth(1).locator('.md-code')).toContainText('File preview, 4, 18')
  })
})
