// @vitest-environment jsdom
//
// The milestone: a day by which something is to be done, on an axis of its own beside the goals. The list draws it over the goals of its book with the projects tied to it and
// gives each project a tag "→ <milestone>"; the gantt draws it as the first row of its book (a diamond on its day, in its own colour) and names the projects; the tree of goals
// has no root for it; the bar of tiers, done rows and provisional rows cut it as they cut the rest.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act, within } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchItems: vi.fn(), fetchOutlook: vi.fn() }))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))

import GanttView from '../../../src/features/deck/GanttView.jsx'
import ListView from '../../../src/features/deck/ListView.jsx'
import { resetBoard } from '../../../src/features/deck/boardState.js'
import { resetDeck } from '../../../src/features/deck/deckState.js'
import { resetFolds } from '../../../src/features/deck/foldState.js'
import { chooseDisplay } from '../../../src/features/deck/displayState.js'
import { closePage, getSnapshot as getPage } from '../../../src/features/deck/pages/pageState.js'
import { closeSheet } from '../../../src/features/deck/sheetState.js'
import { listTree } from '../../../src/features/deck/listTree.js'
import { milestoneLeftText, milestoneLines, milestoneRows, milestoneTagText } from '../../../src/features/deck/milestoneData.js'
import { resetSeats } from '../../../src/features/deck/seatState.js'
import { resetSplit } from '../../../src/features/deck/splitState.js'
import { setSessions } from '../../../src/state/sessions.js'
import { OUTLOOK_RESPONSE, TIER_CLIENT, TIER_DECK, TODAY, row } from './sampleBoard.js'

const ITEMS = [
  row(1, 'goal', null, 1, 'Ship', { deadline: '2026-12-31', due: '2026-12-28' }),
  row(2, 'project', 1, 1, 'Core', { owner: TIER_DECK }),
  row(3, 'project', 1, 2, 'Deploy', { owner: TIER_CLIENT }),
  row(4, 'task', 2, 1, 'Write', { assignee: TIER_DECK, start_planned: '2026-12-08', due: '2026-12-14' }),
  row(30, 'milestone', null, 5, 'Release day', { owner: TIER_DECK, due: '2026-12-24', done_condition: 'the release is out' }),
  row(31, 'milestone', null, 6, 'Old event', { owner: TIER_CLIENT, due: '2026-12-01', state: 'done', done_condition: 'held' }),
]
const LINKS = [
  { id: 1, kind: 'milestone', item_id: 2, other_id: 30, external_db: null },
  { id: 2, kind: 'milestone', item_id: 3, other_id: 30, external_db: null },
  { id: 3, kind: 'milestone', item_id: 3, other_id: 31, external_db: null },
  { id: 4, kind: 'depends', item_id: 3, other_id: 2, external_db: null },
]
const BOOK = { name: 'personal', items: ITEMS, links: LINKS, health_advice: {} }

const respondWith = (items = ITEMS, links = LINKS) => api.fetchItems.mockResolvedValue({ ok: true, today: TODAY, books: [{ name: 'personal', items, links, health_advice: {} }] })

beforeEach(() => {
  respondWith()
  api.fetchOutlook.mockResolvedValue(OUTLOOK_RESPONSE)
})

afterEach(() => {
  cleanup()
  act(() => { closeSheet(); closePage() })
  act(() => { resetBoard(); resetDeck(); resetFolds(); resetSeats(); resetSplit(); setSessions([]) })
  vi.resetAllMocks()
})

