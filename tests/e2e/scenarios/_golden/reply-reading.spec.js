// Golden path: how a reply reads. Headings stand out and the lines are apart, code is coloured, a `flow` block and math
// are drawn, an image shows by a smaller picture, and the parts that draw code, math and flow charts are asked for only
// by a conversation that holds them.
//
// Each run writes pictures of the replies at the size of an iPhone into the test's output folder
// (= test-results/…/1-headings.png … 6-image.png).

import { mkdirSync, rmSync, writeFileSync } from 'node:fs'
import { homedir } from 'node:os'
import { resolve } from 'node:path'
import { test, expect } from '@playwright/test'
import { openClient } from '../../helpers/pwa.js'
import { testCard } from '../../helpers/png.js'

// Under HOME, as the backend reads nothing outside it; the Japanese name is part of what is read.
const FOLDER = resolve(homedir(), '.cache', 'cpc-e2e', 'reply-reading', '画面の写し')
// the files of the build that draw colours, math and flow charts
const PARTS = /\/assets\/(ColouredSource|renderTex|flowModule)-[^/]+\.js$/

const fence = (language, body) => `\`\`\`${language}\n${body}\n\`\`\``

const REPLIES = {
  plain: 'ここには文だけがあります。',
  headings: `# 調べた結果

チャットが読みにくい原因は、見出しが本文とほぼ同じ大きさで、区切りが見えないことでした。

## 直したこと

- 見出しの大きさに差を付ける
- 見出しの上を本文の 1 行ぶん空ける
- 箇条書きの項目の間を少し空ける

### 残り

行の間も広げました。気になる所があれば教えてください。`,
  code: `読み込みの所はこうなります。

${fence('python', 'def load(path: str, *, limit: int = 10) -> list[str]:\n    """Read the first lines."""\n    with open(path) as f:\n        return f.readlines()[:limit]  # 10 lines')}

${fence('bash', 'cd "$HOME/work" && npm test -- --reporter=dot')}

言語を書かない囲みは今のままです。

${fence('', 'plain text block')}`,
  flow: `注文の流れです。

${fence('flow', '注文を受ける -> 在庫を確かめる\n在庫を確かめる -> 発送の準備 : ある\n在庫を確かめる -> 取り寄せる : ない\n取り寄せる -> 在庫を確かめる : 届いた\n発送の準備 -> 送り状を貼る\n送り状を貼る -> 完了\n取り寄せる -> 完了 : 取り消し')}

横に長い物は、横に送って読みます。

${fence('flow', Array.from({ length: 6 }, (_, i) => `振り分け -> 担当の窓口の名前 ${i + 1}`).join('\n'))}`,
  table: `比べた結果です。

| 項目 | 直す前 | 直した後 |
|---|---|---|
| 本文の字 | 14 px | 14 px |
| 表の字 | 12 px | 13 px |
| 見出し | 16 px | 20 px |
| 返事の行間 | 1.5 | 1.7 |

表は本文より少し小さい字です。`,
  math: `円の面積は $S = \\pi r^2$ で、二次方程式の解は次の式です。

$$
x = \\frac{-b \\pm \\sqrt{b^2 - 4ac}}{2a}
$$

和は $\\sum_{k=1}^{n} k = \\frac{n(n+1)}{2}$ と書けます。

シェルの $HOME と \${PWA_SID}、値段の $5 と $10 は、そのまま出ます。`,
  image: `直した画面を撮りました。

![直した画面](<${resolve(FOLDER, 'wide.png')}>)`,
}
const sidOf = (name) => `ses_e2eread${name}`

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

