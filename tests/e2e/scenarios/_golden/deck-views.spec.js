// Golden path: the Deck screens over the sample notebook of Deck (backend/deck/sample/sample_deck.py).
// The task seat's list shows the goals, projects and tasks as one tree (a project a card with its tasks inside) with every row at first (no tier of the open tab narrows it),
// the calendar seat's week draws a grid with the calendar's events and the days of the tasks together, with the tasks of the week beside it (under it on a phone: the calendar is first on a phone too), and
// the bar's tier choice cuts both, and a row moved among its brothers in the list stays there after a reload because the backend holds the new order.

import { test, expect } from '@playwright/test'
import { loadDeckSample, readDeckRows, setDue } from '../../helpers/deck-sample.js'
import { seedSession } from '../../helpers/fixture.js'
import { openClient, openDeck } from '../../helpers/pwa.js'

const SID = 'ses_e2echatgld'
const GOAL = 'Ship Deck'
const PROJECTS = ['Deck core', 'Deploy']
const PROJECT = 'Deck core'
// The row that stands for the week: given today as its day, as the sample's own days (December 2026) fall out of the weeks the screen reads once that month is past.
const WEEK_ROW = 'Tables and rules'
// A row the operator cancelled is kept out of the tasks of the week even on a day inside it; a row whose day is long past is not in the week (a day far ahead
// would stand past the deadline of its goal, which the backend refuses).
// A task of a tab that is due in the week.
const CUT_ROW = 'Phone signing'
const CANCELLED_ROW = 'Own calendar widget'
const FAR_ROW = 'Release notes'
const FAR_DAYS = -40

// The row of the tasks beside the calendar's grid whose own title is `title`, found inside `scope` (a locator).
const calendarRow = (scope, title, level) => scope.locator(`[data-testid=deck-cal-row][data-level=${level}]`).filter({ has: scope.page().locator('[data-testid=deck-cal-title]', { hasText: new RegExp(`^${title}$`) }) })
// The row whose own title is `title`: a card holds the rows of its tasks, so the row is found from its title, not by the titles inside it.
const listRow = (page, title) => page.locator('[data-testid=deck-list-title]', { hasText: new RegExp(`^${title}$`) }).locator('xpath=ancestor::*[@data-testid="deck-list-row"][1]')
const rowId = (row) => row.getAttribute('data-row-id')
// The titles of the rows under one parent, from the top (the sample has a second goal of its own with a project under it).
// A card holds the titles of its tasks, so each row gives its own title: the first one inside it.
const titlesUnder = (page, parentId) => page.locator(`[data-testid=deck-list-row][data-parent="${parentId}"]`)
  .evaluateAll((rows) => rows.map((row) => row.querySelector('[data-testid=deck-list-title]').textContent))

// The seats are the column or the band of the screen: "your turn", "tasks" and "calendar"; a seat opens on its first view (the list, the week).
async function openDeckAt(page, request, seat) {
  await seedSession(request, 'e2e-chat-golden')
  await openClient(page, { sid: SID })
  await openDeck(page)
  await page.locator(`[data-testid=deck-nav-${seat}]`).click()
  // the task seat opens on the table; the tree is what these scenarios read
  if (seat === 'tasks') await page.locator('[data-testid=deck-task-view-list]').click()
}

// The tree of the list starts in the order of what to do first, and a row is moved among its brothers only in the hand's order (the handle of the other orders is off): the operator chooses it first.
async function chooseHandsOrder(page) {
  await page.locator('[data-testid=deck-task-display]').click()
  await page.locator('[data-testid=deck-task-order]').selectOption('hand')
  await page.keyboard.press('Escape')
}

