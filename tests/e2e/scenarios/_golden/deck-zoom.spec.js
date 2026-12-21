// Golden path: the calendar's day, week and month, the gantt and the kanban zoom in and out, on a wide screen (1280 px) and a phone (390 px), and a press on "fit" draws the whole of a screen in one screen.
// Over the sample notebook of Deck and the notebook of the week with long titles (helpers/load_week_titles_deck_sample.py). The buttons (−, the percent, +, fit), Ctrl with the wheel and two fingers (touch events
// made in the page, as a browser without a touch screen has none) change the size of the drawing, the choice is kept on the device for each screen and is there after a reload, a screen too small for its
// words leaves them out (`data-zoom-detail`) and a press on what is left still opens the sheet of the row or the event. The pictures are kept in the test's output folder.

import { test, expect } from '@playwright/test'
import { declareWeekTitlesDeckBook, dropWeekTitlesDeckBook, loadDeckSample, readDeckRows, setDue } from '../../helpers/deck-sample.js'
import { seedSession } from '../../helpers/fixture.js'
import { openClient, openDeck } from '../../helpers/pwa.js'

const SID = 'ses_e2echatgld'
const SIZES = [{ name: 'wide', width: 1280, height: 800 }, { name: 'phone', width: 390, height: 844 }]
// The sample's rows are given today as their day, so that the week and the day hold tasks.
const TODAY_ROWS = ['Tables and rules', 'Phone signing']
// The zoom is kept under this key of the device (zoomState.js).
const ZOOM_KEY = 'deck.zoom'
// What a sub-pixel rounding may add.
const TOLERANCE_PX = 2
// A little over the time a zoom takes to settle (useZoom.js) and the grid to be drawn at it.
const SETTLE_MS = 600

const byId = (page, testid) => page.locator(`[data-testid=${testid}]`)
const percent = async (page) => Number((await byId(page, 'deck-zoom-reset').textContent()).replace('%', ''))
const kept = (page) => page.evaluate((key) => JSON.parse(localStorage.getItem(key) ?? '{}'), ZOOM_KEY)

async function openSeat(page, request, size, seat, view) {
  await seedSession(request, 'e2e-chat-golden')
  await page.setViewportSize({ width: size.width, height: size.height })
  await openClient(page, { sid: SID })
  await openDeck(page)
  await byId(page, `deck-nav-${seat}`).click()
  if (view) await byId(page, view).click()
}

// Two fingers on `selector` that stand `from` pixels apart and go to `to` pixels apart. WebKit has no `Touch` or `TouchEvent` to make, so the event is a plain one that carries the touches the
// screen reads (where each finger is).
async function pinch(page, selector, from, to) {
  await page.evaluate(({ selector: css, from: start, to: end }) => {
    const element = document.querySelector(css)
    const box = element.getBoundingClientRect()
    const centre = { x: box.left + box.width / 2, y: box.top + box.height / 2 }
    const touches = (gap) => [1, 2].map((id) => ({ identifier: id, target: element, clientX: centre.x + (id === 1 ? -gap : gap) / 2, clientY: centre.y }))
    const fire = (type, gap) => {
      const event = new Event(type, { bubbles: true, cancelable: true })
      Object.defineProperty(event, 'touches', { value: gap ? touches(gap) : [] })
      Object.defineProperty(event, 'targetTouches', { value: gap ? touches(gap) : [] })
      element.dispatchEvent(event)
    }
    fire('touchstart', start)
    fire('touchmove', (start + end) / 2)
    fire('touchmove', end)
    fire('touchend', 0)
  }, { selector, from, to })
}

// What a grid of the week or the day holds beyond its frame: sideways (the days) and down (the hours).
const gridOverflow = (page) => page.evaluate(() => {
  const host = document.querySelector('[data-testid=deck-week-grid]')
  const harness = host.querySelector('.fc-view-harness')
  const hours = host.querySelector('.fc-timegrid-body').closest('.fc-scroller')
  return { sideways: harness.scrollWidth - harness.clientWidth, down: hours.scrollHeight - hours.clientHeight, slot: host.querySelector('.fc-timegrid-slot').getBoundingClientRect().height }
})