describe('the lines and rows of the milestones', () => {
  it('reads the projects tied to each milestone and the milestones each project works toward, in the order of the days', () => {
    const { projectsOf, milestonesOf } = milestoneLines(BOOK)
    expect(projectsOf.get(30).map((item) => item.title)).toEqual(['Core', 'Deploy'])
    // the done milestone holds its project, but the project no longer works toward it
    expect(projectsOf.get(31).map((item) => item.title)).toEqual(['Deploy'])
    expect(milestonesOf.get(3).map((item) => item.title)).toEqual(['Release day'])
    expect(milestonesOf.get(2).map((item) => item.title)).toEqual(['Release day'])
    expect(projectsOf.has(99)).toBe(false)
  })

  it('leaves a milestone line that does not join a project to a milestone out', () => {
    const odd = { ...BOOK, links: [{ id: 9, kind: 'milestone', item_id: 4, other_id: 30, external_db: null }, { id: 10, kind: 'milestone', item_id: 2, other_id: 2, external_db: null }] }
    expect(milestoneLines(odd).projectsOf.size).toBe(0)
  })

  it('shows the open milestones with their projects, a done one only when done rows are asked for', () => {
    expect(milestoneRows(BOOK, { scope: null, showDone: false, showCancelled: false }).map(({ item, projects }) => [item.title, projects.map((project) => project.title)])).toEqual([['Release day', ['Core', 'Deploy']]])
    expect(milestoneRows(BOOK, { scope: null, showDone: true, showCancelled: false }).map(({ item }) => item.title)).toEqual(['Old event', 'Release day'])
  })

  it('shows a cancelled milestone only when cancelled rows are asked for, and a done one only when done rows are, each without the other', () => {
    const book = { ...BOOK, items: [...ITEMS, row(32, 'milestone', null, 7, 'Called off', { owner: TIER_DECK, due: '2026-12-02', state: 'cancelled', done_condition: 'held' })] }
    const titles = (view) => milestoneRows(book, { scope: null, ...view }).map(({ item }) => item.title)
    expect(titles({ showDone: false, showCancelled: false })).toEqual(['Release day'])
    expect(titles({ showDone: true, showCancelled: false })).toEqual(['Old event', 'Release day'])
    expect(titles({ showDone: false, showCancelled: true })).toEqual(['Called off', 'Release day'])
    expect(titles({ showDone: true, showCancelled: true })).toEqual(['Old event', 'Called off', 'Release day'])
  })

  it('narrows to a tier: the milestone it holds and the milestone a project of it works toward, each with that tier\'s projects', () => {
    const scope = { id: TIER_CLIENT, agent: 'agent_a', names: ['AP', 'Client'], only: false }
    const rows = milestoneRows(BOOK, { scope, showDone: false, showCancelled: false })
    expect(rows.map(({ item, projects, isWay }) => [item.title, projects.map((project) => project.title), isWay])).toEqual([['Release day', ['Deploy'], true]])
  })

  it('is no root of the tree of goals', () => {
    expect(listTree(ITEMS, { scope: null, showClosed: true, pressed: new Map() }).map((node) => node.item.title)).toEqual(['Ship'])
  })
})

describe('the words of a milestone', () => {
  const t = (key, values = {}) => ({ 'deck.milestone_left': `${values.days} days left`, 'deck.milestone_late': `${values.days} days late`, 'deck.milestone_left_today': 'Today', 'deck.milestone_to_day': `→ ◆ ${values.day}`, 'deck.milestone_to': `→ ${values.title}` })[key]

  it('say how far off the day is, in days left, today and days late, and nothing for a closed milestone or one with no day', () => {
    expect(milestoneLeftText({ due: '2026-12-24', state: 'todo' }, t, '2026-12-21')).toBe('3 days left')
    expect(milestoneLeftText({ due: '2026-12-21', state: 'todo' }, t, '2026-12-21')).toBe('Today')
    expect(milestoneLeftText({ due: '2026-12-19', state: 'todo' }, t, '2026-12-21')).toBe('2 days late')
    expect(milestoneLeftText({ due: '2026-12-24', state: 'done' }, t, '2026-12-21')).toBe('')
    expect(milestoneLeftText({ due: null, state: 'todo' }, t, '2026-12-21')).toBe('')
    expect(milestoneLeftText({ due: '2026-12-24', state: 'todo' }, t, null)).toBe('')
  })

  it('give the short tag of a milestone with a day, and its title when it has none', () => {
    expect(milestoneTagText({ due: '2026-12-24', title: 'Release day' }, t, '2026-12-21')).toBe('→ ◆ 12/24')
    expect(milestoneTagText({ due: '2027-01-05', title: 'Release day' }, t, '2026-12-21')).toBe('→ ◆ 2027/1/5')
    expect(milestoneTagText({ due: null, title: 'Release day' }, t, '2026-12-21')).toBe('→ Release day')
  })
})

