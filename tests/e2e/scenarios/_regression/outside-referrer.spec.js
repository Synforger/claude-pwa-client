// Regression: the screen's address (a name on the tailnet) is not handed to a site outside. A reply holds a picture and
// a link to a stand-in site (helpers/outside-site.js), which keeps the Referer header of what it is asked: by the
// picture in the reply, by the link in the text, by the card under the bubble, by the tap that opens the picture
// outside, and by a picture the page asks for with no rule of its own.
//
// Each run prints one line per way out (`referer by …`) and writes a picture of the reply at the size of an iPhone into
// the test's output folder (= test-results/…/outside-image.png).

import { test, expect } from '@playwright/test'
import { openClient } from '../../helpers/pwa.js'
import { testCard } from '../../helpers/png.js'
import { startOutsideSite } from '../../helpers/outside-site.js'

const SID = 'ses_e2eoutsideref'
const PICTURE = '/photos/harbour.png'
const ARTICLE = '/articles/harbour'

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

const PROBE = '/photos/by-the-page.png'

test.use({ viewport: { width: 390, height: 844 }, locale: 'ja-JP' })

test.describe('regression: a site outside is not told the address of the screen', () => {
  let site

  test.beforeAll(async ({ request }) => {
    site = await startOutsideSite(testCard(720, 480))
    const reply = [
      '港の写真はこれです。',
      `![港の写真](${site.url(PICTURE)})`,
      `撮り方は [元の記事](${site.url(ARTICLE)}) にあります。`,
    ].join('\n\n')
    const res = await request.post('/debug/e2e/seed', {
      data: {
        sid: SID, agent_id: 'agent_e2e', account_id: 'e2e', title: 'outside referrer', notify_mode: 'both',
        jsonl_events: [row('user', 'out-u1', '港の写真を見せてください。', 0), row('assistant', 'out-a1', reply, 1)],
      },
    })
    expect(res.ok()).toBeTruthy()
  })

  test.afterAll(async ({ request }) => {
    await request.delete(`/sessions/${SID}`)
    await site?.close()
  })

  test('nothing the screen asks of a site outside carries a Referer, and its own requests are answered', async ({ page, baseURL }, testInfo) => {
    const own = []
    page.on('request', (request) => {
      if (new URL(request.url()).origin === new URL(baseURL).origin) own.push(request)
    })
    // The Referer of the first request for `path` that `act` leads to. A window it opens is closed again.
    const refererOf = async (path, act) => {
      const from = site.requests.length
      const asked = () => site.requests.slice(from).find((request) => request.path === path)
      const popups = []
      const keep = (popup) => popups.push(popup)
      page.context().on('page', keep)
      await act()
      await expect.poll(asked, { timeout: 15_000 }).toBeTruthy()
      page.context().off('page', keep)
      await Promise.all(popups.map((popup) => popup.close()))
      return asked().referer
    }

    const referers = {}
    referers.picture = await refererOf(PICTURE, () => openClient(page, { sid: SID }))
    const reply = page.locator('[data-testid=message-bubble-agent]')
    const picture = reply.locator('img.md-image')
    await expect.poll(() => picture.evaluate((node) => node.naturalWidth)).toBeGreaterThan(0)
    await page.screenshot({ path: testInfo.outputPath('outside-image.png') })

    referers.link = await refererOf(ARTICLE, () => reply.locator('.bubble a', { hasText: '元の記事' }).click())
    referers.card = await refererOf(ARTICLE, () => reply.locator('.link-card').click())
    referers.browser = await refererOf(PICTURE, () => picture.click())
    // no attribute of its own: only the rule of the page (the entry page) keeps this one quiet
    referers.page = await refererOf(PROBE, () => page.evaluate((url) => { new Image().src = url }, site.url(PROBE)))
    for (const [way, referer] of Object.entries(referers)) {
      const shown = referer === null ? '(no header)' : referer || '(empty header)'
      console.log(`[${testInfo.project.name}] referer by ${way}: ${shown}`)
    }
    // WebKit sends the header empty for a window opened without a referrer: it carries no address either
    const told = Object.entries(referers).filter(([, referer]) => referer)
    expect(told).toEqual([])

    // Without a Referer a browser may also send `Origin: null` with some requests; none of the screen's own does, and
    // the backend answers them.
    expect(own.length).toBeGreaterThan(0)
    for (const request of own) {
      expect((await request.allHeaders()).origin, request.url()).not.toBe('null')
    }
    const writes = own.filter((request) => request.method() === 'POST')
    expect(writes.length).toBeGreaterThan(0)
    for (const request of writes) {
      const response = await request.response()
      expect(response?.status(), request.url()).toBeLessThan(400)
    }
  })
})