test.describe('Deck screens', () => {
  test.beforeEach(async ({ request }) => {
    loadDeckSample()
    const { today } = await readDeckRows(request)
    await setDue(request, WEEK_ROW, today)
    await setDue(request, CUT_ROW, today)
    await setDue(request, CANCELLED_ROW, today)
    await setDue(request, FAR_ROW, dayFrom(today, FAR_DAYS))
  })

  test('the list shows the goal, its projects and their tasks as a tree, every row at first', async ({ page, request }) => {
    await openDeckAt(page, request, 'tasks')
    await expect(page.locator('[data-testid=deck-task-view-list]')).toHaveAttribute('aria-pressed', 'true')
    // no tier of the open tab narrows the list: the rows of the sample are all there without a press (the filters stand in the face of the Display button)
    await page.locator('[data-testid=deck-task-display]').click()
    await expect(page.locator('[data-testid=deck-task-split-tier]')).toHaveValue('all')
    await expect(page.locator('[data-testid=deck-list-none-shown]')).toHaveCount(0)
    const goal = listRow(page, GOAL)
    await expect(goal).toHaveCount(1)
    await expect(goal).toHaveAttribute('data-level', 'goal')
    const goalId = await rowId(goal)
    for (const title of PROJECTS) {
      await expect(listRow(page, title)).toHaveAttribute('data-level', 'project')
      await expect(listRow(page, title)).toHaveAttribute('data-parent', goalId)
    }
    const core = listRow(page, 'Deck core')
    await expect(listRow(page, 'Tables and rules')).toHaveAttribute('data-level', 'task')
    await expect(listRow(page, 'Tables and rules')).toHaveAttribute('data-parent', await rowId(core))
    await expect(listRow(page, 'Phone signing')).toHaveAttribute('data-parent', await rowId(listRow(page, 'Deploy')))
    // a task keeps its subtasks folded until it is pressed
    await expect(listRow(page, 'Write the migration')).toHaveCount(0)
    await listRow(page, 'Tables and rules').locator('[data-testid=deck-list-fold]').first().click()
    await expect(listRow(page, 'Write the migration')).toHaveAttribute('data-parent', await rowId(listRow(page, 'Tables and rules')))
    // closed rows stay out until asked for (the face's choice of how they show)
    await expect(listRow(page, 'Write the plan')).toHaveCount(0)
    await page.locator('[data-testid=deck-view-closed-flow]').check()
    await expect(listRow(page, 'Write the plan')).toHaveCount(1)
  })

  test('the week draws its grid with the events and the days of the tasks, and the tasks of the week beside it, kept to the tier the bar picks', async ({ page, request }) => {
    await openDeckAt(page, request, 'calendar')
    await expect(page.locator('[data-testid=deck-calendar-view-week]')).toHaveAttribute('aria-pressed', 'true')
    const grid = page.locator('[data-testid=deck-week-grid]')
    await expect(grid.locator('.fc-timegrid')).toBeVisible()
    // the days of the tasks stand in the grid with no switch to press, and no tier of the open tab narrows them
    await expect(page.locator('[data-testid=deck-calendar-split-tier]')).toHaveValue('all')
    await expect(grid.locator('.fc-event').filter({ hasText: WEEK_ROW })).toHaveCount(1)
    await expect(grid.locator('.fc-event').filter({ hasText: CUT_ROW })).toHaveCount(1)
    // the tasks of the week: the row that has its day in the week, in the one line of rows, with the titles of the rows above it (the goal, then the project) under its title and its state
    const aside = page.locator('[data-testid=deck-week-today]')
    const tasks = aside.locator('[data-testid=deck-cal-tasks]')
    const row = calendarRow(tasks, WEEK_ROW, 'task')
    await expect(row).toHaveCount(1)
    await expect(row.locator('[data-testid=deck-cal-path]')).toHaveText(`${GOAL} › ${PROJECT}`)
    await expect(row.locator('[data-testid=deck-list-state]').first()).toBeVisible()
    // a cancelled row with its day in the week and a row whose day is long past are not among them
    await expect(calendarRow(tasks, CANCELLED_ROW, 'task')).toHaveCount(0)
    await expect(calendarRow(tasks, FAR_ROW, 'task')).toHaveCount(0)
    // the tier choice is "all" and the tiers that hold a row, with "and below" after each (the sample's rows are not under a tier, so it is "all" alone), and never the operator's own rows;
    // the cut by a tier is tried in deck-tier-scope.spec.js
    const scope = page.locator('[data-testid=deck-calendar-split-tier]')
    await expect(scope.locator('option')).toHaveText(['All'])
    await scope.selectOption('all')
    await expect(grid.locator('.fc-event').filter({ hasText: CUT_ROW })).toHaveCount(1)
    await expect(calendarRow(tasks, CUT_ROW, 'task')).toHaveCount(1)
  })

  // The calendar is the page's main thing: on a phone the grid stands first and is the same grid as on a wide screen (seven days, a month's calendar), with the
  // tasks of its days under it.
  test('on a phone the calendar comes first: the week has seven columns, the month is a seven-column calendar, and the grid stands over the tasks', async ({ page, request }) => {
    await page.setViewportSize({ width: PHONE_WIDTH, height: PHONE_HEIGHT })
    await openDeckAt(page, request, 'calendar')
    const grid = page.locator('[data-testid=deck-week-grid]')
    await expect(grid.locator('.fc-col-header-cell')).toHaveCount(7)
    // the days of the week are as wide as the titles need, so the seven slide sideways inside the week's frame (deck-week-titles.spec.js); the frame stands inside the screen
    await expectInsideTheScreen(grid.locator('.fc-view-harness'))
    await expectGridOverTasks(page, grid)
    await expect(page.locator('.fc-list')).toHaveCount(0)

    await page.locator('[data-testid=deck-calendar-view-month]').click()
    const month = page.locator('[data-testid=deck-month-grid]')
    await expect(month.locator('.fc-col-header-cell')).toHaveCount(7)
    await expect(month.locator('.fc-daygrid-body tr').first().locator('.fc-daygrid-day')).toHaveCount(7)
    await expectInsideTheScreen(month.locator('.fc-col-header-cell'))
    await expectGridOverTasks(page, month)
    await expect(page.locator('.fc-list')).toHaveCount(0)

    await page.locator('[data-testid=deck-calendar-view-today]').click()
    await expectGridOverTasks(page, page.locator('[data-testid=deck-week-grid]'))
  })

  test('a row moved among its brothers in the list keeps its place after a reload', async ({ page, request }) => {
    await openDeckAt(page, request, 'tasks')
    await chooseHandsOrder(page)
    const goalId = await rowId(listRow(page, GOAL))
    await expect.poll(async () => [...(await titlesUnder(page, goalId))].sort()).toEqual([...PROJECTS].sort())
    const before = await titlesUnder(page, goalId)
    await listRow(page, before[0]).locator('[data-testid=deck-list-handle]').first().focus()
    await page.keyboard.press('ArrowDown')
    const moved = [before[1], before[0]]
    await expect.poll(() => titlesUnder(page, goalId)).toEqual(moved)
    // the backend holds the order, so a new read of the page shows it too
    await expect.poll(async () => {
      const { items } = await readDeckRows(request)
      return items.filter((item) => String(item.parent_id) === goalId).sort((a, b) => a.position - b.position).map((item) => item.title)
    }).toEqual(moved)
    await page.reload()
    await page.locator('[data-testid=chat-input]').waitFor({ state: 'visible' })
    await openDeck(page)
    await page.locator('[data-testid=deck-nav-tasks]').click()
    await expect.poll(() => titlesUnder(page, goalId)).toEqual(moved)
  })
})