describe('the list', () => {
  it('draws the milestone over the goals with its day, its tier and its projects, and tags each project with the milestone it works toward', async () => {
    render(<ListView />)
    const band = await screen.findByTestId('deck-milestones')
    const milestones = within(band).getAllByTestId('deck-milestone')
    expect(milestones).toHaveLength(1)
    expect(within(milestones[0]).getByTestId('deck-list-title').textContent).toBe('Release day')
    expect(within(milestones[0]).getByTestId('deck-milestone-name').textContent).toBe('Milestone')
    expect(within(milestones[0]).getByTestId('deck-milestone-due').textContent).toBe('12/24')
    expect(within(milestones[0]).getByTestId('deck-milestone-left').textContent).toBe('12 days left')
    expect(within(milestones[0]).getByTestId('deck-milestone-projects').textContent).toBe('PJs toward it: 2')
    expect(within(milestones[0]).getByTestId('deck-milestone-projects').title).toBe('Projects: Core, Deploy')
    // the band stands before the goals of the book
    expect(band.compareDocumentPosition(screen.getAllByTestId('deck-list-row').find((node) => node.dataset.level === 'goal')) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    const tags = (title) => screen.getAllByTestId('deck-list-row').find((node) => node.dataset.level === 'project' && node.querySelector('[data-testid="deck-list-title"]').textContent === title)
      .querySelectorAll('[data-testid="deck-list-milestone-tag"]')
    expect([...tags('Core')].map((node) => node.textContent)).toEqual(['→ ◆ 12/24'])
    expect([...tags('Deploy')].map((node) => node.textContent)).toEqual(['→ ◆ 12/24'])
    expect(tags('Core')[0].title).toBe('Works toward the milestone Release day')
  })

  it('goes to the page of the milestone from the title of its line and from the tag of a project that works toward it', async () => {
    render(<ListView />)
    const band = await screen.findByTestId('deck-milestones')
    fireEvent.click(within(band).getByTestId('deck-sheet-open'))
    expect(getPage().page).toEqual({ kind: 'milestone', book: 'personal', id: 30 })
    act(() => closePage())
    const core = screen.getAllByTestId('deck-list-row').find((node) => node.dataset.level === 'project' && node.querySelector('[data-testid="deck-list-title"]').textContent === 'Core')
    fireEvent.click(within(core).getByTestId('deck-list-milestone-tag'))
    expect(getPage().page).toEqual({ kind: 'milestone', book: 'personal', id: 30 })
  })

  it('draws no row of the goals for a milestone, and nothing when the book has none', async () => {
    respondWith(ITEMS.filter((item) => item.level !== 'milestone'), [])
    render(<ListView />)
    await screen.findAllByTestId('deck-list-row')
    expect(screen.queryByTestId('deck-milestones')).toBeNull()
    expect(screen.queryAllByTestId('deck-list-milestone-tag')).toHaveLength(0)
  })

  it('draws a book that holds only a milestone', async () => {
    respondWith([ITEMS[4]], [])
    render(<ListView />)
    expect(await screen.findAllByTestId('deck-milestone')).toHaveLength(1)
    expect(screen.getByTestId('deck-milestone-none').textContent).toBe('No project is tied to it')
    expect(screen.queryByTestId('deck-list-none-shown')).toBeNull()
  })
})

describe('the gantt', () => {
  const titleOf = (node) => node.querySelector('[data-testid="deck-gantt-title"] .deck-gantt-title-text')?.textContent

  it('draws the milestone as the first row of the book, a diamond on its day in its own colour, with the projects tied to it', async () => {
    render(<GanttView />)
    const rows = await screen.findAllByTestId('deck-gantt-row')
    expect(rows[0].dataset.kind).toBe('milestone')
    expect(titleOf(rows[0])).toBe('Release day')
    const bar = within(rows[0]).getByTestId('deck-gantt-bar')
    expect(bar.dataset.shape).toBe('diamond')
    expect(bar.className).toContain('deck-gantt-level-milestone')
    expect(within(rows[0]).getByTestId('deck-gantt-milestone-projects').textContent).toBe('Core / Deploy')
    expect(rows.map((node) => node.dataset.kind)).toEqual(['milestone', 'goal', 'project', 'task', 'project'])
  })

  it('tags a project with the milestones it works toward', async () => {
    render(<GanttView />)
    const rows = await screen.findAllByTestId('deck-gantt-row')
    const project = (title) => rows.find((node) => node.dataset.kind === 'project' && titleOf(node) === title)
    expect([...project('Core').querySelectorAll('[data-testid="deck-gantt-milestone-tag"]')].map((node) => node.textContent)).toEqual(['→ ◆ 12/24'])
    expect(project('Deploy').querySelectorAll('[data-testid="deck-gantt-milestone-tag"]')).toHaveLength(1)
  })

  it('goes to the page of the milestone from the tag of a project that works toward it', async () => {
    render(<GanttView />)
    const rows = await screen.findAllByTestId('deck-gantt-row')
    fireEvent.click(within(rows.find((node) => node.dataset.kind === 'project' && titleOf(node) === 'Core')).getByTestId('deck-gantt-milestone-tag'))
    expect(getPage().page).toEqual({ kind: 'milestone', book: 'personal', id: 30 })
  })

  it('shows a done milestone when done rows are asked for, in the order of the days, and no tag toward it on the project', async () => {
    act(() => chooseDisplay({ closedMode: 'flow', showCancelled: true }))
    render(<GanttView />)
    const rows = await screen.findAllByTestId('deck-gantt-row')
    expect(rows.filter((node) => node.dataset.kind === 'milestone').map(titleOf)).toEqual(['Old event', 'Release day'])
    expect([...rows.find((node) => node.dataset.kind === 'project' && titleOf(node) === 'Deploy').querySelectorAll('[data-testid="deck-gantt-milestone-tag"]')].map((node) => node.textContent)).toEqual(['→ ◆ 12/24'])
  })

  it('shows a done milestone without a cancelled one when only done rows are asked for, and the other way round', async () => {
    respondWith([...ITEMS, row(32, 'milestone', null, 7, 'Called off', { owner: TIER_DECK, due: '2026-12-02', state: 'cancelled', done_condition: 'held' })])
    const milestonesShown = async () => (await screen.findAllByTestId('deck-gantt-row')).filter((node) => node.dataset.kind === 'milestone').map(titleOf)
    act(() => chooseDisplay({ closedMode: 'flow', showCancelled: false }))
    render(<GanttView />)
    expect(await milestonesShown()).toEqual(['Old event', 'Release day'])
    cleanup()
    act(() => chooseDisplay({ closedMode: 'hide', showCancelled: true }))
    render(<GanttView />)
    expect(await milestonesShown()).toEqual(['Called off', 'Release day'])
  })

  it('goes to the milestone from its title, and writes nothing over the chart about it: what it holds stands in its own row', async () => {
    render(<GanttView />)
    const rows = await screen.findAllByTestId('deck-gantt-row')
    fireEvent.click(within(rows[0]).getByTestId('deck-gantt-pick'))
    expect(getPage().page).toEqual({ kind: 'milestone', book: 'personal', id: 30 })
    expect(screen.queryByTestId('deck-gantt-picked')).toBeNull()
    expect(within(rows[0]).getByTestId('deck-gantt-milestone-projects').textContent).toBe('Core / Deploy')
  })
})
