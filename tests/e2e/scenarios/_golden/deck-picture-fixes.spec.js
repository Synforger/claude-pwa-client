// Golden path: five things the pictures of the Deck screens showed wrong, over the picture notebook (helpers/load_picture_deck_sample.py), at 390 and 1280 px.
//   - the gantt: a bar that crosses an edge of the days has ◀ before it (left edge) or ▶ after it (right edge), and a row wholly outside is an arrow alone;
//   - the gantt at 390 px: the title column is wide enough for the titles of the rows to be told from each other;
//   - the list: a row that waits for another says who holds it, in the word of the tag at the right of that row ("You", a person, the tier);
//   - the list: a due day in another year is written on one line, and every row of the list is as high as the others of its kind;
//   - the tasks beside the calendar's grid: one line in the order of what to do first, each row with its name tag and the titles of the rows above it.
// Every test also takes the picture it is judged by (the test's output folder).

import { mkdirSync } from 'node:fs'
import { resolve } from 'node:path'
import { test, expect } from '@playwright/test'
import { declarePictureDeckBook, dropPictureDeckBook } from '../../helpers/deck-sample.js'
import { seedSession } from '../../helpers/fixture.js'
import { findOverflows } from '../../helpers/overflow.js'
import { openClient } from '../../helpers/pwa.js'

const SID = 'ses_e2echatgld'
const WIDTHS = [390, 1280]
const HEIGHT = 844

const byId = (page, testid) => page.locator(`[data-testid=${testid}]`)
const ganttRow = (page, title) => page.locator('[data-testid=deck-gantt-row]').filter({ has: page.locator('[data-testid=deck-gantt-pick]', { hasText: exactly(title) }) })
const listRow = (page, title) => page.locator('[data-testid=deck-list-title]', { hasText: exactly(title) }).locator('xpath=ancestor::*[@data-testid="deck-list-row"][1]')
// A title with the characters a regular expression reads (the brackets of "(間に合う)") matched as it is written.
const exactly = (text) => new RegExp(`^${text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}$`)
// The picture the test is judged by goes to the folder in PICTURE_DIR when it is set (a run that keeps them), else to the test's own output folder.
async function takePicture(page, testInfo, name) {
  const folder = process.env.PICTURE_DIR
  if (folder) mkdirSync(folder, { recursive: true })
  await page.screenshot({ path: folder ? resolve(folder, name) : testInfo.outputPath(name) })
}
const boxOf = async (locator) => locator.evaluate((el) => { const { left, right, top, bottom, height } = el.getBoundingClientRect(); return { left, right, top, bottom, height } })

async function openSeat(page, request, width, seat) {
  await seedSession(request, 'e2e-chat-golden')
  await page.setViewportSize({ width, height: HEIGHT })
  await openClient(page, { sid: SID })
  await byId(page, 'deck-open-button').click()
  await byId(page, 'deck-screen').waitFor({ state: 'visible' })
  await byId(page, `deck-nav-${seat}`).click()
}

async function openTasks(page, request, width, view) {
  await openSeat(page, request, width, 'tasks')
  await byId(page, 'deck-task-split-tier').selectOption('all')
  await byId(page, `deck-task-view-${view}`).click()
}

