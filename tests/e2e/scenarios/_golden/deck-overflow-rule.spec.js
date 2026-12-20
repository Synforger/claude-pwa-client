// The rule of the screen of Deck that nothing leaves its frame (helpers/overflow.js) measures only what stands in the flow of a frame: text that is wider than its
// frame is found, and a box placed with `position: absolute` that reaches past the frame it stands in (an event of the calendar that runs over several days) is
// not, while the text inside such a box is asked of that box. The cases are made in a page of their own, with no backend and no screen of Deck behind them.

import { test, expect } from '@playwright/test'
import { findOverflows } from '../../helpers/overflow.js'

const FRAME = 'width: 100px; box-sizing: border-box;'
const LONG = 'a title with no place to break that is far wider than its frame'

async function linesOf(page, body) {
  await page.setContent(`<div data-testid="deck-screen" style="width: 390px">${body}</div>`)
  return findOverflows(page)
}

test.describe('the rule of "nothing leaves its frame"', () => {
  test('finds a long title in the flow of its frame', async ({ page }) => {
    const lines = await linesOf(page, `<div id="frame" style="${FRAME}"><span style="white-space: nowrap">${LONG}</span></div>`)
    expect(lines.filter((line) => line.startsWith('text')).length).toBeGreaterThan(0)
  })

  test('finds a long title that stands in the flow next to a box placed on purpose', async ({ page }) => {
    const lines = await linesOf(page, `<div style="${FRAME} position: relative"><span style="white-space: nowrap">${LONG}</span><div style="position: absolute; left: 0; width: 300px">x</div></div>`)
    expect(lines.filter((line) => line.startsWith('text')).length).toBeGreaterThan(0)
  })

  test('lets a box placed with position absolute be wider than the frame it stands in', async ({ page }) => {
    expect(await linesOf(page, `<div style="${FRAME} position: relative; height: 20px"><div style="position: absolute; left: 0; width: 300px; overflow: hidden; white-space: nowrap">${LONG}</div></div>`)).toEqual([])
  })

  test('still asks a box placed on purpose for the text it holds', async ({ page }) => {
    const lines = await linesOf(page, `<div style="${FRAME} position: relative; height: 20px"><div style="position: absolute; left: 0; width: 120px; white-space: nowrap">${LONG}</div></div>`)
    expect(lines.filter((line) => line.startsWith('text')).length).toBeGreaterThan(0)
  })

  test('does not count what a frame clips', async ({ page }) => {
    expect(await linesOf(page, `<div style="${FRAME}"><div style="overflow: hidden; white-space: nowrap; text-overflow: ellipsis">${LONG}</div></div>`)).toEqual([])
  })
})
