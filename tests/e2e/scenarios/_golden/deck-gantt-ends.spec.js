// Golden path: how the gantt draws a row that has only one end. A row with both days is a bar; a row with a due day only is a diamond with its day beside it; a
// row with a start day only is a bar that fades away to the right (its end is not decided) with its start day and "no due day" beside it; a row with no day is
// no bar and carries a grey "no days" tag. A dot is a row of one day. The rows are of helpers/load_gantt_ends_deck_sample.py.

import { test, expect } from '@playwright/test'
import { declareGanttEndsDeckBook, dropGanttEndsDeckBook } from '../../helpers/deck-sample.js'
import { seedSession } from '../../helpers/fixture.js'
import { findOverflows } from '../../helpers/overflow.js'
import { openClient } from '../../helpers/pwa.js'

const SID = 'ses_e2echatgld'
const WIDTHS = [390, 1280]
const HEIGHT = 844
// The widest the list is when the gantt counts it narrow (ganttNarrow.js NARROW_MAX_PX).
const NARROW_MAX_PX = 680

const byId = (page, testid) => page.locator(`[data-testid=${testid}]`)
const rowOf = (page, title) => page.locator('[data-testid=deck-gantt-row]').filter({ has: page.locator('[data-testid=deck-gantt-pick]', { hasText: new RegExp(`^${title}$`) }) })
const boxOf = async (locator) => locator.evaluate((el) => { const { left, right, top, bottom } = el.getBoundingClientRect(); return { left, right, top, bottom } })
const centreOf = (box) => (box.left + box.right) / 2

async function openGantt(page, request, width) {
  await seedSession(request, 'e2e-chat-golden')
  await page.setViewportSize({ width, height: HEIGHT })
  await openClient(page, { sid: SID })
  await byId(page, 'deck-open-button').click()
  await byId(page, 'deck-screen').waitFor({ state: 'visible' })
  await byId(page, 'deck-nav-tasks').click()
  await byId(page, 'deck-task-scope').selectOption('all')
  await byId(page, 'deck-task-view-gantt').click()
  await byId(page, 'deck-gantt-scroll').waitFor({ state: 'visible' })
}

