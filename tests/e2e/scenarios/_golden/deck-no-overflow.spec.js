// Golden path: no screen of Deck lets its content out of its frame, on a phone (390 px) and on a wide screen (1280 px). The notebook is of rows as long as the
// screens ever meet them (a title of 60 characters, a tier of four names of 20, long labels, reasons and conditions: helpers/load_long_deck_sample.py), and
// every screen is opened over it with its "?" help open (and the face of its "Display ▾" button, which stays open as the views are switched): your turn (the questions with a row's drawer open, the proposals with the changes), the tasks
// (the list, the kanban, the gantt) and the calendar (today, the week, the month). What counts as sticking out is in helpers/overflow.js.
//
// The kanban and the gantt are the two places that move sideways: only their own region does, never the page or the screen of Deck. The test moves the
// region and looks at the screen.

import { test, expect } from '@playwright/test'
import { declareLongDeckBook, dropLongDeckBook } from '../../helpers/deck-sample.js'
import { seedSession } from '../../helpers/fixture.js'
import { findOverflows } from '../../helpers/overflow.js'
import { openClient, openDeck } from '../../helpers/pwa.js'

const SID = 'ses_e2echatgld'
const WIDTHS = [390, 1280]
const PHONE = 390
const HEIGHT = 844

const byId = (page, testid) => page.locator(`[data-testid=${testid}]`)

async function openDeckAt(page, request, width) {
  await seedSession(request, 'e2e-chat-golden')
  await page.setViewportSize({ width, height: HEIGHT })
  await openClient(page, { sid: SID })
  await openDeck(page)
  await byId(page, 'deck-screen').waitFor({ state: 'visible' })
}

// The screens in the order they are opened. Each `open` brings the screen up, and the "?" of a screen is pressed by the step that names it.
const openSeat = (id) => async (page) => { await byId(page, `deck-nav-${id}`).click() }
const press = (testid) => async (page) => { await byId(page, testid).first().click() }
const allRows = (testid) => async (page) => { await byId(page, testid).selectOption('all') }
// Open every card or row that opens and is shut (a card of a proposal or of changes, a row of the questions), so that what is inside them is in the screen.
const openAll = (scope) => async (page) => {
  const shut = page.locator(`[data-testid=${scope}] [data-testid=deck-row-toggle][aria-expanded=false]`)
  while ((await shut.count()) > 0) await shut.first().click()
}

const SCREENS = [
  { name: 'turn-questions', open: openSeat('your_turn'), ready: 'deck-row' },
  { name: 'turn-drawer', open: openAll('deck-your-turn'), ready: 'deck-row-drawer' },
  { name: 'turn-dos', open: press('deck-switch-dos'), ready: 'deck-do-row' },
  { name: 'turn-proposals', open: async (page) => { await press('deck-switch-proposals')(page); await openAll('deck-inbox')(page) }, ready: 'deck-proposal' },
  { name: 'turn-watch', open: async (page) => { await press('deck-switch-watch')(page); await openAll('deck-watch')(page) }, ready: 'deck-changed-body' },
  { name: 'turn-help', open: press('deck-turn-help'), ready: 'deck-help-panel' },
  { name: 'task-list', open: async (page) => { await openSeat('tasks')(page); await allRows('deck-task-split-tier')(page) }, ready: 'deck-list-row' },
  { name: 'task-list-display', open: press('deck-task-display'), ready: 'deck-display-face' },
  { name: 'task-list-help', open: press('deck-task-help'), ready: 'deck-help-panel' },
  { name: 'task-kanban', open: async (page) => { await press('deck-task-help')(page); await press('deck-task-view-kanban')(page) }, ready: 'deck-kanban-card' },
  { name: 'task-kanban-help', open: press('deck-task-help'), ready: 'deck-help-panel' },
  { name: 'task-gantt', open: async (page) => { await press('deck-task-help')(page); await press('deck-task-view-gantt')(page) }, ready: 'deck-gantt-scroll' },
  { name: 'task-gantt-help', open: press('deck-task-help'), ready: 'deck-help-panel' },
  { name: 'calendar-week', open: async (page) => { await openSeat('calendar')(page); await allRows('deck-calendar-split-tier')(page) }, ready: 'deck-week-grid' },
  { name: 'calendar-week-display', open: press('deck-calendar-display'), ready: 'deck-display-face' },
  { name: 'calendar-week-help', open: press('deck-calendar-help'), ready: 'deck-help-panel' },
  { name: 'calendar-today', open: async (page) => { await press('deck-calendar-help')(page); await press('deck-calendar-view-today')(page) }, ready: 'deck-week-grid' },
  { name: 'calendar-today-help', open: press('deck-calendar-help'), ready: 'deck-help-panel' },
  { name: 'calendar-month', open: async (page) => { await press('deck-calendar-help')(page); await press('deck-calendar-view-month')(page) }, ready: 'deck-month-grid' },
  { name: 'calendar-month-help', open: press('deck-calendar-help'), ready: 'deck-help-panel' },
]