test.describe('golden: zoom', () => {
  test.beforeAll(() => declareWeekTitlesDeckBook())
  test.afterAll(() => dropWeekTitlesDeckBook())
  test.beforeEach(async ({ request }) => {
    loadDeckSample()
    const { today } = await readDeckRows(request)
    for (const title of TODAY_ROWS) await setDue(request, title, today)
  })

  for (const size of SIZES) {
    test(`the week at ${size.width} px: fit draws the seven days and every hour in one screen, a press on an event still opens its sheet`, async ({ page, request }, testInfo) => {
      await openSeat(page, request, size, 'calendar')
      const grid = byId(page, 'deck-week-grid')
      await expect(grid).toHaveAttribute('data-week-fit', 'fitted')
      await page.screenshot({ path: testInfo.outputPath(`week-${size.name}-100.png`) })
      await byId(page, 'deck-zoom-fit').click()
      // the choice is told to the screen once the fingers (here, the press) have settled, and the grid is drawn again at it
      await expect.poll(() => percent(page)).toBeLessThan(100)
      await expect.poll(async () => { const { sideways, down } = await gridOverflow(page); return Math.max(sideways, down) <= TOLERANCE_PX }).toBe(true)
      await page.waitForTimeout(SETTLE_MS)
      // the whole grid stands inside what the screen shows of the page (on a phone the tasks are under the grid and the page scrolls, so the frame must not be taller than the screen)
      const room = await page.evaluate(() => ({ grid: document.querySelector('[data-testid=deck-week-grid]').getBoundingClientRect().bottom, view: document.querySelector('.deck-view').getBoundingClientRect().bottom }))
      expect(room.grid).toBeLessThanOrEqual(room.view + TOLERANCE_PX)
      // the zoom is on the grid's wrapper and says how much it draws
      await expect(page.locator('.deck-week-calendar')).toHaveAttribute('data-zoom-detail', /full|compact|dots/)
      await page.screenshot({ path: testInfo.outputPath(`week-${size.name}-fit.png`) })
      const event = grid.locator('.fc-timegrid-event').first()
      await expect(event).toBeVisible()
      await event.click({ force: true })
      await expect(byId(page, 'deck-sheet')).toBeVisible()
    })
  }

  test('the week: the buttons, Ctrl with the wheel and two fingers change the size, and the choice is kept for the screen and is there after a reload', async ({ page, request }, testInfo) => {
    await openSeat(page, request, SIZES[0], 'calendar')
    await expect(byId(page, 'deck-week-grid')).toHaveAttribute('data-week-fit', 'fitted')
    expect(await percent(page)).toBe(100)
    const slotAt100 = (await gridOverflow(page)).slot
    await byId(page, 'deck-zoom-in').click()
    await expect(byId(page, 'deck-zoom-reset')).toHaveText('125%')
    await expect.poll(async () => (await gridOverflow(page)).slot).toBeGreaterThan(slotAt100 * 1.2)
    await page.waitForTimeout(SETTLE_MS)
    await page.screenshot({ path: testInfo.outputPath('week-wide-125.png') })
    // Ctrl with the wheel (a pinch of a trackpad is that): out
    // (the wheel is an event made in the page: the mobile WebKit under test has no mouse wheel to turn)
    await page.evaluate(() => {
      const frame = document.querySelector('.deck-week-calendar')
      const box = frame.getBoundingClientRect()
      frame.dispatchEvent(new WheelEvent('wheel', { bubbles: true, cancelable: true, ctrlKey: true, deltaY: 120, deltaMode: 0, clientX: box.left + box.width / 2, clientY: box.top + box.height / 2 }))
    })
    await expect.poll(() => percent(page)).toBeLessThan(125)
    // two fingers: apart is in
    const before = await percent(page)
    await pinch(page, '.deck-week-calendar', 100, 200)
    await expect.poll(() => percent(page)).toBeGreaterThan(before * 1.5)
    // the choice is the week's alone and stays after a reload
    const chosen = await percent(page)
    expect((await kept(page)).week).toBeCloseTo(chosen / 100, 1)
    expect((await kept(page)).month).toBeUndefined()
    await page.reload()
    await openDeck(page)
    await byId(page, 'deck-nav-calendar').click()
    await expect(byId(page, 'deck-week-grid')).toHaveAttribute('data-week-fit', 'fitted')
    await expect(byId(page, 'deck-zoom-reset')).toHaveText(`${chosen}%`)
    // the percent returns to 100%
    await byId(page, 'deck-zoom-reset').click()
    await expect(byId(page, 'deck-zoom-reset')).toHaveText('100%')
    expect((await kept(page)).week).toBeUndefined()
  })

  test('a week drawn too small for its words leaves the words out and keeps the boxes, and a press on one opens its sheet', async ({ page, request }, testInfo) => {
    await openSeat(page, request, SIZES[1], 'calendar')
    await expect(byId(page, 'deck-week-grid')).toHaveAttribute('data-week-fit', 'fitted')
    for (let press = 0; press < 12; press += 1) await byId(page, 'deck-zoom-out').click()
    await expect(page.locator('.deck-week-calendar')).toHaveAttribute('data-zoom-detail', 'dots')
    const title = byId(page, 'deck-week-grid').locator('.fc-timegrid-event .fc-event-title').first()
    await expect(title).toBeHidden()
    await page.waitForTimeout(SETTLE_MS)
    await page.screenshot({ path: testInfo.outputPath('week-phone-dots.png') })
    const box = byId(page, 'deck-week-grid').locator('.fc-timegrid-event').first()
    await expect(box).toBeVisible()
    await box.click({ force: true })
    await expect(byId(page, 'deck-sheet')).toBeVisible()
  })

  test('the day: a half hour is as tall as the zoom says and fit draws the whole day in one screen', async ({ page, request }, testInfo) => {
    await openSeat(page, request, SIZES[0], 'calendar', 'deck-calendar-view-today')
    await expect(byId(page, 'deck-week-grid').locator('.fc-timegrid-slot').first()).toBeVisible()
    const slotAt100 = (await gridOverflow(page)).slot
    await byId(page, 'deck-zoom-in').click()
    await byId(page, 'deck-zoom-in').click()
    await expect.poll(async () => (await gridOverflow(page)).slot).toBeGreaterThan(slotAt100 * 1.4)
    await page.waitForTimeout(SETTLE_MS)
    await page.screenshot({ path: testInfo.outputPath('day-wide-156.png') })
    await byId(page, 'deck-zoom-fit').click()
    await expect.poll(async () => (await gridOverflow(page)).down <= TOLERANCE_PX).toBe(true)
    expect((await kept(page)).today).toBeLessThanOrEqual(1)
  })

  test('the month: drawn larger from 100% up (it is the whole month already), the grid scrolls and its bar stays', async ({ page, request }, testInfo) => {
    await openSeat(page, request, SIZES[1], 'calendar', 'deck-calendar-view-month')
    const grid = byId(page, 'deck-month-grid')
    await expect(grid.locator('.fc-daygrid-day').first()).toBeVisible()
    await expect(byId(page, 'deck-zoom-out')).toBeDisabled()
    const frame = page.locator('.deck-week-calendar')
    const sizeAt = () => grid.evaluate((host) => ({ width: host.getBoundingClientRect().width, height: host.getBoundingClientRect().height }))
    const at100 = await sizeAt()
    await byId(page, 'deck-zoom-in').click()
    await byId(page, 'deck-zoom-in').click()
    await expect.poll(async () => (await sizeAt()).width).toBeGreaterThan(at100.width * 1.5)
    expect(await frame.evaluate((node) => node.scrollWidth - node.clientWidth)).toBeGreaterThan(50)
    await page.screenshot({ path: testInfo.outputPath('month-phone-156.png') })
    // the bar of the grid (prev, next, today) stays inside the frame while the grid is moved sideways
    await frame.evaluate((node) => { node.scrollLeft = node.scrollWidth })
    const bar = await grid.locator('.fc-header-toolbar').boundingBox()
    const inFrame = await frame.boundingBox()
    expect(bar.x).toBeGreaterThanOrEqual(inFrame.x - TOLERANCE_PX)
    expect(bar.x + bar.width).toBeLessThanOrEqual(inFrame.x + inFrame.width + TOLERANCE_PX)
  })

  for (const size of SIZES) {
    test(`the gantt at ${size.width} px: fit draws every row and every day in one screen, and a press on a title still opens the sheet`, async ({ page, request }, testInfo) => {
      await openSeat(page, request, size, 'tasks', 'deck-task-view-gantt')
      await expect(byId(page, 'deck-gantt-chart')).toBeVisible()
      await page.screenshot({ path: testInfo.outputPath(`gantt-${size.name}-100.png`) })
      const rowHeightAt100 = await byId(page, 'deck-gantt-row').first().evaluate((row) => row.getBoundingClientRect().height)
      // out first: on a wide screen the sample's chart is the whole chart already at 100%, and fit never draws larger than that
      await byId(page, 'deck-zoom-out').click()
      await byId(page, 'deck-zoom-out').click()
      await expect.poll(() => byId(page, 'deck-gantt-row').first().evaluate((row) => row.getBoundingClientRect().height)).toBeLessThan(rowHeightAt100)
      await page.screenshot({ path: testInfo.outputPath(`gantt-${size.name}-64.png`) })
      await byId(page, 'deck-zoom-fit').click()
      await expect.poll(async () => page.evaluate(() => {
        const scroll = document.querySelector('[data-testid=deck-gantt-scroll]')
        const view = document.querySelector('.deck-view')
        return Math.max(scroll.scrollWidth - scroll.clientWidth, view.scrollHeight - view.clientHeight)
      })).toBeLessThanOrEqual(TOLERANCE_PX)
      await expect.poll(() => percent(page)).toBeLessThanOrEqual(100)
      await page.screenshot({ path: testInfo.outputPath(`gantt-${size.name}-fit.png`) })
      await page.locator('[data-testid=deck-gantt-title] [data-testid=deck-table-open]').first().click()
      await expect(byId(page, 'deck-sheet')).toBeVisible()
    })
  }

  for (const size of SIZES) {
    test(`the kanban at ${size.width} px: fit draws every column and every band in one screen, and a press on a card's title still opens the sheet`, async ({ page, request }, testInfo) => {
      await openSeat(page, request, size, 'tasks', 'deck-task-view-kanban')
      await expect(byId(page, 'deck-kanban-board')).toBeVisible()
      await page.screenshot({ path: testInfo.outputPath(`kanban-${size.name}-100.png`) })
      await byId(page, 'deck-zoom-fit').click()
      await expect.poll(async () => page.evaluate(() => {
        const scroll = document.querySelector('.deck-kanban-scroll')
        const view = document.querySelector('.deck-view')
        return Math.max(scroll.scrollWidth - scroll.clientWidth, view.scrollHeight - view.clientHeight)
      })).toBeLessThanOrEqual(TOLERANCE_PX)
      await expect.poll(() => percent(page)).toBeLessThan(100)
      await page.screenshot({ path: testInfo.outputPath(`kanban-${size.name}-fit.png`) })
      await byId(page, 'deck-kanban-title').first().locator('button').first().click({ force: true })
      await expect(byId(page, 'deck-sheet')).toBeVisible()
    })
  }

  test('the kanban: two fingers change the size and the choice is the kanban\'s alone', async ({ page, request }) => {
    await openSeat(page, request, SIZES[1], 'tasks', 'deck-task-view-kanban')
    await expect(byId(page, 'deck-kanban-board')).toBeVisible()
    await pinch(page, '.deck-kanban', 200, 100)
    await expect.poll(() => percent(page)).toBeLessThan(60)
    const chosen = await percent(page)
    await byId(page, 'deck-task-view-gantt').click()
    await expect(byId(page, 'deck-gantt-chart')).toBeVisible()
    expect(await percent(page)).toBe(100)
    expect((await kept(page)).kanban).toBeCloseTo(chosen / 100, 1)
  })
})
