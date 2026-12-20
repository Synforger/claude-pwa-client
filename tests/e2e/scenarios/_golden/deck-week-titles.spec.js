// Golden path: every event of the week's grid shows its whole title, on a phone (390 px) and on a wide screen (1280 px). The notebook holds the events of one week with titles of
// 30 full-width characters (helpers/load_week_titles_deck_sample.py): a long event of two hours, one of 30 minutes (a box one line high), two at the same time, a short title, a long one
// over the whole day and a long one on each of the days beside today. A title is whole when its element holds its text in itself (nothing scrolls inside it, no `…`), the element stands inside
// the box of its event, no other event stands over it, it starts inside the box and inside the frame of the hours (a title scrolled out of sight is not read), it is not wider than the frame
// of the week (a day is read without moving sideways), and it ends with the mark the notebook gives a long title. The pictures of the week are kept in the test's output folder: the week as it opens and,
// moving up and down, the rest of its hours.

import { test, expect } from '@playwright/test'
import { bringBackSampleDeckBook, declareWeekTitlesDeckBook, dropWeekTitlesDeckBook, holdBackSampleDeckBook } from '../../helpers/deck-sample.js'
import { seedSession } from '../../helpers/fixture.js'
import { openClient, openDeck } from '../../helpers/pwa.js'

const SID = 'ses_e2echatgld'
const WIDTHS = [390, 1280]
const HEIGHT = 844
// The events of the helper's notebook that stand in the hours of the week (the all-day row holds the notebook's one).
const TIMED_COUNT = 7
// What a sub-pixel rounding of a box may add.
const TOLERANCE_PX = 1
// The characters a long title of the notebook ends with, and the number of long titles in it (the five of the hours that are long and the one of the all-day row, one of them twice for the two at the same time).
const END_MARK = '【終】'
const LONG_COUNT = 7
// The most pictures of the hours that are taken as the week moves up and down.
const MOST_PICTURES = 8

const byId = (page, testid) => page.locator(`[data-testid=${testid}]`)

// What each event of the grid shows of its title: how far its text reaches past the title's element (sideways and down), whether the element is cut by the ellipsis of a style, how far the element
// stands outside the box of its event, and how much of it another event of the grid stands over.
function readTitles(page) {
  return page.evaluate((tolerance) => {
    // an event folded behind "+N more" is hidden, and not one to read
    const events = [...document.querySelectorAll('[data-testid=deck-week-grid] .fc-event')].filter((event) => getComputedStyle(event).visibility !== 'hidden')
    const frame = document.querySelector('[data-testid=deck-week-grid] .fc-view-harness')
    const hours = document.querySelector('[data-testid=deck-week-grid] .fc-timegrid-body').closest('.fc-scroller').getBoundingClientRect()
    return events.map((event) => {
      const title = event.querySelector('.fc-event-title')
      const box = event.getBoundingClientRect()
      const own = title.getBoundingClientRect()
      // a box that stands in the frame of the hours (or an all-day one) must show where its title begins
      const isInHours = event.classList.contains('fc-timegrid-event')
      const isSeen = !isInHours || (box.bottom > hours.top && box.top < hours.bottom)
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
        noFirstCharacter: own.width === 0 || own.top < box.top - tolerance || (isSeen && isInHours && own.top < hours.top - tolerance),
        widerThanFrame: own.width - frame.clientWidth,
      }
    })
  }, TOLERANCE_PX)
}

test.describe('golden: the week shows every title whole', () => {
  // The sample notebook is held back: the rows other scenarios gave today as their day stand in the all-day row too, and an all-day row holds three events before it folds the rest behind "+N more",
  // where a long title is not drawn to be read.
  test.beforeAll(() => {
    holdBackSampleDeckBook()
    declareWeekTitlesDeckBook()
  })
  test.afterAll(() => {
    dropWeekTitlesDeckBook()
    bringBackSampleDeckBook()
  })

  for (const width of WIDTHS) {
    test(`every event of the week holds its whole title at ${width} px`, async ({ page, request }, testInfo) => {
      await seedSession(request, 'e2e-chat-golden')
      await page.setViewportSize({ width, height: HEIGHT })
      await openClient(page, { sid: SID })
      await openDeck(page)
      await byId(page, 'deck-nav-calendar').click()
      const grid = byId(page, 'deck-week-grid')
      await expect(grid.locator('.fc-timegrid-event')).toHaveCount(TIMED_COUNT)
      await expect(grid.locator('.fc-daygrid-event').first()).toBeVisible()
      // the grid makes its days as wide as the titles need once the events are drawn, and says when it has: wait for that
      await expect(grid).toHaveAttribute('data-week-fit', 'fitted')
      await page.screenshot({ path: testInfo.outputPath(`week-${width}.png`) })
      const fitMs = Number(await grid.getAttribute('data-week-fit-ms'))
      testInfo.annotations.push({ type: 'week-fit-ms', description: String(fitMs) })
      console.log(`week fit at ${width} px: ${fitMs} ms`)
      const titles = await readTitles(page)
      expect(titles.length).toBeGreaterThanOrEqual(TIMED_COUNT + 1)
      expect(titles.filter((title) => title.text.endsWith(END_MARK))).toHaveLength(LONG_COUNT)
      const cut = titles.filter((title) => title.sideways > TOLERANCE_PX || title.down > TOLERANCE_PX || title.ellipsis
        || title.outsideRight > TOLERANCE_PX || title.outsideBottom > TOLERANCE_PX || title.outsideLeft > TOLERANCE_PX || title.coveredBy > 0
        || title.noFirstCharacter || title.widerThanFrame > TOLERANCE_PX)
      expect(cut, `the titles that are cut at ${width} px`).toEqual([])
      // the rest of the hours, a frame at a time
      for (let picture = 1; picture <= MOST_PICTURES; picture += 1) {
        const moved = await page.evaluate(() => {
          const hours = document.querySelector('[data-testid=deck-week-grid] .fc-timegrid-body').closest('.fc-scroller')
          const before = hours.scrollTop
          hours.scrollTop += hours.clientHeight - 24
          return hours.scrollTop - before
        })
        if (moved <= 0) break
        await page.screenshot({ path: testInfo.outputPath(`week-${width}-down-${picture}.png`) })
      }
    })
  }
})