test.describe('golden: Deck screens keep their content in their frames', () => {
  test.beforeAll(() => declareLongDeckBook())
  test.afterAll(() => dropLongDeckBook())

  for (const width of WIDTHS) {
    test(`every screen of Deck holds its content at ${width} px`, async ({ page, request }, testInfo) => {
      await openDeckAt(page, request, width)
      const stuckOut = {}
      for (const screen of SCREENS) {
        await screen.open(page)
        await byId(page, screen.ready).first().waitFor({ state: 'visible' })
        await page.screenshot({ path: testInfo.outputPath(`${screen.name}-${width}.png`) })
        const lines = await findOverflows(page)
        if (lines.length > 0) stuckOut[screen.name] = lines
      }
      expect(stuckOut, `what sticks out of its frame at ${width} px`).toEqual({})
    })
  }

  test('the kanban and the gantt move sideways inside their own region on a phone, and the screen, the bars and the page stay', async ({ page, request }, testInfo) => {
    await openDeckAt(page, request, PHONE)
    await openSeat('tasks')(page)
    await allRows('deck-task-split-tier')(page)
    const scrollLeftOf = (selector) => page.evaluate((sel) => document.querySelector(sel).scrollLeft, selector)
    // The stops: the kanban stops at the head of the 2nd and of the last column (the board's end), the gantt at a third and at the end of its days.
    const stops = {
      kanban: (region) => page.evaluate((sel) => {
        const scroller = document.querySelector(sel)
        const heads = [...scroller.querySelectorAll('[data-testid=deck-kanban-column]')]
        const at = (head) => head.getBoundingClientRect().left - scroller.getBoundingClientRect().left + scroller.scrollLeft
        return [['column2', at(heads[1])], ['column4', at(heads[3])]]
      }, region),
      gantt: (region) => page.evaluate((sel) => {
        const scroller = document.querySelector(sel)
        const reach = scroller.scrollWidth - scroller.clientWidth
        return [['third', reach / 3], ['end', reach]]
      }, region),
    }
    const views = [['kanban', '.deck-kanban-scroll', 'deck-kanban-card'], ['gantt', '[data-testid=deck-gantt-scroll]', 'deck-gantt-scroll']]
    for (const [view, region, ready] of views) {
      await press(`deck-task-view-${view}`)(page)
      await byId(page, ready).first().waitFor({ state: 'visible' })
      expect(await findOverflows(page), `${view}: what sticks out before moving the region`).toEqual([])
      await page.screenshot({ path: testInfo.outputPath(`${view}-start-${PHONE}.png`) })
      for (const [stop, to] of await stops[view](region)) {
        await page.evaluate(({ sel, left }) => { document.querySelector(sel).scrollLeft = left }, { sel: region, left: Math.round(to) })
        await expect.poll(() => scrollLeftOf(region), `${view}: the region moves to ${stop}`).toBeGreaterThan(0)
        for (const frame of ['.deck-view', '.deck-screen', '.deck-seat', 'html']) {
          expect(await scrollLeftOf(frame), `${view}: ${frame} stays still at ${stop}`).toBe(0)
        }
        expect(await findOverflows(page), `${view}: what sticks out at ${stop}`).toEqual([])
        await page.screenshot({ path: testInfo.outputPath(`${view}-${stop}-${PHONE}.png`) })
      }
    }
  })
})
