// @vitest-environment jsdom
//
// The pages of a goal, a project and a milestone: the way to the page, the head (and its ✎ that writes it), how far it has come counted from below, the rows under it (done ones left out until asked, and counted),
// the questions and the timeline, and what a press on a title goes to.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act, within } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchItems: vi.fn(), fetchOutlook: vi.fn(), patchItem: vi.fn(), postState: vi.fn(), fetchTimeline: vi.fn(), fetchQuestionsOf: vi.fn() }))
vi.mock('../../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))
vi.mock('../../../../src/features/deck/pages/pageApi.js', () => ({ fetchTimeline: api.fetchTimeline, fetchQuestionsOf: api.fetchQuestionsOf }))

import { applyBoardRead, resetBoard } from '../../../../src/features/deck/boardState.js'
import PageHost from '../../../../src/features/deck/pages/PageHost.jsx'
import { closePage, getSnapshot as getPage, openPage } from '../../../../src/features/deck/pages/pageState.js'
import { closeSheet, getSnapshot as getSheet } from '../../../../src/features/deck/sheetState.js'
import { OUTLOOK_RESPONSE, TIER_DECK, TODAY, row } from '../sampleBoard.js'

const evidence = (n) => `Made ${n}. PR #${n}`
const done = (id, parent, title, at) => row(id, 'task', parent, id, title, { state: 'done', done_at: at, done_evidence: evidence(id), assignee: TIER_DECK })
const ROWS = [
  row(1, 'goal', null, 1, 'One place for rows', { done_condition: 'Every tab reads Deck', due: '2027-01-31', due_kind: 'estimate', overview: null,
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

const show = async (page) => {
  render(<PageHost />)
  await act(async () => applyBoardRead({ items: { today: TODAY, books: [{ name: 'personal', items: ROWS, links: LINKS, health_advice: {} }] }, outlook: OUTLOOK_RESPONSE }))
  act(() => openPage({ ...page, book: 'personal' }))
}
const text = (testid, within_ = screen) => within_.getByTestId(testid).textContent

beforeEach(() => {
  api.fetchTimeline.mockRejectedValue(new Error('no door yet'))
  api.fetchQuestionsOf.mockResolvedValue([])
})
afterEach(() => {
  cleanup()
  act(() => { closePage(); closeSheet(); resetBoard() })
  vi.resetAllMocks()
})

describe('the page of a project', () => {
  it('says the way to it, what it is for and what it delivers, who holds it and the milestone it goes to, and is held up by its own state derived from below', async () => {
    await show({ kind: 'project', id: 2 })
    expect(screen.getByTestId('deck-page-crumbs').textContent).toContain('Book')
    expect(within(screen.getByTestId('deck-page-crumbs')).getAllByTestId('deck-page-crumb').map((node) => node.textContent)).toEqual(['Book', 'One place for rows'])
    expect(text('deck-page-crumb-here')).toBe('Make Deck')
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
    expect(text('deck-page-progress-split')).toBe('Doing 1 · Waiting 1 · Not begun 2')
    expect(text('deck-page-progress-estimate')).toContain('22.00%')
    expect(text('deck-page-progress-estimate')).toContain('5.70%')
    expect(text('deck-page-progress-shares')).toBe('Share of the 7-day window. The sum of the rows below · estimate: head 4.00% + children 18.00% · spent: head 1.00% + children 4.70%')
    expect(text('deck-page-last-done')).toContain('12-21')
    expect(text('deck-page-look-again')).toBe('1 waiting; next day to look at them: 12/22 (1)')
  })

  it('leaves done and cancelled rows out and says how many, then gathers them under the open ones, the newest done first', async () => {
    await show({ kind: 'project', id: 2 })
    const titles = () => screen.getAllByTestId('deck-page-row-title').map((node) => node.textContent)
    expect(titles()).toEqual(['Write to the calendar', 'Agree to the permission', 'Rework proposals', 'Late for the milestone', 'Early for the milestone'])
    expect(text('deck-page-hidden')).toBe('3 done, 1 cancelled are hidden')
    fireEvent.click(screen.getByTestId('deck-page-show-closed'))
    expect(titles().slice(-3)).toEqual(['Answer the why', 'Split the hands', 'Dropped'])
    expect(screen.getByTestId('deck-page-closed-line').textContent).toContain('3 done')
    expect(screen.queryByTestId('deck-page-hidden')).toBeNull()
  })

  it('leaves a done request under a task that is still open out too, and counts it', async () => {
    await show({ kind: 'project', id: 2 })
    expect(screen.getAllByTestId('deck-page-row-title').map((node) => node.textContent)).not.toContain('Done request')
    expect(text('deck-page-hidden')).toBe('3 done, 1 cancelled are hidden')
  })

  it('draws a request one step in, under the task it is under, and a done row with its day', async () => {
    await show({ kind: 'project', id: 2 })
    const request = screen.getAllByTestId('deck-page-row').find((node) => node.dataset.rowId === '6')
    expect(request.className).toContain('deck-page-trow-sub')
    fireEvent.click(screen.getByTestId('deck-page-show-closed'))
    const finished = screen.getAllByTestId('deck-page-row').find((node) => node.dataset.rowId === '7')
    expect(finished.className).toContain('deck-row-done')
    expect(finished.textContent).toContain('Done 12-21')
  })

  it('opens a task as a sheet over this page, and goes to the page of the goal from its way', async () => {
    await show({ kind: 'project', id: 2 })
    fireEvent.click(screen.getAllByTestId('deck-page-row-title')[0])
    expect(getSheet().target).toEqual({ kind: 'row', book: 'personal', id: 4 })
    expect(getPage().page).toEqual({ kind: 'project', book: 'personal', id: 2 })
    fireEvent.click(screen.getAllByTestId('deck-page-crumb')[1])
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
    api.fetchItems.mockResolvedValue({ ok: true, today: TODAY, books: [] })
    api.fetchOutlook.mockResolvedValue(OUTLOOK_RESPONSE)
    await show({ kind: 'project', id: 2 })
    expect(screen.queryByTestId('deck-page-edit')).toBeNull()
    fireEvent.click(screen.getByTestId('deck-page-edit-open'))
    fireEvent.change(screen.getByTestId('deck-sheet-edit-purpose'), { target: { value: 'Replace the tickets and Vikunja' } })
    await act(async () => fireEvent.click(screen.getByTestId('deck-page-edit-save')))
    expect(api.patchItem).toHaveBeenCalledWith({ book: 'personal', id: 2, changes: { purpose: 'Replace the tickets and Vikunja' } })
  })
})

describe('the page of a goal', () => {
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
    fireEvent.click(screen.getAllByTestId('deck-page-row-title')[0])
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
  it('says its day and how many days are left, and for each project tied to it the tasks that remain up to it and, in red, those after it', async () => {
    await show({ kind: 'milestone', id: 10 })
    expect(text('deck-page-head')).toContain('12 days to go')
    expect(screen.getByTestId('deck-page-milestone-head').textContent).toContain('Progress')
    const project = screen.getByTestId('deck-page-milestone-project')
    expect(project.textContent).toContain('Make Deck')
    expect(project.textContent).toContain('Early for the milestone')
    expect(project.querySelector('.deck-page-late').textContent).toContain('2 days after the due day')
    expect(project.querySelector('.deck-page-late').textContent).toContain('12/26')
    fireEvent.click(within(project).getByText('Late for the milestone'))
    expect(getSheet().target).toEqual({ kind: 'row', book: 'personal', id: 11 })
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
