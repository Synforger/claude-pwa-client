// Golden path: the link cards of a reply lie in one row that scrolls sideways up to the right edge of the screen. A card
// that comes into view shows the title and the picture its page names (a stand-in site, helpers/outside-site.js, which
// the test backend reads), a page without a picture and a picture that cannot be loaded leave the card without a frame,
// and the site is told no address of the screen.
//
// Each run prints one line of counts (the cards, the requests to the backend, the reads outside and their bytes) and
// writes two pictures at the width of an iPhone into the test's output folder (= link-row-start.png, link-row-end.png).

import { readFileSync, rmSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { test, expect } from '@playwright/test'
import { openClient } from '../../helpers/pwa.js'
import { testCard } from '../../helpers/png.js'
import { startOutsideSite } from '../../helpers/outside-site.js'

const SID = 'ses_e2elinkrow'
// The one site outside the test backend reads (helpers/e2e_backend.py)
const HOST = 'preview.example.localhost'
const READS = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..', 'fixtures', '_runtime', 'logs', 'outside-reads.jsonl')

const head = (title, image, filler = 0) => [
  '<!doctype html><html><head><meta charset="utf-8">',
  `<title>${title} | tab name</title>`,
  `<meta property="og:title" content="${title}">`,
  image ? `<meta property="og:image" content="${image}">` : '',
  `</head><body>${'<p>body</p>'.repeat(filler)}</body></html>`,
].join('')

// path → [the text of the link in the reply, the page]
const LINKS = {
  '/articles/harbour': ['港の記事', head('港の朝の写真を撮る: 光の向きと潮の時間を読んで、 毎週同じ場所に通う話', '/photos/harbour.png', 20_000)],
  '/docs/tide': ['潮の表の読み方', head('潮汐表の読み方', null)],
  '/news/ferry': ['渡し船の記事', head('渡し船が新しくなる', '../photos/ferry.png')],
  '/blog/lens': ['レンズの記事', head('消えた画像を持つ記事', '/photos/gone.png')],
  '/talks/walk': ['歩く道の記事', head('港を歩く道', '/photos/walk.png')],
}
const PICTURES = { '/articles/harbour': '/photos/harbour.png', '/news/ferry': '/photos/ferry.png', '/talks/walk': '/photos/walk.png' }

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

test.describe('golden: the link cards of a reply', () => {
  let site

  test.beforeAll(async ({ request }) => {
    site = await startOutsideSite(testCard(720, 480), {
      host: HOST,
      pages: Object.fromEntries(Object.entries(LINKS).map(([path, [, page]]) => [path, page])),
      missing: ['/photos/gone.png'],
    })
    const reply = [
      '港の写真の撮り方は、 次の記事にまとまっています。',
      Object.entries(LINKS).map(([path, [text]]) => `- [${text}](${site.url(path)})`).join('\n'),
    ].join('\n\n')
    const res = await request.post('/debug/e2e/seed', {
      data: {
        sid: SID, agent_id: 'agent_e2e', account_id: 'e2e', title: 'link card row', notify_mode: 'both',
        jsonl_events: [row('user', 'row-u1', '港の写真の撮り方を調べてください。', 0), row('assistant', 'row-a1', reply, 1)],
      },
    })
    expect(res.ok()).toBeTruthy()
    rmSync(READS, { force: true })
  })

  test.afterAll(async ({ request }) => {
    await request.delete(`/sessions/${SID}`)
    await site?.close()
  })

  test('lie in one row, and a seen card shows what its page says', async ({ page }, testInfo) => {
    const doors = []
    const screenToPages = []
    page.on('request', (request) => {
      const url = new URL(request.url())
      if (url.pathname === '/link-preview') doors.push(request.postDataJSON().url)
      if (url.hostname === HOST && !url.pathname.endsWith('.png')) screenToPages.push(url.pathname)
    })
    const reads = () => {
      try { return readFileSync(READS, 'utf8').trim().split('\n').map((line) => JSON.parse(line)) } catch { return [] }
    }
    const pageRequests = () => site.requests.filter((request) => !request.path.endsWith('.png'))

    await openClient(page, { sid: SID })
    const reply = page.locator('[data-testid=message-bubble-agent]')
    const list = reply.locator('.link-cards-row')
    const cards = list.locator('.link-card')
    await expect(cards).toHaveCount(5, { timeout: 15_000 })

    // The two cards in view are asked about, and no other
    const first = cards.nth(0)
    await expect.poll(() => first.locator('img').evaluate((node) => node.naturalWidth).catch(() => 0)).toBeGreaterThan(0)
    await expect(cards.nth(1).locator('.link-card-title')).toHaveText('潮汐表の読み方')
    await expect(first.locator('.link-card-title')).toContainText('港の朝の写真を撮る')
    await expect(cards.nth(1).locator('img')).toHaveCount(0)
    await expect(cards.nth(2).locator('.link-card-title')).toHaveText('渡し船の記事')
    expect([...doors].sort()).toEqual([site.url('/articles/harbour'), site.url('/docs/tide')])
    const atStart = { doors: doors.length, reads: reads().length }

    // One row, each card 220 wide, up to the right edge of the screen; nothing else scrolls sideways
    const boxes = await cards.evaluateAll((nodes) => nodes.map((node) => {
      const { x, y, width, height } = node.getBoundingClientRect()
      return { x, y, width, height }
    }))
    for (const box of boxes) {
      expect(box.y).toBeCloseTo(boxes[0].y, 0)
      expect(box.width).toBeCloseTo(220, 0)
    }
    const listBox = await list.boundingBox()
    expect(listBox.x + listBox.width).toBeCloseTo(390, 0)
    expect(boxes[1].x).toBeLessThan(390)
    expect(boxes[1].x + boxes[1].width).toBeGreaterThan(390)
    expect(listBox.height).toBeLessThan(220)
    expect(await list.evaluate((node) => node.scrollWidth > node.clientWidth)).toBe(true)
    for (const outer of ['.messages', 'html']) {
      expect(await page.locator(outer).first().evaluate((node) => node.scrollWidth - node.clientWidth), outer).toBe(0)
    }
    // the picture is 16:9 over the title, which takes two lines at most
    const picture = await first.locator('img').boundingBox()
    expect(picture.width / picture.height).toBeCloseTo(16 / 9, 1)
    const title = first.locator('.link-card-title')
    const oneLine = (await cards.nth(1).locator('.link-card-title').boundingBox()).height
    expect((await title.boundingBox()).height / oneLine).toBeCloseTo(2, 0)
    expect(await title.evaluate((node) => node.scrollHeight > node.clientHeight)).toBe(true)
    // the list stays at its bottom while the pictures arrive
    await expect.poll(() => page.locator('.messages').evaluate((node) => node.scrollHeight - node.scrollTop - node.clientHeight))
      .toBeLessThanOrEqual(2)
    await page.screenshot({ path: testInfo.outputPath('link-row-start.png') })

    // A scroll comes to rest at the start of a card
    await list.evaluate((node) => node.scrollBy({ left: 150 }))
    await expect.poll(() => list.evaluate((node) => Math.round(node.scrollLeft))).toBe(228)

    // Each card is asked about as it comes into view
    for (let index = 2; index < 5; index += 1) {
      await cards.nth(index).evaluate((node) => node.scrollIntoView({ inline: 'start', block: 'nearest' }))
      await expect.poll(() => doors.length).toBeGreaterThanOrEqual(Math.min(index + 1, 5))
    }
    await list.evaluate((node) => node.scrollTo({ left: node.scrollWidth }))
    await expect(cards.nth(4).locator('.link-card-title')).toHaveText('港を歩く道')
    await expect.poll(() => cards.nth(4).locator('img').evaluate((node) => node.naturalWidth)).toBeGreaterThan(0)
    // the picture that cannot be loaded leaves no frame
    await expect(cards.nth(3).locator('.link-card-title')).toHaveText('消えた画像を持つ記事')
    await expect(cards.nth(3).locator('img')).toHaveCount(0)
    await expect(cards.nth(2).locator('img')).toHaveAttribute('src', site.url('/photos/ferry.png'))
    await page.screenshot({ path: testInfo.outputPath('link-row-end.png') })

    // Scrolled back and forth, no address is asked a second time
    await list.evaluate((node) => node.scrollTo({ left: 0 }))
    await list.evaluate((node) => node.scrollTo({ left: node.scrollWidth }))
    await page.waitForTimeout(500)
    const paths = Object.keys(LINKS).sort()
    expect([...doors].sort()).toEqual(paths.map((path) => site.url(path)))
    expect(pageRequests().map((request) => request.path).sort()).toEqual(paths)
    expect(screenToPages).toEqual([])
    // the site is told no address of the screen, by the backend or by the screen
    expect(site.requests.filter((request) => request.referer)).toEqual([])
    for (const path of Object.values(PICTURES)) expect(site.requests.map((request) => request.path)).toContain(path)

    const taken = reads()
    expect(taken.map((read) => read.path).sort()).toEqual(paths)
    const bytes = taken.reduce((sum, read) => sum + read.bytes, 0)
    const sent = Object.values(LINKS).reduce((sum, [, html]) => sum + Buffer.byteLength(html), 0)
    // reading stops at the end of the head: the long body of the first page is not taken
    expect(taken.find((read) => read.path === '/articles/harbour').bytes)
      .toBeLessThan(Buffer.byteLength(LINKS['/articles/harbour'][1]) / 2)

    // Opened again, the screen asks the backend again, and the backend answers from memory
    await page.reload()
    await expect.poll(() => cards.nth(0).locator('img').count(), { timeout: 15_000 }).toBe(1)
    await expect.poll(() => doors.length).toBeGreaterThan(5)
    expect(reads()).toHaveLength(5)
    console.log(`[${testInfo.project.name}] cards=5 door requests: in view at start=${atStart.doors}, all seen=5; `
      + `reads outside: at start=${atStart.reads}, all seen=${taken.length}, after a reload=${reads().length - taken.length}; `
      + `bytes read=${bytes} of ${sent} the pages hold (${taken.map((read) => `${read.path} ${read.bytes}`).join(', ')})`)
  })
})