test.describe('golden: what the pictures of the Deck screens showed wrong', () => {
  test.use({ locale: 'ja-JP' })
  test.beforeAll(() => declarePictureDeckBook())
  test.afterAll(() => dropPictureDeckBook())

  for (const width of WIDTHS) {
    test(`the gantt: an arrow by the cut end of a bar, and an arrow alone for a row wholly outside, at ${width} px`, async ({ page, request }, testInfo) => {
      await openTasks(page, request, width, 'gantt')
      await byId(page, 'deck-gantt-scroll').waitFor({ state: 'visible' })
      await takePicture(page, testInfo, `gantt-${width}.png`)
      const cuts = async (title) => ganttRow(page, title).locator('[data-testid=deck-gantt-cut]').evaluateAll((arrows) => arrows.map((arrow) => `${arrow.dataset.cut}:${arrow.textContent}`))
      expect(await cuts('左の端をまたぐ棒')).toEqual(['before:◀'])
      expect(await cuts('右の端をまたぐ棒')).toEqual(['after:▶'])
      expect(await cuts('両方の端をまたぐ棒')).toEqual(['before:◀', 'after:▶'])
      expect(await cuts('端の中の棒')).toEqual([])
      // The arrow stands beside the bar, on the side it goes on to, and not over it.
      const bar = await boxOf(ganttRow(page, '左の端をまたぐ棒').locator('[data-testid=deck-gantt-bar]'))
      const before = await boxOf(ganttRow(page, '左の端をまたぐ棒').locator('[data-testid=deck-gantt-cut]'))
      expect(before.right, 'the arrow before the bar ends where the bar starts').toBeLessThanOrEqual(bar.left + 1)
      const farBar = await boxOf(ganttRow(page, '右の端をまたぐ棒').locator('[data-testid=deck-gantt-bar]'))
      const after = await boxOf(ganttRow(page, '右の端をまたぐ棒').locator('[data-testid=deck-gantt-cut]'))
      expect(after.left, 'the arrow after the bar starts where the bar ends').toBeGreaterThanOrEqual(farBar.right - 1)
      // A row wholly outside has no bar and one arrow, as before.
      for (const [title, edge] of [['左の外へ丸ごと出た行', 'before'], ['右の外へ丸ごと出た行', 'after']]) {
        await expect(ganttRow(page, title).locator('[data-testid=deck-gantt-bar]')).toHaveCount(0)
        await expect(ganttRow(page, title).locator('[data-testid=deck-gantt-edge]')).toHaveAttribute('data-edge', edge)
        await expect(ganttRow(page, title).locator('[data-testid=deck-gantt-cut]')).toHaveCount(0)
      }
      expect(await findOverflows(page), `what sticks out of its frame at ${width} px`).toEqual([])
    })
  }

  // A narrow view has no title column: each title stands beside its bar (G15) in the room its columns leave, cut at 12em, and a bar that leaves none carries it.
  test('the gantt at 390 px: the titles of the rows that wait for another are told apart beside their bars, in the frame, and a row is no higher for it', async ({ page, request }, testInfo) => {
    await openTasks(page, request, 390, 'gantt')
    await byId(page, 'deck-gantt-scroll').waitFor({ state: 'visible' })
    await takePicture(page, testInfo, 'gantt-titles-390.png')
    const waiting = ['依存の先 A', '依存で待つ B (間に合う)', '依存で待つ C (間に合わない)', '依存で待つ E (あなたの返事)']
    const rowHeight = (await boxOf(ganttRow(page, '端の中の棒'))).height
    for (const title of waiting) {
      const pick = page.locator('[data-testid=deck-gantt-pick]', { hasText: exactly(title) })
      // Enough of the title is seen to tell it from the others (whole, or "依存で待つ B (" at the least), and it stands inside its row's days, not past them.
      const box = await boxOf(pick)
      const cutAtRight = await pick.evaluate((button) => button.scrollWidth - button.clientWidth)
      expect(cutAtRight <= 1 || box.right - box.left >= 100, `how much of "${title}" is seen (${Math.round(box.right - box.left)} px, ${cutAtRight} px cut at the right)`).toBe(true)
      const track = await boxOf(ganttRow(page, title).locator('.deck-gantt-track'))
      expect(box.right, `the right edge of the title "${title}"`).toBeLessThanOrEqual(track.right + 1)
      expect(box.left, `the left edge of the title "${title}"`).toBeGreaterThanOrEqual(track.left - 1)
      expect(await pick.evaluate((button) => button.scrollHeight - button.clientHeight), `how much of "${title}" is cut off below`).toBeLessThanOrEqual(1)
      expect((await boxOf(ganttRow(page, title))).height, `the height of the row of "${title}"`).toBeLessThanOrEqual(rowHeight + 1)
    }
    // Whatever the days show, the first screen and the days moved to their end, the title of every row is seen (a title is held at the edge of what is seen, or stands
    // beside its bar there): no row looks empty because its title stands beyond an edge.
    for (const scroll of ['start', 'end']) {
      await byId(page, 'deck-gantt-scroll').evaluate((region, to) => { region.scrollLeft = to === 'end' ? region.scrollWidth : 0 }, scroll)
      await takePicture(page, testInfo, `gantt-titles-390-${scroll}.png`)
      const unseen = await page.locator('[data-testid=deck-gantt-pick]').evaluateAll((picks) => {
        const frame = document.querySelector('[data-testid=deck-gantt-scroll]').getBoundingClientRect()
        return picks.map((pick) => { const box = pick.getBoundingClientRect(); return [pick.textContent, Math.round(Math.min(box.right, frame.right) - Math.max(box.left, frame.left))] }).filter(([, seen]) => seen < 40)
      })
      expect(unseen, `the titles seen less than 40 px of, the days at their ${scroll}`).toEqual([])
    }
    expect(await findOverflows(page), 'what sticks out of its frame at 390 px').toEqual([])
  })

  // The operator's "show the table" brings the fixed column back at 390 px: there the titles are wide enough to be told from each other, whole on two lines.
  test('the gantt at 390 px with the table shown: the titles of the rows that wait for another are shown whole in the column, and a row is no higher for it', async ({ page, request }) => {
    await openTasks(page, request, 390, 'gantt')
    await byId(page, 'deck-gantt-scroll').waitFor({ state: 'visible' })
    await byId(page, 'deck-gantt-table-toggle').click()
    const waiting = ['依存の先 A', '依存で待つ B (間に合う)', '依存で待つ C (間に合わない)', '依存で待つ E (あなたの返事)']
    const rowHeight = (await boxOf(ganttRow(page, '端の中の棒'))).height
    for (const title of waiting) {
      const pick = page.locator('[data-testid=deck-gantt-pick]', { hasText: exactly(title) })
      // Whole: nothing of the title is cut off (it takes a second line, and not a third) and none of it is hidden by the days beside it.
      const cut = await pick.evaluate((button) => ({ over: button.scrollHeight - button.clientHeight, wide: button.scrollWidth - button.clientWidth }))
      expect(cut.over, `how much of "${title}" is cut off below`).toBeLessThanOrEqual(1)
      expect(cut.wide, `how much of "${title}" is cut off at the right`).toBeLessThanOrEqual(1)
      expect((await boxOf(ganttRow(page, title))).height, `the height of the row of "${title}"`).toBeLessThanOrEqual(rowHeight + 1)
    }
    // The days beside the column are still seen.
    const frame = await boxOf(byId(page, 'deck-gantt-scroll'))
    const column = await boxOf(page.locator('[data-testid=deck-gantt-title]').first())
    expect(frame.right - column.right, 'the width of the days that is seen beside the title column').toBeGreaterThanOrEqual(100)
    expect(await findOverflows(page), 'what sticks out of its frame at 390 px').toEqual([])
  })

  for (const width of WIDTHS) {
    test(`the list: who holds the row a row waits for, and a due day of next year on one line, at ${width} px`, async ({ page, request }, testInfo) => {
      await openTasks(page, request, width, 'list')
      await byId(page, 'deck-list').waitFor({ state: 'visible' })
      await takePicture(page, testInfo, `list-${width}.png`)
      const blockers = (title) => listRow(page, title).locator('[data-testid=deck-list-blocker]').allTextContents()
      expect(await blockers('依存で待つ B (間に合う)')).toEqual(['待ち: 依存の先 A (AP / Deck)'])
      expect(await blockers('依存で待つ E (あなたの返事)')).toEqual(['待ち: あなたの返事 D (あなた)'])
      // The due day of next year is on one line, as every other due day is.
      const due = listRow(page, '年をまたぐ due').locator('[data-testid=deck-list-due]').first()
      const other = listRow(page, '今日が due の行').locator('[data-testid=deck-list-due]').first()
      const lineHeight = (await boxOf(other)).height
      expect((await boxOf(due)).height, 'the due day of next year is as high as one of this year').toBeLessThanOrEqual(lineHeight + 1)
      expect((await boxOf(listRow(page, '年をまたぐ due'))).height, 'the row of the due day of next year').toBeLessThanOrEqual((await boxOf(listRow(page, '今日が due の行'))).height + 1)
      // Every due day of the list, of this year and of next, is on one line.
      const heights = await page.locator('[data-testid=deck-list-due]').evaluateAll((cells) => cells.map((cell) => Math.round(cell.getBoundingClientRect().height)))
      expect(new Set(heights).size, `the heights of the due days: ${heights.join(',')}`).toBe(1)
      expect(await findOverflows(page), `what sticks out of its frame at ${width} px`).toEqual([])
    })
  }

  for (const width of WIDTHS) {
    for (const view of ['today', 'week', 'month']) {
      test(`the tasks beside the ${view} grid: one line in the order of what to do first, with the way above each row, at ${width} px`, async ({ page, request }, testInfo) => {
        await openSeat(page, request, width, 'calendar')
        await byId(page, `deck-calendar-view-${view}`).click()
        await byId(page, 'deck-cal-tasks').waitFor({ state: 'visible' })
        await takePicture(page, testInfo, `calendar-${view}-${width}.png`)
        const levels = await page.locator('[data-testid=deck-cal-row]').evaluateAll((rows) => rows.map((row) => row.dataset.level))
        expect(levels.length).toBeGreaterThan(0)
        expect(levels.filter((level) => level === 'goal' || level === 'project'), 'a level above the tasks stands as a row of its own only when it has a day itself').toEqual([])
        // Every row has its name tag, and a row under a task or a project names what it stands under.
        const rows = page.locator('[data-testid=deck-cal-row]')
        await expect(rows.first().locator('[data-testid=deck-list-level]')).toHaveCount(1)
        const ways = await page.locator('[data-testid=deck-cal-path]').allTextContents()
        expect(ways.length).toBe(levels.length)
        expect(ways.every((way) => way.includes('目標: 絵を撮る › PJ: 絵の行'))).toBe(true)
        // No fold and no heading of a level: the rows are the one line.
        await expect(page.locator('[data-testid=deck-cal-tasks] [data-testid=deck-list-fold]')).toHaveCount(0)
        expect(await findOverflows(page), `what sticks out of its frame at ${width} px`).toEqual([])
      })
    }
  }
})