test.describe('golden: reading a reply', () => {
  test.beforeAll(async ({ request }) => {
    mkdirSync(FOLDER, { recursive: true })
    writeFileSync(resolve(FOLDER, 'wide.png'), testCard(3000, 2000))
    for (const [name, text] of Object.entries(REPLIES)) {
      const sid = sidOf(name)
      const res = await request.post('/debug/e2e/seed', {
        data: {
          sid, agent_id: 'agent_e2e', account_id: 'e2e', title: name, notify_mode: 'both',
          jsonl_events: [row('user', `${sid}-u`, '見せて', 0), row('assistant', `${sid}-a`, text, 1)],
        },
      })
      expect(res.ok()).toBeTruthy()
    }
  })

  test.afterAll(async ({ request }) => {
    for (const name of Object.keys(REPLIES)) await request.delete(`/sessions/${sidOf(name)}`)
    rmSync(resolve(FOLDER, '..'), { recursive: true, force: true })
  })

  // Opens the conversation of one reply and returns its bubble.
  async function openReply(page, name) {
    await openClient(page, { sid: sidOf(name) })
    const bubble = page.locator('[data-testid=message-bubble-agent] .bubble')
    await expect(bubble).toBeVisible({ timeout: 15_000 })
    return bubble
  }

  async function picture(page, testInfo, name) {
    await page.evaluate(() => document.fonts.ready)
    await page.waitForTimeout(300)
    await page.screenshot({ path: testInfo.outputPath(`${name}.png`) })
  }

  const fits = async (bubble) => expect(await bubble.evaluate((node) => node.scrollWidth - node.clientWidth)).toBeLessThanOrEqual(0)
  const styleOf = (locator, name) => locator.first().evaluate((node, property) => getComputedStyle(node)[property], name)

  test('headings stand out, the lines of a reply are apart, and a table is 13 px', async ({ page }, testInfo) => {
    const requested = []
    page.on('request', (request) => requested.push(request.url()))

    const bubble = await openReply(page, 'headings')
    expect(await styleOf(bubble.locator('h1'), 'fontSize')).toBe('20px')
    expect(await styleOf(bubble.locator('h2'), 'marginTop')).toBe('18px')
    expect(parseFloat(await styleOf(bubble, 'lineHeight'))).toBeCloseTo(14 * 1.7, 1)
    expect(await styleOf(page.locator('[data-testid=message-bubble-user] .bubble'), 'lineHeight')).toBe('21px')
    await picture(page, testInfo, '1-headings')

    const table = await openReply(page, 'table')
    expect(await styleOf(table.locator('td'), 'fontSize')).toBe('13px')
    await fits(table)
    await picture(page, testInfo, '4-table')

    // text alone asks for none of the parts
    await openReply(page, 'plain')
    expect(requested.filter((url) => PARTS.test(url))).toEqual([])
  })

  test('code is coloured, and only a conversation with code asks for the colouring', async ({ page }, testInfo) => {
    const requested = []
    page.on('request', (request) => requested.push(request.url()))
    const bubble = await openReply(page, 'code')
    await expect(bubble.locator('.md-code .token').first()).toBeVisible()
    await expect(bubble.locator('.md-code-language')).toHaveText(['python', 'bash'])
    await expect(bubble.locator('.md-code-wrap').nth(2).locator('.token')).toHaveCount(0)
    expect(requested.filter((url) => PARTS.test(url)).map((url) => PARTS.exec(url)[1])).toEqual(['ColouredSource'])
    await fits(bubble)
    await picture(page, testInfo, '2-code')
  })

  test('a flow block is drawn at its own size, and a wide one is dragged sideways', async ({ page }, testInfo) => {
    const bubble = await openReply(page, 'flow')
    const charts = bubble.locator('.fig-flow')
    await expect(charts).toHaveCount(2)
    const sizes = await charts.evaluateAll((nodes) => nodes.map((node) => ({
      room: node.clientWidth, content: node.scrollWidth,
      drawn: node.querySelector('svg').getBoundingClientRect().width,
      asked: Number(node.querySelector('svg').getAttribute('width')),
    })))
    for (const { drawn, asked } of sizes) expect(drawn).toBeCloseTo(asked, 0)
    expect(sizes[1].content).toBeGreaterThan(sizes[1].room)
    await charts.nth(1).evaluate((node) => { node.scrollLeft = node.scrollWidth })
    expect(await charts.nth(1).evaluate((node) => node.scrollLeft)).toBeGreaterThan(0)
    await charts.nth(1).evaluate((node) => { node.scrollLeft = 0 })
    await fits(bubble)
    // the words of a box stand in its middle
    const offsets = await charts.nth(0).locator('.fig-flow-box').evaluateAll((boxes) => boxes.map((box) => {
      const frame = box.querySelector('rect').getBoundingClientRect()
      const words = box.querySelector('text').getBoundingClientRect()
      return Math.abs((words.top + words.bottom) / 2 - (frame.top + frame.bottom) / 2)
    }))
    expect(Math.max(...offsets)).toBeLessThanOrEqual(2.5)
    await bubble.evaluate((node) => node.scrollIntoView({ block: 'start' }))
    await picture(page, testInfo, '3-flow')
  })

  test('math is drawn with its fonts, and dollar signs of a shell and of money stay', async ({ page }, testInfo) => {
    const bubble = await openReply(page, 'math')
    await expect(bubble.locator('.math-tex')).toHaveCount(3)
    await expect(bubble).toContainText('シェルの $HOME と ${PWA_SID}、値段の $5 と $10 は、そのまま出ます。')
    await expect.poll(() => page.evaluate(() => [...document.fonts].some((f) => f.family.includes('KaTeX') && f.status === 'loaded'))).toBe(true)
    await fits(bubble)
    await picture(page, testInfo, '5-math')
  })

  test('an image shows by a smaller picture, kept over a change of tab, and a tap opens the file', async ({ page }, testInfo) => {
    const bubble = await openReply(page, 'image')
    const image = bubble.locator('img.md-image')
    await expect(image).toBeVisible()
    await expect.poll(() => image.evaluate((node) => [node.naturalWidth, node.naturalHeight])).toEqual([1080, 720])
    const url = await image.getAttribute('src')
    expect(url).toMatch(/^blob:/)
    await fits(bubble)
    await picture(page, testInfo, '6-image')

    // to another conversation and back, in the same page
    for (const name of ['plain', 'image']) {
      await page.locator('[data-testid=drawer-toggle]').click()
      await page.locator('[data-testid=session-drawer]').getByText(name, { exact: true }).click()
    }
    await expect(image).toHaveAttribute('src', url)

    await image.click()
    await expect(page.getByTestId('file-preview-image')).toBeVisible()
    await expect.poll(() => page.getByTestId('file-preview-image').evaluate((node) => node.naturalWidth)).toBe(3000)
  })
})
