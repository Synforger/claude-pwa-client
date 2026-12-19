// Golden path: every event of the week's grid shows its whole title, on a phone (390 px) and on a wide screen (1280 px). The notebook holds the events of one week with titles of
// 30 full-width characters (helpers/load_week_titles_deck_sample.py): a long event of two hours, one of 30 minutes (a box one line high), two at the same time, a short title, a long one
// over the whole day and a long one on each of the days beside today. A title is whole when its element holds its text in itself (nothing scrolls inside it, no `…`), the element stands inside
// the box of its event, and no other event stands over it. The pictures of the week are kept in the test's output folder.

import { test, expect } from '@playwright/test'
import { declareWeekTitlesDeckBook, dropWeekTitlesDeckBook } from '../../helpers/deck-sample.js'
import { seedSession } from '../../helpers/fixture.js'
import { openClient } from '../../helpers/pwa.js'

const SID = 'ses_e2echatgld'
const WIDTHS = [390, 1280]
const HEIGHT = 844
// The events of the helper's notebook that stand in the hours of the week (the all-day row holds the notebook's one and the days of the sample's tasks, which other scenarios move to today).
const TIMED_COUNT = 7
// What a sub-pixel rounding of a box may add.
const TOLERANCE_PX = 1

const byId = (page, testid) => page.locator(`[data-testid=${testid}]`)

// What each event of the grid shows of its title: how far its text reaches past the title's element (sideways and down), whether the element is cut by the ellipsis of a style, how far the element
// stands outside the box of its event, and how much of it another event of the grid stands over.
function readTitles(page) {
  return page.evaluate((tolerance) => {
    // an event folded behind "+N more" is hidden, and not one to read
    const events = [...document.querySelectorAll('[data-testid=deck-week-grid] .fc-event')].filter((event) => getComputedStyle(event).visibility !== 'hidden')
    return events.map((event) => {
      const title = event.querySelector('.fc-event-title')
      const box = event.getBoundingClientRect()
      const own = title.getBoundingClientRect()
      // an event of the hours is compared with the events of the hours, an all-day one with the all-day ones (the grid scrolls up, and what has left its frame there is not drawn over the all-day row)
      const kind = (node) => node.classList.contains('fc-timegrid-event')
      const covered = events.filter((other) => {
        if (other === event || kind(other) !== kind(event)) return false
        const over = other.getBoundingClientRect()
        return Math.min(own.right, over.right) - Math.max(own.left, over.left) > tolerance && Math.min(own.bottom, over.bottom) - Math.max(own.top, over.top) > tolerance
      }).length
      return {
        text: title.textContent,
        sideways: title.scrollWidth - title.clientWidth,
        down: title.scrollHeight - title.clientHeight,
        ellipsis: getComputedStyle(title).textOverflow === 'ellipsis',
        outsideRight: own.right - box.right,
        outsideBottom: own.bottom - box.bottom,
        outsideLeft: box.left - own.left,
        coveredBy: covered,
      }
    })
  }, TOLERANCE_PX)
}

test.describe('golden: the week shows every title whole', () => {
  test.beforeAll(() => declareWeekTitlesDeckBook())
  test.afterAll(() => dropWeekTitlesDeckBook())

  for (const width of WIDTHS) {
    test(`every event of the week holds its whole title at ${width} px`, async ({ page, request }, testInfo) => {
      await seedSession(request, 'e2e-chat-golden')
      await page.setViewportSize({ width, height: HEIGHT })
      await openClient(page, { sid: SID })
      await byId(page, 'deck-open-button').click()
      await byId(page, 'deck-nav-calendar').click()
      const grid = byId(page, 'deck-week-grid')
      await expect(grid.locator('.fc-timegrid-event')).toHaveCount(TIMED_COUNT)
      await expect(grid.locator('.fc-daygrid-event').first()).toBeVisible()
      // the grid makes its days as wide as the titles need once the events are drawn, and says when it has: wait for that
      await expect(grid).toHaveAttribute('data-week-fit', 'fitted')
      await page.screenshot({ path: testInfo.outputPath(`week-${width}.png`) })
      const titles = await readTitles(page)
      expect(titles.length).toBeGreaterThanOrEqual(TIMED_COUNT + 1)
      const cut = titles.filter((title) => title.sideways > TOLERANCE_PX || title.down > TOLERANCE_PX || title.ellipsis
        || title.outsideRight > TOLERANCE_PX || title.outsideBottom > TOLERANCE_PX || title.outsideLeft > TOLERANCE_PX || title.coveredBy > 0)
      expect(cut, `the titles that are cut at ${width} px`).toEqual([])
    })
  }
})