test.describe('golden: the gantt draws a row of one end', () => {
  test.use({ locale: 'ja-JP' })
  test.beforeAll(() => declareGanttEndsDeckBook())
  test.afterAll(() => dropGanttEndsDeckBook())

  for (const width of WIDTHS) {
    test(`the picture of every way a row's days stand, at ${width} px`, async ({ page, request }, testInfo) => {
      await openGantt(page, request, width)
      await page.screenshot({ path: testInfo.outputPath(`gantt-ends-${width}-start.png`) })
      await byId(page, 'deck-gantt-scroll').evaluate((region) => { region.scrollLeft = region.scrollWidth })
      await page.screenshot({ path: testInfo.outputPath(`gantt-ends-${width}-end.png`) })
    })
  }
  for (const width of WIDTHS) {
    test(`each way a row's days stand is its own shape with its own tag, in its frame, at ${width} px`, async ({ page, request }) => {
      await openGantt(page, request, width)
      const today = await byId(page, 'deck-gantt-day').evaluateAll((days) => days.find((day) => day.dataset.today)?.dataset.day)
      const dayOffset = (offset) => new Date(Date.parse(`${today}T00:00:00Z`) + offset * 86_400_000).toISOString().slice(0, 10)
      // The column of a day: the track of a row is as many equal columns as there are days (a day that carries a date on the axis is wider than its column).
      const days = await byId(page, 'deck-gantt-day').evaluateAll((all) => all.map((day) => day.dataset.day))
      const track = await boxOf(page.locator('[data-testid=deck-gantt-row] .deck-gantt-track').first())
      const dayBox = async (offset) => {
        const width = (track.right - track.left) / days.length
        const at = days.indexOf(dayOffset(offset))
        return { left: track.left + at * width, right: track.left + (at + 1) * width }
      }
      const shapeOf = (title) => rowOf(page, title).locator('[data-testid=deck-gantt-bar]')
      const tagOf = (title) => rowOf(page, title).locator('[data-testid=deck-gantt-tag]')

      // Both days: a bar and no tag. One day: a dot with its day.
      await expect(shapeOf('Both days')).toHaveAttribute('data-shape', 'bar')
      await expect(tagOf('Both days')).toHaveCount(0)
      await expect(shapeOf('One day')).toHaveClass(/deck-gantt-bar-point/)
      await expect(tagOf('One day')).toHaveAttribute('data-tag', 'day')

      // A due day only: a diamond in the middle of its day's column, no bar from the day the row was made, and the due day written beside it, to its right.
      await expect(shapeOf('Due only')).toHaveAttribute('data-shape', 'diamond')
      expect(Math.abs(centreOf(await boxOf(shapeOf('Due only'))) - centreOf(await dayBox(12)))).toBeLessThan(1.5)
      await expect(tagOf('Due only')).toHaveAttribute('data-tag', 'diamond')
      await expect(tagOf('Due only')).toContainText(new RegExp(`${Number(dayOffset(12).slice(5, 7))}/${Number(dayOffset(12).slice(8, 10))}`))
      expect((await boxOf(tagOf('Due only'))).left).toBeGreaterThanOrEqual((await boxOf(shapeOf('Due only'))).right - 1)
      await expect(shapeOf('Due only, late')).toHaveClass(/deck-gantt-bar-late/)

      // The shape in the right half of the days has its tag to its left, and the tag does not run into the diamond.
      await expect(tagOf('Due only, far right')).toHaveClass(/deck-gantt-tag-before/)
      expect((await boxOf(tagOf('Due only, far right'))).right).toBeLessThanOrEqual((await boxOf(shapeOf('Due only, far right'))).left + 1)

      // A start day only: an open bar from the start to today (a bar of the least width on the start day when that is after today), with its tag at its right.
      await expect(shapeOf('Start only, begun')).toHaveAttribute('data-shape', 'open')
      const begun = await boxOf(shapeOf('Start only, begun'))
      expect(begun.left).toBeLessThan((await dayBox(0)).left)
      expect(begun.right).toBeGreaterThan((await dayBox(0)).left)
      await expect(tagOf('Start only, begun')).toHaveAttribute('data-tag', 'open')
      expect((await boxOf(tagOf('Start only, begun'))).left).toBeGreaterThanOrEqual(begun.right - 1)
      await expect(shapeOf('Start only, ahead')).toHaveAttribute('data-shape', 'open')
      expect((await boxOf(shapeOf('Start only, ahead'))).left).toBeGreaterThan((await dayBox(0)).right)

      // No day at all: no bar. A wide view keeps its tag in view at the head of the days while they are moved to their end; a narrow view has no title column and writes the
      // title with the tag at today's line (G15), where they move with the days.
      await expect(rowOf(page, 'No days').locator('[data-testid=deck-gantt-bar], [data-testid=deck-gantt-edge]')).toHaveCount(0)
      await expect(tagOf('No days')).toHaveAttribute('data-tag', 'none')
      const frame = await boxOf(byId(page, 'deck-gantt-scroll'))
      if (width <= NARROW_MAX_PX) {
        const tag = await boxOf(tagOf('No days'))
        expect(tag.left, 'the tag of a row of no day stands at today\'s line').toBeGreaterThanOrEqual((await dayBox(0)).left - 1)
        expect(tag.right, 'the tag of a row of no day, the days at their start').toBeLessThanOrEqual(frame.right + 1)
      } else {
        for (const scroll of ['start', 'end']) {
          await byId(page, 'deck-gantt-scroll').evaluate((region, to) => { region.scrollLeft = to === 'end' ? region.scrollWidth : 0 }, scroll)
          const tag = await boxOf(tagOf('No days'))
          expect(tag.left, `the tag of a row of no day, the days at their ${scroll}`).toBeGreaterThanOrEqual(frame.left)
          expect(tag.right, `the tag of a row of no day, the days at their ${scroll}`).toBeLessThanOrEqual(frame.right + 1)
        }
      }

      expect(await findOverflows(page), `what sticks out of its frame at ${width} px`).toEqual([])
    })
  }
})