const PHONE_WIDTH = 390
const PHONE_HEIGHT = 844

// Every box of `cells` stands inside the width of the screen (the month is not a calendar that needs a sideways move; the week's frame is).
async function expectInsideTheScreen(cells) {
  const edges = await cells.evaluateAll((nodes) => nodes.map((node) => node.getBoundingClientRect()).map(({ left, right }) => [left, right, window.innerWidth]))
  for (const [left, right, width] of edges) {
    expect(left).toBeGreaterThanOrEqual(0)
    expect(right).toBeLessThanOrEqual(width + 1)
  }
}

// The grid ends where the tasks of its days begin: the tasks are under it, not over it.
async function expectGridOverTasks(page, grid) {
  const tasks = page.locator('[data-testid=deck-week-today]')
  await expect(tasks).toBeVisible()
  const [gridBox, tasksBox] = [await grid.boundingBox(), await tasks.boundingBox()]
  expect(gridBox.y + gridBox.height).toBeLessThanOrEqual(tasksBox.y + 1)
}

// The day `days` after `day` (both as YYYY-MM-DD), by whole days on the calendar.
function dayFrom(day, days) {
  const at = new Date(`${day}T00:00:00Z`)
  at.setUTCDate(at.getUTCDate() + days)
  return at.toISOString().slice(0, 10)
}
