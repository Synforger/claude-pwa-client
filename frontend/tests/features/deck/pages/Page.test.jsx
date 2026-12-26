// @vitest-environment jsdom
//
// The pages of a goal, a project and a milestone: the way to the page, the head (and its ✎ that writes it), how far it has come counted from below, the rows under it (the view's table, done ones left out until asked,
// and counted; the group a page opens in: the default preset, the form last seen, the first form), the questions and the timeline, and what a press on a title goes to.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act, waitFor, within } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchItems: vi.fn(), fetchOutlook: vi.fn(), patchItem: vi.fn(), postState: vi.fn(), fetchTimeline: vi.fn(), fetchQuestionsOf: vi.fn(), fetchViewPresets: vi.fn(), putViewPresets: vi.fn() }))
vi.mock('../../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))
vi.mock('../../../../src/features/deck/pages/pageApi.js', () => ({ fetchTimeline: api.fetchTimeline, fetchQuestionsOf: api.fetchQuestionsOf }))
vi.mock('../../../../src/_common/useIsWide.js', () => ({ useIsWide: () => true }))

import { applyBoardRead, resetBoard } from '../../../../src/features/deck/boardState.js'
import { resetDeck } from '../../../../src/features/deck/deckState.js'
import { chooseDisplay, getSnapshot as getDisplay, resetDisplay } from '../../../../src/features/deck/displayState.js'
import { resetPresets } from '../../../../src/features/deck/table/presetState.js'
import { resetOpenedPresets } from '../../../../src/features/deck/table/useViewPage.js'
import { getSnapshot as getSeats, resetSeats } from '../../../../src/features/deck/seatState.js'
import { resetSort } from '../../../../src/features/deck/sortState.js'
import PageHost from '../../../../src/features/deck/pages/PageHost.jsx'
import { resetListOrder } from '../../../../src/features/deck/listOrderState.js'
import { closePage, getSnapshot as getPage, openPage } from '../../../../src/features/deck/pages/pageState.js'
import { closeSheet, getSnapshot as getSheet } from '../../../../src/features/deck/sheetState.js'
import { OUTLOOK_RESPONSE, TIER_DECK, TODAY, row } from '../sampleBoard.js'
import { expectButtonsZoom, frameOf, keep, kept, percentOf, zoomOf, useDeviceStorage } from '../zoomAssert.js'

const evidence = (n) => `Made ${n}. PR #${n}`
const done = (id, parent, title, at) => row(id, 'task', parent, id, title, { state: 'done', done_at: at, done_evidence: evidence(id), assignee: TIER_DECK })
const ROWS = [
  row(1, 'goal', null, 1, 'One place for rows', { theme_counts: { open: 5, late: 1 }, done_condition: 'Every tab reads Deck', due: '2027-01-31', due_kind: 'estimate', overview: null,
    derived_state: 'doing', progress: { done: 0, total: 2, doing: 1, waiting: 0, todo: 1, estimate_pct: null, actual_pct: null } }),
  row(2, 'project', 1, 1, 'Make Deck', { owner: TIER_DECK, purpose: 'Replace the tickets', deliverable: 'The screens', done_condition: 'plan at tiers/AP/plan.md is done', estimate_head_pct: 4, estimate_children_pct: 18, actual_head_pct: 1, actual_children_pct: 4.7,
    derived_state: 'doing', progress: { done: 2, total: 6, doing: 1, waiting: 1, todo: 2, estimate_pct: 22, actual_pct: 5.7 },
    situation: { level: 'late', why: ['2 open rows are past their day'] } }),
  row(3, 'project', 1, 2, 'Move the tickets', { derived_state: 'todo', progress: { done: 0, total: 0, doing: 0, waiting: 0, todo: 0, estimate_pct: null, actual_pct: null } }),
  row(4, 'task', 2, 1, 'Write to the calendar', { state: 'doing', assignee: TIER_DECK, due: '2026-12-26', next_step: 'paste the URL' }),
  row(5, 'task', 2, 2, 'Rework proposals', { state: 'waiting', assignee: TIER_DECK, waiting_on: 'AP', due: '2026-12-11', next_check: '2026-12-22' }),
  row(6, 'subtask', 4, 1, 'Agree to the permission', { assignee: 'operator', due: '2026-12-22', needs_human: true }),
  done(7, 2, 'Answer the why', '2026-12-21T12:01:00+09:00'),
  done(8, 2, 'Split the hands', '2026-12-20T03:35:00+09:00'),
  row(9, 'task', 2, 9, 'Dropped', { state: 'cancelled' }),
  row(13, 'subtask', 4, 2, 'Done request', { state: 'done', done_at: '2026-12-20T09:00:00+09:00', assignee: 'operator' }),
  row(10, 'milestone', null, 1, 'Ship the rebuild', { due: '2026-12-24', owner: TIER_DECK, done_condition: 'It runs on the real machine', state: 'doing' }),
  row(11, 'task', 2, 10, 'Late for the milestone', { state: 'todo', assignee: TIER_DECK, due: '2026-12-26' }),
  row(12, 'task', 2, 11, 'Early for the milestone', { state: 'todo', assignee: TIER_DECK, due: '2026-12-22' }),
]
const LINKS = [{ id: 1, kind: 'milestone', item_id: 2, other_id: 10, external_db: null }]

const BOARD = { today: TODAY, books: [{ name: 'personal', items: ROWS, links: LINKS, health_advice: {} }] }

const show = async (page) => {
  render(<PageHost />)
  await act(async () => applyBoardRead({ items: BOARD, outlook: OUTLOOK_RESPONSE }))
  act(() => openPage({ ...page, book: 'personal' }))
}
const text = (testid, within_ = screen) => within_.getByTestId(testid).textContent
// the rows under the page, as the view's table draws them
const titles = () => screen.getAllByTestId('deck-table-row').map((node) => node.querySelector('[data-testid="deck-table-open"]').textContent)
const rowOf = (title) => screen.getAllByTestId('deck-table-row').find((node) => node.querySelector('[data-testid="deck-table-open"]').textContent === title)
const titleOf = (title) => within(rowOf(title)).getByTestId('deck-table-open')

function makeLocalStorage() {
  let held = {}
  return { getItem: (key) => (key in held ? held[key] : null), setItem: (key, value) => { held[key] = String(value) }, removeItem: (key) => { delete held[key] } }
}

beforeEach(() => {
  vi.stubGlobal('localStorage', makeLocalStorage())
  api.fetchTimeline.mockRejectedValue(new Error('no door yet'))
  api.fetchQuestionsOf.mockResolvedValue([])
  api.fetchItems.mockResolvedValue(BOARD)
  api.fetchOutlook.mockResolvedValue(OUTLOOK_RESPONSE)
  api.fetchViewPresets.mockResolvedValue({ ok: true, available: true, presets: [], defaults: {} })
  api.putViewPresets.mockResolvedValue({ ok: true, available: true, presets: [], defaults: {} })
})
afterEach(() => {
  cleanup()
  act(() => { closePage(); closeSheet(); resetBoard(); resetDeck(); resetSeats(); resetSort(); resetDisplay(); resetPresets(); resetOpenedPresets(); resetListOrder() })
  vi.resetAllMocks()
  vi.unstubAllGlobals()
})

describe('the page of a project', () => {
  it('says the way to it, what it is for and what it delivers, who holds it and the milestone it goes to, and is held up by its own state derived from below', async () => {
    await show({ kind: 'project', id: 2 })
    expect(screen.getByTestId('deck-page-crumbs').textContent).toContain('Book')
    expect(within(screen.getByTestId('deck-page-crumbs')).getAllByTestId('deck-page-crumb').map((node) => node.textContent)).toEqual(['Book'])
    expect(screen.getByTestId('deck-page-crumbs').textContent).not.toContain('Stands in')
    expect(within(screen.getByTestId('deck-page-crumbs')).getAllByTestId('deck-table-chip').map((node) => node.textContent)).toEqual(['One place for rows', 'Ship the rebuild'])
    // one line for each parent of the PJ (a theme, a milestone), each ending in the page's own name
    expect(screen.getAllByTestId('deck-page-crumb-here').map((node) => node.textContent)).toEqual(['Make Deck', 'Make Deck'])
    expect(text('deck-page-title')).toBe('Make Deck')
    const facts = Object.fromEntries(screen.getAllByTestId('deck-page-fact').map((node) => [node.dataset.fact, node.textContent]))
    expect(facts.purpose).toContain('Replace the tickets')
    expect(facts.deliverable).toContain('The screens')
    expect(facts.milestones).toContain('Ship the rebuild')
    expect(text('deck-page-state')).toContain('Doing')
    expect(text('deck-page-situation')).toBe('Late')
    expect(text('deck-page-why')).toContain('2 open rows are past their day')
  })

  it('says the progress the backend worked out, the cancelled one outside the whole, the estimate against what was spent and its head and children, and when the waiting are to be looked at again', async () => {
    await show({ kind: 'project', id: 2 })
    expect(text('deck-page-progress-count')).toContain('Tasks done 2 / 6')
    expect(text('deck-page-progress-count')).toContain('(1 cancelled, not counted)')
    expect(text('deck-page-progress-split')).toBe('Doing 1 · Waiting 1 · In review 0 · Not begun 2')
    expect(text('deck-page-progress-estimate')).toContain('22.00%')
    expect(text('deck-page-progress-estimate')).toContain('5.70%')
    expect(text('deck-page-progress-shares')).toBe('Share of the 7-day window. The sum of the rows below · estimate: head 4.00% + children 18.00% · spent: head 1.00% + children 4.70%')
    expect(text('deck-page-last-done')).toContain('12-21')
    expect(text('deck-page-look-again')).toBe('1 waiting; next day to look at them: 12/22 (1)')
  })

  it('puts the rows under it in the view\'s table, a request one step in under its task, and leaves done and cancelled rows out and counted until the face asks', async () => {
    await show({ kind: 'project', id: 2 })
    expect(titles().sort()).toEqual(['Agree to the permission', 'Early for the milestone', 'Late for the milestone', 'Rework proposals', 'Write to the calendar'])
    expect(rowOf('Agree to the permission').className).toContain('deck-table-request')
    expect(rowOf('Write to the calendar').className).not.toContain('deck-table-request')
    expect(text('deck-table-note')).toContain('hidden')
    act(() => chooseDisplay({ closedMode: 'bottom', showCancelled: true }))
    expect(titles().slice(-3).sort()).toEqual(['Answer the why', 'Dropped', 'Split the hands'])
    expect(rowOf('Answer the why').className).toContain('deck-table-closed')
    expect(rowOf('Answer the why').textContent).toContain('12/21')
  })

  it('opens with the preset its group (a PJ\'s page × the table) chose as its default, and keeps the presets of that group apart from the task seat\'s and the other groups\'', async () => {
    api.fetchViewPresets.mockResolvedValue({ ok: true, available: true, presets: [
      { name: 'By state', screen: 'page-project-table', view: { kind: 'table', row_kind: 'task', group: ['state'] } },
      { name: 'Of the goals', screen: 'page-theme-table', view: { kind: 'table', row_kind: 'task', group: ['project'] } },
    ], defaults: { 'page-project-table': 'By state', 'page-theme-table': 'Of the goals' } })
    await show({ kind: 'project', id: 2 })
    await waitFor(() => expect(getDisplay().tableGroup).toEqual(['state']))
    fireEvent.click(screen.getByTestId('deck-task-display'))
    const part = await screen.findByTestId('deck-view-presets-part')
    expect(part.textContent).toContain('By state')
    expect(part.textContent).not.toContain('Of the goals')
    expect(screen.getByTestId('deck-view-tag-presets').textContent).toContain('By state')
  })

  it('opens in the first form of its group while nothing is the default and the device has seen none: a PJ\'s page lists its tasks with no heading, whatever the seat chose', async () => {
    act(() => chooseDisplay({ rowKind: 'project', tableGroup: ['theme'] }))
    await show({ kind: 'project', id: 2 })
    expect(getDisplay().rowKind).toBe('task')
    expect(getDisplay().tableGroup).toEqual([])
    expect(getSeats().taskView).toBe('table')
    expect(screen.getByTestId('deck-view-tag-presets').textContent).toContain('none')
  })

  it('opens a theme\'s page headed by theme and a milestone\'s page listing its PJs headed by milestone', async () => {
    await show({ kind: 'goal', id: 1 })
    expect(getDisplay().rowKind).toBe('task')
    expect(getDisplay().tableGroup).toEqual(['theme'])
    act(() => openPage({ kind: 'milestone', book: 'personal', id: 10 }))
    await waitFor(() => expect(getDisplay().rowKind).toBe('project'))
    expect(getDisplay().tableGroup).toEqual(['milestone'])
  })

  it('keeps what is chosen under a page for its group on the device (not in the seat\'s display), and the seat shows what it had once the page is left', async () => {
    act(() => chooseDisplay({ rowKind: 'project', tableGroup: ['theme'] }))
    const seat = getDisplay()
    const onDevice = localStorage.getItem('cpc_deck_display')
    await show({ kind: 'project', id: 2 })
    act(() => chooseDisplay({ tableGroup: ['state'] }))
    expect(localStorage.getItem('cpc_deck_display')).toBe(onDevice)
    expect(JSON.parse(localStorage.getItem('cpc_deck_page_memory')).forms['project:table'].group).toEqual(['state'])
    act(() => closePage())
    expect(getDisplay()).toEqual(seat)
    expect(getSeats().taskView).toBe('table')
    // the page of another PJ opens in the form its group was last seen in
    act(() => openPage({ kind: 'project', book: 'personal', id: 3 }))
    await waitFor(() => expect(getDisplay().tableGroup).toEqual(['state']))
    // the default preset of the group wins over the form last seen
    act(() => closePage())
    api.fetchViewPresets.mockResolvedValue({ ok: true, available: true, presets: [{ name: 'By day', screen: 'page-project-table', view: { kind: 'table', row_kind: 'task', group: ['due'] } }], defaults: { 'page-project-table': 'By day' } })
    act(() => resetPresets())
    act(() => openPage({ kind: 'project', book: 'personal', id: 2 }))
    await waitFor(() => expect(getDisplay().tableGroup).toEqual(['due']))
  })

  it('opens a kind of page in the view it was last seen in, and each view of it in its own form', async () => {
    await show({ kind: 'project', id: 2 })
    fireEvent.click(screen.getByTestId('deck-task-view-kanban'))
    await waitFor(() => expect(getSeats().taskView).toBe('kanban'))
    act(() => chooseDisplay({ rowKind: 'project' }))
    fireEvent.click(screen.getByTestId('deck-task-view-table'))
    await waitFor(() => expect(getDisplay().rowKind).toBe('task'))
    fireEvent.click(screen.getByTestId('deck-task-view-kanban'))
    await waitFor(() => expect(getDisplay().rowKind).toBe('project'))
    act(() => closePage())
    expect(getSeats().taskView).toBe('table')
    act(() => openPage({ kind: 'project', book: 'personal', id: 3 }))
    await waitFor(() => expect(getSeats().taskView).toBe('kanban'))
    // the kind of the other page is its own: a theme\'s page was never seen in the kanban
    act(() => openPage({ kind: 'goal', book: 'personal', id: 1 }))
    await waitFor(() => expect(getSeats().taskView).toBe('table'))
  })

  it('goes back to the first form of its group, not the seat\'s, with "back to the first form"', async () => {
    await show({ kind: 'milestone', id: 10 })
    act(() => chooseDisplay({ rowKind: 'task', tableGroup: ['state'] }))
    fireEvent.click(screen.getByTestId('deck-task-display'))
    fireEvent.click(await screen.findByTestId('deck-view-reset'))
    expect(getDisplay().rowKind).toBe('project')
    expect(getDisplay().tableGroup).toEqual(['milestone'])
  })

  it('opens a task as a sheet over this page, and goes to the page of the goal from its way', async () => {
    await show({ kind: 'project', id: 2 })
    fireEvent.click(titleOf('Write to the calendar'))
    expect(getSheet().target).toEqual({ kind: 'row', book: 'personal', id: 4 })
    expect(getPage().page).toEqual({ kind: 'project', book: 'personal', id: 2 })
    fireEvent.click(within(screen.getByTestId('deck-page-crumbs')).getAllByTestId('deck-table-chip')[0])
    expect(getPage().page).toEqual({ kind: 'goal', book: 'personal', id: 1 })
  })

  it('shows the timeline the door gave: a day at a time, newest first, each entry with its row, its line and what the work made', async () => {
    api.fetchTimeline.mockResolvedValue([
      { at: '2026-12-21T12:01:00+09:00', kind: 'done', item_id: 7, title: 'Answer the why', line: 'Made 7.', refs: ['PR #7', '`task check`'] },
      { at: '2026-12-21T09:00:00+09:00', kind: 'decided', item_id: 4, title: 'Write to the calendar', line: 'Write it from Deck', refs: [] },
      { at: '2026-12-20T22:29:00+09:00', kind: 'answered', item_id: 4, title: 'Write to the calendar', line: 'Yes, measure first', refs: [] },
    ])
    await show({ kind: 'project', id: 2 })
    await act(async () => {})
    const days = screen.getAllByTestId('deck-page-timeline-day')
    expect(days.map((node) => node.querySelector('h3').textContent)).toEqual(['12-21', '12-20'])
    const entries = within(days[0]).getAllByTestId('deck-page-timeline-entry')
    expect(entries.map((node) => node.dataset.kind)).toEqual(['done', 'decided'])
    expect(entries[0].textContent).toContain('Made 7.')
    expect(within(entries[0]).getByTestId('deck-page-timeline-refs').textContent).toContain('task check')
    expect(api.fetchTimeline).toHaveBeenCalledWith({ book: 'personal', id: 2 }, expect.anything())
  })

  it('turns the timeline round with the switch at its heading, the oldest day first, and keeps the choice for the next page', async () => {
    api.fetchTimeline.mockResolvedValue([
      { at: '2026-12-21T12:01:00+09:00', kind: 'done', item_id: 7, title: 'Answer the why', line: 'Made 7.', refs: [] },
      { at: '2026-12-20T22:29:00+09:00', kind: 'answered', item_id: 4, title: 'Write to the calendar', line: 'Yes, measure first', refs: [] },
    ])
    await show({ kind: 'project', id: 2 })
    await act(async () => {})
    const toggle = within(screen.getByTestId('deck-page-timeline')).getByTestId('deck-order-toggle')
    expect(toggle.textContent).toBe('Newest first ⇅')
    fireEvent.click(toggle)
    expect(toggle.textContent).toBe('Oldest first ⇅')
    expect(screen.getAllByTestId('deck-page-timeline-day').map((node) => node.querySelector('h3').textContent)).toEqual(['12-20', '12-21'])
  })

  it('shows the timeline the door gave in its place, and folds what is past the first five', async () => {
    const at = (n) => `2026-12-${String(10 + n).padStart(2, '0')}T10:00:00+09:00`
    api.fetchTimeline.mockResolvedValue(Array.from({ length: 8 }, (_, n) => ({ at: at(8 - n), kind: 'done', item_id: 7, title: `Entry ${n}`, line: `Line ${n}`, refs: [] })))
    await show({ kind: 'project', id: 2 })
    await act(async () => {})
    expect(screen.getAllByTestId('deck-page-timeline-entry')).toHaveLength(5)
    expect(text('deck-page-timeline-more')).toBe('3 earlier ›')
    fireEvent.click(screen.getByTestId('deck-page-timeline-more'))
    expect(screen.getAllByTestId('deck-page-timeline-entry')).toHaveLength(8)
  })

  it('says the questions asked below it with their answers, read from the questions door for the rows that show a question', async () => {
    api.fetchQuestionsOf.mockResolvedValue([{ id: 1, item_id: 7, title: 'Write it to Google?', answer: 'Yes, measure first', answered_at: '2026-12-20T22:29:00+09:00', asked_at: '2026-12-20T20:00:00+09:00', needs_human: false }])
    await show({ kind: 'project', id: 2 })
    await act(async () => {})
    const question = screen.getByTestId('deck-page-question')
    expect(question.textContent).toContain('Answered 12-20 22:29')
    expect(question.textContent).toContain('Yes, measure first')
    expect(api.fetchQuestionsOf.mock.calls[0][0]).toEqual([{ book: 'personal', id: 6 }])
  })

  it('writes the head through the door of changes only after its ✎, and only what differs', async () => {
    api.patchItem.mockResolvedValue({ ok: true })
    await show({ kind: 'project', id: 2 })
    expect(screen.queryByTestId('deck-page-edit')).toBeNull()
    fireEvent.click(screen.getByTestId('deck-page-edit-open'))
    fireEvent.change(screen.getByTestId('deck-sheet-edit-purpose'), { target: { value: 'Replace the tickets and Vikunja' } })
    await act(async () => fireEvent.click(screen.getByTestId('deck-page-edit-save')))
    expect(api.patchItem).toHaveBeenCalledWith({ book: 'personal', id: 2, changes: { purpose: 'Replace the tickets and Vikunja' } })
  })
})

describe('the page of a goal', () => {
  it('says how many rows under it are open and late in the head, and has no state and no situation (a theme has neither)', async () => {
    await show({ kind: 'goal', id: 1 })
    expect(text('deck-page-theme-counts')).toBe('5 open · 1 late')
    expect(screen.queryByTestId('deck-page-state')).toBeNull()
    expect(screen.queryByTestId('deck-page-situation')).toBeNull()
  })

  it('says its overview as a dashed blank to write in while it has none, the shape it aims at, how sure its day is and the milestones its projects go to', async () => {
    await show({ kind: 'goal', id: 1 })
    const facts = Object.fromEntries(screen.getAllByTestId('deck-page-fact').map((node) => [node.dataset.fact, node.textContent]))
    expect(screen.getByTestId('deck-page-blank-overview').textContent).toContain('Not written.')
    expect(facts.done_condition).toContain('Every tab reads Deck')
    expect(facts.due).toContain('Estimated')
    expect(facts.milestones).toContain('Ship the rebuild')
    fireEvent.click(screen.getByTestId('deck-page-blank-overview'))
    expect(screen.getByTestId('deck-page-edit')).toBeTruthy()
  })

  it('says its projects, lists the projects that are late or at risk with the reasons, and goes to a project\'s page from its title', async () => {
    await show({ kind: 'goal', id: 1 })
    expect(text('deck-page-progress-count')).toContain('Projects done 0 / 2')
    const flagged = screen.getByTestId('deck-page-attention-row')
    expect(flagged.dataset.level).toBe('late')
    expect(flagged.textContent).toContain('Make Deck')
    expect(flagged.textContent).toContain('2 open rows are past their day')
    fireEvent.click(within(flagged).getAllByRole('button')[0])
    expect(getPage().page).toEqual({ kind: 'project', book: 'personal', id: 2 })
  })
})

describe('the timeline of a goal', () => {
  it('names the project each entry is under, which goes to its page', async () => {
    api.fetchTimeline.mockResolvedValue([{ at: '2026-12-21T12:01:00+09:00', kind: 'done', item_id: 7, title: 'Answer the why', line: 'Made 7.', refs: [] }])
    await show({ kind: 'goal', id: 1 })
    await act(async () => {})
    fireEvent.click(screen.getByTestId('deck-page-timeline-project'))
    expect(getPage().page).toEqual({ kind: 'project', book: 'personal', id: 2 })
  })
})

describe('the page of a milestone', () => {
  it('says its day and how many days are left, and how many of the PJs tied to it are done (the tasks too once the backend counts them)', async () => {
    await show({ kind: 'milestone', id: 10 })
    expect(text('deck-page-head')).toContain('12 days to go')
    expect(text('deck-page-milestone-projects')).toBe('Projects done 0 / 1')
    expect(screen.queryByTestId('deck-page-milestone-tasks')).toBeNull()
  })

  it('says the tasks done of those tied to it when the row carries the count', async () => {
    const counted = ROWS.map((one) => (one.id === 10 ? { ...one, progress: { done: 0, total: 1, doing: 0, waiting: 0, todo: 1, estimate_pct: null, actual_pct: null, tasks: { done: 1, total: 3 } } } : one))
    api.fetchItems.mockResolvedValue({ ...BOARD, books: [{ ...BOARD.books[0], items: counted }] })
    render(<PageHost />)
    await act(async () => applyBoardRead({ items: { ...BOARD, books: [{ ...BOARD.books[0], items: counted }] }, outlook: OUTLOOK_RESPONSE }))
    act(() => openPage({ kind: 'milestone', book: 'personal', id: 10 }))
    expect(text('deck-page-milestone-tasks')).toBe('Tasks done 1 / 3')
  })

  it('puts the PJs tied to it in the table every page has (not a table of its own), under the bar that picks the view', async () => {
    await show({ kind: 'milestone', id: 10 })
    expect(screen.getByTestId('deck-task-bar')).toBeTruthy()
    expect(screen.queryByTestId('deck-page-milestone-projects-table')).toBeNull()
    expect(titles()).toContain('Make Deck')
    fireEvent.click(titleOf('Make Deck'))
    expect(getPage().page).toEqual({ kind: 'project', book: 'personal', id: 2 })
  })
})

describe('a page whose row is not there', () => {
  it('says so, and the page of the book is the screen\'s own list', async () => {
    await show({ kind: 'project', id: 999 })
    expect(screen.getByTestId('deck-page-missing')).toBeTruthy()
    act(() => openPage({ kind: 'book', book: 'personal' }))
    expect(screen.queryByTestId('deck-page')).toBeNull()
    expect(screen.queryByTestId('deck-page-missing')).toBeNull()
  })
})

describe('the head of a project\'s timeline', () => {
  it('says what is moving with its next step and what waits with whom, before the days', async () => {
    api.fetchTimeline.mockResolvedValue([{ at: '2026-12-21T12:01:00+09:00', kind: 'done', item_id: 7, title: 'Answer the why', line: 'Made 7.', refs: [] }])
    await show({ kind: 'project', id: 2 })
    await act(async () => {})
    const now = screen.getByTestId('deck-page-now')
    expect(within(now).getByTestId('deck-page-now-doing').textContent).toContain('Write to the calendar')
    expect(within(now).getByTestId('deck-page-now-doing').textContent).toContain('Next step: paste the URL')
    expect(within(now).getByTestId('deck-page-now-waiting').textContent).toContain('1 waiting')
    expect(within(now).getByTestId('deck-page-now-waiting').textContent).toContain('Rework proposals waits for AP')
    expect(now.compareDocumentPosition(screen.getAllByTestId('deck-page-timeline-day')[0]) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
  })

  it('is not on the page of a goal', async () => {
    await show({ kind: 'goal', id: 1 })
    expect(screen.queryByTestId('deck-page-now')).toBeNull()
  })
})

describe('the zoom of a page', () => {
  useDeviceStorage()

  it('has its buttons at the right of the way at the top and a zoom of its own, and the rows under it keep the zoom of the table, apart from the page\'s', async () => {
    keep({ table: 0.5 })
    await show({ kind: 'project', id: 2 })
    await screen.findAllByTestId('deck-table-row')
    expect(screen.getByTestId('deck-page').querySelector('.deck-page-top [data-testid="deck-page-crumbs"] + [data-testid="deck-zoom"]')).not.toBeNull()
    expect(percentOf('page')).toBe('100%')
    expect(percentOf('table')).toBe('50%')
    await expectButtonsZoom('page')
    // the page's zoom did not move the table's, and the table is not inside what the page zooms
    expect(zoomOf('table')).toBe(0.5)
    expect(frameOf('table').closest('.deck-zoom-body')).toBeNull()
    expect(frameOf('page').querySelectorAll(':scope > .deck-zoom-body').length).toBe(2)
  })

  it('leaves Ctrl with the wheel over the rows to the rows: the table is zoomed and the page round it is not', async () => {
    await show({ kind: 'project', id: 2 })
    const rows = await screen.findAllByTestId('deck-table-row')
    const wheel = new WheelEvent('wheel', { deltaY: 100, ctrlKey: true, bubbles: true, cancelable: true })
    rows[0].dispatchEvent(wheel)
    expect(wheel.defaultPrevented).toBe(true)
    expect(zoomOf('table')).toBeLessThan(0.9)
    expect(zoomOf('page')).toBe(1)
    // over the head of the page it is the page that is zoomed
    screen.getByTestId('deck-page-head').dispatchEvent(new WheelEvent('wheel', { deltaY: 100, ctrlKey: true, bubbles: true, cancelable: true }))
    expect(zoomOf('page')).toBeLessThan(0.9)
    await waitFor(() => expect(kept().page).toBeLessThan(0.9))
  })

  it('keeps the head of a milestone\'s page in the zoomed part and its rows outside it, as the other pages', async () => {
    await show({ kind: 'milestone', id: 10 })
    await screen.findAllByTestId('deck-table-row')
    expect(frameOf('page').querySelectorAll(':scope > .deck-zoom-body').length).toBe(2)
    expect(frameOf('table').closest('.deck-zoom-body')).toBeNull()
    expect(frameOf('page').querySelector('.deck-zoom-body [data-testid="deck-page-head"]')).not.toBeNull()
  })
})