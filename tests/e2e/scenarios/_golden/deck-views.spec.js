// Golden path: the Deck screens over the sample notebook of Deck (backend/deck/sample/sample_deck.py).
// The list shows the goals, projects and tasks as one tree (a project a card with its tasks inside), the week draws a grid with the calendar's
// events and, when "Task days" is pressed, the rows that have a day (those of the open tab's tier at first, all of them when "All" is
// pressed) with the rows to do today beside it, and a row moved among its brothers in the list stays there after a reload because the
// backend holds the new order.

import { test, expect } from '@playwright/test'
import { loadDeckSample, readDeckRows, setDue } from '../../helpers/deck-sample.js'
import { seedSession } from '../../helpers/fixture.js'
import { openClient } from '../../helpers/pwa.js'

const SID = 'ses_e2echatgld'
const GOAL = 'Ship Deck'
const PROJECTS = ['Deck core', 'Deploy']
// To do soon, in the state todo: the rows to do today beside the week pick them. The row that stands for the week is given today as its day, as the sample's own
// days (December 2026) fall out of the weeks the screen reads once that month is past.
const DUE_SOON = ['Tables and rules', 'Doors for the tabs']
const WEEK_ROW = 'Tables and rules'
// Not to do now: waiting, put away for someday, provisional, done.
const NOT_NOW = ['Phone signing', 'Widget on the lock screen', 'Maybe a map screen', 'Write the plan']

// The row whose own title is `title`: a card holds the rows of its tasks, so the row is found from its title, not by the titles inside it.
const listRow = (page, title) => page.locator('[data-testid=deck-list-title]', { hasText: new RegExp(`^${title}$`) }).locator('xpath=ancestor::*[@data-testid="deck-list-row"][1]')
const rowId = (row) => row.getAttribute('data-row-id')
// The titles of the rows under one parent, from the top (the sample has a second goal of its own with a project under it).
// A card holds the titles of its tasks, so each row gives its own title: the first one inside it.
const titlesUnder = (page, parentId) => page.locator(`[data-testid=deck-list-row][data-parent="${parentId}"]`)
  .evaluateAll((rows) => rows.map((row) => row.querySelector('[data-testid=deck-list-title]').textContent))

async function openDeck(page, request, pane) {
  await seedSession(request, 'e2e-chat-golden')
  await openClient(page, { sid: SID })
  await page.locator('[data-testid=deck-open-button]').click()
  await page.locator(`[data-testid=deck-nav-${pane}]`).click()
}

// The sample's rows are assigned to no tier, so the list, narrowed to the open tab's tier at first, shows none until "All" is pressed.
async function showEveryRow(page) {
  await expect(page.locator('[data-testid=deck-list-none-shown]')).toBeVisible()
  await page.locator('[data-testid=deck-list-scope-all]').click()
}

test.describe('Deck screens', () => {
  test.beforeEach(async ({ request }) => {
    loadDeckSample()
    const { today } = await readDeckRows(request)
    await setDue(request, WEEK_ROW, today)
  })

  test('the list shows the goal, its projects and their tasks as a tree', async ({ page, request }) => {
    await openDeck(page, request, 'list')
    await showEveryRow(page)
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
    // closed rows stay out until asked for
    await expect(listRow(page, 'Write the plan')).toHaveCount(0)
    await page.locator('[data-testid=deck-list-closed]').check()
    await expect(listRow(page, 'Write the plan')).toHaveCount(1)
  })

  test('the week draws its grid with the calendar, the rows that have a day when asked, and the rows to do today beside it', async ({ page, request }) => {
    await openDeck(page, request, 'week')
    const grid = page.locator('[data-testid=deck-week-grid]')
    await expect(grid.locator('.fc-timegrid')).toBeVisible()
    // the week opens on the calendar's events, so no row of the tasks is in the grid yet
    await expect(page.locator('[data-testid=deck-week-mode-events]')).toHaveAttribute('aria-pressed', 'true')
    await expect(grid.locator('.fc-event').filter({ hasText: WEEK_ROW })).toHaveCount(0)
    await page.locator('[data-testid=deck-week-mode-tasks]').click()
    // the sample's rows are assigned to no tier, so none is of the open tab's tier until "All" is pressed
    await expect(page.locator('[data-testid=deck-week-scope-mine]')).toHaveAttribute('aria-pressed', 'true')
    await expect(grid.locator('.fc-event').filter({ hasText: WEEK_ROW })).toHaveCount(0)
    await page.locator('[data-testid=deck-week-scope-all]').click()
    await expect(grid.locator('.fc-event').filter({ hasText: WEEK_ROW })).toHaveCount(1)
    const titles = page.locator('[data-testid=deck-week-today] [data-testid=deck-today-title]')
    for (const title of DUE_SOON) await expect(titles.filter({ hasText: title })).toHaveCount(1)
    for (const title of NOT_NOW) await expect(titles.filter({ hasText: title })).toHaveCount(0)
    // the row of the task itself, not the rows under it (their way names it too)
    const row = page.locator('[data-testid=deck-week-today] [data-testid=deck-today-row]').filter({ has: page.locator('[data-testid=deck-today-title]').getByText(WEEK_ROW, { exact: true }) })
    await expect(row.locator('[data-testid=deck-today-way]')).toContainText(`${GOAL} › Deck core`)
    await expect(row.locator('[data-testid=deck-today-state]')).toBeVisible()
  })

  test('a row moved among its brothers in the list keeps its place after a reload', async ({ page, request }) => {
    await openDeck(page, request, 'list')
    await showEveryRow(page)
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
    await page.locator('[data-testid=deck-open-button]').click()
    await page.locator('[data-testid=deck-nav-list]').click()
    await showEveryRow(page)
    await expect.poll(() => titlesUnder(page, goalId)).toEqual(moved)
  })
})
